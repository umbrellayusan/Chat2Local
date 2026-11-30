# Chat2Local (crypto-winter.xyz) 保姆级使用教程

> 覆盖 Windows / macOS / Linux 安装、4 大网页 AI（Gemini / ChatGPT / Claude / DeepSeek）联动、安全回滚及高频报错排查。由 **[crypto-winter.xyz](https://crypto-winter.xyz/)** 出品。

## 1. 启动本地沙箱服务（Python 3.10+，零第三方依赖）
```powershell
cd Chat2Local/server
python bridge_server.py --root "C:\path	o\your\project"
# 全自动免确认可加 --yolo（建议先 git commit）
```
复制终端打印出的 `鉴权 Token`。

## 2. 安装 Chrome 扩展
1. 打开 `chrome://extensions/` 开启 **开发者模式**。
2. 点 **加载未封装的扩展程序**，选择 `extension/` 文件夹（确认启用的是 **`Chat2Local (crypto-winter.xyz)`**，停用旧版测试扩展避免重复执行）。
3. 打开 Gemini / ChatGPT / Claude / DeepSeek 按 `F5` 刷新，粘贴 Token 点 **连接**。

## 3. 日常使用与安全回滚
- **一键引导**：点面板 **复制引导词** 发给 AI，随后直接提需求。
- **拖动/归位**：按住顶部标题栏任意拖动，双击标题栏恢复右下角。
- **防重跑**：已执行指令已持久化记录在浏览器本地，刷新不重跑；手动强制重跑需 4 秒内连点两次。
- **自动备份**：覆盖文件前自动备份到工作区 `.bridge_backup/`；连续自动 15 轮自动熔断。

## 4. Base USDC 升级 Pro
前往 **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/)** 使用 Base 原生 USDC 购买周/月/年/创始授权码，在面板 **设置** 中激活即可解锁 4 平台全自动与云端选择器热更新。
