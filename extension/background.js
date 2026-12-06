const DEFAULT_BRIDGE_BASE = 'http://127.0.0.1:18923';
const NATIVE_HOST_NAME = 'xyz.cryptowinter.chat2local';

async function callLocal(path, method, token, body, timeoutMs = 15000) {
  const headers = { 'X-Bridge-Token': token || '' };
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const init = { method, headers, signal: controller.signal };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  try {
    const res = await fetch(`${DEFAULT_BRIDGE_BASE}${path}`, init);
    const data = await res.json().catch(() => ({}));
    return { ok: res.ok, status: res.status, data };
  } catch (err) {
    if (err && err.name === 'AbortError') {
      return { ok: false, status: 408, error: `本地服务请求超时 (${Math.round(timeoutMs / 1000)}s)` };
    }
    return { ok: false, status: 0, error: String(err) };
  } finally {
    clearTimeout(timer);
  }
}

function sendNative(payload) {
  return new Promise((resolve) => {
    if (!chrome.runtime || typeof chrome.runtime.sendNativeMessage !== 'function') {
      resolve({ ok: false, nativeMissing: true, error: '当前浏览器未启用 Native Messaging' });
      return;
    }
    try {
      chrome.runtime.sendNativeMessage(NATIVE_HOST_NAME, payload, (res) => {
        if (chrome.runtime.lastError) {
          const msg = chrome.runtime.lastError.message || '未检测到本地自动连接宿主';
          const missing = /not found|forbidden|specified native messaging host/i.test(msg);
          resolve({ ok: false, nativeMissing: missing, error: msg });
          return;
        }
        resolve(res || { ok: false, error: '本地宿主无响应' });
      });
    } catch (err) {
      resolve({ ok: false, nativeMissing: true, error: String(err) });
    }
  });
}

async function persistToken(token) {
  if (!token) return;
  try {
    await chrome.storage.local.set({ c2lToken: token });
  } catch {}
}

