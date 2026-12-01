<p align="center">
  <img src="./assets/chat2local-hero.jpg" alt="Chat2Local — 本地 AI 编程桥接工具，将网页版 AI 对话直接接入本地安全沙箱" width="100%" />
</p>

<h1 align="center">Chat2Local</h1>

<p align="center">
  <strong>把你现有的网页版 AI（Gemini / ChatGPT / Claude / DeepSeek）直接变成安全可控的本地编程 Agent —— 零 API 账单、零云盘同步延迟、本地沙箱 100% 开源可审计。</strong>
</p>

<p align="center">
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest"><img src="https://img.shields.io/badge/release-v1.0.2-38bdf8?style=flat-square" alt="Release v1.0.2" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-34d399?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/依赖-零第三方包-0ea5e9?style=flat-square" alt="零第三方依赖" />
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme_zh"><img src="https://img.shields.io/badge/Pro%20控制台-Base%20USDC-6366f1?style=flat-square" alt="Base USDC 控制台" /></a>
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme_zh&utm_campaign=affiliate"><img src="https://img.shields.io/badge/推广返佣-30%25%20USDC-10b981?style=flat-square" alt="30% USDC 返佣" /></a>
</p>

<p align="center">
  <a href="./README.md">English README</a> ·
  <a href="./docs/TUTORIAL_ZH.md">保姆级中文教程</a> ·
  <a href="./docs/TUTORIAL_EN.md">English Tutorial</a> ·
  <a href="./PROTOCOL.md">通信协议规范</a> ·
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest">下载 v1.0.2 打包版</a> ·
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme_zh">获取 Pro 与免费试用</a>
</p>

---

## 为什么做 Chat2Local？

已经买了 **Gemini Pro、ChatGPT Plus、Claude Pro** 或在用 **DeepSeek 网页版**，结果 **Antigravity / Cursor / Claude Code** 额度动不动就见底，按量调 API 又肉疼？

相比挂 Google Drive 双向同步（不仅会因 `node_modules` 碎文件卡死、还容易双端覆盖冲突），**Chat2Local** 直接通过“浏览器扩展 + 本机零依赖沙箱服务（仅监听 `127.0.0.1`）”，让网页版 AI **原生直连你的本地项目目录**：

- **彻底免复制粘贴**：支持 `grep_search` 全库极速检索、读取代码、修改文件、执行编译/单测，并把报错日志自动回传给网页 AI 闭环修复。
- **v1.0.2 防卡死异步引擎**：全新异步后台任务队列（`/execute_async`、`/jobs/<id>`、`/abort`），Windows 控制台自动免疫 QuickEdit 静默冻结，面板一键 **中止（Abort）** 彻底回收整个子进程树（`taskkill /F /T`），支持 `detach: true` 后台启动开发服务。
- **本地执行层 100% 开源透明**：纯 Python 标准库编写（零 `pip install` 第三方依赖），Web3 与全栈开发者 2 分钟即可审计完所有本地执行代码。
- **多重硬安全护栏**：工作目录严格锁死、`.env` / 私钥 / 助记词硬拦截、改写前自动备份到 `.bridge_backup/`、连续 15 轮自动熔断防失控。
- **无缝翻倍 IDE 额度**：把长文档、多语言页面、大段样板代码与跨窗口盲审交给网页版 Gemini / Claude 直接在本地盘干活，把宝贵的 IDE/CLI 额度留给高难排障与终审。

---

## 免费开源版 vs. Pro 专业版

