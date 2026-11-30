# Chat2Local (crypto-winter.xyz) Complete User Guide

> Setup guide for Windows / macOS / Linux, multi-platform Web AI workflows (Gemini, ChatGPT, Claude, DeepSeek), rollbacks, and FAQ. Powered by **[crypto-winter.xyz](https://crypto-winter.xyz/)**.

## 1. Start the Local Sandbox Server (Python 3.10+, zero pip dependencies)
```powershell
cd Chat2Local/server
python bridge_server.py --root "C:\path	o\your\project"
# Add --yolo for hands-free execution (commit your git branch first)
```
Copy the `X-Bridge-Token` printed in your terminal.

## 2. Install Chrome Extension
1. Open `chrome://extensions/` and enable **Developer mode**.
2. Click **Load unpacked** and select `extension/` (ensure **`Chat2Local (crypto-winter.xyz)`** is active and disable any older prototype extension).
3. Refresh (`F5`) Gemini / ChatGPT / Claude / DeepSeek, paste the Token, and click **Connect**.

## 3. Daily Workflow & Safety
- **Copy Prompt**: Click **Copy Prompt** in the panel and send it to your AI chat.
- **Draggable UI**: Drag the header anywhere; double-click header to reset.
- **Anti-Duplicate**: Executed command hashes persist in `chrome.storage.local` across refreshes; manual re-run requires a 4s double-click.
- **Auto-Backup**: Originals are saved to `.bridge_backup/` before overwrite; auto-loop pauses at 15 consecutive turns.

## 4. Upgrade to Pro (Base Native USDC)
Visit **[crypto-winter.xyz/portal/](https://crypto-winter.xyz/portal/)** to purchase a Pro key with Base USDC, then activate it under **Settings** in the floating panel.
