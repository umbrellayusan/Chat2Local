<p align="center">
  <img src="./assets/chat2local-hero.jpg" alt="Chat2Local — Local AI Coding Bridge connecting Web AI Chats to Your Local IDE Sandbox" width="100%" />
</p>

<h1 align="center">Chat2Local</h1>

<p align="center">
  <strong>Turn your existing Web AI chats (Gemini, ChatGPT, Claude, DeepSeek) into a safe local coding agent — zero API bills, zero cloud-drive sync lag, 100% auditable local sandbox.</strong>
</p>

<p align="center">
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest"><img src="https://img.shields.io/badge/release-v1.0.2-38bdf8?style=flat-square" alt="Release v1.0.2" /></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-34d399?style=flat-square" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/dependencies-zero-0ea5e9?style=flat-square" alt="Zero Dependencies" />
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme&utm_campaign=chat2local"><img src="https://img.shields.io/badge/Pro%20Portal-Base%20USDC-6366f1?style=flat-square" alt="Base USDC Portal" /></a>
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme&utm_campaign=affiliate"><img src="https://img.shields.io/badge/Affiliate-30%25%20USDC-10b981?style=flat-square" alt="30% USDC Affiliate" /></a>
</p>

<p align="center">
  <a href="./README_ZH.md">中文文档</a> ·
  <a href="./docs/TUTORIAL_EN.md">Full Guide (EN)</a> ·
  <a href="./docs/TUTORIAL_ZH.md">保姆级教程 (ZH)</a> ·
  <a href="./PROTOCOL.md">Protocol Spec</a> ·
  <a href="https://github.com/umbrellayusan/Chat2Local/releases/latest">Download v1.0.2</a> ·
  <a href="https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme">Pro Portal &amp; Free Trial</a>
</p>

---

## Why Chat2Local?

Already paying for **Gemini Pro, ChatGPT Plus, Claude Pro**, or using **DeepSeek Web** — yet still hitting **Antigravity / Cursor / Claude Code** quota limits or burning expensive API bills?

Instead of fragile Google Drive two-way sync workarounds (which choke on `node_modules` and risk file conflicts), **Chat2Local** bridges your existing browser AI tabs **directly to a locked local workspace on `127.0.0.1`**:

- **Zero copy-paste loop**: reads files, runs `grep_search` across your repo, applies edits, executes tests/builds, and feeds terminal output straight back to your Web AI chat.
- **v1.0.2 Anti-Freeze Async Engine**: non-blocking background job queue (`/execute_async`, `/jobs/<id>`, `/abort`), Win32 QuickEdit freeze immunity on Windows, one-click **Abort** button with full process-tree cleanup (`taskkill /F /T`), and `detach: true` support for dev servers.
- **100% auditable local sandbox**: pure Python standard library (`zero pip install`), easy to audit in 2 minutes before running on sensitive Web3 or production repos.
- **Hard security guardrails**: locked workspace root, `.env` / private-key / mnemonic blocking, automatic `.bridge_backup/` before every write, and a 15-turn auto-loop circuit breaker.
- **Double your IDE quota cleanly**: let Web Gemini / Claude handle heavy codebase exploration, refactors, boilerplate, and cross-review directly on disk — keeping your IDE/CLI quota strictly for hard debugging and final verification.

---

## Free Open-Core vs. Pro

| Feature | Open-Source Free | Pro (Includes 3-Day / 50-Run Free Trial) |
| :--- | :---: | :---: |
| 100% Auditable Local Sandbox Server (`127.0.0.1`, Zero Deps) | Yes | Yes |
| v1.0.2 Async Anti-Freeze Engine + Abort + `grep_search` | Yes | Yes |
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
| **Weekly Pass (7 Days)** | **$1.99 USDC** | Emergency sprint when IDE/CLI quota hits cooldown |
| **Monthly Pro (30 Days)** | **$4.99 USDC** | Everyday full-stack, indie & Web3 builders |
| **Annual Pro (365 Days)** | **$19.99 USDC** *(Early Bird)* | Power users saving over 65% vs monthly |
| **Founder v1.x Pass** *(Limited 100)* | **$39.99 USDC** | All v1.x releases + 12+ months selector maintenance |

**30% Base USDC Affiliate Program**: Grab your personal referral link in **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=affiliate)** and earn **30% Base USDC** on every referred Pro purchase — open to developers, technical bloggers, and YouTube/X creators.

---

## Quick Start (2 Minutes)

### 1. Start the Local Sandbox Server

Requires Python 3.10+ (zero `pip install` needed):

```powershell
cd server
python bridge_server.py --root "C:\path\to\your\project"
# Add --yolo to skip terminal y/N prompts (commit your git branch first!)
```

Copy the generated `X-Bridge-Token` printed in your terminal.

### 2. Load the Chrome / Edge Extension

1. Download the latest `Chat2Local-v1.0.2-Extension.zip` from [GitHub Releases](https://github.com/umbrellayusan/Chat2Local/releases/latest) (or use the `extension/` folder in this repo).
2. Open `chrome://extensions/` (or `edge://extensions/`) and enable **Developer mode**.
3. Click **Load unpacked** and select the `extension/` directory.
4. Open Gemini, ChatGPT, Claude, or DeepSeek in your browser and press `F5`.
5. Paste your local Token into the draggable **Chat2Local** panel and click **Connect**.

### 3. Start Coding Without Copy-Paste

Click **Copy Prompt** inside the panel (or paste [PROTOCOL.md](./PROTOCOL.md)), then describe your coding task normally.

---

## Built by Crypto Winter Labs

Explore the full **[Crypto winter](https://crypto-winter.xyz/?utm_source=github&utm_medium=readme)** developer & Web3 security ecosystem:
- **[6-Chain EVM Smart Contract Scanner & AI Audit Studio](https://crypto-winter.xyz/portal/?utm_source=github&utm_medium=readme)** — Base, BNB Chain, Ethereum, Arbitrum, Optimism & Polygon pre-audit scanning & Foundry regression test generation.
- **[2026 Crypto Winter Deep Research Guide](https://crypto-winter.xyz/crypto-winter/?utm_source=github&utm_medium=readme)** — On-chain cycle metrics, liquidity regimes & risk frameworks.
- **[Daily 4-Language Macro, Web3 & AI News Desk](https://crypto-winter.xyz/en/news/?utm_source=github&utm_medium=readme)** — Fact-checked institutional research in English, Chinese, French & German.
