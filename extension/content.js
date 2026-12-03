(() => {
  const CMD_PREFIXES = ['###CHAT2LOCAL_V1###', '###GEMINI_BRIDGE_V1###'];
  const RES_PREFIX = '###BRIDGE_RESULT###';
  const MAX_AUTO_STEPS = 15;
  const MAX_STORED_HASHES = 300;
  const EDGE_GAP = 8;
  const SITE_URL = 'https://crypto-winter.xyz/';
  const SETUP_URL = 'https://crypto-winter.xyz/zh/chat2local/';
  const PORTAL_URL = 'https://crypto-winter.xyz/portal/?lang=zh#chat2local-pro';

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
            resolve({ ok: false, status: 0, error: chrome.runtime.lastError.message || '扩展通信中断' });
            return;
          }
          resolve(res || { ok: false, status: 0, error: '本地服务无响应' });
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
      },
      chatgpt: {
        label: 'ChatGPT',
        hosts: ['chatgpt.com', 'chat.openai.com'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['button[data-testid="stop-button"]', 'button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['#prompt-textarea', 'div.ProseMirror[contenteditable="true"]', 'textarea[data-id="root"]'],
        send_selectors: ['button[data-testid="send-button"]', 'button[aria-label*="Send prompt" i]', 'button[aria-label*="发送"]'],
      },
      claude: {
        label: 'Claude',
        hosts: ['claude.ai'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['div.ProseMirror[contenteditable="true"]', 'fieldset div[contenteditable="true"]', 'div[contenteditable="true"][role="textbox"]'],
        send_selectors: ['button[aria-label*="Send" i]', 'button[aria-label*="发送"]'],
      },
      deepseek: {
        label: 'DeepSeek',
        hosts: ['chat.deepseek.com'],
        code_blocks: ['pre code', 'code'],
        stop_selectors: ['div[role="button"][aria-label*="Stop" i]', 'button[aria-label*="Stop" i]', 'button[aria-label*="停止"]'],
        editor_selectors: ['textarea#chat-input', 'textarea'],
        send_selectors: ['div[role="button"][aria-disabled="false"] svg', 'button[aria-label*="Send" i]', 'button[aria-label*="发送"]'],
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
        width: 304px; background: #14171c; color: #e6edf3;
        border: 1px solid #30363d; border-radius: 12px;
        box-shadow: 0 10px 28px rgba(0,0,0,0.48); padding: 12px; font-size: 12px;
        box-sizing: border-box;
      }
      .row { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 8px; }
      .header { cursor: grab; user-select: none; touch-action: none; padding-bottom: 6px; margin-bottom: 8px; border-bottom: 1px solid #21262d; }
      .header.dragging { cursor: grabbing; }
      .collapsed .header { border-bottom: none; padding-bottom: 0; margin-bottom: 0; }
      .title { font-weight: 600; display: flex; align-items: center; gap: 5px; font-size: 12px; min-width: 0; }
      .grip { color: #6e7681; font-size: 13px; letter-spacing: -1px; }
      .dot { width: 8px; height: 8px; border-radius: 50%; background: #f85149; display: inline-block; flex-shrink: 0; }
      .dot.ok { background: #3fb950; }
      .badge { font-size: 10px; padding: 2px 6px; border-radius: 999px; background: #21262d; color: #8b949e; border: 1px solid #30363d; white-space: nowrap; }
      .badge.pro { background: #1f3b2c; color: #3fb950; border-color: #2ea043; }
      .badge.trial { background: #2d2614; color: #d29922; border-color: #9e6a03; }
      input { width: 100%; box-sizing: border-box; background: #0d1117; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px; padding: 5px 8px; font-size: 11px; }
      button { background: #21262d; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px; padding: 5px 8px; cursor: pointer; font-size: 11px; white-space: nowrap; }
      button:hover { background: #30363d; }
      button.primary { background: #238636; border-color: #2ea043; }
      button.accent { background: #1f6feb; border-color: #388bfd; }
      button.danger { background: #b62324; border-color: #f85149; color: #fff; }
      .subbox { background: #0d1117; border: 1px solid #21262d; border-radius: 8px; padding: 8px; margin-bottom: 8px; }
      .log { background: #0d1117; border: 1px solid #21262d; border-radius: 6px; padding: 6px 8px; color: #8b949e; min-height: 32px; line-height: 1.4; word-break: break-word; }
      .log.err { color: #ff7b72; border-color: #6e2b2b; }
      .meta { font-size: 11px; color: #8b949e; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .footer { margin-top: 6px; padding-top: 6px; border-top: 1px solid #21262d; display: flex; justify-content: space-between; align-items: center; font-size: 10px; color: #8b949e; }
      .link { color: #58a6ff; text-decoration: none; font-size: 11px; }
      .link:hover { text-decoration: underline; }
      .collapsed .body { display: none; }
      .hidden { display: none !important; }
    </style>
    <div class="card" id="card">
      <div class="row header" id="dragHeader" title="按住拖动位置，双击恢复右下角">
        <div class="title">
          <span class="grip">⋮⋮</span>
          <span class="dot" id="dot"></span>
          <span>Chat2Local</span>
          <span class="badge" id="platformBadge">...</span>
        </div>
        <div style="display:flex;gap:4px;">
          <button id="toggleSettings" title="License 与工作区设置">设置</button>
          <button id="toggleFold">收起</button>
        </div>
      </div>
      <div class="body">
        <div class="row" style="margin-bottom:6px;">
          <span class="badge" id="planBadge">正在自动连接…</span>
          <a class="link" href="${PORTAL_URL}" target="_blank" rel="noopener">购买/管理授权码 ↗</a>
        </div>
        <div class="subbox hidden" id="offlineBanner" style="border-color:#6e4020;background:#1a1510;">
          <div style="font-size:11px;color:#f0c674;margin-bottom:6px;line-height:1.45;" id="offlineHint">
            未检测到本地引擎。首次使用请双击压缩包内的「一键安装.bat」，之后每次打开网页将自动连接。
          </div>
          <div class="row" style="margin-bottom:0;">
            <button id="reconnectBtn" class="primary" style="flex:1;">一键自动连接</button>
            <a class="link" href="${SETUP_URL}" target="_blank" rel="noopener" style="white-space:nowrap;">下载安装包 ↗</a>
          </div>
        </div>
        <div class="row" id="quickLicenseRow">
          <input id="quickLicenseInput" type="text" placeholder="输入购买的授权码 (C2L-PRO-...)" />
          <button id="quickActivateBtn" class="accent">激活</button>
        </div>
        <div class="row" id="wsRow" style="margin-bottom:6px;">
          <div class="meta" id="wsLabel" style="flex:1;">工作区: 等待连接…</div>
          <button id="pickWsBtn" title="弹出系统窗口选择要锁定的本地项目文件夹">选文件夹</button>
        </div>
        <div class="subbox hidden" id="settingsBox">
          <div class="meta" style="margin-bottom:4px;">Pro 授权码 (License Key)</div>
          <div class="row">
            <input id="licenseInput" type="text" placeholder="C2L-PRO-..." />
            <button id="activateBtn" class="accent">激活</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">手动指定本地路径</div>
          <div class="row">
            <input id="workspaceInput" type="text" placeholder="C:/path/to/project" />
            <button id="switchWsBtn">切换</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">高级：手动 Token（通常无需填写）</div>
          <div class="row" style="margin-bottom:0;">
            <input id="tokenInput" type="password" placeholder="留空即自动获取" />
            <button id="saveToken">连接</button>
            <button id="restartBtn" title="重启后台本地引擎">重启</button>
          </div>
        </div>
        <div class="row">
          <button id="autoBtn" style="flex:1;">自动模式：关</button>
          <button id="runNowBtn">手动执行</button>
          <button id="abortBtn" class="danger hidden">中止</button>
        </div>
        <div class="row">
          <button id="copyPromptBtn" class="accent" style="flex:1;" title="新对话第1句点一下：自动填入连接指令到输入框，在末尾写上你的任务发送即可">① 一键让AI接入本地</button>
          <button id="copyReplyBtn" class="hidden">复制结果</button>
          <button id="fixJsonBtn" class="accent hidden">让AI修JSON</button>
          <span id="stepInfo" style="color:#8b949e;font-size:11px;">0 / ${MAX_AUTO_STEPS}</span>
          <button id="resetSteps">清零</button>
        </div>
        <div class="log" id="logBox">正在自动连接本地沙箱...</div>
        <div class="footer">
          <span>Chat2Local · v1.1.0 自动连接</span>
          <a class="link" style="font-size:10px;" href="${SITE_URL}" target="_blank" rel="noopener">crypto-winter.xyz ↗</a>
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
  let isConnected = false;

  function setLog(text, isErr = false) {
    logBox.textContent = text;
    logBox.classList.toggle('err', Boolean(isErr));
  }
  function setRunningUI(running) {
    isRunning = running;
    abortBtn.classList.toggle('hidden', !running);
    runNowBtn.textContent = running ? '执行中…' : '手动执行';
  }
  function updateAutoUI() {
    autoBtn.textContent = autoMode ? '自动模式：开' : '自动模式：关';
    autoBtn.className = autoMode ? 'primary' : '';
    stepInfo.textContent = `${autoSteps} / ${MAX_AUTO_STEPS}`;
  }
  function renderServerStatus(data) {
    serverStatus = data;
    const lic = data && data.license ? data.license : {};
    const tier = lic.tier || 'free';
    if (tier === 'pro') {
      const daysText = (lic.days_left && lic.days_left > 3650) ? '永久' : `剩 ${lic.days_left ?? '-'} 天`;
      planBadge.textContent = `Pro 已激活 · ${daysText}`;
      planBadge.className = 'badge pro';
      quickLicenseRow.classList.add('hidden');
    } else if (tier === 'trial') {
      planBadge.textContent = `试用 · 剩 ${lic.trial_runs_left ?? 0} 次 / ${lic.trial_days_left ?? 0} 天`;
      planBadge.className = 'badge trial';
      quickLicenseRow.classList.remove('hidden');
    } else {
      planBadge.textContent = '免费版 (Gemini手动)';
      planBadge.className = 'badge';
      quickLicenseRow.classList.remove('hidden');
    }
    if (data && data.root) {
      const parts = String(data.root).split(/[\\/]/).filter(Boolean);
      const shortName = parts.length ? parts[parts.length - 1] : data.root;
      wsLabel.textContent = `工作区: ${shortName}`;
      wsLabel.title = data.root;
      workspaceInput.value = data.root;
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
    resetPosition(); setLog('已恢复默认右下角位置');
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
    planBadge.textContent = '请刷新网页';
    planBadge.className = 'badge trial';
    offlineBanner.classList.remove('hidden');
    offlineHint.textContent = '插件刚完成更新或重载，点下方按钮刷新一下当前网页即可秒恢复连接（您的永久授权与配置已保存）。';
    $('reconnectBtn').textContent = '一键刷新本页恢复连接';
    setLog('插件已更新：点「一键刷新本页恢复连接」或按 F5 即可恢复', true);
  }

  async function pingServer(tryNative = true, silent = false) {
    if (contextInvalidated) return false;
    if (!silent) setLog(tryNative ? '正在自动连接本地引擎...' : '正在检查本地连接...');
    const res = await sendBg({ type: tryNative ? 'AUTO_CONNECT' : 'PING', token, tryNative });
    if (res && /Extension context invalidated/i.test(String(res.error || ''))) {
      handleContextInvalidated();
      return false;
    }
    if (!res || !res.ok) {
      isConnected = false;
      dot.classList.remove('ok');
      planBadge.textContent = '未连接';
      planBadge.className = 'badge';
      offlineBanner.classList.remove('hidden');
      $('reconnectBtn').textContent = '一键自动连接';
      if (res && res.nativeMissing) {
        offlineHint.textContent = '首次使用请双击下载包内的「一键安装并开启自动连接.bat」，安装后每次打开网页将自动亮绿灯连接。';
      } else if (res && res.status === 401) {
        offlineHint.textContent = '检测到旧终端占用端口（Token 不一致），请关闭旧黑框后点「一键自动连接」。';
      } else {
        offlineHint.textContent = (res && res.error) ? `连接提示：${res.error}` : '未检测到本地 127.0.0.1:18923 引擎，点击下方一键自动连接。';
      }
      if (!silent) {
        setLog(res && res.status === 401 ? 'Token 不一致：请关闭旧终端黑框或重新一键连接' : '等待本地引擎就绪（首次请运行「一键安装.bat」）', true);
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
    setLog(res.autoStarted ? '已自动唤醒并连接本地引擎，可直接开始使用！' : `已自动连接 (${res.data && res.data.yolo ? '全自动' : '安全确认'})，等待新指令`);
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
        return { ok: false, error: firstErr.message || 'JSON 解析失败', raw: cleaned };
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
    const editor = queryFirstVisible(activePlatformCfg && activePlatformCfg.editor_selectors);
    if (!editor) {
      setLog('执行完毕，但未找到输入框，请点「复制结果」手动粘贴发送', true);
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
    setLog('已填入输入框，如未自动发出请手动按回车或点「复制结果」');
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
      setLog('任务已中止（可点「复制结果」查看已执行部分）', true);
      return;
    }
    setLog('执行完毕，正在回传结果...');
    const sent = await sendReplyToChat(formatted);
    if (sent) setLog('已回传，等待下一轮指令');
  }

  async function runBlock(block, isManual = false) {
    if (isRunning) {
      setLog('当前已有指令正在运行，请等待或点击红色「中止」按钮', true);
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
    setLog(`提交 ${block.ops.length} 条指令到本地沙箱...`);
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
          setLog(`失败: ${(legacy && legacy.data && legacy.data.error) || (legacy && legacy.error) || '本地服务调用失败'}`, true);
          return;
        }
        await finishExecution(legacy.data && legacy.data.results, legacy.data && legacy.data.license, false);
        return;
      }
      if (!startRes || !startRes.ok) {
        if (startRes && startRes.status === 402) {
          autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI();
          if (startRes.data && startRes.data.license) renderServerStatus({ ...(serverStatus || {}), license: startRes.data.license });
          setLog((startRes.data && startRes.data.error) || '试用已结束，请前往 crypto-winter.xyz/portal/ 升级 Pro', true);
          return;
        }
        if (startRes && startRes.status === 409 && startRes.data && startRes.data.active_job_id) {
          activeJobId = startRes.data.active_job_id;
          setLog(`上一任务仍在运行 (${startRes.data.elapsed_sec || 0}s)，可点「中止」清理`, true);
          return;
        }
        setLog(`启动失败: ${(startRes && startRes.data && startRes.data.error) || (startRes && startRes.error) || '请确认本地 bridge_server.py 已启动'}`, true);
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
            setLog(`轮询失败: ${(poll && poll.error) || '本地服务连接中断'}`, true);
            return;
          }
          continue;
        }
        pollFailCount = 0;
        const d = poll.data || {};
        if (!d.done) {
          setLog(`执行中 (${d.current_op || 1}/${d.total_ops || block.ops.length} ${d.current_action || ''}) · ${d.elapsed_sec || 0}s`);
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
    if (!key) { setLog('请先输入购买的授权码 (C2L-PRO-...)', true); return; }
    quickLicenseInput.value = key;
    licenseInput.value = key;
    setLog('正在自动连接并激活 Pro 授权码...');
    const res = await sendBg({ type: 'ACTIVATE_LICENSE', token, licenseKey: key });
    if (res && res.token && res.token !== token) {
      token = res.token;
      tokenInput.value = token;
    }
    if (!res || !res.ok) {
      if (res && res.nativeMissing) {
        offlineBanner.classList.remove('hidden');
        setLog('已记住授权码：请先双击「一键安装.bat」，连接后点一下激活即可生效', true);
      } else {
        setLog(`激活失败: ${(res && res.data && res.data.error) || (res && res.error) || '请检查网络或授权码'}`, true);
      }
      return;
    }
    isConnected = true;
    dot.classList.add('ok');
    offlineBanner.classList.add('hidden');
    renderServerStatus(res.data);
    setLog('🎉 Pro 授权已激活并自动绑定本机！');
    syncSelectorsFromLocal();
  }

  $('toggleFold').onclick = () => { const folded = card.classList.toggle('collapsed'); $('toggleFold').textContent = folded ? '展开' : '收起'; requestAnimationFrame(keepInsideViewport); };
  $('toggleSettings').onclick = () => { settingsBox.classList.toggle('hidden'); requestAnimationFrame(keepInsideViewport); };
  $('saveToken').onclick = () => { token = tokenInput.value.trim(); chrome.storage.local.set({ c2lToken: token }, () => pingServer(!token, false)); };
  $('reconnectBtn').onclick = () => {
    if (contextInvalidated) { window.location.reload(); return; }
    pingServer(true, false);
  };
  $('restartBtn').onclick = async () => {
    setLog('正在重启本地后台引擎...');
    const res = await sendBg({ type: 'RESTART_BRIDGE', token });
    if (res && res.ok) {
      if (res.token) { token = res.token; tokenInput.value = token; }
      isConnected = true; dot.classList.add('ok'); offlineBanner.classList.add('hidden');
      renderServerStatus(res.data);
      setLog('本地引擎已重启并自动重连');
    } else {
      setLog(`重启失败: ${(res && res.error) || '请检查是否已运行一键安装'}`, true);
    }
  };
  $('quickActivateBtn').onclick = () => doActivateLicense(quickLicenseInput.value);
  $('activateBtn').onclick = () => doActivateLicense(licenseInput.value);
  $('pickWsBtn').onclick = async () => {
    setLog('正在打开系统文件夹选择窗口...');
    const res = await sendBg({ type: 'PICK_WORKSPACE', token });
    if (res && res.token) { token = res.token; tokenInput.value = token; }
    if (res && res.cancelled) { setLog('已取消切换工作区'); return; }
    if (!res || !res.ok) {
      setLog(`选择目录失败: ${(res && res.data && res.data.error) || (res && res.error) || '请先连接本地引擎'}`, true);
      return;
    }
    isConnected = true; dot.classList.add('ok'); offlineBanner.classList.add('hidden');
    renderServerStatus(res.data);
    setLog(`已锁定本地目录: ${res.data && res.data.root ? res.data.root : '成功'}`);
  };
  $('switchWsBtn').onclick = async () => {
    const nextRoot = workspaceInput.value.trim(); if (!nextRoot) return;
    const res = await sendBg({ type: 'SET_WORKSPACE', token, root: nextRoot });
    if (!res || !res.ok) { setLog(`切换失败: ${(res && res.data && res.data.error) || (res && res.error) || '权限不足或路径无效'}`, true); return; }
    renderServerStatus(res.data); setLog('已切换本地工作区');
  };
  autoBtn.onclick = () => {
    autoMode = !autoMode; chrome.storage.local.set({ c2lAuto: autoMode }); updateAutoUI();
    if (autoMode) { for (const b of scanCommandBlocks().blocks) markHashExecuted(b.hash, true); }
    setLog(autoMode ? '已开启全自动闭环（仅监听后续新指令）' : '已暂停自动闭环');
  };
  $('resetSteps').onclick = () => { autoSteps = 0; updateAutoUI(); setLog('连续计数已清零'); };
  $('copyPromptBtn').onclick = async () => {
    const starterText = `${PROTOCOL_PROMPT}\n\n我的任务（请直接开始）：\n`;
    try { await navigator.clipboard.writeText(starterText); } catch {}
    const editor = queryFirstVisible(activePlatformCfg && activePlatformCfg.editor_selectors);
    if (editor) {
      const existing = (editor.tagName === 'TEXTAREA' ? editor.value : (editor.innerText || editor.textContent || '')).trim();
      const combined = existing && !existing.includes('###CHAT2LOCAL_V1###')
        ? `${PROTOCOL_PROMPT}\n\n我的任务：\n${existing}`
        : starterText;
      if (editor.tagName === 'TEXTAREA') fillTextarea(editor, combined);
      else fillContentEditable(editor, combined);
      setLog('已自动填入输入框！在末尾写上你的任务按回车发送即可（同一对话只需点 1 次）');
    } else {
      setLog('已复制连接指令：请 Ctrl+V 粘贴到新对话第 1 句，在末尾写上任务发送即可');
    }
  };
  copyReplyBtn.onclick = async () => {
    if (!lastReplyText) return;
    try { await navigator.clipboard.writeText(lastReplyText); setLog('结果已复制到剪贴板，请直接 Ctrl+V 粘贴发送'); } catch { setLog('剪贴板受限，已输出到控制台', true); console.log(lastReplyText); }
  };
  fixJsonBtn.onclick = async () => {
    if (!lastParseError) return;
    fixJsonBtn.classList.add('hidden');
    await sendReplyToChat(`你刚才输出的 ###CHAT2LOCAL_V1### 指令块 JSON 格式解析失败（${lastParseError.error}）。请只重新输出一次严格合法的 JSON 指令块（注意转义双引号与换行、不要夹杂多余字符）。`);
  };
  abortBtn.onclick = async () => {
    setLog('正在中止当前命令并清理子进程树...', true);
    const res = await sendBg({ type: 'ABORT_JOB', token, jobId: activeJobId });
    if (pollTimer) { clearTimeout(pollTimer); pollTimer = null; }
    activeJobId = null;
    setRunningUI(false);
    setLog(res && res.ok ? '已中止当前命令，面板已解锁' : `中止请求失败: ${(res && res.error) || '请检查本地终端'}`, !(res && res.ok));
  };
  runNowBtn.onclick = () => {
    if (isRunning) { setLog('当前指令正在运行中，可点红色「中止」取消', true); return; }
    const { blocks, latestInvalid } = scanCommandBlocks();
    if (latestInvalid) {
      lastParseError = latestInvalid;
      fixJsonBtn.classList.remove('hidden');
      setLog(`检测到最新指令块但 JSON 解析失败: ${latestInvalid.error}`, true);
      return;
    }
    if (!blocks.length) { setLog('当前页面未找到可执行指令块（或仍处于生成中）'); return; }
    const latest = blocks[blocks.length - 1];
    const now = Date.now();
    if (executedHashes.has(latest.hash)) {
      if (manualForceConfirm.hash === latest.hash && now < manualForceConfirm.expiresAt) {
        manualForceConfirm = { hash: null, expiresAt: 0 }; runBlock(latest, true); return;
      }
      manualForceConfirm = { hash: latest.hash, expiresAt: now + 4000 };
      setLog('最新指令已执行过，4秒内再点一次可强制重跑');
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
    chrome.storage.local.get(['c2lToken', 'c2lAuto', 'c2lPos', 'c2lExecutedHashes'], (saved) => {
      if (Array.isArray(saved.c2lExecutedHashes)) { for (const h of saved.c2lExecutedHashes) markHashExecuted(h, false); }
      if (saved.c2lToken) { token = saved.c2lToken; tokenInput.value = token; }
      autoMode = Boolean(saved.c2lAuto); updateAutoUI();
      if (saved.c2lPos && typeof saved.c2lPos.left === 'number' && typeof saved.c2lPos.top === 'number') {
        requestAnimationFrame(() => applyPosition(saved.c2lPos.left, saved.c2lPos.top));
      }
      pingServer(true, false);
      reconnectTimer = setInterval(() => {
        if (!contextInvalidated && !isConnected && !isRunning) pingServer(!token, true);
      }, 12000);
      setTimeout(() => { for (const b of scanCommandBlocks().blocks) markHashExecuted(b.hash, true); initializedHistory = true; }, 2200);
    });
    setInterval(() => {
      if (!initializedHistory || !autoMode || isRunning) return;
      if (autoSteps >= MAX_AUTO_STEPS) { autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI(); setLog(`连续 ${MAX_AUTO_STEPS} 轮已达上限，自动暂停`); return; }
      if (isPlatformGenerating()) { stableTicks = 0; return; }
      const { blocks, latestInvalid } = scanCommandBlocks();
      if (latestInvalid && !executedHashes.has(latestInvalid.hash)) {
        lastParseError = latestInvalid;
        fixJsonBtn.classList.remove('hidden');
        setLog(`最新指令 JSON 有误 (${latestInvalid.error})，请点「让AI修JSON」`, true);
        return;
      }
      if (!blocks.length) return;
      const latest = blocks[blocks.length - 1];
      if (executedHashes.has(latest.hash)) return;
      if (pendingHash === latest.hash) stableTicks += 1; else { pendingHash = latest.hash; stableTicks = 1; }
      if (stableTicks >= 2) { pendingHash = null; stableTicks = 0; runBlock(latest, false); }
    }, 800);
  }
  bootstrap();
})();
