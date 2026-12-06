"""Build the iOS 10.2–10.3 arm64 tweak and Settings bundle on Windows."""
import os
import json
from pathlib import Path
import subprocess
import yaml

ROOT = Path(__file__).resolve().parent
local_tools = ROOT / '.toolchain/local-tools.json'
settings = json.loads(local_tools.read_text(encoding='utf-8')) if local_tools.exists() else {}
ZIG = Path(os.environ.get('RECORDER_ZIG') or settings.get('zig') or ROOT / '.toolchain/zig/zig.exe')
LINKER = Path(os.environ.get('RECORDER_LINKER') or settings.get('linker') or ROOT / '.toolchain/llvm/ld.lld.exe')
SDK = ROOT / '.toolchain/sdks/iPhoneOS10.3.sdk'
OUT = ROOT / 'build'
OUT.mkdir(exist_ok=True)


def run(command):
    result = subprocess.run([str(x) for x in command], cwd=ROOT,
                            capture_output=True, encoding='utf-8', errors='replace')
    if result.returncode:
        print(result.stdout)
        print(result.stderr[-10000:])
        raise SystemExit(result.returncode)


common = [ZIG, 'cc', '-target', 'aarch64-ios',
          '-Xclang', '-triple', '-Xclang', 'arm64-apple-ios10.2.0',
          '-isysroot', SDK, '-iframework', SDK / 'System/Library/Frameworks',
          '-isystem', SDK / 'usr/include', '-fblocks', '-O2',
          '-Wno-nullability-completeness', '-Wno-nullability-completeness-on-arrays',
          '-Wno-expansion-to-defined', '-Wno-availability', '-Wno-macro-redefined']
run([*common, '-fobjc-arc', '-c', 'src/CCRecordAudio.m', '-o', OUT / 'CCRecordAudio.o'])
run([*common, '-fobjc-arc', '-c', 'src/CCRecordPrefs.m', '-o', OUT / 'CCRecordPrefs.o'])
def symbols(path):
    path = path.resolve()
    text = path.read_text()
    if not text.startswith('---'):
        return symbols(path.parent / text.strip())
    text = text.replace('!tapi-tbd-v2', '').replace('!tapi-tbd-v3', '')
    result = set()
    for document in yaml.safe_load_all(text):
        for export in document.get('exports', []):
            if 'arm64' not in export.get('archs', []):
                continue
            result.update(export.get('symbols', []))
            result.update(export.get('weak-def-symbols', []))
            result.update(export.get('thread-local-symbols', []))
            for name in export.get('objc-classes', []):
                name = name[1:] if name.startswith('_') else name
                result.update(['_OBJC_CLASS_$_' + name, '_OBJC_METACLASS_$_' + name])
            for name in export.get('objc-ivars', []):
                name = name[1:] if name.startswith('_') else name
                result.add('_OBJC_IVAR_$_' + name)
    return result


# The old SDK uses TAPI v2 and checkout contains symlink text on Windows.
# Convert only the required link interfaces to v4; runtime libraries are Apple's.
stubs = OUT / 'link-stubs'
stubs.mkdir(exist_ok=True)
def stub(name, install, exported):
    document = {'tbd-version': 4, 'targets': ['arm64-ios'], 'install-name': install,
                'exports': [{'targets': ['arm64-ios'], 'symbols': sorted(exported)}]}
    (stubs / (name + '.tbd')).write_text('--- !tapi-tbd\n' + yaml.safe_dump(document) + '...\n')

system = symbols(SDK / 'usr/lib/libSystem.B.tbd')
for path in (SDK / 'usr/lib/system').glob('*.tbd'):
    system.update(symbols(path))
stub('libSystem', '/usr/lib/libSystem.B.dylib', system)
stub('libobjc', '/usr/lib/libobjc.A.dylib', symbols(SDK / 'usr/lib/libobjc.A.tbd'))
frameworks = ['Foundation', 'UIKit', 'ReplayKit', 'CoreFoundation', 'CoreGraphics']
for name in frameworks:
    stub(name, f'/System/Library/Frameworks/{name}.framework/{name}',
         symbols(SDK / f'System/Library/Frameworks/{name}.framework/{name}.tbd'))

prefs = '/System/Library/PrivateFrameworks/Preferences.framework/Preferences'
stub('Preferences', prefs, symbols(SDK / (prefs[1:] + '.tbd')))
link = [LINKER, '-flavor', 'darwin', '-arch', 'arm64', '-platform_version',
        'ios', '10.2', '10.3', '-syslibroot', SDK,
        '-L' + str(stubs)]
run([*link, '-dylib', '-install_name', '/Library/MobileSubstrate/DynamicLibraries/CCRecordAudio.dylib',
     OUT / 'CCRecordAudio.o', '-lSystem', '-lobjc',
     *[stubs / (name + '.tbd') for name in frameworks],
     '-o', OUT / 'CCRecordAudio.dylib'])
run([*link, '-bundle', OUT / 'CCRecordPrefs.o', '-lSystem', '-lobjc',
     *[stubs / (name + '.tbd') for name in ('CoreFoundation', 'Foundation', 'UIKit', 'Preferences')],
     '-o', OUT / 'CCRecordPrefs'])
print('Built CCRecordAudio and CCRecordPrefs for arm64 iOS 10.2–10.3.')
