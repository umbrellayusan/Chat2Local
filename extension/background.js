const DEFAULT_BRIDGE_BASE = 'http://127.0.0.1:18923';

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

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  const token = msg.token || '';
  if (msg.type === 'PING') {
    callLocal('/health', 'GET', token, undefined, 6000).then(sendResponse);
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
    callLocal('/license/activate', 'POST', token, {
      license_key: msg.licenseKey || '',
      cloud_url: msg.cloudUrl || '',
    }, 15000).then(sendResponse);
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
});
