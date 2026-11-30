const DEFAULT_BRIDGE_BASE = 'http://127.0.0.1:18923';

async function callLocal(path, method, token, body) {
  const headers = { 'X-Bridge-Token': token || '' };
  const init = { method, headers };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    init.body = JSON.stringify(body);
  }
  const res = await fetch(`${DEFAULT_BRIDGE_BASE}${path}`, init);
  const data = await res.json().catch(() => ({}));
  return { ok: res.ok, status: res.status, data };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  const token = msg.token || '';
  if (msg.type === 'PING') {
    callLocal('/health', 'GET', token)
      .then(sendResponse)
      .catch((err) => sendResponse({ ok: false, status: 0, error: String(err) }));
    return true;
  }
  if (msg.type === 'EXECUTE_OPS') {
    callLocal('/execute', 'POST', token, {
      ops: msg.ops,
      platform: msg.platform || 'gemini',
      trigger: msg.trigger || 'manual'
    })
      .then(sendResponse)
      .catch((err) => sendResponse({ ok: false, status: 0, error: String(err) }));
    return true;
  }
  if (msg.type === 'ACTIVATE_LICENSE') {
    callLocal('/license/activate', 'POST', token, {
      license_key: msg.licenseKey || '',
      cloud_url: msg.cloudUrl || ''
    })
      .then(sendResponse)
      .catch((err) => sendResponse({ ok: false, status: 0, error: String(err) }));
    return true;
  }
  if (msg.type === 'SET_WORKSPACE') {
    callLocal('/workspace', 'POST', token, { root: msg.root || '' })
      .then(sendResponse)
      .catch((err) => sendResponse({ ok: false, status: 0, error: String(err) }));
    return true;
  }
  if (msg.type === 'GET_SELECTORS') {
    callLocal('/selectors', 'GET', token)
      .then(sendResponse)
      .catch((err) => sendResponse({ ok: false, status: 0, error: String(err) }));
    return true;
  }
});
