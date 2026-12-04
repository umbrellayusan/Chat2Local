# Chat2Local v1.1.0 使用教程

## 三步自动连接

### 1. 下载并加载扩展

下载 [Chat2Local-AllInOne-v1.1.0.zip](https://github.com/umbrellayusan/Chat2Local/releases/latest/download/Chat2Local-AllInOne-v1.1.0.zip) 并解压。在 Chrome、Edge 或 Brave 中开启开发者模式，加载解压后的 extension/ 目录。Chromium 解压版保留固定 ID，安装器也会查找受支持浏览器中已加载的 Chat2Local ID。弹出窗口和网页侧栏支持英文、简体中文、日文和韩文。此直装包适用于 Chromium 系浏览器。常规 Firefox 的永久安装需要 Mozilla 签名的版本。

### 2. 一键安装并选文件夹

安装 Python 3.10+ 后，Windows 双击 `一键安装并开启自动连接.bat`。macOS 或 Linux 在解压目录运行 `bash install_mac_linux.sh`。在弹窗选择要授权的项目文件夹，连接后也可在扩展面板点击「选文件夹」。

安装器会注册 Native Messaging。Windows 可在登录系统后静默自启。macOS/Linux 由已注册的浏览器按需唤醒。Brave 自动连接注册适用于 Windows 和 macOS。

### 3. 打开对话并连接

打开 Gemini、ChatGPT、Claude 或 DeepSeek，等待连接指示灯变绿。扩展会唤醒回环服务并自动取得本地 Token，安装完成后无需保留黑框终端或手抄 Token。点击 **① 一键让AI接入本地**，连接指令自动填入对话框。补充任务、检查内容后发送。已有 Pro 授权码时，在面板首屏粘贴并点击「激活」。

## 通过 pipx 安装

PyPI 包提供本地桥接器。浏览器扩展从发布包单独加载。PyPI 发布后执行：

```sh
pipx run --spec crypto-winter-chat2local chat2local install --root .
pipx run --spec crypto-winter-chat2local chat2local status
pipx run --spec crypto-winter-chat2local chat2local start --root .
```

`install` 注册 Native Messaging 并启动后台桥接。省略 `--root` 时使用已有工作区或弹窗选择。`status` 检查带鉴权的 `127.0.0.1:18923/health`。本地服务尚未运行时，可用 `start` 前台启动。从源码运行仍可使用 `python server/bridge_server.py --root .`。

如果需要在前台 `start` 运行时从另一终端查询状态，请先用 `pipx install crypto-winter-chat2local` 安装，再直接调用 `chat2local status`。同一包的并发 `pipx run` 可能等待缓存锁。

## 工作区与自动执行

请选择单个项目目录。服务仅绑定 `127.0.0.1` 并通过 `X-Bridge-Token` 鉴权。受支持的文件操作会拦截 `.env` 和私钥文件，覆盖前备份到 `.bridge_backup/`。自动循环达到 15 轮会停下，Windows 上的中止操作使用 `taskkill /F /T` 结束任务进程树。一键安装会开启自动执行，请核对授权目录与发送到网页 AI 的内容。

## 面板使用提示

- **一键引导**：点面板 **复制引导词** 发给 AI，随后直接提需求。
- **拖动/归位**：按住顶部标题栏任意拖动，双击标题栏恢复右下角。
- **防重跑**：已执行指令已持久化记录在浏览器本地，刷新不重跑；手动强制重跑需 4 秒内连点两次。

## Pro 授权

在 [Crypto Winter 工作台](https://crypto-winter.xyz/portal/#bridge) 购码后，回到扩展面板首屏粘贴并激活。
