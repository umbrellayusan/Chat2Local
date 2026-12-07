<p align="center">
  <img src="./assets/chat2local-hero.jpg" alt="Chat2Local — Local AI Coding Bridge connecting Web AI Chats to Your Local IDE Sandbox" width="100%" />
</p>

<h1 align="center">Chat2Local</h1>

<p align="center">
  <strong>Turn your existing Web AI chats (Gemini, ChatGPT, Claude, DeepSeek) into a safe local coding agent — zero API bills, zero cloud-drive sync lag, 100% auditable local sandbox.</strong>
</p>

<p align="center">
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest"><img src="https://img.shields.io/badge/release-v1.1.0-38bdf8?style=flat-square" alt="Release v1.1.0" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-34d399?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/dependencies-zero-0ea5e9?style=flat-square" alt="Zero Dependencies" />
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme&utm_campaign=chat2local"><img src="https://img.shields.io/badge/Pro%20Portal-Base%20USDC-6366f1?style=flat-square" alt="Base USDC Portal" /></a>
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme&utm_campaign=affiliate"><img src="https://img.shields.io/badge/Affiliate-30%25%20USDC-10b981?style=flat-square" alt="30% USDC Affiliate" /></a>
  <a href="https://crypto-winter.xyz/crypto-winter/"><img src="https://crypto-winter.xyz/badge/crypto-winter-index.svg" alt="Crypto Winter Index" height="20" /></a>
</p>

<p align="center">
  <a href="./README_ZH.md">中文文档</a> ·
  <a href="./docs/TUTORIAL_EN.md">Full Guide (EN)</a> ·
  <a href="./docs/TUTORIAL_ZH.md">保姆级教程 (ZH)</a> ·
  <a href="./PROTOCOL.md">Protocol Spec</a> ·
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest">Download v1.1.0</a> ·
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme">Pro Portal &amp; Free Trial</a>
</p>

---

## Why Chat2Local?

Already paying for **Gemini Pro, ChatGPT Plus, Claude Pro**, or using **DeepSeek Web** — yet still hitting **Antigravity / Cursor / Claude Code** quota limits or burning expensive API bills?

Instead of fragile Google Drive two-way sync workarounds (which choke on `node_modules` and risk file conflicts), **Chat2Local** bridges your existing browser AI tabs **directly to a locked local workspace on `127.0.0.1`**:

- **Zero copy-paste loop**: reads files, runs `grep_search` across your repo, applies edits, executes tests/builds, and feeds terminal output straight back to your Web AI chat.
- **v1.1.0 Anti-Freeze Async Engine**: non-blocking background job queue (`/execute_async`, `/jobs/<id>`, `/abort`), Win32 QuickEdit freeze immunity on Windows, one-click **Abort** button with full process-tree cleanup (`taskkill /F /T`), and `detach: true` support for dev servers.
- **100% auditable local sandbox**: pure Python standard library (`zero pip install`), easy to audit in 2 minutes before running on sensitive Web3 or production repos.
- **Hard security guardrails**: locked workspace root, `.env` / private-key / mnemonic blocking, automatic `.bridge_backup/` before every write, and a 15-turn auto-loop circuit breaker.
- **Double your IDE quota cleanly**: let Web Gemini / Claude handle heavy codebase exploration, refactors, boilerplate, and cross-review directly on disk — keeping your IDE/CLI quota strictly for hard debugging and final verification.

---

## Free Open-Core vs. Pro

| Feature | Open-Source Free | Pro (Includes 3-Day / 50-Run Free Trial) |
| :--- | :---: | :---: |
| 100% Auditable Local Sandbox Server (`127.0.0.1`, Zero Deps) | Yes | Yes |
| v1.1.0 Async Anti-Freeze Engine + Abort + `grep_search` | Yes | Yes |
| Workspace Lock + Secret File Blocker + Auto-Backup | Yes | Yes |
| Gemini Web Manual / One-Click Execution | Yes | Yes |
| **Full Auto-Loop (Zero Copy-Paste)** | 3-Day / 50-Run Trial | Unlimited |
| **Multi-Platform (Gemini + ChatGPT + Claude + DeepSeek)** | Trial | Unlimited |
| **Cloud DOM Selector Hot-Updates** (survives site UI changes) | Built-in Fallback | Auto-Synced |
| **In-Panel Dynamic Workspace Switcher** | CLI flag | In-Panel |

---

## Pro Pricing (Base Native USDC)

Instant on-chain checkout via **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme)** — pay with Base native USDC, zero middleman markup.

