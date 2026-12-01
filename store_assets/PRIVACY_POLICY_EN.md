# Chat2Local Browser Extension Privacy Policy

**Last Updated:** December 2026
**Project Repository:** https://github.com/umbrellayusan/Chat2Local
**Portal:** https://crypto-winter.xyz/portal/

## 1. Local-Only Loopback Architecture (`127.0.0.1:18923`)
Chat2Local is a local-first developer bridge. The browser extension holds **zero outbound internet host permissions** (`host_permissions` is strictly limited to `http://127.0.0.1:18923/*`). All file reads, `grep_search` queries, file writes, `.bridge_backup/` snapshots, and local test executions occur strictly between your browser extension and your self-hosted open-source Python 3.10+ sandbox running on your own machine's loopback interface.

## 2. Zero Upload of Source Code, Secrets, or Private Keys
- Chat2Local **never** transmits your source code, directory layout, terminal output, `.env` files, private keys, or wallet mnemonics to any Chat2Local server or third-party analytics endpoint.
- The local Python sandbox enforces a hard-coded workspace jail and blocks access to `.env` files, private keys, keystores, and mnemonic patterns before returning any response to the browser.
- Text you manually or automatically exchange inside a web AI tab (Gemini, ChatGPT, Claude, or DeepSeek) is governed solely by that AI provider's own terms and privacy policy.

## 3. Optional Pro License Verification (Local Companion Only)
- The open-source local sandbox and manual Gemini Web execution mode work completely offline from our servers and make **zero** network requests to `crypto-winter.xyz`.
- Only if you voluntarily paste and activate an optional Pro license key does your **local Python companion server** (not the browser extension directly) send a minimal license verification request containing only your license key and device hash to `https://crypto-winter.xyz`. It never transmits source code, file paths, prompts, or command outputs.

## 4. Browser Local Storage
The extension requests only the `storage` permission to save your local bridge token (`X-Bridge-Token`), UI toggle states, and panel position locally on your device. No browsing history is collected.

## 5. No Ads, No Telemetry, No Data Sale
Chat2Local contains zero advertising SDKs, zero behavioral tracking, and never sells or shares user data.

## 6. Contact
For privacy or security inquiries, open an issue at https://github.com/umbrellayusan/Chat2Local or email `umbrellayusan@protonmail.com`.
