"""Sign on the jailbroken phone, package a deb, install, and respring."""
import hashlib
import getpass
import io
import os
import plistlib
from pathlib import Path, PurePosixPath
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(os.environ['TEMP']) / 'codex-clutch-python'))
import paramiko


def connect():
    client = paramiko.SSHClient()
    client.load_host_keys(os.path.expanduser('~/.ssh/known_hosts'))
    host = os.environ.get('IPHONE_HOST') or input('iPhone SSH host: ').strip()
    use_keys = os.environ.get('IPHONE_USE_KEYS') == '1'
    password = None if use_keys else os.environ.get('IPHONE_PASSWORD') or getpass.getpass('iPhone root SSH password: ')
    port = int(os.environ.get('IPHONE_PORT', '2222'))
    client.connect(host, port=port,
                   username='root', password=password,
                   look_for_keys=use_keys, allow_agent=use_keys, timeout=10)
    return client


def command(client, text):
    _, stdout, stderr = client.exec_command(text, timeout=45)
    result, error = stdout.read(), stderr.read()
    if stdout.channel.recv_exit_status():
        raise RuntimeError(error.decode(errors='replace') + result.decode(errors='replace'))
    return result


def upload(client, path, data):
    channel = client.get_transport().open_session()
    channel.exec_command('cat > ' + path)
    channel.sendall(data)
    channel.shutdown_write()
    if channel.recv_exit_status():
        raise RuntimeError('Upload failed: ' + path)


def archive(entries):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode='w:gz', format=tarfile.USTAR_FORMAT) as tar:
        directories = {parent for name in entries for parent in PurePosixPath(name).parents
                       if parent != PurePosixPath('.')}
        for directory in sorted(directories, key=lambda p: (len(p.parts), str(p))):
            info = tarfile.TarInfo('./' + str(directory))
            info.type, info.mode = tarfile.DIRTYPE, 0o755
            info.uname, info.gname = 'root', 'wheel'
            tar.addfile(info)
        for name, (data, mode) in entries.items():
            info = tarfile.TarInfo('./' + name)
            info.uid = info.gid = 0
            info.uname, info.gname = 'root', 'wheel'
            info.size, info.mode = len(data), mode
            info.mtime = int(time.time())
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def ar(entries):
    result = bytearray(b'!<arch>\n')
    for name, data in entries:
        header = f'{name + "/":<16}{int(time.time()):<12}{0:<6}{0:<6}{"100644":<8}{len(data):<10}`\n'
        assert len(header) == 60
        result.extend(header.encode() + data)
        if len(data) % 2:
            result.extend(b'\n')
    return result


def main():
    client = connect()
    try:
        for filename in ['CCRecordAudio.dylib', 'CCRecordPrefs']:
            source = ROOT / 'build' / filename
            remote = '/var/tmp/ccrecord-audio-' + filename
            upload(client, remote, source.read_bytes())
            command(client, f'chmod 755 {remote} && ldid -S {remote}')
            source.write_bytes(command(client, 'cat ' + remote))
            command(client, 'rm -f ' + remote)
        entries = {
            'Library/MobileSubstrate/DynamicLibraries/CCRecordAudio.dylib': ((ROOT / 'build/CCRecordAudio.dylib').read_bytes(), 0o755),
            'Library/MobileSubstrate/DynamicLibraries/CCRecordAudio.plist': ((ROOT / 'CCRecordAudio.plist').read_bytes(), 0o644),
        }
        bundle = 'Library/PreferenceBundles/CCRecordPrefs.bundle/'
        for icon in ('icon.png', 'icon@2x.png', 'icon@3x.png'):
            entries[bundle + icon] = ((ROOT / 'resources/CCRecordPrefs' / icon).read_bytes(), 0o644)
        entries[bundle + 'CCRecordPrefs'] = ((ROOT / 'build/CCRecordPrefs').read_bytes(), 0o755)
        entries[bundle + 'Info.plist'] = (plistlib.dumps({
            'CFBundleIdentifier': 'local.ccrecordaudio.settings', 'CFBundleName': 'CCRecord',
            'CFBundleExecutable': 'CCRecordPrefs', 'CFBundlePackageType': 'BNDL',
            'CFBundleVersion': '1', 'NSPrincipalClass': 'CCRASettingsController',
        }), 0o644)
        entries[bundle + 'Root.plist'] = (plistlib.dumps({'title': 'CCRecord 录屏', 'items': [
            {'cell': 'PSGroupCell', 'label': '视频', 'footerText': '目标码率在下次开始录制时生效。'},
            {'cell': 'PSLinkListCell', 'detail': 'PSListItemsController', 'label': '录屏码率',
             'key': 'RPBitRateOverride', 'get': 'bitrate:', 'set': 'setBitrate:specifier:',
             'validTitles': ['8 Mb/s', '12 Mb/s', '16 Mb/s'],
             'validValues': [8000000, 12000000, 16000000]},
        ]}), 0o644)
        entries['Library/PreferenceLoader/Preferences/CCRecord.plist'] = (plistlib.dumps({'entry': {
            'bundle': 'CCRecordPrefs', 'cell': 'PSLinkCell', 'detail': 'CCRASettingsController',
            'isController': True, 'label': 'CCRecord 录屏', 'icon': 'icon.png',
        }}), 0o644)
        control = b'''Package: local.ccrecordaudio
Name: CCRecord Audio (iOS 10)
Version: 0.1.8
Architecture: iphoneos-arm
Depends: mobilesubstrate, preferenceloader, cy+cpu.arm64, firmware (>= 10.2), firmware (<< 10.4)
Conflicts: com.cabralcole.ccrecord
Description: Control Center screen recording with selectable 8, 12 or 16 Mb/s video bitrate.
Author: Local development, based on Cole Cabral CCRecord
Maintainer: Local development
Section: Tweaks
'''
        package = ar([('debian-binary', b'2.0\n'),
                      ('control.tar.gz', archive({'control': (control, 0o644)})),
                      ('data.tar.gz', archive(entries))])
        output = ROOT / 'dist/local.ccrecordaudio_0.1.8_iphoneos-arm.deb'
        output.parent.mkdir(exist_ok=True)
        output.write_bytes(package)
        print('Package:', output, 'SHA256:', hashlib.sha256(package).hexdigest(), flush=True)
        upload(client, '/var/tmp/ccrecord-audio.deb', package)
        print(command(client, 'dpkg -i /var/tmp/ccrecord-audio.deb').decode(errors='replace'), flush=True)
        # Remove only this tweak's old diagnostic log after upgrading.
        command(client, 'rm -f /var/mobile/Library/Logs/CCRecordAudio.log')
        # Restart only SpringBoard so Substrate loads this SpringBoard-only tweak.
        client.exec_command('killall SpringBoard')
        print('SpringBoard restart requested.', flush=True)
    finally:
        client.close()


if __name__ == '__main__':
    main()
