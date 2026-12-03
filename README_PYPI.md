# Chat2Local by Crypto Winter

Connect a supported browser AI chat to a local project with a zero-runtime-dependency Python 3.10+ bridge.

## Install with pipx

The Python package installs the local bridge. Load the browser extension separately from the release. Once the package is published:

```sh
pipx run --spec crypto-winter-chat2local chat2local install --root .
pipx run --spec crypto-winter-chat2local chat2local status
pipx run --spec crypto-winter-chat2local chat2local start --root .
```

`install` registers Native Messaging and starts the background bridge. Omit `--root` to use an existing configured project or choose a folder. `status` checks the authenticated `127.0.0.1:18923/health` endpoint. Use `start` for a foreground session when the bridge is not already running. You can still run `python server/bridge_server.py --root .` from a source checkout.

To query status from a second terminal while foreground `start` is running, use `pipx install crypto-winter-chat2local` and call `chat2local status` directly. Concurrent `pipx run` invocations can wait on the same cache lock.

## Browser auto-connect

Load the extension from the [GitHub release](https://github.com/umbrellayusan/Chat2Local/releases). Native Messaging connects the extension to the bridge. Windows can start silently at sign-in. On macOS and Linux, a registered browser wakes the bridge on demand. Select a project folder, then use **① 一键让AI接入本地** in the panel to prefill the chat composer. Enter a Pro key in the activation box at the top of the panel.

## Workspace and automation

Choose a single project folder. The service binds to `127.0.0.1` and checks `X-Bridge-Token`. Supported file operations block `.env` and private-key files and back up overwritten files in `.bridge_backup/`. Automatic loops stop after 15 turns. On Windows Abort uses `taskkill /F /T` for the job’s process tree. The one-click installer enables automatic execution. Review the project you are authorizing and the content you send to your AI provider.

[Project website and setup guide](https://crypto-winter.xyz/chat2local/) · [Source and MIT license](https://github.com/umbrellayusan/Chat2Local)
