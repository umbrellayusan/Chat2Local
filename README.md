# Chat2Local (crypto-winter.xyz)

> **Turn your Web AI chats (Gemini, ChatGPT, Claude, DeepSeek) into a safe local coding agent — zero API bills, 100% auditable local sandbox.**

[中文文档](./README_ZH.md) · [Full Guide (EN)](./docs/TUTORIAL_EN.md) · [保姆级教程 (ZH)](./docs/TUTORIAL_ZH.md) · [Protocol Spec](./PROTOCOL.md) · [Pro Portal & Base USDC Checkout](https://crypto-winter.xyz/portal/)

---

## Why Chat2Local?

Already paying for Gemini Pro, ChatGPT Plus, Claude Pro, or using DeepSeek Web, yet still hitting CLI/IDE quota walls or paying steep API bills?

**Chat2Local** bridges your existing browser AI tabs directly to a locked local workspace on your machine:
- **Zero copy-paste loop**: reads project files, applies edits, runs tests/builds, and feeds terminal errors straight back to the chat.
- **100% auditable local execution**: the local Python sandbox server is fully open source with zero third-party dependencies.
- **Hard security guardrails**: locked workspace root, `.env`/private-key/mnemonic blocking, automatic backups before every write, and a 15-turn auto-loop circuit breaker.
- **Draggable floating controller**: move anywhere on screen, remembers position, double-click header to reset.

> *[Insert 20-second demo GIF here: Left side Web AI chat -> Right side VS Code updating & tests turning green]*

---

## Free Open-Core vs. Pro

| Feature | Open-Source Free | Pro (3-Day / 50-Run Trial) |
| :--- | :---: | :---: |
| 100% Auditable Local Sandbox Server (`127.0.0.1`) | Yes | Yes |
| Workspace Lock + Secret File Blocker + Auto-Backup | Yes | Yes |
| Gemini Web Manual / One-Click Execution | Yes | Yes |
| **Full Auto-Loop (Zero Copy-Paste)** | 3-Day / 50-Run Trial | Unlimited |
| **Multi-Platform (Gemini + ChatGPT + Claude + DeepSeek)** | Trial | Yes |
| **Cloud DOM Selector Hot-Updates** (survives site UI changes) | Built-in Fallback | Auto-Synced |
| **Dynamic Workspace Switcher** (switch folders from panel) | CLI flag | In-Panel |

---

## Pro Pricing (Base Native USDC)

Pay directly with **Base native USDC** via [crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/) — instant on-chain verification, zero middleman markup.

| Plan | Price | Best For |
| :--- | :---: | :--- |
| **Free Trial** | **$0** | 3 days or 50 auto-runs to finish a real feature |
| **Weekly Pass (7 Days)** | **$1.99 USDC** | Emergency sprint when CLI/IDE quota runs dry |
| **Monthly Pro (30 Days)** | **$4.99 USDC** | Everyday full-stack & Web3 builders |
| **Annual Pro (365 Days)** | **$19.99 USDC** *(Early Bird)* | Power users saving over 65% vs monthly |
| **Founder v1.x Pass** *(Limited 100)* | **$39.99 USDC** | All v1.x releases + 12+ months selector maintenance |

**Affiliate Program**: Share your referral link from `crypto-winter.xyz/portal/` and earn **30% Base USDC** on referred Pro purchases.

---

## Quick Start (2 Minutes)

### 1. Start the Local Sandbox Server

Requires Python 3.10+ (zero `pip install` needed):

```powershell
cd server
python bridge_server.py --root "C:\path	o\your\project"
# Add --yolo to skip terminal y/N prompts (commit your git branch first!)
```

Copy the generated `X-Bridge-Token` printed in your terminal.

### 2. Load the Chrome Extension

1. Open `chrome://extensions/` and enable **Developer mode**.
2. Click **Load unpacked** and select the `extension/` folder (or download the pre-packaged `.zip` from GitHub Releases).
3. Open Gemini, ChatGPT, Claude, or DeepSeek in Chrome and refresh (`F5`).
4. Paste your local Token into the draggable **Chat2Local** panel and click **Connect**.

### 3. Tell the AI to Use the Protocol

Paste the one-line protocol prompt from [PROTOCOL.md](./PROTOCOL.md) or click **Copy Prompt** inside the panel, then describe your coding task.

---

## Built by Crypto Winter Labs

Need on-chain deployment monitoring (Base / BNB Chain) or an authorized Solidity pre-audit (29 USDC)? Explore [crypto-winter.xyz](https://crypto-winter.xyz/).
