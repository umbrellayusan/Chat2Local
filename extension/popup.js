(() => {
  'use strict';
  const SETUP_URL = 'https://crypto-winter.xyz/chat2local/';
  const PORTAL_URL = 'https://crypto-winter.xyz/portal/#chat2local-pro';

  const I18N = {
    en: {
      checking: 'Checking…', h_checking: 'Connecting to your local engine…', s_checking: 'Everything stays on 127.0.0.1.',
      online: 'Connected', offline: 'Not connected',
      h_online: 'Ready. Open an AI chat.', s_online: 'The Chat2Local panel appears inside the chat tab.',
      h_offline: 'One step to get started', s_offline: 'A tiny local engine runs on your computer.',
      step_install: 'Run the one-click installer once', step_install_sub: 'After that, every AI tab connects itself.',
      btn_get: 'Get installer', btn_retry: 'I installed it — connect', btn_pick: 'Choose folder',
      ws_label: 'Locked workspace', ws_none: 'No folder yet', open_label: 'Open an AI chat to start',
      lic_sum: 'Have a Pro license key?', btn_activate: 'Activate', lic_buy: 'Get / manage license ↗',
      foot: 'No code uploaded · local sandbox only', help: 'Help ↗',
      free: 'Free', pro: 'Pro', trial: 'Trial', busy: 'Working…',
      lic_ok: 'License activated.', lic_fail: 'Activation failed: ', lic_empty: 'Paste your key first.',
      err_native: 'Installer not detected yet. Run it (again, if you installed this extension afterwards), then press connect.', err_401: 'An old local process is using the port. Close it, then retry.',
      mcp_title: 'Reverse MCP (IDE → Web AI)', mcp_idle: 'Open an AI tab & toggle MCP Worker',
      mcp_workers: '{0} worker(s) online ({1})', mcp_pro: 'Pro · ∞', mcp_trial: 'Trial · {0} MCP', mcp_free: 'Pro only',
      btn_setup_ide: '⚡ Auto-connect IDE', btn_copy_mcp: 'JSON',
      mcp_setup_ok: 'Connected {0}! {1}', mcp_setup_none: 'No IDE folder detected — JSON copied instead.',
      mcp_copied: 'Copied mcpServers JSON! Paste into mcp_config.json.', mcp_err: 'Could not reach local engine.',
    },
    zh: {
      checking: '检测中…', h_checking: '正在连接本地引擎…', s_checking: '所有数据只在 127.0.0.1 本机流转。',
      online: '已连接', offline: '未连接',
      h_online: '已就绪，打开一个 AI 对话即可', s_online: 'Chat2Local 面板会出现在聊天页面内。',
      h_offline: '只差 1 步即可使用', s_offline: '电脑上会运行一个极小的本地引擎。',
      step_install: '运行一次「一键安装」', step_install_sub: '之后每个 AI 网页都会自动连接。',
      btn_get: '获取安装包', btn_retry: '我已安装，立即连接', btn_pick: '选择文件夹',
      ws_label: '已锁定工作区', ws_none: '尚未选择文件夹', open_label: '打开 AI 对话开始使用',
      lic_sum: '有 Pro 授权码？', btn_activate: '激活', lic_buy: '购买 / 管理授权码 ↗',
      foot: '不上传代码 · 纯本地沙箱', help: '帮助 ↗',
      free: '免费版', pro: 'Pro', trial: '试用', busy: '处理中…',
      lic_ok: '授权已激活。', lic_fail: '激活失败：', lic_empty: '请先粘贴授权码。',
      err_native: '尚未检测到安装程序，请运行一次（若是先装的安装包、后装的扩展，请再运行一次），然后点连接。', err_401: '旧的本地进程占用了端口，请关闭后重试。',
      mcp_title: '反向 MCP（IDE 借用网页额度）', mcp_idle: '打开 AI 网页并开启 MCP 接单即可',
      mcp_workers: '{0} 个网页接单中 ({1})', mcp_pro: 'Pro · 无限', mcp_trial: '试用 · 剩 {0} 次', mcp_free: 'Pro 专属',
      btn_setup_ide: '⚡ 一键接入本机 IDE', btn_copy_mcp: '复制JSON',
      mcp_setup_ok: '已自动接入 {0}！{1}', mcp_setup_none: '未检测到本机 IDE 目录，已自动复制 JSON 供手动粘贴。',
      mcp_copied: '已复制 mcpServers JSON！粘入 mcp_config.json 即可。', mcp_err: '无法连接本地引擎。',
    },
    ja: {
      checking: '確認中…', h_checking: 'ローカルエンジンに接続中…', s_checking: 'すべて 127.0.0.1 内で完結します。',
      online: '接続済み', offline: '未接続',
      h_online: '準備完了。AIチャットを開く', s_online: 'チャットタブ内に Chat2Local パネルが表示されます。',
      h_offline: 'あと1ステップで開始', s_offline: '小さなローカルエンジンがPC上で動作します。',
      step_install: 'ワンクリックインストーラーを1回実行', step_install_sub: '以降は各AIタブが自動接続します。',
      btn_get: 'インストーラーを入手', btn_retry: 'インストール済み — 接続', btn_pick: 'フォルダを選択',
      ws_label: 'ロック中のワークスペース', ws_none: 'フォルダ未選択', open_label: 'AIチャットを開いて開始',
      lic_sum: 'Proライセンスキーをお持ちですか？', btn_activate: '有効化', lic_buy: 'ライセンス購入・管理 ↗',
      foot: 'コードは送信されません · ローカルサンドボックス', help: 'ヘルプ ↗',
      free: '無料', pro: 'Pro', trial: '試用', busy: '処理中…',
      lic_ok: 'ライセンスを有効化しました。', lic_fail: '有効化に失敗：', lic_empty: '先にキーを貼り付けてください。',
      err_native: 'インストーラーが未検出です。実行してください（拡張機能を後からインストールした場合は再実行）。その後、接続を押してください。', err_401: '古いローカルプロセスがポートを使用中です。終了後に再試行してください。',
      mcp_title: '逆方向 MCP（IDE → Web AI）', mcp_idle: 'AIタブで MCPワーカー をオンにしてください',
      mcp_workers: '{0} 件稼働中 ({1})', mcp_pro: 'Pro · 無制限', mcp_trial: '試用 · 残{0}回', mcp_free: 'Pro専用',
      btn_setup_ide: '⚡ IDEを自動設定', btn_copy_mcp: 'JSON',
      mcp_setup_ok: '{0} を自動設定しました！{1}', mcp_setup_none: 'IDEが見つからないため JSON をコピーしました。',
      mcp_copied: 'mcpServers JSONをコピーしました！', mcp_err: 'ローカルエンジンに接続できません。',
    },
    ko: {
      checking: '확인 중…', h_checking: '로컬 엔진에 연결 중…', s_checking: '모든 데이터는 127.0.0.1 안에서만 처리됩니다.',
      online: '연결됨', offline: '연결 안 됨',
      h_online: '준비 완료. AI 채팅을 여세요', s_online: '채팅 탭 안에 Chat2Local 패널이 나타납니다.',
      h_offline: '딱 한 단계면 시작', s_offline: '작은 로컬 엔진이 내 컴퓨터에서 실행됩니다.',
      step_install: '원클릭 설치 프로그램을 한 번 실행', step_install_sub: '이후 모든 AI 탭이 자동으로 연결됩니다.',
      btn_get: '설치 프로그램 받기', btn_retry: '설치 완료 — 연결', btn_pick: '폴더 선택',
      ws_label: '잠긴 작업 폴더', ws_none: '폴더 미선택', open_label: 'AI 채팅을 열어 시작',
      lic_sum: 'Pro 라이선스 키가 있나요?', btn_activate: '활성화', lic_buy: '라이선스 구매·관리 ↗',
      foot: '코드 업로드 없음 · 로컬 샌드박스 전용', help: '도움말 ↗',
      free: '무료', pro: 'Pro', trial: '체험', busy: '처리 중…',
      lic_ok: '라이선스가 활성화되었습니다.', lic_fail: '활성화 실패: ', lic_empty: '먼저 키를 붙여넣으세요.',
      err_native: '설치 프로그램이 아직 감지되지 않았습니다. 실행하세요(확장 프로그램을 나중에 설치했다면 다시 실행). 그런 다음 연결을 누르세요.', err_401: '이전 로컬 프로세스가 포트를 사용 중입니다. 종료 후 다시 시도하세요.',
      mcp_title: '역방향 MCP (IDE → 웹 AI)', mcp_idle: 'AI 탭에서 MCP 워커를 켜세요',
      mcp_workers: '{0}개 워커 대기 중 ({1})', mcp_pro: 'Pro · 무제한', mcp_trial: '체험 · {0}회', mcp_free: 'Pro 전용',
      btn_setup_ide: '⚡ IDE 자동 연결', btn_copy_mcp: 'JSON',
      mcp_setup_ok: '{0} 자동 설정 완료! {1}', mcp_setup_none: 'IDE 폴더가 없어 JSON을 대신 복사했습니다.',
      mcp_copied: 'mcpServers JSON 복사 완료!', mcp_err: '로컬 엔진에 연결할 수 없습니다.',
    },
  };

  const code = (navigator.language || 'en').toLowerCase().slice(0, 2);
  const L = I18N[code] || I18N.en;
  const $ = (id) => document.getElementById(id);
  const app = $('app');
  let token = '';

  document.documentElement.lang = I18N[code] ? code : 'en';
  document.querySelectorAll('[data-i18n]').forEach((el) => { if (L[el.dataset.i18n]) el.textContent = L[el.dataset.i18n]; });
  $('buyLink').href = PORTAL_URL;
  $('helpLink').href = SETUP_URL;

  const send = (payload) => new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage(payload, (res) => {
        resolve(chrome.runtime.lastError ? { ok: false, error: chrome.runtime.lastError.message } : (res || { ok: false }));
      });
    } catch (e) { resolve({ ok: false, error: String(e) }); }
  });

  function setText(id, key) { $(id).textContent = L[key]; }

  function renderPlan(data) {
    const lic = (data && data.license) || {};
    const pill = $('planPill');
    const tier = lic.tier || 'free';
    pill.className = 'pill' + (tier === 'pro' ? ' pro' : tier === 'trial' ? ' trial' : '');
    pill.textContent = tier === 'pro' ? L.pro : tier === 'trial' ? `${L.trial} · ${lic.trial_runs_left ?? 0}` : L.free;
    $('licBox').classList.toggle('hidden', tier === 'pro');
    const qPill = $('mcpQuotaPill');
    if (qPill) {
      qPill.className = 'pill' + (tier === 'pro' ? ' pro' : tier === 'trial' ? ' trial' : '');
      qPill.textContent = tier === 'pro'
        ? L.mcp_pro
        : tier === 'trial'
          ? L.mcp_trial.replace('{0}', String(lic.mcp_trial_runs_left ?? 0))
          : L.mcp_free;
    }
    const mcp = (data && data.mcp) || {};
    const meta = $('mcpMeta');
    if (meta) {
      const count = Number(mcp.workers || 0);
      const plats = Array.isArray(mcp.online_platforms) && mcp.online_platforms.length ? mcp.online_platforms.join(', ') : '';
      meta.textContent = count > 0
        ? L.mcp_workers.replace('{0}', String(count)).replace('{1}', plats)
        : L.mcp_idle;
    }
  }

  function render(res) {
    if (res && res.ok) {
      app.dataset.state = 'online';
      setText('statusText', 'online'); setText('headline', 'h_online'); setText('subline', 's_online');
      renderPlan(res.data);
      const root = res.data && res.data.root;
      $('wsName').textContent = root ? String(root).split(/[\\/]/).filter(Boolean).pop() || root : L.ws_none;
      $('wsName').title = root || '';
      return;
    }
    app.dataset.state = 'offline';
    setText('statusText', 'offline'); setText('headline', 'h_offline'); setText('subline', 's_offline');
    $('planPill').className = 'pill'; $('planPill').textContent = L.free;
    const hint = $('errorHint');
    const msg = res && res.status === 401 ? L.err_401 : (res && res.nativeMissing ? L.err_native : '');
    hint.textContent = msg; hint.classList.toggle('hidden', !msg);
  }

  async function connect(btn) {
    if (btn) { btn.disabled = true; }
    const res = await send({ type: 'AUTO_CONNECT', token });
    if (res && res.token) token = res.token;
    render(res);
    if (btn) { btn.disabled = false; }
    return res;
  }

  $('getBtn').addEventListener('click', () => chrome.tabs.create({ url: SETUP_URL }));
  $('retryBtn').addEventListener('click', (e) => connect(e.currentTarget));
  document.querySelectorAll('.chip').forEach((c) => c.addEventListener('click', () => chrome.tabs.create({ url: c.dataset.url })));

  $('pickBtn').addEventListener('click', async (e) => {
    const btn = e.currentTarget; btn.disabled = true;
    const res = await send({ type: 'PICK_WORKSPACE', token });
    btn.disabled = false;
    if (res && res.ok) { if (res.token) token = res.token; await connect(); }
  });

  $('setupIdeBtn').addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    const hint = $('mcpHint');
    btn.disabled = true;
    const res = await send({ type: 'MCP_SETUP_IDES', token, installRule: true });
    btn.disabled = false;
    const d = (res && res.data) || {};
    const done = Array.isArray(d.configured) ? d.configured : [];
    if (res && res.ok && done.length) {
      const names = done.map((x) => x.label).join(', ');
      const reload = code === 'zh' ? (done[0].reload_hint_zh || done[0].reload_hint || '') : (done[0].reload_hint || '');
      hint.textContent = L.mcp_setup_ok.replace('{0}', names).replace('{1}', reload);
      hint.style.color = 'var(--ok)';
      hint.classList.remove('hidden');
      return;
    }
    if (d.ide_config) {
      try { await navigator.clipboard.writeText(JSON.stringify(d.ide_config, null, 2)); } catch {}
      hint.textContent = L.mcp_setup_none;
      hint.style.color = 'var(--warn)';
      hint.classList.remove('hidden');
      return;
    }
    hint.textContent = L.mcp_err;
    hint.style.color = 'var(--warn)';
    hint.classList.remove('hidden');
  });

  $('licBtn').addEventListener('click', async (e) => {
    const btn = e.currentTarget; const key = $('licInput').value.trim();
    if (!key) { $('licInput').placeholder = L.lic_empty; return; }
    btn.disabled = true;
    const res = await send({ type: 'ACTIVATE_LICENSE', token, licenseKey: key });
    btn.disabled = false;
    const ok = res && res.ok && (!res.data || res.data.ok !== false);
    if (ok) { $('licInput').value = ''; await connect(); }
    else {
      const why = (res && res.data && (res.data.error || res.data.message)) || (res && res.error) || '';
      $('licInput').value = ''; $('licInput').placeholder = (L.lic_fail + why).slice(0, 60);
    }
  });

  (async () => {
    try { const s = await chrome.storage.local.get('c2lToken'); token = s.c2lToken || ''; } catch {}
    await connect();
  })();
})();
