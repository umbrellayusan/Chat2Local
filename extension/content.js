(() => {
  const CMD_PREFIXES = ['###CHAT2LOCAL_V1###', '###GEMINI_BRIDGE_V1###'];
  const RES_PREFIX = '###BRIDGE_RESULT###';
  const MAX_AUTO_STEPS = 15;
  const MAX_STORED_HASHES = 300;
  const EDGE_GAP = 8;
  const LANG_PREFIX = C2L_LANG === 'en' ? '' : `/${C2L_LANG}`;
  const SITE_URL = `https://crypto-winter.xyz${LANG_PREFIX}/`;
  const AIRDROP_URL = `https://crypto-winter.xyz${LANG_PREFIX}/testnet/demo/`;
  const SETUP_URL = `https://crypto-winter.xyz${LANG_PREFIX}/chat2local/`;
  const PORTAL_URL = `https://crypto-winter.xyz/portal/?lang=${C2L_LANG === 'zh' ? 'zh' : 'en'}#chat2local-pro`;

  const PROTOCOL_PROMPT = `You are connected to my local workspace via Chat2Local (crypto-winter.xyz).
Whenever you need to inspect files, search code, edit files, or run terminal commands, output ONE fenced code block starting with ###CHAT2LOCAL_V1### followed by strict valid JSON:
{
  "ops": [
    { "action": "list_dir", "path": ".", "max_depth": 3 },
    { "action": "grep_search", "path": ".", "query": "keyword" },
    { "action": "read_file", "path": "README.md", "start_line": 1, "end_line": 120 },
    { "action": "replace_text", "path": "app.py", "old_text": "exact old", "new_text": "exact new" },
    { "action": "write_file", "path": "new_file.py", "content": "..." },
    { "action": "run_cmd", "command": "pytest", "timeout": 120 }
  ]
}
Rules: Use "detach": true in run_cmd when launching long-running servers. Wait for my ###BRIDGE_RESULT### reply before deciding the next step.`;

  let token = '';
  let autoMode = false;
  let isRunning = false;
  let activeJobId = null;
  let pollTimer = null;
  let autoSteps = 0;
  let initializedHistory = false;
  let pendingHash = null;
  let stableTicks = 0;
  let hasCustomPos = false;
  let selectorConfig = null;
  let activePlatformKey = null;
  let activePlatformCfg = null;
  let serverStatus = null;
  let lastReplyText = '';
  let lastParseError = null;
  let manualForceConfirm = { hash: null, expiresAt: 0 };

  const executedHashes = new Set();
  let executedHashList = [];

  function hashText(str) {
    let h = 2166136261;
    for (let i = 0; i < str.length; i++) {
      h ^= str.charCodeAt(i);
      h = Math.imul(h, 16777619);
    }
    return (h >>> 0).toString(16);
  }

  function markHashExecuted(h, persist = true) {
    if (!h) return;
    if (!executedHashes.has(h)) {
      executedHashes.add(h);
      executedHashList.push(h);
      if (executedHashList.length > MAX_STORED_HASHES) {
        const removed = executedHashList.splice(0, executedHashList.length - MAX_STORED_HASHES);
        for (const r of removed) executedHashes.delete(r);
      }
      if (persist) chrome.storage.local.set({ c2lExecutedHashes: executedHashList });
    }
  }

  function sendBg(payload) {
    return new Promise((resolve) => {
      try {
        chrome.runtime.sendMessage(payload, (res) => {
          if (chrome.runtime.lastError) {
            resolve({ ok: false, status: 0, error: chrome.runtime.lastError.message || c2lT('extBroken') });
            return;
          }
          resolve(res || { ok: false, status: 0, error: c2lT('noResp') });
        });
      } catch (err) {
        resolve({ ok: false, status: 0, error: String(err) });
      }
    });
  }

  function detectPlatform(config) {
    const host = window.location.hostname.toLowerCase();
    const platforms = (config && config.platforms) || {};
    for (const [key, cfg] of Object.entries(platforms)) {
      if ((cfg.hosts || []).some((h) => host === h || host.endsWith('.' + h))) return { key, cfg };
    }
    return { key: 'gemini', cfg: platforms.gemini || null };
  }

  const FALLBACK_SELECTORS = {
    version: 'builtin-fallback',
    platforms: {
      gemini: {
        label: 'Gemini',
        hosts: ['gemini.google.com'],
        code_blocks: ['code', 'pre'],
        stop_selectors: ['button[aria-label*="Stop" i]', 'button[aria-label*="停止"]', 'mat-icon[data-mat-icon-name="stop"]'],
        editor_selectors: ['rich-textarea .ql-editor[contenteditable="true"]', 'div[contenteditable="true"][role="textbox"]', '.ql-editor[contenteditable="true"]'],
        send_selectors: ['button[aria-label*="Send" i]', 'button[aria-label*="发送"]', 'button.send-button'],
        assistant_message_selectors: ['model-response .markdown', 'model-response message-content', 'model-response', '.model-response-text'],
      },
      chatgpt: {
        label: 'ChatGPT',
        hosts: ['chatgpt.com', 'chat.openai.com'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['button[data-testid="stop-button"]', 'button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['#prompt-textarea', 'div.ProseMirror[contenteditable="true"]', 'textarea[data-id="root"]'],
        send_selectors: ['button[data-testid="send-button"]', 'button[aria-label*="Send prompt" i]', 'button[aria-label*="发送"]'],
        assistant_message_selectors: ['[data-message-author-role="assistant"] .markdown', '[data-message-author-role="assistant"]', 'article[data-testid^="conversation-turn-"] .markdown'],
      },
      claude: {
        label: 'Claude',
        hosts: ['claude.ai'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['div.ProseMirror[contenteditable="true"]', 'fieldset div[contenteditable="true"]', 'div[contenteditable="true"][role="textbox"]'],
        send_selectors: ['button[aria-label*="Send" i]', 'button[aria-label*="发送"]'],
        assistant_message_selectors: ['[data-testid="assistant-message"]', '.font-claude-response', '.font-claude-message', '[data-is-streaming]'],
      },
      deepseek: {
        label: 'DeepSeek',
        hosts: ['chat.deepseek.com'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['div[role="button"][aria-label*="Stop" i]', 'button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['textarea#chat-input', 'textarea'],
        send_selectors: ['div[role="button"][aria-disabled="false"] svg', 'button[aria-label*="Send" i]', 'button[aria-label*="发送"]'],
        assistant_message_selectors: ['.ds-markdown', '[class*="assistant"] .markdown-body', '.fbb737a4'],
      },
    },
  };

  async function loadDefaultSelectors() {
    try {
      const res = await fetch(chrome.runtime.getURL('selectors.default.json'));
      if (!res.ok) return FALLBACK_SELECTORS;
      const data = await res.json();
      return (data && data.platforms) ? data : FALLBACK_SELECTORS;
    } catch {
      return FALLBACK_SELECTORS;
    }
  }

  const hostEl = document.createElement('div');
  hostEl.id = 'chat2local-bridge-root';
  hostEl.style.cssText = 'position:fixed;right:18px;bottom:86px;z-index:2147483647;font-family:system-ui,-apple-system,sans-serif;';
  document.body.appendChild(hostEl);
  const shadow = hostEl.attachShadow({ mode: 'open' });

  shadow.innerHTML = `
    <style>
      .card {
        width: 312px;
        background:
          radial-gradient(ellipse 90% 60% at 10% 0%, rgba(96, 168, 238, 0.22), transparent 62%),
          linear-gradient(155deg, rgba(14, 24, 40, 0.94), rgba(9, 16, 29, 0.97) 75%);
        color: #f3f6fc;
        border: 1px solid rgba(176, 214, 248, 0.24);
        border-radius: 14px;
        box-shadow: inset 0 1px 0 rgba(218, 240, 255, 0.20), 0 18px 42px rgba(1, 5, 14, 0.62);
        backdrop-filter: blur(18px) saturate(150%);
        -webkit-backdrop-filter: blur(18px) saturate(150%);
        padding: 12px;
        font-family: Inter, "Segoe UI", "PingFang SC", "Microsoft YaHei UI", system-ui, sans-serif;
        font-size: 12px;
        box-sizing: border-box;
        -webkit-font-smoothing: antialiased;
      }
      .row { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 8px; }
      .header { cursor: grab; user-select: none; touch-action: none; padding-bottom: 8px; margin-bottom: 9px; border-bottom: 1px solid rgba(168, 206, 240, 0.14); }
      .header.dragging { cursor: grabbing; }
      .collapsed .header { border-bottom: none; padding-bottom: 0; margin-bottom: 0; }
      .title { font-weight: 700; display: flex; align-items: center; gap: 6px; font-size: 12.5px; letter-spacing: -0.01em; min-width: 0; }
      .grip { color: #647b96; font-size: 12px; letter-spacing: -1px; }
      .dot { width: 7px; height: 7px; border-radius: 50%; background: #ff9c94; display: inline-block; flex-shrink: 0; }
      .dot.ok { background: #86e0b3; box-shadow: 0 0 0 3px rgba(134, 224, 179, 0.16), 0 0 8px rgba(134, 224, 179, 0.65); }
      .badge { font-size: 10.5px; font-weight: 600; padding: 2px 8px; border-radius: 999px; background: rgba(20, 34, 56, 0.78); color: #9eb0c6; border: 1px solid rgba(168, 206, 240, 0.18); white-space: nowrap; }
      .badge.pro { background: rgba(86, 208, 252, 0.14); color: #9be6ff; border-color: rgba(125, 211, 252, 0.36); }
      .badge.trial { background: rgba(245, 202, 127, 0.12); color: #f5ca7f; border-color: rgba(245, 202, 127, 0.35); }
      input { width: 100%; box-sizing: border-box; background: #0a1220; color: #f3f6fc; border: 1px solid rgba(168, 206, 240, 0.22); border-radius: 8px; padding: 6px 8px; font-size: 11px; }
      input:focus { outline: none; border-color: #5ad0fa; }
      button { background: rgba(22, 36, 58, 0.82); color: #dce7f5; border: 1px solid rgba(168, 206, 240, 0.18); border-radius: 8px; padding: 5px 9px; cursor: pointer; font: inherit; font-size: 11px; font-weight: 600; white-space: nowrap; transition: border-color 0.15s ease, background 0.15s ease, filter 0.15s ease; }
      button:hover { background: rgba(30, 49, 78, 0.92); border-color: rgba(125, 211, 252, 0.38); color: #ffffff; }
      button.primary { background: rgba(134, 224, 179, 0.16); border-color: rgba(134, 224, 179, 0.42); color: #bdf5d8; }
      button.primary:hover { background: rgba(134, 224, 179, 0.24); }
      button.accent { background: linear-gradient(135deg, #62dcff 0%, #3b82ff 100%); border-color: rgba(155, 230, 255, 0.42); color: #04101d; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.36), 0 6px 18px rgba(59, 130, 255, 0.25); }
      button.accent:hover { filter: brightness(1.06); color: #04101d; }
      button.danger { background: rgba(255, 115, 105, 0.18); border-color: rgba(255, 156, 148, 0.48); color: #ffd4d0; }
      button.danger:hover { background: rgba(255, 115, 105, 0.28); }
      button.master { width: 100%; padding: 9px 12px; font-size: 12.5px; font-weight: 700; border-radius: 10px; }
      .subbox { background: rgba(9, 17, 30, 0.72); border: 1px solid rgba(168, 206, 240, 0.14); border-radius: 10px; padding: 9px; margin-bottom: 8px; }
      .log { background: rgba(9, 17, 30, 0.72); border: 1px solid rgba(168, 206, 240, 0.13); border-radius: 8px; padding: 7px 9px; color: #9eb0c6; min-height: 30px; line-height: 1.42; word-break: break-word; font-size: 11px; }
      .log.err { color: #ff9c94; border-color: rgba(255, 156, 148, 0.35); }
      .meta { font-size: 11px; color: #9eb0c6; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .footer { margin-top: 8px; padding-top: 7px; border-top: 1px solid rgba(168, 206, 240, 0.13); display: flex; justify-content: space-between; align-items: center; font-size: 10.5px; color: #7388a3; }
      .footer-links { display: flex; align-items: center; gap: 6px; }
      .link { color: #5ad0fa; text-decoration: none; font-size: 11px; transition: color 0.15s ease; }
      .link:hover { color: #9be6ff; text-decoration: underline; }
      .link.airdrop { color: #9be6ff; font-weight: 600; }
      .collapsed .body { display: none; }
      .hidden { display: none !important; }
    </style>
    <div class="card" id="card">
      <div class="row header" id="dragHeader" title="${c2lT('dragTitle')}">
        <div class="title">
          <span class="grip">⋮⋮</span>
          <span class="dot" id="dot"></span>
          <span>Chat2Local</span>
          <span class="badge" id="platformBadge">...</span>
        </div>
        <div style="display:flex;gap:4px;">
          <button id="toggleSettings" title="${c2lT('settingsTitle')}">${c2lT('advBtn')}</button>
          <button id="toggleFold">${c2lT('fold')}</button>
        </div>
      </div>
      <div class="body">
        <div class="row" style="margin-bottom:6px;">
          <span class="badge" id="planBadge">${c2lT('connecting')}</span>
          <a class="link" href="${PORTAL_URL}" target="_blank" rel="noopener">${c2lT('buy')}</a>
        </div>
        <div class="subbox hidden" id="offlineBanner" style="border-color:rgba(245,202,127,0.34);background:rgba(245,202,127,0.08);">
          <div style="font-size:11px;color:#f5ca7f;margin-bottom:6px;line-height:1.45;" id="offlineHint">
            ${c2lT('offlineDefault')}
          </div>
          <div class="row" style="margin-bottom:0;">
            <button id="reconnectBtn" class="accent" style="flex:1;">${c2lT('autoConnect')}</button>
            <a class="link" href="${SETUP_URL}" target="_blank" rel="noopener" style="white-space:nowrap;">${c2lT('downloadPkg')}</a>
          </div>
        </div>
        <div class="row" id="quickLicenseRow">
          <input id="quickLicenseInput" type="text" placeholder="${c2lT('licPh')}" />
          <button id="quickActivateBtn" class="accent">${c2lT('activate')}</button>
        </div>
        <div class="row" id="wsRow" style="margin-bottom:8px;">
          <div class="meta" id="wsLabel" style="flex:1;">${c2lT('wsWaiting')}</div>
          <button id="pickWsBtn" title="${c2lT('pickWsTitle')}">${c2lT('pickWs')}</button>
        </div>
        <div class="row" style="margin-bottom:8px;">
          <button id="masterBtn" class="accent master">${c2lT('masterOff')}</button>
        </div>
        <div class="row hidden" id="helperActionRow">
          <button id="copyReplyBtn" class="hidden" style="flex:1;">${c2lT('copyResult')}</button>
          <button id="fixJsonBtn" class="accent hidden" style="flex:1;">${c2lT('fixJson')}</button>
        </div>
        <div class="subbox hidden" id="mcpRecentBox" style="padding:7px 9px;margin-bottom:8px;">
          <div class="meta" style="margin-bottom:3px;color:#5ad0fa;">${c2lT('mcpRecentTitle')}</div>
          <div id="mcpRecentList" style="font-size:10.5px;color:#9eb0c6;line-height:1.45;">${c2lT('mcpNoWrites')}</div>
        </div>
        <div class="subbox hidden" id="settingsBox">
          <div class="row">
            <button id="copyPromptBtn" class="accent" style="flex:1;" title="${c2lT('promptTitle')}">${c2lT('promptBtn')}</button>
            <button id="runNowBtn">${c2lT('runNow')}</button>
            <button id="abortBtn" class="danger hidden">${c2lT('abort')}</button>
          </div>
          <div class="row">
            <button id="autoBtn" style="flex:1;">${c2lT('autoOff')}</button>
            <button id="mcpWorkerBtn" style="flex:1;" title="${c2lT('mcpWorkerTitle')}">${c2lT('mcpWorkerOff')}</button>
          </div>
          <div class="row">
            <button id="copyMcpCfgBtn" style="flex:1;">${c2lT('mcpCopyCfg')}</button>
            <span id="stepInfo" style="color:#9eb0c6;font-size:11px;">0 / ${MAX_AUTO_STEPS}</span>
            <button id="resetSteps">${c2lT('resetSteps')}</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">${c2lT('licLabel')}</div>
          <div class="row">
            <input id="licenseInput" type="text" placeholder="C2L-PRO-..." />
            <button id="activateBtn" class="accent">${c2lT('activate')}</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">${c2lT('manualPath')}</div>
          <div class="row">
            <input id="workspaceInput" type="text" placeholder="C:/path/to/project" />
            <button id="switchWsBtn">${c2lT('switchWs')}</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">${c2lT('mcpAllowLabel')}</div>
          <div class="row">
            <input id="mcpAllowlistInput" type="text" placeholder="${c2lT('mcpAllowPh')}" />
            <button id="saveAllowlistBtn">${c2lT('mcpAllowSave')}</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">${c2lT('advToken')}</div>
          <div class="row" style="margin-bottom:0;">
            <input id="tokenInput" type="password" placeholder="${c2lT('tokenPh')}" />
            <button id="saveToken">${c2lT('connect')}</button>
            <button id="restartBtn" title="${c2lT('restartTitle')}">${c2lT('restart')}</button>
          </div>
        </div>
        <div class="log" id="logBox">${c2lT('initLog')}</div>
        <div class="footer">
          <a class="link" style="font-size:10.5px;" href="${SITE_URL}" target="_blank" rel="noopener">crypto-winter.xyz ↗</a>
          <div class="footer-links">
            <a class="link airdrop" style="font-size:10.5px;" href="${AIRDROP_URL}" target="_blank" rel="noopener">${c2lT('airdropLink')}</a>
          </div>
        </div>
      </div>
    </div>
  `;

  const $ = (id) => shadow.getElementById(id);
  const card = $('card');
  const dragHeader = $('dragHeader');
  const dot = $('dot');
  const platformBadge = $('platformBadge');
  const planBadge = $('planBadge');
  const tokenInput = $('tokenInput');
  const licenseInput = $('licenseInput');
  const quickLicenseRow = $('quickLicenseRow');
  const quickLicenseInput = $('quickLicenseInput');
  const offlineBanner = $('offlineBanner');
  const offlineHint = $('offlineHint');
  const workspaceInput = $('workspaceInput');
  const settingsBox = $('settingsBox');
  const autoBtn = $('autoBtn');
  const runNowBtn = $('runNowBtn');
  const abortBtn = $('abortBtn');
  const copyReplyBtn = $('copyReplyBtn');
  const fixJsonBtn = $('fixJsonBtn');
  const stepInfo = $('stepInfo');
  const wsLabel = $('wsLabel');
  const logBox = $('logBox');
  const masterBtn = $('masterBtn');
  const helperActionRow = $('helperActionRow');
  const mcpWorkerBtn = $('mcpWorkerBtn');
  const copyMcpCfgBtn = $('copyMcpCfgBtn');
  const mcpRecentBox = $('mcpRecentBox');
  const mcpRecentList = $('mcpRecentList');
  const mcpAllowlistInput = $('mcpAllowlistInput');
  let isConnected = false;
  let mcpWorkerEnabled = false;
  let mcpBusy = false;
  let activeMcpTaskId = null;
  let hasRecentWrites = false;
  const mcpWorkerId = `tab-${Math.random().toString(36).slice(2, 10)}`;

  function syncHelperRow() {
    if (!helperActionRow) return;
    const anyVisible = !copyReplyBtn.classList.contains('hidden') || !fixJsonBtn.classList.contains('hidden');
    helperActionRow.classList.toggle('hidden', !anyVisible);
  }
  function updateMasterUI() {
    if (!masterBtn) return;
    if (isRunning) {
      masterBtn.textContent = c2lT('masterBusy');
      masterBtn.className = 'danger master';
      return;
    }
    const active = isConnected && (mcpWorkerEnabled || autoMode);
    masterBtn.textContent = active ? c2lT('masterOn') : c2lT('masterOff');
    masterBtn.className = active ? 'primary master' : 'accent master';
  }

  function setLog(text, isErr = false) {
    logBox.textContent = text;
    logBox.classList.toggle('err', Boolean(isErr));
  }
  function setRunningUI(running) {
    isRunning = running;
    abortBtn.classList.toggle('hidden', !running);
    runNowBtn.textContent = running ? c2lT('running') : c2lT('runNow');
    updateMasterUI();
  }
  function updateAutoUI() {
    autoBtn.textContent = autoMode ? c2lT('autoOn') : c2lT('autoOff');
    autoBtn.className = autoMode ? 'primary' : '';
    stepInfo.textContent = `${autoSteps} / ${MAX_AUTO_STEPS}`;
    updateMasterUI();
  }
  function renderServerStatus(data) {
    serverStatus = data;
    const lic = data && data.license ? data.license : {};
    const tier = lic.tier || 'free';
    if (tier === 'pro') {
      const daysText = (lic.days_left && lic.days_left > 3650) ? c2lT('forever') : c2lT('daysLeft', lic.days_left ?? '-');
      planBadge.textContent = c2lT('proActive', daysText);
      planBadge.className = 'badge pro';
      quickLicenseRow.classList.add('hidden');
    } else if (tier === 'trial') {
      planBadge.textContent = c2lT('trialLeft', lic.trial_runs_left ?? 0, lic.trial_days_left ?? 0);
      planBadge.className = 'badge trial';
      quickLicenseRow.classList.remove('hidden');
    } else {
      planBadge.textContent = c2lT('freePlan');
      planBadge.className = 'badge';
      quickLicenseRow.classList.remove('hidden');
    }
    if (data && data.root) {
      const parts = String(data.root).split(/[\\/]/).filter(Boolean);
      const shortName = parts.length ? parts[parts.length - 1] : data.root;
      wsLabel.textContent = c2lT('wsLabel', shortName);
      wsLabel.title = data.root;
      workspaceInput.value = data.root;
    }
    if (data && data.mcp && Array.isArray(data.mcp.write_allowlist) && mcpAllowlistInput) {
      mcpAllowlistInput.value = data.mcp.write_allowlist.join(', ');
    }
  }

  function updateMcpUI() {
    if (!mcpWorkerBtn) return;
    mcpWorkerBtn.textContent = mcpWorkerEnabled ? c2lT('mcpWorkerOn') : c2lT('mcpWorkerOff');
    mcpWorkerBtn.className = mcpWorkerEnabled ? 'primary' : '';
    mcpRecentBox.classList.toggle('hidden', !(mcpWorkerEnabled && hasRecentWrites));
    updateMasterUI();
  }

  function renderMcpRecent(writes) {
    if (!mcpRecentList) return;
    hasRecentWrites = Array.isArray(writes) && writes.length > 0;
    mcpRecentBox.classList.toggle('hidden', !(mcpWorkerEnabled && hasRecentWrites));
    if (!hasRecentWrites) {
      mcpRecentList.textContent = c2lT('mcpNoWrites');
      return;
    }
    mcpRecentList.textContent = writes
      .slice(0, 3)
      .map((w) => `[${w.at || ''}] ${w.output_path} (${w.bytes || 0} B)`)
      .join('\n');
    mcpRecentList.style.whiteSpace = 'pre-line';
  }

  function getAssistantMessageNodes() {
    const sels = (activePlatformCfg && activePlatformCfg.assistant_message_selectors) || [
      'model-response .markdown',
      '[data-message-author-role="assistant"] .markdown',
      '[data-testid="assistant-message"]',
      '.ds-markdown',
    ];
    for (const sel of sels) {
      let found = [];
      try { found = Array.from(document.querySelectorAll(sel)); } catch {}
      const visible = found.filter((el) => el && el.offsetParent !== null && !isInsideUserMessage(el));
      if (visible.length) return visible;
    }
    return [];
  }

  function domToCleanText(node) {
    if (!node) return '';
    if (node.nodeType === 3) return node.nodeValue || '';
    if (node.nodeType !== 1) return '';
    const tag = node.tagName.toLowerCase();
    if (tag === 'button' || tag === 'svg' || tag === 'mat-icon' || tag === 'style' || tag === 'script') return '';
    if (node.getAttribute && (node.getAttribute('role') === 'button' || /copy-button|code-block-decoration/i.test(node.className || ''))) return '';
    if (tag === 'br') return '\n';
    if (tag === 'hr') return '\n---\n';
    if (tag === 'pre') {
      const codeEl = node.querySelector('code');
      const rawCode = (codeEl ? codeEl.textContent : node.textContent) || '';
      const langMatch = codeEl && (codeEl.className || '').match(/language-([a-zA-Z0-9_+-]+)/);
      const lang = langMatch ? langMatch[1] : '';
      return `\n\`\`\`${lang}\n${rawCode.replace(/\n+$/, '')}\n\`\`\`\n`;
    }
    const inner = Array.from(node.childNodes).map(domToCleanText).join('');
    if (/^h[1-6]$/.test(tag)) return `\n${'#'.repeat(Number(tag[1]))} ${inner.trim()}\n\n`;
    if (tag === 'li') return `- ${inner.trim()}\n`;
    if (tag === 'tr') return `${inner.trim()}\n`;
    if (tag === 'td' || tag === 'th') return `${inner.trim()} | `;
    if (tag === 'p' || tag === 'blockquote') return `${inner.trim()}\n\n`;
    if (tag === 'ul' || tag === 'ol' || tag === 'table' || tag === 'div' || tag === 'section' || tag === 'article') {
      return inner.endsWith('\n') ? `${inner}\n` : `${inner}\n`;
    }
    return inner;
  }

  function extractCleanMessageText(el) {
    if (!el) return '';
    const rawVisible = (el.innerText || el.textContent || '').trim();
    const codeNodes = Array.from(el.querySelectorAll('pre code'));
    if (codeNodes.length === 1) {
      const codeText = (codeNodes[0].textContent || '').trim();
      if (codeText && rawVisible && codeText.length >= rawVisible.length * 0.65) {
        return codeText;
      }
    }
    const structured = domToCleanText(el)
      .replace(/[ \t]+\n/g, '\n')
      .replace(/\n{3,}/g, '\n\n')
      .trim();
    return structured || rawVisible;
  }

  async function refreshMcpRecentFromLocal() {
    const st = await sendBg({ type: 'MCP_STATUS', token });
    if (st && st.ok && st.data) {
      renderMcpRecent(st.data.recent_writes || []);
      if (st.data.license) renderServerStatus({ ...(serverStatus || {}), license: st.data.license });
    }
  }

  async function executeMcpTask(task) {
    mcpBusy = true;
    activeMcpTaskId = task.task_id;
    const outPath = task.output_path || '';
    setLog(c2lT('mcpClaimed', outPath));
    const startedAt = Date.now();
    try {
      const beforeNodes = getAssistantMessageNodes();
      const beforeCount = beforeNodes.length;
      const beforeText = beforeCount ? extractCleanMessageText(beforeNodes[beforeCount - 1]) : '';

      const sent = await sendReplyToChat(task.prompt || '');
      if (!sent) {
        await sendBg({ type: 'MCP_FAIL', token, taskId: task.task_id, workerId: mcpWorkerId, error: '无法定位网页 AI 输入框或发送按钮' });
        setLog(c2lT('mcpFail', outPath, c2lT('noInputBox')), true);
        return;
      }

      // Phase A: wait up to 20s for streaming to start or a new/changed assistant reply to appear
      let sawActivity = false;
      const startDeadline = Date.now() + 20000;
      while (Date.now() < startDeadline) {
        await new Promise((r) => setTimeout(r, 700));
        if (isPlatformGenerating()) { sawActivity = true; break; }
        const curNodes = getAssistantMessageNodes();
        if (curNodes.length > beforeCount) { sawActivity = true; break; }
        if (curNodes.length && extractCleanMessageText(curNodes[curNodes.length - 1]) !== beforeText) {
          sawActivity = true;
          break;
        }
      }
      if (!sawActivity) {
        await sendBg({ type: 'MCP_FAIL', token, taskId: task.task_id, workerId: mcpWorkerId, error: '网页 AI 20秒内未开始生成，请确认标签页已登录且未弹窗阻挡' });
        setLog(c2lT('mcpFail', outPath, 'No response started'), true);
        return;
      }

      // Phase B: wait up to 300s for generation to finish & stabilize across 3 consecutive ticks
      const genDeadline = Date.now() + 300000;
      let lastObserved = '';
      let stableCount = 0;
      let lastBeat = Date.now();
      while (Date.now() < genDeadline) {
        await new Promise((r) => setTimeout(r, 900));
        const elapsedSec = Math.round((Date.now() - startedAt) / 1000);
        if (Date.now() - lastBeat >= 7500) {
          lastBeat = Date.now();
          sendBg({
            type: 'MCP_HEARTBEAT',
            token,
            workerId: mcpWorkerId,
            platform: activePlatformKey || 'gemini',
            label: (activePlatformCfg && activePlatformCfg.label) || activePlatformKey || 'Gemini',
            busyTaskId: task.task_id,
          });
        }
        const generating = isPlatformGenerating();
        const curNodes = getAssistantMessageNodes();
        const latestText = curNodes.length ? extractCleanMessageText(curNodes[curNodes.length - 1]) : '';
        if (generating) {
          stableCount = 0;
          lastObserved = latestText;
          setLog(c2lT('mcpGenerating', outPath, elapsedSec));
          continue;
        }
        if (latestText && latestText !== beforeText) {
          if (latestText === lastObserved) stableCount += 1;
          else { lastObserved = latestText; stableCount = 1; }
          if (stableCount >= 3) break;
        }
        setLog(c2lT('mcpGenerating', outPath, elapsedSec));
      }

      if (!lastObserved || lastObserved === beforeText) {
        await sendBg({ type: 'MCP_FAIL', token, taskId: task.task_id, workerId: mcpWorkerId, error: '生成超时或未提取到完整助手正文' });
        setLog(c2lT('mcpFail', outPath, 'Empty or timed out'), true);
        return;
      }

      // Phase C: post raw reply back to local sandbox File-Sink
      const doneRes = await sendBg({
        type: 'MCP_COMPLETE',
        token,
        taskId: task.task_id,
        workerId: mcpWorkerId,
        content: lastObserved,
      });
      if (!doneRes || !doneRes.ok) {
        const err = (doneRes && doneRes.data && doneRes.data.error) || (doneRes && doneRes.error) || 'write failed';
        setLog(c2lT('mcpFail', outPath, err), true);
        return;
      }
      const rc = (doneRes.data && doneRes.data.receipt) || {};
      setLog(c2lT('mcpDone', rc.output_path || outPath, rc.bytes || 0, rc.lines || 0));
      refreshMcpRecentFromLocal();
    } catch (err) {
      await sendBg({ type: 'MCP_FAIL', token, taskId: task.task_id, workerId: mcpWorkerId, error: String(err) });
      setLog(c2lT('mcpFail', outPath, String(err)), true);
    } finally {
      activeMcpTaskId = null;
      mcpBusy = false;
    }
  }

  function clampPosition(left, top) {
    const rect = hostEl.getBoundingClientRect();
    const maxLeft = Math.max(EDGE_GAP, window.innerWidth - rect.width - EDGE_GAP);
    const maxTop = Math.max(EDGE_GAP, window.innerHeight - rect.height - EDGE_GAP);
    return { left: Math.min(Math.max(EDGE_GAP, Math.round(left)), Math.round(maxLeft)), top: Math.min(Math.max(EDGE_GAP, Math.round(top)), Math.round(maxTop)) };
  }
  function applyPosition(left, top) {
    const pos = clampPosition(left, top);
    hostEl.style.right = 'auto'; hostEl.style.bottom = 'auto';
    hostEl.style.left = `${pos.left}px`; hostEl.style.top = `${pos.top}px`;
    hasCustomPos = true; return pos;
  }
  function resetPosition() {
    hasCustomPos = false; hostEl.style.left = 'auto'; hostEl.style.top = 'auto';
    hostEl.style.right = '18px'; hostEl.style.bottom = '86px'; chrome.storage.local.remove('c2lPos');
  }
  function keepInsideViewport() { if (!hasCustomPos) return; const rect = hostEl.getBoundingClientRect(); applyPosition(rect.left, rect.top); }

  let dragState = null;
  dragHeader.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || (e.target instanceof Element && e.target.closest('button'))) return;
    const rect = hostEl.getBoundingClientRect();
    dragState = { pointerId: e.pointerId, offsetX: e.clientX - rect.left, offsetY: e.clientY - rect.top, moved: false };
    dragHeader.classList.add('dragging'); dragHeader.setPointerCapture(e.pointerId); e.preventDefault();
  });
  dragHeader.addEventListener('pointermove', (e) => {
    if (!dragState || e.pointerId !== dragState.pointerId) return;
    dragState.moved = true; applyPosition(e.clientX - dragState.offsetX, e.clientY - dragState.offsetY);
  });
  function endDrag(e) {
    if (!dragState || e.pointerId !== dragState.pointerId) return;
    dragHeader.classList.remove('dragging');
    try { dragHeader.releasePointerCapture(e.pointerId); } catch {}
    if (dragState.moved) { const rect = hostEl.getBoundingClientRect(); chrome.storage.local.set({ c2lPos: applyPosition(rect.left, rect.top) }); }
    dragState = null;
  }
  dragHeader.addEventListener('pointerup', endDrag);
  dragHeader.addEventListener('pointercancel', endDrag);
  dragHeader.addEventListener('dblclick', (e) => {
    if (e.target instanceof Element && e.target.closest('button')) return;
    resetPosition(); setLog(c2lT('posReset'));
  });
  window.addEventListener('resize', keepInsideViewport);

  async function syncSelectorsFromLocal() {
    const res = await sendBg({ type: 'GET_SELECTORS', token });
    if (res && res.ok && res.data && res.data.selectors && res.data.selectors.platforms) {
      selectorConfig = res.data.selectors;
      const det = detectPlatform(selectorConfig);
      activePlatformKey = det.key; activePlatformCfg = det.cfg;
      if (activePlatformCfg) platformBadge.textContent = activePlatformCfg.label;
    }
  }
  let contextInvalidated = false;
  let reconnectTimer = null;

  function handleContextInvalidated() {
    contextInvalidated = true;
    isConnected = false;
    if (reconnectTimer) { clearInterval(reconnectTimer); reconnectTimer = null; }
    dot.classList.remove('ok');
    planBadge.textContent = c2lT('refreshPage');
    planBadge.className = 'badge trial';
    offlineBanner.classList.remove('hidden');
    offlineHint.textContent = c2lT('refreshHint');
    $('reconnectBtn').textContent = c2lT('refreshBtn');
    setLog(c2lT('refreshLog'), true);
  }

  async function pingServer(tryNative = true, silent = false) {
    if (contextInvalidated) return false;
    if (!silent) setLog(tryNative ? c2lT('connLogAuto') : c2lT('connLogCheck'));
    const res = await sendBg({ type: tryNative ? 'AUTO_CONNECT' : 'PING', token, tryNative });
    if (res && /Extension context invalidated/i.test(String(res.error || ''))) {
      handleContextInvalidated();
      return false;
    }
    if (!res || !res.ok) {
      isConnected = false;
      dot.classList.remove('ok');
      planBadge.textContent = c2lT('notConnected');
      planBadge.className = 'badge';
      offlineBanner.classList.remove('hidden');
      $('reconnectBtn').textContent = c2lT('autoConnect');
      if (res && res.nativeMissing) {
        offlineHint.textContent = c2lT('nativeHint');
      } else if (res && res.status === 401) {
        offlineHint.textContent = c2lT('portHint');
      } else {
        offlineHint.textContent = (res && res.error) ? c2lT('connHint', res.error) : c2lT('noEngineHint');
      }
      if (!silent) {
        setLog(res && res.status === 401 ? c2lT('tokenMismatchLog') : c2lT('waitingEngineLog'), true);
      }
      return false;
    }
    if (res.token && res.token !== token) {
      token = res.token;
      tokenInput.value = token;
    }
    isConnected = true;
    dot.classList.add('ok');
    offlineBanner.classList.add('hidden');
    renderServerStatus(res.data);
    updateMasterUI();
    setLog(res.autoStarted ? c2lT('autoStartedLog') : c2lT('connectedLog', res.data && res.data.yolo ? c2lT('modeYolo') : c2lT('modeSafe')));
    syncSelectorsFromLocal();
    return true;
  }

  function queryFirstVisible(selectors) {
    for (const sel of (selectors || [])) {
      try { for (const el of document.querySelectorAll(sel)) { if (el && el.offsetParent !== null) return el; } } catch {}
    }
    return null;
  }

  function isInsideUserMessage(el) {
    if (!el || !el.closest) return false;
    return Boolean(el.closest('user-query, .user-query, [data-message-author-role="user"], [data-testid="user-message"]'));
  }

  function isTemplateExample(ops) {
    if (!Array.isArray(ops) || !ops.length) return true;
    const raw = JSON.stringify(ops);
    return raw.includes('"old_text":"..."') || raw.includes('"content":"..."') || raw.includes('"old_text":"exact old"');
  }

  function parseCommandJson(rawStr) {
    let cleaned = rawStr.trim();
    cleaned = cleaned.replace(/^```(?:json|text)?\s*/i, '').replace(/\s*```$/, '').trim();
    try {
      return { ok: true, parsed: JSON.parse(cleaned), canonical: cleaned };
    } catch (firstErr) {
      // Safe fallback: strip trailing commas before } or ]
      const relaxed = cleaned.replace(/,\s*([}\]])/g, '$1');
      try {
        return { ok: true, parsed: JSON.parse(relaxed), canonical: relaxed };
      } catch {
        return { ok: false, error: firstErr.message || c2lT('jsonErr'), raw: cleaned };
      }
    }
  }

  function scanCommandBlocks() {
    const sels = (activePlatformCfg && activePlatformCfg.code_blocks) || ['pre code', 'code', 'pre'];
    const seen = new Set();
    const blocks = [];
    let latestInvalid = null;
    for (const sel of sels) {
      let nodes = [];
      try { nodes = document.querySelectorAll(sel); } catch {}
      for (const el of nodes) {
        if (seen.has(el)) continue;
        if (el.tagName === 'PRE' && el.querySelector('code')) continue;
        if (isInsideUserMessage(el)) continue;
        seen.add(el);
        const text = (el.innerText || el.textContent || '').trim();
        const prefix = CMD_PREFIXES.find((p) => text.startsWith(p));
        if (!prefix) continue;
        const jsonStr = text.slice(prefix.length).trim();
        if (!jsonStr) continue;
        const parsedRes = parseCommandJson(jsonStr);
        if (parsedRes.ok && parsedRes.parsed && Array.isArray(parsedRes.parsed.ops)) {
          if (isTemplateExample(parsedRes.parsed.ops)) continue;
          blocks.push({ hash: hashText(parsedRes.canonical), ops: parsedRes.parsed.ops });
          latestInvalid = null;
        } else if (!parsedRes.ok) {
          latestInvalid = { hash: hashText(jsonStr), error: parsedRes.error };
        }
      }
    }
    return { blocks, latestInvalid };
  }

  function isPlatformGenerating() { return Boolean(queryFirstVisible(activePlatformCfg && activePlatformCfg.stop_selectors)); }

  function fillTextarea(el, value) {
    el.focus();
    const proto = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value');
    if (proto && proto.set) proto.set.call(el, value); else el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function fillContentEditable(el, value) {
    el.focus();
    try {
      document.execCommand('selectAll', false, null);
      if (value.length <= 16000 && document.execCommand('insertText', false, value)) return;
    } catch {}
    try {
      const dt = new DataTransfer();
      dt.setData('text/plain', value);
      const evt = new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true });
      el.textContent = '';
      el.dispatchEvent(evt);
      if ((el.innerText || el.textContent || '').trim().length > 10) return;
    } catch {}
    el.textContent = value;
    el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: value }));
  }

  async function sendReplyToChat(replyText) {
    lastReplyText = replyText;
    copyReplyBtn.classList.remove('hidden');
    syncHelperRow();
    const editor = queryFirstVisible(activePlatformCfg && activePlatformCfg.editor_selectors);
    if (!editor) {
      setLog(c2lT('noInputBox'), true);
      return false;
    }
    if (editor.tagName === 'TEXTAREA') fillTextarea(editor, replyText);
    else fillContentEditable(editor, replyText);

    for (let attempt = 0; attempt < 16; attempt++) {
      await new Promise((r) => setTimeout(r, 160));
      const sendNode = queryFirstVisible(activePlatformCfg && activePlatformCfg.send_selectors);
      const sendBtn = sendNode && sendNode.closest ? (sendNode.closest('button, [role="button"]') || sendNode) : sendNode;
      if (sendBtn && !sendBtn.disabled && sendBtn.getAttribute('aria-disabled') !== 'true') {
        sendBtn.click();
        return true;
      }
    }
    editor.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
    setLog(c2lT('filledInput'));
    return true;
  }

  async function finishExecution(results, licData, aborted) {
    if (licData) renderServerStatus({ ...(serverStatus || {}), license: licData });
    const fence = String.fromCharCode(96).repeat(3);
    const nl = String.fromCharCode(10);
    const formatted = RES_PREFIX + nl + fence + 'json' + nl + JSON.stringify(results || [], null, 2) + nl + fence;
    if (aborted) {
      lastReplyText = formatted;
      copyReplyBtn.classList.remove('hidden');
      setLog(c2lT('abortedPartial'), true);
      return;
    }
    setLog(c2lT('doneSending'));
    const sent = await sendReplyToChat(formatted);
    if (sent) setLog(c2lT('sentWaiting'));
  }

  async function runBlock(block, isManual = false) {
    if (isRunning) {
      setLog(c2lT('busyRun'), true);
      return;
    }
    if (!isConnected) {
      const woke = await pingServer(true, false);
      if (!woke) return;
    }
    setRunningUI(true);
    activeJobId = null;
    fixJsonBtn.classList.add('hidden');
    markHashExecuted(block.hash, true);
    if (!isManual) { autoSteps += 1; updateAutoUI(); }
    setLog(c2lT('submitting', block.ops.length));
    try {
      const startRes = await sendBg({
        type: 'EXECUTE_ASYNC',
        token,
        ops: block.ops,
        platform: activePlatformKey || 'gemini',
        trigger: isManual ? 'manual' : 'auto',
      });
      if (startRes && startRes.status === 404) {
        // Backwards compatibility with older v1.0.1 local bridge_server.py
        const legacy = await sendBg({
          type: 'EXECUTE_OPS',
          token,
          ops: block.ops,
          platform: activePlatformKey || 'gemini',
          trigger: isManual ? 'manual' : 'auto',
        });
        if (!legacy || !legacy.ok) {
          setLog(c2lT('failed', (legacy && legacy.data && legacy.data.error) || (legacy && legacy.error) || c2lT('localCallFail')), true);
          return;
        }
        await finishExecution(legacy.data && legacy.data.results, legacy.data && legacy.data.license, false);
        return;
      }
      if (!startRes || !startRes.ok) {
        if (startRes && startRes.status === 402) {
          autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI();
          if (startRes.data && startRes.data.license) renderServerStatus({ ...(serverStatus || {}), license: startRes.data.license });
          setLog((startRes.data && startRes.data.error) || c2lT('trialEnded'), true);
          return;
        }
        if (startRes && startRes.status === 409 && startRes.data && startRes.data.active_job_id) {
          activeJobId = startRes.data.active_job_id;
          setLog(c2lT('prevRunning', startRes.data.elapsed_sec || 0), true);
          return;
        }
        setLog(c2lT('startFail', (startRes && startRes.data && startRes.data.error) || (startRes && startRes.error) || c2lT('checkBridge')), true);
        return;
      }

      activeJobId = startRes.data && startRes.data.job_id;
      let pollFailCount = 0;
      while (activeJobId) {
        await new Promise((r) => { pollTimer = setTimeout(r, 700); });
        pollTimer = null;
        const poll = await sendBg({ type: 'POLL_JOB', token, jobId: activeJobId });
        if (!poll || !poll.ok) {
          pollFailCount += 1;
          if (pollFailCount >= 5) {
            setLog(c2lT('pollFail', (poll && poll.error) || c2lT('localLost')), true);
            return;
          }
          continue;
        }
        pollFailCount = 0;
        const d = poll.data || {};
        if (!d.done) {
          setLog(c2lT('execProgress', d.current_op || 1, d.total_ops || block.ops.length, d.current_action || '', d.elapsed_sec || 0));
          continue;
        }
        await finishExecution(d.results, d.license, Boolean(d.aborted));
        return;
      }
    } finally {
      if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
      activeJobId = null;
      setTimeout(() => setRunningUI(false), 1200);
    }
  }

  async function doActivateLicense(rawKey) {
    const key = (rawKey || '').trim();
    if (!key) { setLog(c2lT('enterKey'), true); return; }
    quickLicenseInput.value = key;
    licenseInput.value = key;
    setLog(c2lT('activating'));
    const res = await sendBg({ type: 'ACTIVATE_LICENSE', token, licenseKey: key });
    if (res && res.token && res.token !== token) {
      token = res.token;
      tokenInput.value = token;
    }
    if (!res || !res.ok) {
      if (res && res.nativeMissing) {
        offlineBanner.classList.remove('hidden');
        setLog(c2lT('keyRemembered'), true);
      } else {
        setLog(c2lT('actFail', (res && res.data && res.data.error) || (res && res.error) || c2lT('checkKey')), true);
      }
      return;
    }
    isConnected = true;
    dot.classList.add('ok');
    offlineBanner.classList.add('hidden');
    renderServerStatus(res.data);
    setLog(c2lT('actOk'));
    syncSelectorsFromLocal();
  }

  $('toggleFold').onclick = () => { const folded = card.classList.toggle('collapsed'); $('toggleFold').textContent = folded ? c2lT('unfold') : c2lT('fold'); requestAnimationFrame(keepInsideViewport); };
  $('toggleSettings').onclick = () => { settingsBox.classList.toggle('hidden'); requestAnimationFrame(keepInsideViewport); };
  $('saveToken').onclick = () => { token = tokenInput.value.trim(); chrome.storage.local.set({ c2lToken: token }, () => pingServer(!token, false)); };
  $('reconnectBtn').onclick = () => {
    if (contextInvalidated) { window.location.reload(); return; }
    pingServer(true, false);
  };
  $('restartBtn').onclick = async () => {
    setLog(c2lT('restarting'));
    const res = await sendBg({ type: 'RESTART_BRIDGE', token });
    if (res && res.ok) {
      if (res.token) { token = res.token; tokenInput.value = token; }
      isConnected = true; dot.classList.add('ok'); offlineBanner.classList.add('hidden');
      renderServerStatus(res.data);
      setLog(c2lT('restarted'));
    } else {
      setLog(c2lT('restartFail', (res && res.error) || c2lT('checkInstall')), true);
    }
  };
  $('quickActivateBtn').onclick = () => doActivateLicense(quickLicenseInput.value);
  $('activateBtn').onclick = () => doActivateLicense(licenseInput.value);
  $('pickWsBtn').onclick = async () => {
    setLog(c2lT('openingPicker'));
    const res = await sendBg({ type: 'PICK_WORKSPACE', token });
    if (res && res.token) { token = res.token; tokenInput.value = token; }
    if (res && res.cancelled) { setLog(c2lT('cancelledWs')); return; }
    if (!res || !res.ok) {
      setLog(c2lT('pickFail', (res && res.data && res.data.error) || (res && res.error) || c2lT('connectFirst')), true);
      return;
    }
    isConnected = true; dot.classList.add('ok'); offlineBanner.classList.add('hidden');
    renderServerStatus(res.data);
    setLog(c2lT('wsLocked', res.data && res.data.root ? res.data.root : c2lT('success')));
  };
  $('switchWsBtn').onclick = async () => {
    const nextRoot = workspaceInput.value.trim(); if (!nextRoot) return;
    const res = await sendBg({ type: 'SET_WORKSPACE', token, root: nextRoot });
    if (!res || !res.ok) { setLog(c2lT('switchFail', (res && res.data && res.data.error) || (res && res.error) || c2lT('badPath')), true); return; }
    renderServerStatus(res.data); setLog(c2lT('wsSwitched'));
  };
  masterBtn.onclick = async () => {
    if (isRunning) {
      abortBtn.onclick();
      return;
    }
    const active = isConnected && (mcpWorkerEnabled || autoMode);
    if (active) {
      mcpWorkerEnabled = false;
      autoMode = false;
      persistMcpWorkerPref(false);
      chrome.storage.local.set({ c2lAuto: false });
      updateAutoUI();
      updateMcpUI();
      setLog(c2lT('masterPaused'));
      return;
    }
    masterBtn.disabled = true;
    setLog(c2lT('masterStarting'));
    try {
      const ok = isConnected || (await pingServer(true, false));
      if (!ok) return;
      const tier = (serverStatus && serverStatus.license && serverStatus.license.tier) || 'free';
      const label = (activePlatformCfg && activePlatformCfg.label) || activePlatformKey || 'Gemini';
      if (tier === 'free') {
        setLog(c2lT('masterFreeReady'));
        return;
      }
      // 1. Auto-configure installed IDEs (Antigravity / Cursor / Claude Code) silently
      const setupRes = await sendBg({ type: 'MCP_SETUP_IDES', token, installRule: true });
      const configured = (setupRes && setupRes.data && Array.isArray(setupRes.data.configured)) ? setupRes.data.configured : [];
      // 2. Enable both Reverse MCP Worker + bidirectional auto loop and remember permanently
      for (const b of scanCommandBlocks().blocks) markHashExecuted(b.hash, true);
      autoMode = true;
      mcpWorkerEnabled = true;
      chrome.storage.local.set({ c2lAuto: true });
      persistMcpWorkerPref(true);
      updateAutoUI();
      updateMcpUI();
      sendBg({
        type: 'MCP_HEARTBEAT',
        token,
        workerId: mcpWorkerId,
        platform: activePlatformKey || 'gemini',
        label,
        busyTaskId: activeMcpTaskId,
      });
      refreshMcpRecentFromLocal();
      if (configured.length) {
        const names = configured.map((x) => x.label).join(' / ');
        setLog(c2lT('masterReady', names, label));
      } else {
        setLog(c2lT('masterReadySimple', label));
      }
    } finally {
      masterBtn.disabled = false;
      updateMasterUI();
    }
  };
  autoBtn.onclick = () => {
    autoMode = !autoMode; chrome.storage.local.set({ c2lAuto: autoMode }); updateAutoUI();
    if (autoMode) { for (const b of scanCommandBlocks().blocks) markHashExecuted(b.hash, true); }
    setLog((autoMode ? c2lT('autoOnLog') : c2lT('autoOffLog')));
  };
  function persistMcpWorkerPref(enabled) {
    const plat = activePlatformKey || 'gemini';
    chrome.storage.local.get(['c2lMcpWorkerMap'], (saved) => {
      const map = (saved && saved.c2lMcpWorkerMap && typeof saved.c2lMcpWorkerMap === 'object') ? { ...saved.c2lMcpWorkerMap } : {};
      map[plat] = Boolean(enabled);
      chrome.storage.local.set({ c2lMcpWorkerMap: map });
    });
  }
  mcpWorkerBtn.onclick = async () => {
    const lic = (serverStatus && serverStatus.license) || {};
    if (!mcpWorkerEnabled && lic.tier === 'free') {
      setLog(c2lT('mcpLockedFree'), true);
      return;
    }
    mcpWorkerEnabled = !mcpWorkerEnabled;
    persistMcpWorkerPref(mcpWorkerEnabled);
    updateMcpUI();
    if (mcpWorkerEnabled) {
      if (!isConnected) await pingServer(true, false);
      const label = (activePlatformCfg && activePlatformCfg.label) || activePlatformKey || 'Gemini';
      setLog(c2lT('mcpOnLog', label));
      sendBg({
        type: 'MCP_HEARTBEAT',
        token,
        workerId: mcpWorkerId,
        platform: activePlatformKey || 'gemini',
        label,
        busyTaskId: activeMcpTaskId,
      });
      refreshMcpRecentFromLocal();
    } else {
      setLog(c2lT('mcpOffLog'));
    }
  };
  copyMcpCfgBtn.onclick = async () => {
    if (!isConnected) {
      const woke = await pingServer(true, false);
      if (!woke) return;
    }
    const res = await sendBg({ type: 'MCP_SETUP_IDES', token, installRule: true });
    const d = (res && res.data) || {};
    const done = Array.isArray(d.configured) ? d.configured : [];
    if (res && res.ok && done.length) {
      const names = done.map((x) => x.label).join(', ');
      const hint = C2L_LANG === 'zh' ? (done[0].reload_hint_zh || done[0].reload_hint || '') : (done[0].reload_hint || '');
      setLog(c2lT('mcpCfgCopied', names, hint));
      return;
    }
    if (d.ide_config) {
      try { await navigator.clipboard.writeText(JSON.stringify(d.ide_config, null, 2)); } catch {}
      setLog(c2lT('mcpCfgFallback'));
      return;
    }
    setLog(c2lT('mcpCfgFail', (res && res.error) || c2lT('noResp')), true);
  };
  $('saveAllowlistBtn').onclick = async () => {
    const raw = (mcpAllowlistInput && mcpAllowlistInput.value) || '';
    const res = await sendBg({ type: 'MCP_SET_ALLOWLIST', token, allowlist: raw });
    if (!res || !res.ok) {
      setLog(c2lT('failed', (res && res.error) || c2lT('noResp')), true);
      return;
    }
    const list = (res.data && res.data.write_allowlist) || [];
    mcpAllowlistInput.value = list.join(', ');
    setLog(c2lT('mcpAllowSaved', list.length ? list.join(', ') : '*'));
  };
  $('resetSteps').onclick = () => { autoSteps = 0; updateAutoUI(); setLog(c2lT('stepsCleared')); };
  $('copyPromptBtn').onclick = async () => {
    const starterText = `${PROTOCOL_PROMPT}\n\n${c2lT('taskStart')}\n`;
    try { await navigator.clipboard.writeText(starterText); } catch {}
    const editor = queryFirstVisible(activePlatformCfg && activePlatformCfg.editor_selectors);
    if (editor) {
      const existing = (editor.tagName === 'TEXTAREA' ? editor.value : (editor.innerText || editor.textContent || '')).trim();
      const combined = existing && !existing.includes('###CHAT2LOCAL_V1###')
        ? `${PROTOCOL_PROMPT}\n\n${c2lT('task')}\n${existing}`
        : starterText;
      if (editor.tagName === 'TEXTAREA') fillTextarea(editor, combined);
      else fillContentEditable(editor, combined);
      setLog(c2lT('filledPrompt'));
    } else {
      setLog(c2lT('copiedPrompt'));
    }
  };
  copyReplyBtn.onclick = async () => {
    if (!lastReplyText) return;
    try { await navigator.clipboard.writeText(lastReplyText); setLog(c2lT('copiedResult')); } catch { setLog(c2lT('clipboardBlocked'), true); console.log(lastReplyText); }
  };
  fixJsonBtn.onclick = async () => {
    if (!lastParseError) return;
    fixJsonBtn.classList.add('hidden');
    syncHelperRow();
    await sendReplyToChat(c2lT('fixJsonPrompt', lastParseError.error));
  };
  abortBtn.onclick = async () => {
    setLog(c2lT('aborting'), true);
    const res = await sendBg({ type: 'ABORT_JOB', token, jobId: activeJobId });
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    activeJobId = null;
    setRunningUI(false);
    setLog(res && res.ok ? c2lT('aborted') : c2lT('abortFail', (res && res.error) || c2lT('checkTerminal')), !(res && res.ok));
  };
  runNowBtn.onclick = () => {
    if (isRunning) { setLog(c2lT('alreadyRunning'), true); return; }
    const { blocks, latestInvalid } = scanCommandBlocks();
    if (latestInvalid) {
      lastParseError = latestInvalid;
      fixJsonBtn.classList.remove('hidden');
      setLog(c2lT('latestInvalid', latestInvalid.error), true);
      return;
    }
    if (!blocks.length) { setLog(c2lT('noBlocks')); return; }
    const latest = blocks[blocks.length - 1];
    const now = Date.now();
    if (executedHashes.has(latest.hash)) {
      if (manualForceConfirm.hash === latest.hash && now < manualForceConfirm.expiresAt) {
        manualForceConfirm = { hash: null, expiresAt: 0 }; runBlock(latest, true); return;
      }
      manualForceConfirm = { hash: latest.hash, expiresAt: now + 4000 };
      setLog(c2lT('alreadyExecuted'));
      return;
    }
    manualForceConfirm = { hash: null, expiresAt: 0 };
    runBlock(latest, true);
  };

  async function bootstrap() {
    selectorConfig = await loadDefaultSelectors();
    const det = detectPlatform(selectorConfig);
    activePlatformKey = det.key; activePlatformCfg = det.cfg;
    if (activePlatformCfg) platformBadge.textContent = activePlatformCfg.label;
    chrome.storage.local.get(['c2lToken', 'c2lAuto', 'c2lPos', 'c2lExecutedHashes', 'c2lMcpWorkerMap'], (saved) => {
      if (Array.isArray(saved.c2lExecutedHashes)) { for (const h of saved.c2lExecutedHashes) markHashExecuted(h, false); }
      if (saved.c2lToken) { token = saved.c2lToken; tokenInput.value = token; }
      autoMode = Boolean(saved.c2lAuto); updateAutoUI();
      if (saved.c2lPos && typeof saved.c2lPos.left === 'number' && typeof saved.c2lPos.top === 'number') {
        requestAnimationFrame(() => applyPosition(saved.c2lPos.left, saved.c2lPos.top));
      }
      const savedMap = saved.c2lMcpWorkerMap && typeof saved.c2lMcpWorkerMap === 'object' ? saved.c2lMcpWorkerMap : {};
      pingServer(true, false).then((ok) => {
        const tier = (serverStatus && serverStatus.license && serverStatus.license.tier) || 'free';
        if (ok && tier !== 'free' && savedMap[activePlatformKey || 'gemini']) {
          mcpWorkerEnabled = true;
          updateMcpUI();
          const label = (activePlatformCfg && activePlatformCfg.label) || activePlatformKey || 'Gemini';
          sendBg({ type: 'MCP_HEARTBEAT', token, workerId: mcpWorkerId, platform: activePlatformKey || 'gemini', label, busyTaskId: null });
          refreshMcpRecentFromLocal();
        }
      });
      reconnectTimer = setInterval(() => {
        if (!contextInvalidated && !isConnected && !isRunning) pingServer(!token, true);
      }, 12000);
      setTimeout(() => { for (const b of scanCommandBlocks().blocks) markHashExecuted(b.hash, true); initializedHistory = true; }, 2200);
    });
    setInterval(() => {
      if (!initializedHistory || !autoMode || isRunning || mcpBusy) return;
      if (autoSteps >= MAX_AUTO_STEPS) { autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI(); setLog(c2lT('stepLimit', MAX_AUTO_STEPS)); return; }
      if (isPlatformGenerating()) { stableTicks = 0; return; }
      const { blocks, latestInvalid } = scanCommandBlocks();
      if (latestInvalid && !executedHashes.has(latestInvalid.hash)) {
        lastParseError = latestInvalid;
        fixJsonBtn.classList.remove('hidden');
        syncHelperRow();
        setLog(c2lT('jsonBad', latestInvalid.error), true);
        return;
      }
      if (!blocks.length) return;
      const latest = blocks[blocks.length - 1];
      if (executedHashes.has(latest.hash)) return;
      if (pendingHash === latest.hash) stableTicks += 1; else { pendingHash = latest.hash; stableTicks = 1; }
      if (stableTicks >= 2) { pendingHash = null; stableTicks = 0; runBlock(latest, false); }
    }, 800);
    updateMcpUI();
    setInterval(async () => {
      if (contextInvalidated || !isConnected || !mcpWorkerEnabled) return;
      const label = (activePlatformCfg && activePlatformCfg.label) || activePlatformKey || 'Gemini';
      if (mcpBusy || isRunning) {
        sendBg({
          type: 'MCP_HEARTBEAT',
          token,
          workerId: mcpWorkerId,
          platform: activePlatformKey || 'gemini',
          label,
          busyTaskId: activeMcpTaskId,
        });
        return;
      }
      const claimed = await sendBg({
        type: 'MCP_CLAIM',
        token,
        workerId: mcpWorkerId,
        platform: activePlatformKey || 'gemini',
        label,
      });
      if (claimed && claimed.ok && claimed.data && claimed.data.has_task && claimed.data.task) {
        executeMcpTask(claimed.data.task);
      }
    }, 2500);
  }
  bootstrap();
})();