| Plan | Price | Best For |
| :--- | :--- | :--- |
| **Free Trial** | **$0** | **3 days or 50 auto-runs** — ship a real feature first |
| **Weekly Pass (7 Days)** | **$3.99 USDC** | Emergency sprint when Antigravity / Cursor / Claude Code quota hits cooldown |
| **Monthly Pro (30 Days)** | **$9.90 USDC** | Unlimited Reverse MCP (IDE → Web AI File-Sink) + 4 platforms + 12 refs (pays for itself in 2 days) |
| **Annual Pro (365 Days)** *(Most Popular)* | **$59.00 USDC** *(~$4.92/mo)* | Save 50% vs monthly · **$17.70 USDC** per referral at 30% partner tier |
| **Founder v1.x Pass** *(Early-Bird · list $99)* | **$69.00 USDC** | Lifetime all v1.x releases + Reverse MCP upgrades · **$20.70 USDC** per referral |

**30% Base USDC Affiliate Program**: Grab your personal referral link in **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=affiliate)** and earn **30% Base USDC** on every referred Pro purchase — open to developers, technical bloggers, and YouTube/X creators.

---

## Three steps to auto-connect

### 1. Download and load the extension

Download [Chat2Local-AllInOne-v1.1.0.zip](https://github.com/umbrellayusan/Chat2Local/releases/latest/download/Chat2Local-AllInOne-v1.1.0.zip) and extract it. In Chrome, Edge, or Brave, enable developer mode and load the unpacked extension/ directory. The Chromium build keeps its fixed extension ID. The installer can also discover Chat2Local IDs already loaded in supported browsers. The popup and in-page panel support English, Simplified Chinese, Japanese, and Korean. The direct-install ZIP targets Chromium browsers. Persistent installation in standard Firefox requires a Mozilla-signed build.

[Chat2Local website](https://crypto-winter.xyz/chat2local/) · [Privacy policy](https://crypto-winter.xyz/chat2local/privacy/)

### 2. Run the one-click installer and choose a project folder

With Python 3.10+ installed, double-click `一键安装并开启自动连接.bat` on Windows, or run `bash install_mac_linux.sh` in the extracted folder on macOS or Linux. Choose the project you want to share in the native folder picker. You can also select a folder from the Chat2Local panel after connecting.

The installer registers the Native Messaging host. Windows can start the bridge silently at sign-in. macOS and Linux wake the bridge on demand through a registered browser. Brave registration is available on Windows and macOS.

### 3. Open a chat and connect

Open Gemini, ChatGPT, Claude, or DeepSeek and wait for the green connection indicator. The extension wakes the loopback service and retrieves the local token automatically, so you can close the installer and skip manual token copying. Click **① 一键让AI接入本地** to fill the chat composer with the connection instructions. Review the text, add your task, and send it. If you already have a Pro key, paste it into the activation box at the top of the panel and select **Activate**.

## Install with pipx

The Python package installs the local bridge. Load the browser extension separately from the release. Once the package is published:

```sh
pipx run --spec crypto-winter-chat2local chat2local install --root .
pipx run --spec crypto-winter-chat2local chat2local status
pipx run --spec crypto-winter-chat2local chat2local start --root .
```

`install` registers Native Messaging and starts the background bridge. Omit `--root` to use an existing configured project or choose a folder. `status` checks the authenticated `127.0.0.1:18923/health` endpoint. Use `start` for a foreground session when the bridge is not already running. You can still run `python server/bridge_server.py --root .` from a source checkout.

To query status from a second terminal while foreground `start` is running, use `pipx install crypto-winter-chat2local` and call `chat2local status` directly. Concurrent `pipx run` invocations can wait on the same cache lock.

## Workspace and automation

Choose a single project folder. The service binds to `127.0.0.1` and checks `X-Bridge-Token`. Supported file operations block `.env` and private-key files and back up overwritten files in `.bridge_backup/`. Automatic loops stop after 15 turns. On Windows Abort uses `taskkill /F /T` for the job’s process tree. The one-click installer enables automatic execution. Review the project you are authorizing and the content you send to your AI provider.

## Built by Crypto Winter Labs

Explore the full **[Crypto winter](https://crypto-winter.xyz/?utm_source=github&utm_medium=readme)** developer & Web3 security ecosystem:
- **[6-Chain EVM Smart Contract Scanner & AI Audit Studio](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme)** — Base, BNB Chain, Ethereum, Arbitrum, Optimism & Polygon pre-audit scanning & Foundry regression test generation.
- **[2026 Crypto Winter Deep Research Guide](https://crypto-winter.xyz/crypto-winter/?utm_source=github&utm_medium=readme)** — On-chain cycle metrics, liquidity regimes & risk frameworks.
- **[Daily 4-Language Macro, Web3 & AI News Desk](https://crypto-winter.xyz/en/news/?utm_source=github&utm_medium=readme)** — Fact-checked institutional research in English, Chinese, French & German.