| 功能项 | 开源免费版 | Pro 版（含 3 天 / 50 轮免费试用） |
| :--- | :---: | :---: |
| 100% 开源本地沙箱服务（仅监听 `127.0.0.1`，零依赖） | 支持 | 支持 |
| v1.0.2 防卡死异步引擎 + 一键 Abort + `grep_search` | 支持 | 支持 |
| 目录锁死 + 私钥/`.env` 拦截 + 自动备份 | 支持 | 支持 |
| Gemini 网页版手动一键执行 | 支持 | 支持 |
| **全自动连续闭环（免复制粘贴）** | 3 天 / 50 轮体验 | 不限次数 |
| **多平台全家桶（Gemini + ChatGPT + Claude + DeepSeek）** | 试用期全开 | 全部支持 |
| **云端 DOM 选择器热更新**（网页改版无感恢复） | 内置静态规则 | 自动热更新 |
| **悬浮窗内快捷切换工作目录** | 命令行参数 | 面板内直切 |

---

## Pro 定价（Base 主网原生 USDC）

通过 **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme_zh)** 使用 **Base 原生 USDC** 支付，链上确认秒级发卡：

| 档位 | 价格 | 适用人群 |
| :--- | :--- | :--- |
| **免费试用** | **$0** | **3 天或 50 次自动执行**，足够完整跑完一个真实模块 |
| **应急周卡（7 天）** | **$1.99 USDC** | IDE / CLI 额度刚见底，本周急着交付需求 |
| **标准月卡（30 天）** | **$4.99 USDC** | 日常高频全栈、独立开发与 Web3 开发者主力档位 |
| **主力年卡（365 天）** | **$19.99 USDC** *（早鸟价）* | 相比月卡省 65% 以上 |
| **创始 v1.x 买断版** *（限量 100 席）* | **$39.99 USDC** | 涵盖全部 v1.x 更新及至少 12 个月选择器维护 |

**30% Base USDC 推广返佣计划**：前往 **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=affiliate_zh)** 一键生成专属邀请链接，推荐好友或粉丝购买 Pro 即可自动获得 **30% Base 原生 USDC 返佣**（欢迎 AI / Web3 技术博主、独立开发者加入分润合作）。

---

## 2 分钟快速上手

### 1. 启动本地沙箱服务

需要 Python 3.10+（无需 `pip install` 任何第三方包）：

```powershell
cd server
python bridge_server.py --root "C:\path\to\your\project"
# 需要全程免确认可加 --yolo（建议先 git commit 留好回滚点）
```

复制终端打印出的随机鉴权 `Token`。

### 2. 加载 Chrome / Edge 扩展

1. 从 [GitHub Releases](https://github.com/umbrellayusan/Chat2Local/releases/latest) 下载 `Chat2Local-v1.0.2-Extension.zip` 并解压（或直接使用本仓库 `extension/` 目录）。
2. 浏览器打开 `chrome://extensions/`（或 `edge://extensions/`）并开启右上角 **开发者模式**。
3. 点击 **加载未封装的扩展程序**，选择 `extension/` 文件夹。
4. 打开 Gemini / ChatGPT / Claude / DeepSeek 网页并按 `F5` 刷新。
5. 在可拖拽的 **Chat2Local** 面板中粘贴 Token 点击 **连接**，即可开始使用。

### 3. 告诉 AI 使用桥接协议

在悬浮窗中点击 **复制引导词** 发送给 AI，然后直接说出你的代码修改需求即可。

---

## 更多 Crypto Winter Labs 开发者工具

访问 **[crypto-winter.xyz](https://crypto-winter.xyz/zh/?utm_source=github&utm_medium=readme_zh)** 探索完整生态：
- **[6 链 EVM 合约扫链 & AI 安全写代码工作台](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme_zh)** — 支持 Base / BNB Chain / Ethereum / Arbitrum / Optimism / Polygon 合约安全体检、最小修复补丁与 Foundry 回归测试生成。
- **[2026 Crypto Winter 深度指南](https://crypto-winter.xyz/zh/crypto-winter/?utm_source=github&utm_medium=readme_zh)** — 加密寒冬链上底部指标、流动性周期与仓位风控框架。
- **[每日四语宏观、Web3 与 AI 深度新闻台](https://crypto-winter.xyz/news/?utm_source=github&utm_medium=readme_zh)** — 中/英/法/德四语同步核查发布。
