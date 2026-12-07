# CCRecord Audio · iOS 10.2–10.3

基于 [Slogutis/CCRecord](https://github.com/Slogutis/CCRecord)（MIT）修改。

## 当前版本与验证状态

`0.1.8` 为设置列表中的 **CCRecord 录屏** 加入红底白色录制图标。在 **设置 → CCRecord 录屏 → 录屏码率** 可选择 **8、12、16 Mb/s** 三档，首次安装默认 8 Mb/s。修改从下一段录像开始生效。按目标码率估算，每分钟视频分别约 60、90、120 MB，实际大小随内容变化。安装包为 `dist/local.ccrecordaudio_0.1.8_iphoneos-arm.deb`，适用于已安装 MobileSubstrate 和 PreferenceLoader 的 arm64 iOS 10.2–10.3 设备。

在 iPad Pro 9.7 英寸（iOS 10.2.1）上用 ffprobe 检查实际录制的 H.264 视频轨道，8、12、16 Mb/s 三档的平均码率分别为 7.88、12.53、16.37 Mb/s。

旧版 `0.1.6` 的目标设备为越狱 iPhone 6 Plus / iOS 10.3.3 / ARM64。
用户已确认 `0.1.0` 录屏声音正常、录制期间手机流畅。
`0.1.1` 移除调试功能；`0.1.3` 保留麦克风关闭逻辑和原生圆角方形底盘，只重绘中央录制图标，用户已确认外观满意。

`0.1.6` 基于 `0.1.3`，点击开始或停止录屏后保持控制中心展开，由用户手动收起。只替换录屏按钮的切换动作，保留系统的开始、停止、保存和图标状态流程；没有加入采样率或延迟采集实验。已安装到手机，用户已确认新交互正常。

已知限制：先在桌面录屏、再启动部分旧游戏时，扬声器与录制声音可能加速、升调。目前请先打开游戏、等音乐正常后再录屏。采样率和延迟采集实验尚未可靠解决问题，已撤下；`0.1.6` 的音频逻辑沿用 `0.1.3`。调查与测试记录见 [AUDIO-INVESTIGATION.md](AUDIO-INVESTIGATION.md)。

原版 CCRecord 只通过 MobileGestalt 和 ControlCenterUI 打开系统隐藏的录屏按钮，实际录制由系统 ReplayKit 完成。
本版沿用系统按钮和保存流程，不依赖 Activator 或 Flipswitch，不需要安装独立 App。

## 相对原版的修改

- 强制 `RPScreenRecorder` 的麦克风状态为关闭。
- 点击录屏按钮开始或停止录制时，不再自动收起控制中心；其他快捷按钮和手动收起操作仍沿用系统流程。
- 拦截 iOS 10 系统录屏启动路径，在传入录制服务前再次明确关闭麦克风。
- 保留系统处理应用声音的路径，不强改 PCM 格式、采样率、音量或所有应用的音频会话。
- 保留控制中心原生圆角方形底盘、背景材质和点击效果，与旁边的手电筒、计时器和相机协调。
- 中央图标为简洁的圆环加实心圆点：未录制时为深色，录制时变红，尺寸和线宽与其他快捷图标接近。
- 只在录屏按钮上添加不接收触摸的图标绘制层，隐藏系统的旧录制/停止图标，避免方块残留；按钮原有触摸处理保持不变。
- 根据 `RPScreenRecorder.isRecording` 绘制状态，在系统更新录制状态、按钮布局变化时刷新，不使用轮询定时器。
- 不写插件文件日志或 NSLog，不采集音频诊断状态，不提供命令行调试通知入口。
- MobileGestalt 的内部设备标记只在排列控制中心按钮的同一线程中临时返回真。

上述麦克风关闭策略在当前手机上已得到用户实测确认。其他设备、系统版本或音频输出设备的效果尚未验证。

## 手机使用与测试

1. 解锁手机，打开有持续背景音乐/音效的游戏，先听一下正常声音。
2. 从屏幕底部上滑打开控制中心，在快捷按钮区域找到圆环加圆点的录屏图标；若没有直接出现，尝试在快捷按钮区域左右翻页。
3. 点一下开始录制，控制中心保持展开；手动收起后，玩 10–20 秒，观察扬声器音量和音质是否发生变化。
4. 再次打开控制中心，点同一按钮停止，控制中心保持展开，等待系统保存到相册。
5. 在相册播放视频，检查应用声音、画面方向以及停止后系统声音是否恢复正常。

本版目标是只录应用声音，关闭麦克风。系统可能弹出录屏权限提示，按提示允许。
若按钮缺失、无法停止、保存失败或声音异常，请反馈具体步骤和表现。
自 `0.1.1` 起已移除旧版的 `CCRecordAudio.log`、音频状态诊断和 `recordctl` 调试工具；控制中心是录制入口。

## 文件与构建

- `src/CCRecordAudio.m`：当前插件实现，不需要 Logos 预处理器。
- `CCRecordAudio.plist`：仅注入 SpringBoard 的 Substrate 过滤配置。
- `build.py`：Windows 编译，使用 iOS 10.3 SDK、Zig Clang 和 LLVM Mach-O 链接器。
- `tools/deploy.py`：在手机上用 ldid 签名、生成 DEB、安装并注销桌面。
- `Tweak.xm`、`CCRFS/`：保留的上游原始实现，当前 Windows 构建不使用。

`dist` 包含 CCRecord 和 PreferenceLoader 2.2.6 的安装包。设备尚未安装 PreferenceLoader 时，先安装 `preferenceloader_2.2.6.deb`，再安装 `local.ccrecordaudio_0.1.8_iphoneos-arm.deb`，最后重启 SpringBoard。设备已有 PreferenceLoader 时，可以直接安装 CCRecord。

随附的 PreferenceLoader 来自 BigBoss，按 GNU LGPL v3 分发。[原始安装包](http://apt.thebigboss.org/repofiles/cydia/debs2.0/preferenceloader_2.2.6.deb) · [2.2.6 源码](https://github.com/sbingner/preferenceloader/tree/56f477efc988e700db5ce37ae771c0405284dded) · [许可证](dist/PreferenceLoader-LICENSE.txt)

编译需要 Python、Zig 0.14.1、支持 Mach-O 的 LLVM 链接器，以及 iOS 10.3 SDK。SDK 和编译器不包含在仓库内。
可用环境变量 `RECORDER_ZIG`、`RECORDER_LINKER` 指定编译器和链接器的完整路径，或在忽略的 `.toolchain/local-tools.json` 中设置 `zig`、`linker` 路径。

首次准备 Python 依赖和 SDK：

```powershell
python -m pip install -r requirements.txt
git clone --depth 1 --filter=blob:none --sparse https://github.com/theos/sdks.git .toolchain/sdks
git -C .toolchain/sdks sparse-checkout set iPhoneOS10.3.sdk
```

在项目根目录执行：

```powershell
python build.py
python tools\deploy.py
```

部署时按提示输入手机 SSH 地址和 root 密码（密码不回显），端口默认 `2222`。
自动化部署可用 `IPHONE_HOST`、`IPHONE_PASSWORD`、`IPHONE_PORT` 环境变量指定连接信息。
使用已有 SSH 密钥时，可设置 `IPHONE_USE_KEYS=1`。
首次连接前应先通过普通 SSH 核实并保存手机主机密钥，部署脚本读取当前用户的 `~/.ssh/known_hosts`。
部署会重启 SpringBoard，请避免在游戏尚未保存或其他安装/传输任务进行时操作。

## 卸载

在 Cydia 中卸载 **CCRecord Audio (iOS 10.3)**，再注销桌面，或用 root SSH：

```sh
dpkg --purge local.ccrecordaudio
killall SpringBoard
```

不会自动卸载其他插件，也不会删除游戏数据或相册视频。

## 参考

- CCRecord：<https://github.com/Slogutis/CCRecord>
- iOS 10.2 ReplayKit / ControlCenterUI 接口声明：`nst/iOS-Runtime-Headers` 提交 `995b3bb9011192afcd70eed8fb73f1b6688c52f2`；所有使用的挂接点均已在实际 iOS 10.3.3 手机上核对存在。
- SDK：<https://github.com/theos/sdks>

许可证见 `LICENSE`。
