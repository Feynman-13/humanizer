# Humanizer Studio 桌面版

一个 Tk 桌面程序，把「文本改写」和「写作轨迹回放」放进同一个窗口。Windows 提供单文件 EXE，macOS 提供 `.app` 程序包；没有 Python 也能运行。

## 功能

- **Humanize 页**：输入/打开文本，调强度、候选数、seed 和开关，点 Rewrite 在后台线程改写；右侧显示改写文本、风险分、困惑度、突发度、判定和耗时；支持打开、保存、复制，以及一键把结果送到回放页。
- **Replay Studio 页**：沿用原回放器的全部功能——分析/编译、思考表编辑、时间轴预览、播放/停止、Word 窗口聚焦、OBS 录制控制；速度与 OBS 开关会随脚本保存和缩放。
- **数据本地处理**：默认引擎零依赖、零网络；只有开启 LLM 或 OBS 时才访问你配置的服务。
- **跨平台输入**：中文等字符用剪贴板粘贴（macOS 为 ⌘V，Windows 为 Ctrl+V），ASCII 仍用真实击键事件；窗口聚焦在 Windows 走 Win32，在 macOS 走 System Events。

## 下载与运行

| 系统 | 交付物 | 运行方式 |
| --- | --- | --- |
| Windows 10/11 | `Humanizer-Studio-Windows.zip` | 解压，运行 `Humanizer Studio.exe`；首次可能被 SmartScreen 拦，选「更多信息 → 仍要运行」 |
| macOS 11+ | `Humanizer-Studio-macOS-Intel.zip`（Intel）/ `Humanizer-Studio-macOS-AppleSilicon.zip`（Apple Silicon） | 解压，把 `.app` 拖到「应用程序」，右键 → 打开；若被 Gatekeeper 拦，去「系统设置 → 隐私与安全性」点「仍要打开」 |

macOS 首次使用回放功能时，系统可能请求**辅助功能（Accessibility）**和**自动化（Automation）**权限——前者用于发送按键，后者用于激活 Word 等目标窗口。旧系统路径为「系统偏好设置 → 安全性与隐私」。

## 从源码运行

```bash
git clone https://github.com/Feynman-13/humanizer.git
cd humanizer
python -m pip install -e '.[desktop]'
python -m humanizer.app
# 或安装后的命令
humanizer-studio
# 直接带文件/指定默认页启动
humanizer-studio --text essay.txt --tab replay
humanizer-studio --version
```

快捷键：Windows/Linux 用 Ctrl，macOS 用 ⌘。`Ctrl/⌘+R` 改写，`Ctrl/⌘+Enter` 开始/停止回放，`Ctrl/⌘+O` 打开，`Ctrl/⌘+S` 保存，`Ctrl/⌘+Q` 退出；复制输出只走 Edit 菜单，没有 `Ctrl/⌘+C` 快捷键（保留文本控件自身的复制行为）。界面字体自动跟随系统（Windows 为 Segoe UI/Consolas，macOS 为 San Francisco/Menlo，Linux 为 DejaVu）。

## 从源码打包

Windows（在 Windows 上执行）：

```powershell
scripts\build_windows.ps1
# 输出 dist\Humanizer Studio.exe 和 dist\Humanizer-Studio-Windows.zip
```

macOS（在 macOS 上执行）：

```bash
bash scripts/build_macos.sh
# 输出 dist/Humanizer Studio.app 和 dist/Humanizer-Studio-macOS.zip
UNIVERSAL=1 bash scripts/build_macos.sh  # 需要 universal2 Python，产出 Intel+Apple Silicon 通用包
```

两个脚本都会先安装 `.[desktop]` 再调用 `packaging/humanizer.spec`。图标由 `python scripts/make_icons.py` 生成；重新生成图标后再打包即可。发布流程由 `.github/workflows/desktop-release.yml` 处理：推 `desktop-v*` 标签会自动构建 Windows 与两个 macOS 架构（Intel 用 macos-13，Apple Silicon 用 macos-14，各自产出独立 zip）并把 zip 附到 Release；也可在 Actions 页手动触发。

## 已知边界

- 移动端不支持；回放依赖桌面键盘事件与窗口系统。
- 无代码签名的二进制会触发系统提示，这是分发证书问题，不是程序故障。
- `python -m humanizer.replay.gui` 仍是独立的回放器入口；桌面版只是把它嵌入第二个标签页。
- 打包体积较大是 Tk + PyAutoGUI 的代价；不需要桌面版时继续用零依赖 CLI 即可。
