# Chat2Local v1.1.0 user guide

## Three steps to auto-connect

### 1. Download and load the extension

Download [Chat2Local-AllInOne-v1.1.0.zip](https://github.com/umbrellayusan/Chat2Local/releases/latest/download/Chat2Local-AllInOne-v1.1.0.zip) and extract it. In Chrome, Edge, or Brave, enable developer mode and load the unpacked extension/ directory. The Chromium build keeps its fixed extension ID. The installer can also discover Chat2Local IDs already loaded in supported browsers. The popup and in-page panel support English, Simplified Chinese, Japanese, and Korean. The direct-install ZIP targets Chromium browsers. Persistent installation in standard Firefox requires a Mozilla-signed build.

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

## Panel tips

- **Draggable UI**: Drag the header anywhere; double-click header to reset.
- **Anti-Duplicate**: Executed command hashes persist in `chrome.storage.local` across refreshes; manual re-run requires a 4s double-click.

## Pro activation

Purchase a key in the [Crypto Winter workspace](https://crypto-winter.xyz/portal/#bridge). Return to the browser panel and activate the key at the top of the panel.