async function ensureConnected(currentToken, tryNative = true) {
  let token = (currentToken || '').trim();
  if (token) {
    const quick = await callLocal('/health', 'GET', token, undefined, 2500);
    if (quick.ok) {
      return { ok: true, status: 200, token, data: quick.data, autoConnected: false };
    }
    if (!tryNative) {
      return { ...quick, token };
    }
  } else if (!tryNative) {
    return { ok: false, status: 0, error: '尚未配置本地服务 Token' };
  }

  const nativeRes = await sendNative({ action: 'ensure_running' });
  if (nativeRes && nativeRes.ok && nativeRes.token) {
    await persistToken(nativeRes.token);
    const health = nativeRes.health || (await callLocal('/health', 'GET', nativeRes.token, undefined, 4000)).data || {};
    return {
      ok: true,
      status: 200,
      token: nativeRes.token,
      data: health,
      autoConnected: true,
      autoStarted: Boolean(nativeRes.auto_started),
    };
  }

  // Fallback: if user ran manual bridge_server.py with saved token, return original ping error clearly
  if (token) {
    const retry = await callLocal('/health', 'GET', token, undefined, 2500);
    if (retry.ok) return { ok: true, status: 200, token, data: retry.data, autoConnected: false };
    return {
      ok: false,
      status: retry.status,
      error: retry.status === 401 ? 'Token 校验失败' : (nativeRes.error || retry.error),
      nativeMissing: Boolean(nativeRes.nativeMissing),
    };
  }
  return {
    ok: false,
    status: 0,
    error: nativeRes.error || '未检测到本地自动连接服务',
    nativeMissing: Boolean(nativeRes.nativeMissing),
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  const token = msg.token || '';

  if (msg.type === 'AUTO_CONNECT') {
    ensureConnected(token, true).then(sendResponse);
    return true;
  }
  if (msg.type === 'PING') {
    ensureConnected(token, Boolean(msg.tryNative)).then(sendResponse);
    return true;
  }
  if (msg.type === 'RESTART_BRIDGE') {
    sendNative({ action: 'restart' }).then(async (res) => {
      if (res && res.ok && res.token) {
        await persistToken(res.token);
        sendResponse({ ok: true, status: 200, token: res.token, data: res.health || {}, autoConnected: true });
      } else {
        sendResponse(res || { ok: false, error: '重启失败' });
      }
    });
    return true;
  }
  if (msg.type === 'PICK_WORKSPACE') {
    (async () => {
      const conn = await ensureConnected(token, true);
      if (conn.ok) {
        const picked = await callLocal('/workspace/pick', 'POST', conn.token, {}, 125000);
        if (picked.ok && picked.data && picked.data.ok) {
          sendResponse({ ok: true, status: 200, token: conn.token, data: picked.data });
          return;
        }
        if (picked.data && picked.data.cancelled) {
          sendResponse({ ok: false, cancelled: true, token: conn.token });
          return;
        }
      }
      const nativePick = await sendNative({ action: 'pick_workspace' });
      if (nativePick && nativePick.ok && nativePick.token) {
        await persistToken(nativePick.token);
        sendResponse({ ok: true, status: 200, token: nativePick.token, data: nativePick.health || { root: nativePick.root } });
      } else {
        sendResponse(nativePick || { ok: false, error: '无法打开系统文件夹选择器' });
      }
    })().catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }
  if (msg.type === 'EXECUTE_ASYNC') {
    callLocal('/execute_async', 'POST', token, {
      ops: msg.ops,
      platform: msg.platform || 'gemini',
      trigger: msg.trigger || 'manual',
    }, 10000).then(sendResponse);
    return true;
  }
  if (msg.type === 'POLL_JOB') {
    const id = encodeURIComponent(msg.jobId || '');
    callLocal(`/jobs/${id}`, 'GET', token, undefined, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'ABORT_JOB') {
    const path = msg.jobId ? `/jobs/${encodeURIComponent(msg.jobId)}/abort` : '/abort';
    callLocal(path, 'POST', token, {}, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'EXECUTE_OPS') {
    callLocal('/execute', 'POST', token, {
      ops: msg.ops,
      platform: msg.platform || 'gemini',
      trigger: msg.trigger || 'manual',
    }, 130000).then(sendResponse);
    return true;
  }
  if (msg.type === 'ACTIVATE_LICENSE') {
    (async () => {
      const conn = await ensureConnected(token, true);
      if (!conn.ok) {
        sendResponse({ ok: false, status: 0, nativeMissing: conn.nativeMissing, error: conn.error || '请先完成一键安装以连接本地引擎' });
        return;
      }
      const res = await callLocal('/license/activate', 'POST', conn.token, {
        license_key: msg.licenseKey || '',
        cloud_url: msg.cloudUrl || '',
      }, 15000);
      sendResponse({ ...res, token: conn.token });
    })().catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }
  if (msg.type === 'SET_WORKSPACE') {
    callLocal('/workspace', 'POST', token, { root: msg.root || '' }, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'GET_SELECTORS') {
    callLocal('/selectors', 'GET', token, undefined, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_STATUS') {
    callLocal('/mcp/status', 'GET', token, undefined, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_HEARTBEAT') {
    callLocal('/mcp/worker/heartbeat', 'POST', token, {
      worker_id: msg.workerId || '',
      platform: msg.platform || 'gemini',
      label: msg.label || '',
      busy_task_id: msg.busyTaskId || null,
    }, 6000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_CLAIM') {
    callLocal('/mcp/worker/claim', 'POST', token, {
      worker_id: msg.workerId || '',
      platform: msg.platform || 'gemini',
      label: msg.label || '',
    }, 6000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_COMPLETE') {
    const id = encodeURIComponent(msg.taskId || '');
    callLocal(`/mcp/tasks/${id}/complete`, 'POST', token, {
      worker_id: msg.workerId || '',
      content: msg.content || '',
    }, 30000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_FAIL') {
    const id = encodeURIComponent(msg.taskId || '');
    callLocal(`/mcp/tasks/${id}/fail`, 'POST', token, {
      worker_id: msg.workerId || '',
      error: msg.error || 'Web AI worker failed',
    }, 10000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_SET_ALLOWLIST') {
    callLocal('/mcp/allowlist', 'POST', token, {
      allowlist: msg.allowlist ?? '',
    }, 8000).then(sendResponse);
    return true;
  }
  if (msg.type === 'MCP_SETUP_IDES') {
    callLocal('/mcp/setup-ides', 'POST', token, {
      targets: Array.isArray(msg.targets) ? msg.targets : undefined,
      install_rule: msg.installRule !== false,
    }, 10000).then(sendResponse);
    return true;
  }
});
