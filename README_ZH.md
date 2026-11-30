# Chat2Local (crypto-winter.xyz)

> **把你现有的网页版 AI（Gemini / ChatGPT / Claude / DeepSeek）直接变成安全可控的本地编程 Agent —— 零 API 账单，本地沙箱 100% 开源可审计。**

[English README](./README.md) · [保姆级中文教程](./docs/TUTORIAL_ZH.md) · [English Tutorial](./docs/TUTORIAL_EN.md) · [通信协议规范](./PROTOCOL.md) · [获取 Pro 授权 (Base USDC)](https://crypto-winter.xyz/portal/)

---

## 为什么做 Chat2Local？

已经买了 Gemini Pro、ChatGPT Plus、Claude Pro 或在用 DeepSeek 网页版，结果 CLI / IDE 客户端额度动不动就见底，按量调 API 又太肉疼？

**Chat2Local** 通过“浏览器扩展 + 本机零依赖沙箱服务”，把网页版对话直接接到你的本地项目目录：
- **彻底免复制粘贴**：自动读项目代码、修改文件、执行编译/单测、把报错日志自动回传给网页 AI 闭环修复。
- **本地执行层 100% 开源透明**：零第三方依赖，Web3 开发者 2 分钟即可审计完所有本地代码，绝不上传隐私。
- **多重硬安全护栏**：工作目录严格锁死、`.env`/私钥/助记词硬拦截、改写前自动备份到 `.bridge_backup/`、连续 15 轮自动熔断防刷屏。
- **可拖拽悬浮面板**：标题栏按住任意拖动、刷新记住位置、防拖出屏幕、双击标题栏一键归位。

> *[在此放一段 20 秒无剪辑演示 GIF：左侧网页对话自动运行，右侧 VS Code 代码实时修改并跑绿单元测试]*

---

## 免费开源版 vs. Pro 专业版

| 功能项 | 开源免费版 | Pro 版（含 3 天 / 50 轮免费试用） |
| :--- | :---: | :---: |
| 100% 开源本地沙箱服务（仅监听 `127.0.0.1`） | 支持 | 支持 |
| 目录锁死 + 私钥/`.env` 拦截 + 自动备份 | 支持 | 支持 |
| Gemini 网页版手动一键执行 | 支持 | 支持 |
| **全自动连续闭环（免复制粘贴）** | 3 天 / 50 轮体验 | 不限次数 |
| **多平台全家桶（Gemini + ChatGPT + Claude + DeepSeek）** | 试用期全开 | 全部支持 |
| **云端 DOM 选择器热更新**（网页改版 5 分钟无感恢复） | 内置静态规则 | 自动热更新 |
| **悬浮窗内快捷切换工作目录** | 命令行参数 | 面板内直切 |

---

## Pro 定价（Base 主网原生 USDC）

通过 [crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/) 使用 **Base 原生 USDC** 支付，链上秒级确认发卡：

| 档位 | 价格 | 适用人群 |
| :--- | :---: | :--- |
| **免费试用** | **$0** | **3 天或 50 次自动执行**，足够完整跑完一个模块 |
| **应急周卡（7 天）** | **$1.99 USDC** | CLI / IDE 额度刚用完，急着本周赶完需求 |
| **标准月卡（30 天）** | **$4.99 USDC** | 日常高频全栈与 Web3 开发者主力档位 |
| **主力年卡（365 天）** | **$19.99 USDC** *（早鸟价）* | 相比月卡省 65% 以上 |
| **创始 v1.x 买断版** *（限量 100 席）* | **$39.99 USDC** | 涵盖全部 v1.x 更新及至少 12 个月选择器适配维护 |

**推广返佣计划**：在 `crypto-winter.xyz/portal/` 生成专属邀请链接，推荐好友购买 Pro 享 **30% Base USDC 返佣**。

---

## 2 分钟快速上手

### 1. 启动本地沙箱服务

需要 Python 3.10+（无需 `pip install` 任何第三方包）：

```powershell
cd server
python bridge_server.py --root "C:\你的项目路径"
# 需要全程免确认可加 --yolo（建议先 git commit 留好回滚点）
```

复制终端打印出的随机鉴权 `Token`。

### 2. 加载 Chrome 扩展

1. 浏览器打开 `chrome://extensions/` 并开启右上角 **开发者模式**。
2. 点击 **加载未封装的扩展程序**，选择本仓库的 `extension/` 文件夹。
3. 打开 Gemini / ChatGPT / Claude / DeepSeek 网页并按 `F5` 刷新。
4. 在可拖拽的 **Chat2Local** 面板中粘贴 Token 点击 **连接**，即可开始使用。

### 3. 告诉 AI 使用桥接协议

在悬浮窗中点击 **复制引导词** 发送给 AI，然后直接说出你的代码修改需求即可。

---

## 更多开发者工具

由 **Crypto Winter Labs** 出品。主站 [crypto-winter.xyz](https://crypto-winter.xyz/) 同时提供 Base / BNB Chain 实时扫链与 29 USDC 授权 Solidity 合约预检服务。
