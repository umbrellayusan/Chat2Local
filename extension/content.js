(() => {
  const CMD_PREFIXES = ['###CHAT2LOCAL_V1###', '###GEMINI_BRIDGE_V1###'];
  const RES_PREFIX = '###BRIDGE_RESULT###';
  const MAX_AUTO_STEPS = 15;
  const MAX_STORED_HASHES = 300;
  const EDGE_GAP = 8;
  const SITE_URL = 'https://crypto-winter.xyz/';
  const PORTAL_URL = 'https://crypto-winter.xyz/portal/';

  const PROTOCOL_PROMPT = `You are connected to my local workspace via Chat2Local (crypto-winter.xyz).
Whenever you need to inspect files, edit code, or run terminal commands, output a fenced code block starting with ###CHAT2LOCAL_V1### followed by strict JSON:
{
  "ops": [
    { "action": "list_dir", "path": ".", "max_depth": 3 },
    { "action": "read_file", "path": "README.md", "start_line": 1, "end_line": 120 },
    { "action": "replace_text", "path": "app.py", "old_text": "...", "new_text": "..." },
    { "action": "write_file", "path": "new_file.py", "content": "..." },
    { "action": "run_cmd", "command": "pytest" }
  ]
}
Wait for my ###BRIDGE_RESULT### reply after each batch before deciding the next step.`;

  let token = '';
  let autoMode = false;
  let isRunning = false;
  let autoSteps = 0;
  let initializedHistory = false;
  let pendingHash = null;
  let stableTicks = 0;
  let hasCustomPos = false;
  let selectorConfig = null;
  let activePlatformKey = null;
  let activePlatformCfg = null;
  let serverStatus = null;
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

  function detectPlatform(config) {
    const host = window.location.hostname.toLowerCase();
    const platforms = (config && config.platforms) || {};
    for (const [key, cfg] of Object.entries(platforms)) {
      if ((cfg.hosts || []).some((h) => host === h || host.endsWith('.' + h))) return { key, cfg };
    }
    return { key: 'gemini', cfg: platforms.gemini || null };
  }

  async function loadDefaultSelectors() {
    const res = await fetch(chrome.runtime.getURL('selectors.default.json'));
    return await res.json();
  }

  const hostEl = document.createElement('div');
  hostEl.id = 'chat2local-bridge-root';
  hostEl.style.cssText = 'position:fixed;right:18px;bottom:86px;z-index:2147483647;font-family:system-ui,-apple-system,sans-serif;';
  document.body.appendChild(hostEl);
  const shadow = hostEl.attachShadow({ mode: 'open' });

  shadow.innerHTML = `
    <style>
      .card {
        width: 294px; background: #14171c; color: #e6edf3;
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
      .subbox { background: #0d1117; border: 1px solid #21262d; border-radius: 8px; padding: 8px; margin-bottom: 8px; }
      .log { background: #0d1117; border: 1px solid #21262d; border-radius: 6px; padding: 6px 8px; color: #8b949e; min-height: 30px; line-height: 1.4; word-break: break-all; }
      .meta { font-size: 11px; color: #8b949e; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
      .footer { margin-top: 6px; padding-top: 6px; border-top: 1px solid #21262d; display: flex; justify-content: space-between; align-items: center; font-size: 10px; color: #8b949e; }
      .link { color: #58a6ff; text-decoration: none; font-size: 11px; }
      .link:hover { text-decoration: underline; }
      .collapsed .body { display: none; }
      .hidden { display: none; }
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
          <span class="badge" id="planBadge">未连接</span>
          <a class="link" href="${PORTAL_URL}" target="_blank" rel="noopener">Base USDC 升级 Pro ↗</a>
        </div>
        <div class="row">
          <input id="tokenInput" type="password" placeholder="粘贴本地终端 Token" />
          <button id="saveToken">连接</button>
        </div>
        <div class="subbox hidden" id="settingsBox">
          <div class="meta" style="margin-bottom:4px;">Pro 授权码 (License Key)</div>
          <div class="row">
            <input id="licenseInput" type="text" placeholder="C2L-PRO-..." />
            <button id="activateBtn" class="accent">激活</button>
          </div>
          <div class="meta" style="margin-bottom:4px;">切换本地工作区路径 (Pro / 试用)</div>
          <div class="row" style="margin-bottom:0;">
            <input id="workspaceInput" type="text" placeholder="C:/path/to/project" />
            <button id="switchWsBtn">切换</button>
          </div>
        </div>
        <div class="row">
          <button id="autoBtn" style="flex:1;">自动模式：关</button>
          <button id="runNowBtn">手动执行</button>
        </div>
        <div class="row">
          <button id="copyPromptBtn" style="flex:1;">复制引导词</button>
          <span id="stepInfo" style="color:#8b949e;font-size:11px;">0 / ${MAX_AUTO_STEPS}</span>
          <button id="resetSteps">清零</button>
        </div>
        <div class="meta" id="wsLabel" style="margin-bottom:6px;">工作区: -</div>
        <div class="log" id="logBox">等待连接本地 127.0.0.1:18923 ...</div>
        <div class="footer">
          <span>Powered by</span>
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
  const workspaceInput = $('workspaceInput');
  const settingsBox = $('settingsBox');
  const autoBtn = $('autoBtn');
  const stepInfo = $('stepInfo');
  const wsLabel = $('wsLabel');
  const logBox = $('logBox');

  function setLog(text) { logBox.textContent = text; }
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
      planBadge.textContent = `Pro · 剩 ${lic.days_left ?? '-'} 天`;
      planBadge.className = 'badge pro';
    } else if (tier === 'trial') {
      planBadge.textContent = `试用 · 剩 ${lic.trial_runs_left ?? 0} 次 / ${lic.trial_days_left ?? 0} 天`;
      planBadge.className = 'badge trial';
    } else {
      planBadge.textContent = '免费版 (Gemini手动)';
      planBadge.className = 'badge';
    }
    if (data && data.root) {
      wsLabel.textContent = `工作区: ${data.root}`;
      wsLabel.title = data.root;
      if (!workspaceInput.value) workspaceInput.value = data.root;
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

  function syncSelectorsFromLocal() {
    chrome.runtime.sendMessage({ type: 'GET_SELECTORS', token }, (res) => {
      if (res && res.ok && res.data && res.data.selectors && res.data.selectors.platforms) {
        selectorConfig = res.data.selectors;
        const det = detectPlatform(selectorConfig);
        activePlatformKey = det.key; activePlatformCfg = det.cfg;
        if (activePlatformCfg) platformBadge.textContent = activePlatformCfg.label;
      }
    });
  }
  function pingServer() {
    chrome.runtime.sendMessage({ type: 'PING', token }, (res) => {
      if (chrome.runtime.lastError || !res || !res.ok) {
        dot.classList.remove('ok'); planBadge.textContent = '未连接'; planBadge.className = 'badge';
        setLog(res && res.status === 401 ? 'Token 校验失败' : '未检测到本地 127.0.0.1:18923 服务');
        return;
      }
      dot.classList.add('ok'); renderServerStatus(res.data);
      setLog(`已连接 (${res.data && res.data.yolo ? 'YOLO' : '安全确认'})，等待新指令`);
      syncSelectorsFromLocal();
    });
  }

  $('toggleFold').onclick = () => { const folded = card.classList.toggle('collapsed'); $('toggleFold').textContent = folded ? '展开' : '收起'; requestAnimationFrame(keepInsideViewport); };
  $('toggleSettings').onclick = () => { settingsBox.classList.toggle('hidden'); requestAnimationFrame(keepInsideViewport); };
  $('saveToken').onclick = () => { token = tokenInput.value.trim(); chrome.storage.local.set({ c2lToken: token }, () => pingServer()); };
  $('activateBtn').onclick = () => {
    const key = licenseInput.value.trim(); if (!key) { setLog('请先输入 License Key'); return; }
    setLog('正在校验 License...');
    chrome.runtime.sendMessage({ type: 'ACTIVATE_LICENSE', token, licenseKey: key }, (res) => {
      if (!res || !res.ok) { setLog(`激活失败: ${(res && res.data && res.data.error) || '请检查网络或密钥'}`); return; }
      renderServerStatus(res.data); setLog('Pro 授权激活成功！'); syncSelectorsFromLocal();
    });
  };
  $('switchWsBtn').onclick = () => {
    const nextRoot = workspaceInput.value.trim(); if (!nextRoot) return;
    chrome.runtime.sendMessage({ type: 'SET_WORKSPACE', token, root: nextRoot }, (res) => {
      if (!res || !res.ok) { setLog(`切换失败: ${(res && res.data && res.data.error) || '权限不足或路径无效'}`); return; }
      renderServerStatus(res.data); setLog('已切换本地工作区');
    });
  };
  autoBtn.onclick = () => {
    autoMode = !autoMode; chrome.storage.local.set({ c2lAuto: autoMode }); updateAutoUI();
    if (autoMode) { for (const b of findCommandBlocks()) markHashExecuted(b.hash, true); }
    setLog(autoMode ? '已开启全自动闭环（仅监听后续新指令）' : '已暂停自动闭环');
  };
  $('resetSteps').onclick = () => { autoSteps = 0; updateAutoUI(); setLog('连续计数已清零'); };
  $('copyPromptBtn').onclick = async () => {
    try { await navigator.clipboard.writeText(PROTOCOL_PROMPT); setLog('协议引导词已复制，粘贴发给 AI 即可开始'); } catch { setLog('复制失败，请查看 PROTOCOL.md'); }
  };

  function queryFirstVisible(selectors) {
    for (const sel of (selectors || [])) {
      try { for (const el of document.querySelectorAll(sel)) { if (el && el.offsetParent !== null) return el; } } catch {}
    }
    return null;
  }
  function findCommandBlocks() {
    const sels = (activePlatformCfg && activePlatformCfg.code_blocks) || ['pre code', 'code'];
    const seen = new Set(); const blocks = [];
    for (const sel of sels) {
      let nodes = []; try { nodes = document.querySelectorAll(sel); } catch {}
      for (const el of nodes) {
        if (seen.has(el)) continue; if (el.tagName === 'PRE' && el.querySelector('code')) continue;
        seen.add(el);
        const text = (el.innerText || el.textContent || '').trim();
        const prefix = CMD_PREFIXES.find((p) => text.startsWith(p));
        if (!prefix) continue;
        const jsonStr = text.slice(prefix.length).trim();
        try { const parsed = JSON.parse(jsonStr); if (parsed && Array.isArray(parsed.ops)) blocks.push({ hash: hashText(jsonStr), ops: parsed.ops }); } catch {}
      }
    }
    return blocks;
  }
  function isPlatformGenerating() { return Boolean(queryFirstVisible(activePlatformCfg && activePlatformCfg.stop_selectors)); }
  function fillTextarea(el, value) {
    el.focus();
    const proto = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value');
    if (proto && proto.set) proto.set.call(el, value); else el.value = value;
    el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true }));
  }
  function fillContentEditable(el, value) {
    el.focus(); document.execCommand('selectAll', false, null);
    if (!document.execCommand('insertText', false, value)) {
      el.textContent = value;
      el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: value }));
    }
  }
  async function sendReplyToChat(replyText) {
    const editor = queryFirstVisible(activePlatformCfg && activePlatformCfg.editor_selectors);
    if (!editor) { setLog('执行完成，但未匹配到输入框（可在 Console 复制结果）'); console.log(replyText); return; }
    if (editor.tagName === 'TEXTAREA') fillTextarea(editor, replyText); else fillContentEditable(editor, replyText);
    await new Promise((r) => setTimeout(r, 450));
    const sendNode = queryFirstVisible(activePlatformCfg && activePlatformCfg.send_selectors);
    const sendBtn = sendNode && sendNode.closest ? (sendNode.closest('button, [role="button"]') || sendNode) : sendNode;
    if (sendBtn && !sendBtn.disabled && sendBtn.getAttribute('aria-disabled') !== 'true') sendBtn.click();
    else editor.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
  }

  async function runBlock(block, isManual = false) {
    if (isRunning) return;
    isRunning = true;
    markHashExecuted(block.hash, true);
    if (!isManual) { autoSteps += 1; updateAutoUI(); }
    setLog(`本地执行 ${block.ops.length} 条指令...`);
    chrome.runtime.sendMessage({ type: 'EXECUTE_OPS', token, ops: block.ops, platform: activePlatformKey || 'gemini', trigger: isManual ? 'manual' : 'auto' }, async (res) => {
      try {
        if (chrome.runtime.lastError || !res || !res.ok) {
          if (res && res.status === 402) {
            autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI();
            if (res.data && res.data.license) renderServerStatus({ ...(serverStatus || {}), license: res.data.license });
            setLog(res.data.error || '试用已结束，请前往 crypto-winter.xyz/portal/ 升级 Pro');
            return;
          }
          setLog(`失败: ${(res && res.data && res.data.error) || (res && res.error) || '本地服务调用失败'}`);
          return;
        }
        if (res.data && res.data.license) renderServerStatus({ ...(serverStatus || {}), license: res.data.license });
        const results = (res.data && res.data.results) || [];
        const fence = String.fromCharCode(96).repeat(3);
        const nl = String.fromCharCode(10);
        const formatted = RES_PREFIX + nl + fence + 'json' + nl + JSON.stringify(results, null, 2) + nl + fence;
        setLog('执行完毕，自动回传中...');
        await sendReplyToChat(formatted);
        setLog('已回传，等待下一轮指令');
      } finally { setTimeout(() => { isRunning = false; }, 1600); }
    });
  }

  $('runNowBtn').onclick = () => {
    const blocks = findCommandBlocks();
    if (!blocks.length) { setLog('当前页面未找到指令块'); return; }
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
      pingServer();
      setTimeout(() => { for (const b of findCommandBlocks()) markHashExecuted(b.hash, true); initializedHistory = true; }, 2200);
    });
    setInterval(() => {
      if (!initializedHistory || !autoMode || isRunning) return;
      if (autoSteps >= MAX_AUTO_STEPS) { autoMode = false; chrome.storage.local.set({ c2lAuto: false }); updateAutoUI(); setLog(`连续 ${MAX_AUTO_STEPS} 轮已达上限，自动暂停`); return; }
      if (isPlatformGenerating()) { stableTicks = 0; return; }
      const blocks = findCommandBlocks(); if (!blocks.length) return;
      const latest = blocks[blocks.length - 1]; if (executedHashes.has(latest.hash)) return;
      if (pendingHash === latest.hash) stableTicks += 1; else { pendingHash = latest.hash; stableTicks = 1; }
      if (stableTicks >= 2) { pendingHash = null; stableTicks = 0; runBlock(latest, false); }
    }, 800);
  }
  bootstrap();
})();
