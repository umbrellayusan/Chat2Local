(() => {
  'use strict';

  const PLATFORM_NAMES = {
    gemini: 'Gemini',
    chatgpt: 'ChatGPT',
    claude: 'Claude',
    deepseek: 'DeepSeek',
  };

  const I18N = {
    en: {
      checking: 'Checking…',
      h_checking: 'Connecting to local service…',
      s_checking: 'Traffic stays on 127.0.0.1.',
      online: 'Local online',
      offline: 'Offline',
      h_online: 'Connected to your workspace',
      s_online: 'Open a chat tab below — controls appear in the corner.',
      h_offline: 'Local helper not running',
      s_offline: 'Run the installer once; chat tabs reconnect on their own.',
      step_install: 'Run the installer once',
      step_install_sub: 'Sets up the background helper on 127.0.0.1.',
      btn_get: 'Download installer',
      btn_retry: 'Already installed — retry',
      btn_pick: 'Change',
      ws_label: 'Workspace',
      ws_none: 'No folder selected',
      open_label: 'Open a chat',
      lic_sum: 'Enter Pro license key',
      btn_activate: 'Activate',
      lic_buy: 'Manage license ↗',
      eco_site: 'Crypto winter',
      eco_site_sub: 'crypto-winter.xyz',
      eco_airdrop: 'Airdrop Token',
      eco_airdrop_sub: 'Testnet & allocation',
      foot: 'Localhost 127.0.0.1',
      portal: 'Portal ↗',
      help: 'Docs ↗',
      free: 'Free',
      pro: 'Pro',
      trial: 'Trial',
      busy: 'Working…',
      lic_ok: 'License active.',
      lic_fail: 'Failed: ',
      lic_empty: 'Paste your key first.',
      err_native: 'Local installer not found yet. Run it once (re-run if you loaded the extension later), then retry.',
      err_401: 'An older local process is holding the port. Close it and retry.',
      mcp_idle: 'Connect a chat tab so your IDE can use it.',
      mcp_workers: 'Active: {1} ({0} tab)',
      mcp_workers_plural: 'Active: {1} ({0} tabs)',
      btn_setup_ide: 'Sync local IDE',
      mcp_setup_ok: 'Synced {0}. {1}',
      mcp_setup_none: 'No IDE config found — JSON copied to clipboard.',
      mcp_err: 'Could not reach the local service.',
    },
    zh: {
      checking: '检测中…',
      h_checking: '正在连本地服务…',
      s_checking: '仅在本机 127.0.0.1 通信。',
      online: '本机在线',
      offline: '未连接',
      h_online: '已连上本地目录',
      s_online: '打开下面任意聊天页，右下角就能直接操作。',
      h_offline: '还没装本地服务',
      s_offline: '在电脑上跑一遍安装脚本，以后开网页会自动连。',
      step_install: '先运行一次安装脚本',
      step_install_sub: '装好后在后台常驻 127.0.0.1，不上传代码。',
      btn_get: '下载安装包',
      btn_retry: '已安装，重新连接',
      btn_pick: '换目录',
      ws_label: '当前目录',
      ws_none: '还没选目录',
      open_label: '常用网页',
      lic_sum: '输入 Pro 授权码',
      btn_activate: '激活',
      lic_buy: '购买或管理授权 ↗',
      eco_site: 'Crypto winter 官网',
      eco_site_sub: 'crypto-winter.xyz',
      eco_airdrop: '空投代币',
      eco_airdrop_sub: '测试网与空投说明',
      foot: '仅走 127.0.0.1',
      portal: '控制台 ↗',
      help: '文档 ↗',
      free: '免费版',
      pro: 'Pro',
      trial: '试用',
      busy: '处理中…',
      lic_ok: '已激活。',
      lic_fail: '激活失败：',
      lic_empty: '请先填入授权码。',
      err_native: '没找到本地服务，先跑一次安装包里的脚本（如果是后装的扩展，再跑一次）后点重试。',
      err_401: '端口被旧进程占着，关掉旧窗口后再试。',
      mcp_idle: '在聊天页点一下连接，IDE 就能直接调用。',
      mcp_workers: '当前在线：{1}（{0} 个标签）',
      mcp_workers_plural: '当前在线：{1}（{0} 个标签）',
      btn_setup_ide: '同步到本机 IDE',
      mcp_setup_ok: '已写入 {0} 配置。{1}',
      mcp_setup_none: '没扫描到 IDE 目录，已复制配置 JSON 到剪贴板。',
      mcp_err: '连不上本地服务，稍后再试。',
    },
    ja: {
      checking: '確認中…',
      h_checking: 'ローカルに接続中…',
      s_checking: '通信は 127.0.0.1 内のみで完結します。',
      online: '接続中',
      offline: '未接続',
      h_online: 'ローカルに接続済み',
      s_online: '下のチャットを開くと右下に操作パネルが出ます。',
      h_offline: 'ローカルサービス未起動',
      s_offline: 'インストーラーを1回実行すれば以降は自動接続します。',
      step_install: 'インストーラーを1回実行',
      step_install_sub: '127.0.0.1 上で待機し、外部へコードは送りません。',
      btn_get: 'インストーラーを入手',
      btn_retry: 'インストール済み・再接続',
      btn_pick: '変更',
      ws_label: '作業フォルダ',
      ws_none: '未選択',
      open_label: 'チャットを開く',
      lic_sum: 'Pro キーを入力',
      btn_activate: '有効化',
      lic_buy: 'ライセンス管理 ↗',
      eco_site: 'Crypto winter',
      eco_site_sub: 'crypto-winter.xyz',
      eco_airdrop: 'エアドロップ',
      eco_airdrop_sub: 'テストネット・配布案内',
      foot: 'ローカル 127.0.0.1',
      portal: 'コンソール ↗',
      help: 'ガイド ↗',
      free: '無料',
      pro: 'Pro',
      trial: '試用',
      busy: '処理中…',
      lic_ok: '有効化しました。',
      lic_fail: '失敗：',
      lic_empty: 'キーを入力してください。',
      err_native: 'ローカルサービスが見つかりません。インストーラー実行後に再接続してください。',
      err_401: '古いプロセスがポートを使用中です。終了後に再試行してください。',
      mcp_idle: 'チャット側で接続すると IDE から利用できます。',
      mcp_workers: '稼働中：{1}（{0} タブ）',
      mcp_workers_plural: '稼働中：{1}（{0} タブ）',
      btn_setup_ide: 'IDE に連携',
      mcp_setup_ok: '{0} に設定を反映しました。{1}',
      mcp_setup_none: 'IDE が見つからないため JSON をコピーしました。',
      mcp_err: 'ローカルサービスに接続できません。',
    },
    ko: {
      checking: '확인 중…',
      h_checking: '로컬 서비스 연결 중…',
      s_checking: '모든 통신은 127.0.0.1 안에서만 처리됩니다.',
      online: '로컬 연결됨',
      offline: '연결 안 됨',
      h_online: '작업 폴더와 연결됨',
      s_online: '아래 채팅을 열면 오른쪽 아래에 제어 창이 뜹니다.',
      h_offline: '로컬 서비스 미실행',
      s_offline: '설치 스크립트를 한 번 실행하면 이후 자동으로 붙습니다.',
      step_install: '설치 스크립트 한 번 실행',
      step_install_sub: '127.0.0.1 에서만 동작하며 코드를 외부로 보내지 않습니다.',
      btn_get: '설치 파일 받기',
      btn_retry: '설치 완료 · 다시 연결',
      btn_pick: '변경',
      ws_label: '작업 폴더',
      ws_none: '선택된 폴더 없음',
      open_label: '채팅 열기',
      lic_sum: 'Pro 키 입력',
      btn_activate: '활성화',
      lic_buy: '라이선스 관리 ↗',
      eco_site: 'Crypto winter',
      eco_site_sub: 'crypto-winter.xyz',
      eco_airdrop: '에어드롭 토큰',
      eco_airdrop_sub: '테스트넷 · 배정 안내',
      foot: '로컬 127.0.0.1',
      portal: '콘솔 ↗',
      help: '문서 ↗',
      free: '무료',
      pro: 'Pro',
      trial: '체험',
      busy: '처리 중…',
      lic_ok: '활성화되었습니다.',
      lic_fail: '실패: ',
      lic_empty: '키를 먼저 입력하세요.',
      err_native: '로컬 서비스가 감지되지 않았습니다. 설치 스크립트 실행 후 다시 시도하세요.',
      err_401: '이전 프로세스가 포트를 사용 중입니다. 종료 후 다시 시도하세요.',
      mcp_idle: '채팅 탭에서 연결하면 IDE에서 바로 쓸 수 있습니다.',
      mcp_workers: '연결됨: {1} ({0}개 탭)',
      mcp_workers_plural: '연결됨: {1} ({0}개 탭)',
      btn_setup_ide: '로컬 IDE 연결',
      mcp_setup_ok: '{0} 설정을 반영했습니다. {1}',
      mcp_setup_none: 'IDE 폴더가 없어 JSON을 클립보드에 복사했습니다.',
      mcp_err: '로컬 서비스에 연결할 수 없습니다.',
    },
  };

  const code = (navigator.language || 'en').toLowerCase().slice(0, 2);
  const lang = I18N[code] ? code : 'en';
  const L = I18N[lang];
  const prefix = lang === 'en' ? '' : `/${lang}`;
  const SITE_URL = `https://crypto-winter.xyz${prefix}/`;
  const AIRDROP_URL = `https://crypto-winter.xyz${prefix}/testnet/demo/`;
  const SETUP_URL = `https://crypto-winter.xyz${prefix}/chat2local/`;
  const PORTAL_URL = `https://crypto-winter.xyz/portal/?lang=${lang === 'zh' ? 'zh' : 'en'}#chat2local-pro`;

  const $ = (id) => document.getElementById(id);
  const app = $('app');
  let token = '';

  document.documentElement.lang = lang;
  document.querySelectorAll('[data-i18n]').forEach((el) => {
    if (L[el.dataset.i18n]) el.textContent = L[el.dataset.i18n];
  });

  $('brandSiteLink').href = SITE_URL;
  $('siteCard').href = SITE_URL;
  $('airdropCard').href = AIRDROP_URL;
  $('buyLink').href = PORTAL_URL;
  $('portalFootLink').href = PORTAL_URL;
  $('helpLink').href = SETUP_URL;

  const send = (payload) => new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage(payload, (res) => {
        resolve(chrome.runtime.lastError ? { ok: false, error: chrome.runtime.lastError.message } : (res || { ok: false }));
      });
    } catch (e) { resolve({ ok: false, error: String(e) }); }
  });

  function setText(id, key) { $(id).textContent = L[key]; }

  function formatPlatforms(list) {
    if (!Array.isArray(list) || !list.length) return '';
    return list.map((p) => PLATFORM_NAMES[String(p).toLowerCase()] || p).join(', ');
  }

  function renderPlan(data) {
    const lic = (data && data.license) || {};
    const pill = $('planPill');
    const tier = lic.tier || 'free';
    pill.className = 'pill' + (tier === 'pro' ? ' pro' : tier === 'trial' ? ' trial' : '');
    pill.textContent = tier === 'pro' ? L.pro : tier === 'trial' ? `${L.trial} · ${lic.trial_runs_left ?? 0}` : L.free;
    $('licBox').classList.toggle('hidden', tier === 'pro');

    const mcp = (data && data.mcp) || {};
    const meta = $('mcpMeta');
    if (meta) {
      const count = Number(mcp.workers || 0);
      const plats = formatPlatforms(mcp.online_platforms);
      if (count > 0) {
        const tpl = count === 1 ? L.mcp_workers : (L.mcp_workers_plural || L.mcp_workers);
        meta.textContent = tpl.replace('{0}', String(count)).replace('{1}', plats);
      } else {
        meta.textContent = L.mcp_idle;
      }
    }
  }

  function render(res) {
    if (res && res.ok) {
      app.dataset.state = 'online';
      setText('statusText', 'online');
      setText('headline', 'h_online');
      setText('subline', 's_online');
      renderPlan(res.data);
      const root = res.data && res.data.root;
      $('wsName').textContent = root ? String(root).split(/[\\/]/).filter(Boolean).pop() || root : L.ws_none;
      $('wsName').title = root || '';
      return;
    }
    app.dataset.state = 'offline';
    setText('statusText', 'offline');
    setText('headline', 'h_offline');
    setText('subline', 's_offline');
    $('planPill').className = 'pill';
    $('planPill').textContent = L.free;
    const hint = $('errorHint');
    const msg = res && res.status === 401 ? L.err_401 : (res && res.nativeMissing ? L.err_native : '');
    hint.textContent = msg;
    hint.classList.toggle('hidden', !msg);
  }

  async function connect(btn) {
    if (btn) btn.disabled = true;
    const res = await send({ type: 'AUTO_CONNECT', token });
    if (res && res.token) token = res.token;
    render(res);
    if (btn) btn.disabled = false;
    return res;
  }

  $('getBtn').addEventListener('click', () => chrome.tabs.create({ url: SETUP_URL }));
  $('retryBtn').addEventListener('click', (e) => connect(e.currentTarget));
  document.querySelectorAll('.chip').forEach((c) => {
    c.addEventListener('click', () => chrome.tabs.create({ url: c.dataset.url }));
  });

  $('pickBtn').addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    const res = await send({ type: 'PICK_WORKSPACE', token });
    btn.disabled = false;
    if (res && res.ok) {
      if (res.token) token = res.token;
      await connect();
    }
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
      const reload = lang === 'zh' ? (done[0].reload_hint_zh || done[0].reload_hint || '') : (done[0].reload_hint || '');
      hint.textContent = L.mcp_setup_ok.replace('{0}', names).replace('{1}', reload);
      hint.style.color = 'var(--cw-ok)';
      hint.classList.remove('hidden');
      return;
    }
    if (d.ide_config) {
      try { await navigator.clipboard.writeText(JSON.stringify(d.ide_config, null, 2)); } catch {}
      hint.textContent = L.mcp_setup_none;
      hint.style.color = 'var(--cw-warn)';
      hint.classList.remove('hidden');
      return;
    }
    hint.textContent = L.mcp_err;
    hint.style.color = 'var(--cw-warn)';
    hint.classList.remove('hidden');
  });

  $('licBtn').addEventListener('click', async (e) => {
    const btn = e.currentTarget;
    const key = $('licInput').value.trim();
    if (!key) { $('licInput').placeholder = L.lic_empty; return; }
    btn.disabled = true;
    const res = await send({ type: 'ACTIVATE_LICENSE', token, licenseKey: key });
    btn.disabled = false;
    const ok = res && res.ok && (!res.data || res.data.ok !== false);
    if (ok) {
      $('licInput').value = '';
      await connect();
    } else {
      const why = (res && res.data && (res.data.error || res.data.message)) || (res && res.error) || '';
      $('licInput').value = '';
      $('licInput').placeholder = (L.lic_fail + why).slice(0, 60);
    }
  });

  (async () => {
    try { const s = await chrome.storage.local.get('c2lToken'); token = s.c2lToken || ''; } catch {}
    await connect();
  })();
})();
