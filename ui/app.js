/**
 * AD BioGuard — Frontend Application
 * Navigation stack: select → face-select / finger-select → action screens
 */

const App = (() => {

  /* ── State ───────────────────────────────────────────────────── */
  let config        = {};
  let cameraStream  = null;
  let currentScreen = 'init';
  let screenStack   = [];   // navigation history for ← Back

  /* ── Boot ────────────────────────────────────────────────────── */
  async function init() {
    startClock();
    await waitForPywebview();

    try {
      const raw = await pywebview.api.get_config();
      config = JSON.parse(raw);
    } catch(e) {
      config = { username: 'demo.user', camera_ok: true,
                 dev_mode: true, demo_mode: true };
    }

    document.getElementById('header-user').textContent =
      config.username.toUpperCase();
    document.getElementById('select-username').textContent =
      `WORKSTATION LOCKED  ·  ${config.username.toUpperCase()}`;

    if (config.demo_mode)
      document.getElementById('header-mode').style.display = 'inline';
    if (config.dev_mode)
      document.getElementById('dev-bar').style.display = 'flex';

    if (!config.camera_ok) {
      document.getElementById('face-badge-text').textContent = 'No Webcam';
      const badge = document.getElementById('face-badge');
      badge.style.color       = 'var(--amber)';
      badge.style.borderColor = 'var(--amber)';
      document.getElementById('webcam-badge-text').textContent = 'Not detected';
      const wb = document.getElementById('webcam-badge');
      wb.style.color       = 'var(--amber)';
      wb.style.borderColor = 'var(--amber)';
      const wc = document.getElementById('card-face-webcam');
      wc.style.opacity = '0.45';
      wc.style.pointerEvents = 'none';
    }

    // 1. Aktivatsiyadan o'tganmi?
    if (!config.activated) {
      sleep(400).then(() => showScreen('setup', false));
      return;
    }

    setInitStatus('Session starting...');

    // 2. Internet yo'q — offline rejim
    if (!config.online) {
      // Org bilan → admin username + parol (adauth.tech)
      if (config.has_offline) {
        sleep(400).then(() => showScreen('offline-admin', false));
        return;
      }
      // Orgsiz → faqat parol
      if (config.has_personal_offline) {
        sleep(400).then(() => showScreen('offline', false));
        return;
      }
      // Hech qanday offline yo'q
      setInitStatus('Internet yo\'q. IT administratorga murojaat qiling.');
      return;
    }

    // 4. Oddiy holatda — session boshlash
    await callApi('start_session');
  }

  async function waitForPywebview() {
    for (let i = 0; i < 50; i++) {
      if (typeof pywebview !== 'undefined' && pywebview.api) return;
      await sleep(100);
    }
  }

  /* ══════════════════════════════════════════════════════════════
     SETUP — Aktivatsiya (doc 02)
  ══════════════════════════════════════════════════════════════ */
  function showScreen(name, push = true) {
    if (push && currentScreen !== 'init') screenStack.push(currentScreen);
    document.querySelectorAll('.screen').forEach(s => s.classList.remove('active'));
    const el = document.getElementById(`screen-${name}`);
    if (el) { el.classList.add('active'); currentScreen = name; }
  }

  function showSetupOrg()      { showScreen('setup-org'); }
  function showSetupPersonal() { showScreen('setup-personal'); } // kelgusida

  function onSetupStatus(msg) {
    const org = document.getElementById('setup-org-btn');
    if (org) org.innerHTML = `<div class="spinner" style="display:inline-block"></div> &nbsp; ${msg}`;
  }

  function onSetupError(msg) {
    const orgStatus  = document.getElementById('setup-org-status');
    const orgText    = document.getElementById('setup-org-status-text');
    const orgBtn     = document.getElementById('setup-org-btn');
    if (orgStatus) {
      orgStatus.style.display = 'block';
      if (orgText) orgText.textContent = msg;
      if (orgBtn)  { orgBtn.disabled = false; orgBtn.innerHTML = '→ &nbsp; Aktivatsiya'; }
    }
  }

  function onActivated() {
    showScreen('setup-success', false);
    // 2s keyin MAJBURIY admin parol o'rnatish ekraniga o't
    sleep(2000).then(() => showScreen('setup-admin-pw', false));
  }

  async function submitOrgActivation() {
    const code = document.getElementById('setup-org-code')?.value?.trim();
    if (!code) { onSetupError('Activation Code kiritilishi shart'); return; }
    const btn = document.getElementById('setup-org-btn');
    if (btn) { btn.disabled = true; }
    const status = document.getElementById('setup-org-status');
    if (status) status.style.display = 'none';
    await callApi('activate_org', code);
  }

  async function submitPersonalActivation() {
    const email    = document.getElementById('setup-email')?.value?.trim();
    const password = document.getElementById('setup-password')?.value;
    if (!email || !password) { onSetupError('Email va parol kiritilishi shart'); return; }
    const btn = document.getElementById('setup-personal-btn');
    if (btn) { btn.disabled = true; }
    await callApi('activate_personal', email, password);
  }

  // ── Offline parol o'rnatish (setup dan keyin) ─────────────────
  async function submitOfflineSetup() {
    const pw1 = document.getElementById('offline-setup-pw')?.value;
    const pw2 = document.getElementById('offline-setup-pw2')?.value;
    const statusEl = document.getElementById('offline-setup-status');
    const statusTx = document.getElementById('offline-setup-status-text');
    const btn      = document.getElementById('offline-setup-btn');

    if (!pw1 || pw1.length < 6) {
      if (statusEl) statusEl.style.display = 'flex';
      if (statusTx) statusTx.textContent = 'Parol kamida 6 ta belgi bo\'lishi kerak';
      return;
    }
    if (pw1 !== pw2) {
      if (statusEl) statusEl.style.display = 'flex';
      if (statusTx) statusTx.textContent = 'Parollar mos emas';
      return;
    }
    if (statusEl) statusEl.style.display = 'none';
    if (btn) { btn.disabled = true; btn.innerHTML = '<div class="spinner" style="display:inline-block"></div> &nbsp; Saqlanmoqda...'; }
    await callApi('set_personal_offline_password', pw1);
  }

  function onPersonalOfflineSet() {
    // Admin setup ekranidan kelsa — session boshlash
    onAdminSetupDone();
  }

  function onPersonalOfflineError(msg) {
    const statusEl = document.getElementById('offline-setup-status');
    const statusTx = document.getElementById('offline-setup-status-text');
    const btn      = document.getElementById('offline-setup-btn');
    if (statusEl) statusEl.style.display = 'flex';
    if (statusTx) statusTx.textContent = msg;
    if (btn)     { btn.disabled = false; btn.innerHTML = '→ &nbsp; Saqlash'; }
  }

  function skipOfflineSetup() {
    // O'tkazib yuborish o'chirilgan — admin parol majburiy
    console.warn('skipOfflineSetup disabled');
  }

  /* ── Internet monitoring (doc 06) ────────────────────────────── */
  function onInternetLost() {
    stopCamera();
    callApi('stop_finger_poll');
    // Lock ekranida qolamiz — PC ochilmaydi
    // Admin Panel tugmasi lock ekranida paydo bo'ladi
    setInitStatus('Internet uzildi. Admin panel orqali boshqaring.');
    showScreen('init', false);
    // Lock ekranida admin tugmasini ko'rsatamiz
    const adminBtn = document.getElementById('lock-admin-btn');
    if (adminBtn) adminBtn.style.display = 'flex';
  }

  function onInternetRestored() {
    if (currentScreen === 'offline' || currentScreen === 'offline-admin' || currentScreen === 'init') {
      setInitStatus('Internet qaytdi. Session tiklanmoqda...');
      showScreen('init', false);
      callApi('start_session');
    }
  }

  /* ── Screen navigation ───────────────────────────────────────── */
  function goBack() {
    stopCamera();
    callApi('stop_finger_poll');

    // Admin paneldan chiqsa — discovery to'xtatamiz, login ga qaytamiz
    if (currentScreen === 'admin-panel') {
      _adminToken = '';
      const prev = screenStack.pop();
      showScreen(prev || 'admin-login', false);
      return;
    }

    // Admin login dan chiqsa — lock ekraniga qaytamiz (init yoki select)
    if (currentScreen === 'admin-login') {
      screenStack.length = 0;  // stackni tozalaymiz
      const base = document.getElementById('screen-select')?.classList.contains('active') ? 'select' : 'init';
      showScreen(base, false);
      return;
    }

    const prev = screenStack.pop();
    if (prev) showScreen(prev, false);
    else      showScreen('select', false);
  }

  /* ── Session ────────────────────────────────────────────────────*/
  function onSessionReady(sessionId) {
    setInitStatus('Session established · ' + sessionId.slice(0, 8) + '...');
    sleep(400).then(() => showScreen('select', false));
  }

  /* ── Main method select ──────────────────────────────────────── */
  function selectMethod(method) {
    if (method === 'face')   showScreen('face-select');
    else                     showScreen('finger-select');
  }

  /* ══════════════════════════════════════════════════════════════
     FACE — WEBCAM
  ══════════════════════════════════════════════════════════════ */
  function startFaceWebcam() {
    showScreen('face');
    setFaceStatus('idle', 'Opening camera...');

    if (!config.camera_ok) {
      setFaceStatus('error', 'No webcam detected on this device');
      const wrap = document.querySelector('.cam-wrap');
      if (wrap) wrap.innerHTML = `
        <div style="display:flex;flex-direction:column;align-items:center;
             justify-content:center;height:100%;gap:10px;
             font-family:var(--font-mono);color:var(--text-muted);">
          <div style="font-size:32px;opacity:0.3">⬡</div>
          <div style="font-size:11px;letter-spacing:0.1em;text-transform:uppercase">
            No camera device found</div>
          <div style="font-size:10px;color:var(--text-dim)">
            Connect a webcam or use Phone Camera</div>
        </div>`;
      const btn = document.getElementById('capture-btn');
      if (btn) btn.disabled = true;
      return;
    }

    navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user' }, audio: false })
      .then(stream => {
        cameraStream = stream;
        const video = document.getElementById('camera-video');
        video.srcObject = stream;
        video.play();
        setFaceStatus('active', 'Camera active — look at the camera');
        const btn = document.getElementById('capture-btn');
        if (btn) btn.disabled = false;
      })
      .catch(err => {
        setFaceStatus('error', 'Camera denied: ' + err.message);
        const btn = document.getElementById('capture-btn');
        if (btn) btn.disabled = true;
      });
  }

  function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(t => t.stop());
      cameraStream = null;
    }
    const video = document.getElementById('camera-video');
    if (video) video.srcObject = null;
  }

  function captureFrame() {
    const video = document.getElementById('camera-video');
    if (!video || !video.srcObject) {
      setFaceStatus('error', 'Camera not ready');
      return;
    }
    const canvas = document.getElementById('camera-canvas');
    canvas.width  = video.videoWidth  || 640;
    canvas.height = video.videoHeight || 480;
    if (!canvas.width || !canvas.height) {
      setFaceStatus('error', 'Frame not ready, try again');
      return;
    }
    const ctx = canvas.getContext('2d');
    ctx.translate(canvas.width, 0);
    ctx.scale(-1, 1);
    ctx.drawImage(video, 0, 0);
    const b64 = canvas.toDataURL('image/jpeg', 0.85).split(',')[1];

    const btn = document.getElementById('capture-btn');
    btn.disabled = true;
    btn.innerHTML = '<div class="spinner"></div> &nbsp; Verifying...';
    setFaceStatus('verifying', 'Analyzing face...');
    stopCamera();
    callApi('capture_face', b64);
  }

  function onFaceRetry(reason) {
    const btn = document.getElementById('capture-btn');
    if (btn) { btn.disabled = false; btn.innerHTML = '⊙ &nbsp; Capture &amp; Verify'; }
    setFaceStatus('error', reason + ' — try again');
    startFaceWebcam();
  }

  function setFaceStatus(state, text) {
    const ind = document.getElementById('face-indicator');
    const txt = document.getElementById('face-status-text');
    if (ind) ind.className = `status-indicator ${state}`;
    if (txt) txt.textContent = text;
  }

  /* ══════════════════════════════════════════════════════════════
     FACE — PHONE QR
  ══════════════════════════════════════════════════════════════ */
  function startFaceQR() {
    showScreen('face-qr');
    const blink  = document.getElementById('face-qr-blink');
    const status = document.getElementById('face-qr-status');
    if (blink)  blink.style.background  = 'var(--amber)';
    if (status) status.textContent = 'Generating QR code...';
    callApi('start_face_qr_poll');
  }

  function renderFaceQR(url) {
    const loading = document.getElementById('face-qr-loading');
    const codeEl  = document.getElementById('face-qr-code');
    if (loading) loading.style.display = 'none';
    if (codeEl) {
      codeEl.style.display = 'block';
      codeEl.innerHTML = '';
      try {
        new QRCode(codeEl, {
          text: url, width: 180, height: 180,
          colorDark: '#0a0f1e', colorLight: '#ffffff',
          correctLevel: QRCode.CorrectLevel.M,
        });
      } catch(e) {
        codeEl.innerHTML = `<div style="font-size:9px;padding:8px;word-break:break-all">${url}</div>`;
      }
    }
    const status = document.getElementById('face-qr-status');
    const blink  = document.getElementById('face-qr-blink');
    if (status) status.textContent = 'Scan with your phone';
    if (blink)  blink.style.background = 'var(--accent)';
    setFaceTimerBar(120);
  }

  function setFaceTimerBar(seconds) {
    const bar   = document.getElementById('face-timer-bar');
    const label = document.getElementById('face-qr-timer');
    if (!bar) return;
    bar.style.transition = 'none';
    bar.style.width = '100%';
    updateFaceTimer(seconds);
  }

  function updateFaceTimer(remaining) {
    const bar   = document.getElementById('face-timer-bar');
    const label = document.getElementById('face-qr-timer');
    if (!bar || !label) return;
    bar.style.transition = 'width 2s linear';
    bar.style.width = Math.max(0, (remaining / 120) * 100) + '%';
    const m = Math.floor(remaining / 60);
    const s = remaining % 60;
    label.textContent = `${m}:${String(s).padStart(2,'0')}`;
    if (remaining < 30) bar.style.background = 'var(--amber)';
    if (remaining < 10) bar.style.background = 'var(--red)';
  }

  /* ══════════════════════════════════════════════════════════════
     FINGERPRINT — QR
  ══════════════════════════════════════════════════════════════ */
  function startFingerQR() {
    showScreen('finger');
    const blink  = document.getElementById('qr-blink');
    const status = document.getElementById('qr-status-text');
    if (blink)  blink.style.background  = 'var(--amber)';
    if (status) status.textContent = 'Generating QR code...';
    callApi('start_finger_poll');
  }

  function renderQR(url) {
    const loading = document.getElementById('qr-loading');
    const codeEl  = document.getElementById('qr-code');
    if (loading) loading.style.display = 'none';
    if (codeEl) {
      codeEl.style.display = 'block';
      codeEl.innerHTML = '';
      try {
        new QRCode(codeEl, {
          text: url, width: 180, height: 180,
          colorDark: '#0a0f1e', colorLight: '#ffffff',
          correctLevel: QRCode.CorrectLevel.M,
        });
      } catch(e) {
        codeEl.innerHTML = `<div style="font-size:9px;padding:8px;word-break:break-all">${url}</div>`;
      }
    }
    const status = document.getElementById('qr-status-text');
    const blink  = document.getElementById('qr-blink');
    if (status) status.textContent = 'Scan with your phone to authenticate';
    if (blink)  blink.style.background = 'var(--accent)';
    setTimerBar(120);
  }

  function setTimerBar(seconds) {
    const bar = document.getElementById('timer-bar');
    if (!bar) return;
    bar.style.background = 'linear-gradient(90deg, var(--accent), var(--cyan))';
    bar.style.transition = 'none';
    bar.style.width = '100%';
    updateTimer(seconds);
  }

  function updateTimer(remaining) {
    const bar   = document.getElementById('timer-bar');
    const label = document.getElementById('qr-timer');
    if (!bar || !label) return;
    bar.style.transition = 'width 2s linear';
    bar.style.width = Math.max(0, (remaining / 120) * 100) + '%';
    const m = Math.floor(remaining / 60);
    const s = remaining % 60;
    label.textContent = `${m}:${String(s).padStart(2,'0')}`;
    if (remaining < 30) bar.style.background = 'var(--amber)';
    if (remaining < 10) bar.style.background = 'var(--red)';
  }

  function onQRExpired() {
    const status = document.getElementById('qr-status-text');
    const blink  = document.getElementById('qr-blink');
    const bar    = document.getElementById('timer-bar');
    if (status) status.textContent = 'QR expired — go back and try again';
    if (blink)  blink.style.background = 'var(--red)';
    if (bar)    { bar.style.width = '0%'; bar.style.background = 'var(--red)'; }
  }

  /* ══════════════════════════════════════════════════════════════
     VERIFIED — any method leads here
  ══════════════════════════════════════════════════════════════ */
  function onVerified() {
    stopCamera();
    callApi('stop_finger_poll');

    const methodMap = {
      'face':       'Face · Webcam',
      'face-qr':    'Face · Phone Camera',
      'finger':     'Fingerprint · Phone',
    };
    const label = methodMap[currentScreen] || 'Biometric';
    document.getElementById('success-method').textContent =
      'Authenticated via ' + label.toUpperCase();

    // BUG FIX: animatsiyani force-restart qilamiz
    const bar  = document.querySelector('#screen-success .success-bar');
    const ring = document.querySelector('#screen-success .success-ring');
    if (bar) {
      bar.style.animation = 'none';
      bar.offsetHeight;   // reflow
      bar.style.animation = '';
    }
    if (ring) {
      ring.style.animation = 'none';
      ring.offsetHeight;
      ring.style.animation = '';
    }

    showScreen('success', false);

    // BUG FIX: setTimeout ishlatamiz — sleep+then zanjiriga bog'liq emas
    let _hideCalled = false;
    const _doHide = () => {
      if (_hideCalled) return;
      _hideCalled = true;
      callApi('hide_lock');
    };
    setTimeout(_doHide, 2500);
    // Fallback — 4s da ham chaqirilmagan bo'lsa
    setTimeout(_doHide, 4000);
  }
  /* ── Error ───────────────────────────────────────────────────── */
  function onError(msg) { setInitStatus('Error: ' + msg); }

  /* ── Blocked (doc 05) ────────────────────────────────────────── */
  function onBlocked(message) {
    stopCamera();
    callApi('stop_finger_poll');
    const el = document.getElementById('blocked-message');
    if (el) el.textContent = message;
    showScreen('blocked', false);
  }

  /* ── Auto-lock warning (doc 04) ─────────────────────────────── */
  function onAutolockWarning(secondsLeft) {
    const overlay = document.getElementById('autolock-overlay');
    const countdown = document.getElementById('autolock-countdown');
    if (!overlay) return;
    overlay.style.display = 'flex';
    if (countdown) countdown.textContent = secondsLeft;
    // countdown ticker
    let remaining = secondsLeft;
    const tick = setInterval(() => {
      remaining--;
      if (countdown) countdown.textContent = Math.max(0, remaining);
      if (remaining <= 0) clearInterval(tick);
    }, 1000);
    overlay._tick = tick;
  }

  async function extendSession() {
    const overlay = document.getElementById('autolock-overlay');
    if (overlay) {
      if (overlay._tick) clearInterval(overlay._tick);
      overlay.style.display = 'none';
    }
    await callApi('extend_session');
  }

  /* ── Offline login (doc 06) ──────────────────────────────────── */
  function onOfflineRetry(message) {
    // Shaxsiy offline ekrani
    const row = document.getElementById('offline-status-row');
    const txt = document.getElementById('offline-status-text');
    const btn = document.getElementById('offline-submit-btn');
    if (row) row.style.display = 'flex';
    if (txt) txt.textContent = message;
    if (btn) { btn.disabled = false; btn.innerHTML = '→ &nbsp; Kirish'; }
    // Admin offline ekrani
    const arow = document.getElementById('offline-admin-status-row');
    const atxt = document.getElementById('offline-admin-status-text');
    const abtn = document.getElementById('offline-admin-btn');
    if (arow) arow.style.display = 'flex';
    if (atxt) atxt.textContent = message;
    if (abtn) { abtn.disabled = false; abtn.innerHTML = '→ &nbsp; Kirish'; }
  }

  // Org admin — adauth.tech login/parol
  async function submitAdminOfflineLogin() {
    const username = document.getElementById('offline-admin-username')?.value?.trim();
    const password = document.getElementById('offline-admin-password')?.value;
    if (!username || !password) {
      onOfflineRetry('Login va parol kiritilishi shart');
      return;
    }
    const btn = document.getElementById('offline-admin-btn');
    if (btn) { btn.disabled = true; btn.innerHTML = '<div class="spinner" style="display:inline-block"></div> &nbsp; Tekshirilmoqda...'; }
    const row = document.getElementById('offline-admin-status-row');
    if (row) row.style.display = 'none';
    await callApi('offline_login', username, password);
  }

  // Shaxsiy — foydalanuvchi o'zi o'rnatgan parol
  async function submitOfflineLogin() {
    const password = document.getElementById('offline-password')?.value;
    if (!password) {
      onOfflineRetry('Parol kiritilishi shart');
      return;
    }
    const btn = document.getElementById('offline-submit-btn');
    if (btn) { btn.disabled = true; btn.innerHTML = '<div class="spinner" style="display:inline-block"></div> &nbsp; Tekshirilmoqda...'; }
    const row = document.getElementById('offline-status-row');
    if (row) row.style.display = 'none';
    await callApi('personal_offline_login', password);
  }

  /* ══════════════════════════════════════════════════════════════
     ADMIN PANEL
  ══════════════════════════════════════════════════════════════ */
  let _adminToken = '';

  function showAdminLogin() {
    // Ekran ochilganda eski holatni tozalaymiz
    const pw  = document.getElementById('admin-panel-pw');
    const btn = document.getElementById('admin-panel-btn');
    const err = document.getElementById('admin-panel-error');
    if (pw)  pw.value = '';
    if (btn) { btn.disabled = false; btn.innerHTML = '→ &nbsp; Kirish'; }
    if (err) err.style.display = 'none';
    // lock ekranidan chiqmasdan admin panel ochiladi — stack ga qo'shamiz
    showScreen('admin-login', true);
  }

  // ── Admin parol o'rnatish (aktivatsiyadan keyin, majburiy) ──
  async function submitAdminSetup() {
    const pw1 = document.getElementById('admin-setup-pw')?.value;
    const pw2 = document.getElementById('admin-setup-pw2')?.value;
    const statusEl = document.getElementById('admin-setup-status');
    const statusTx = document.getElementById('admin-setup-status-text');
    const btn      = document.getElementById('admin-setup-btn');

    if (!pw1 || pw1.length < 6) {
      if (statusEl) statusEl.style.display = 'flex';
      if (statusTx) statusTx.textContent = 'Parol kamida 6 ta belgi bo\'lishi kerak';
      return;
    }
    if (pw1 !== pw2) {
      if (statusEl) statusEl.style.display = 'flex';
      if (statusTx) statusTx.textContent = 'Parollar mos emas';
      return;
    }
    if (statusEl) statusEl.style.display = 'none';
    if (btn) { btn.disabled = true; btn.innerHTML = '<div class="spinner" style="display:inline-block"></div> &nbsp; Saqlanmoqda...'; }
    await callApi('set_personal_offline_password', pw1);
  }

  function onAdminSetupDone() {
    // Admin parol saqlandi — session boshlash
    sleep(600).then(async () => {
      try {
        const raw = await pywebview.api.get_config();
        config = JSON.parse(raw);
      } catch(e) {}
      await callApi('start_session');
    });
  }

  async function submitAdminPanelLogin() {
    const pw  = document.getElementById('admin-panel-pw')?.value;
    const btn = document.getElementById('admin-panel-btn');
    const err = document.getElementById('admin-panel-error');
    if (!pw) { if (err) { err.style.display='flex'; err.querySelector('.status-text').textContent='Parol kiritilishi shart'; } return; }
    if (btn) { btn.disabled = true; btn.innerHTML = '<div class="spinner" style="display:inline-block"></div> &nbsp; Tekshirilmoqda...'; }
    if (err) err.style.display = 'none';
    await callApi('admin_login', pw);
  }

  function onAdminLoginOk(token) {
    _adminToken = token;
    showScreen('admin-panel', true);
    // Skanerlashni boshlash
    callApi('start_lan_scan');
    _renderDevices([]);
  }

  function onAdminLoginFail(msg) {
    const btn = document.getElementById('admin-panel-btn');
    const err = document.getElementById('admin-panel-error');
    if (btn) { btn.disabled = false; btn.innerHTML = '→ &nbsp; Kirish'; }
    if (err) { err.style.display = 'flex'; err.querySelector('.status-text').textContent = msg; }
  }

  function onLanDevicesUpdate(raw) {
    try {
      const devices = JSON.parse(raw);
      _renderDevices(devices);
    } catch(e) {}
  }

  function _stateLabel(state) {
    if (state === 'locked')   return { text: 'LOCKED',   color: 'var(--red)',    dot: '🔴' };
    if (state === 'unlocked') return { text: 'ACTIVE',   color: 'var(--green)',  dot: '🟢' };
    if (state === 'disabled') return { text: 'DISABLED', color: 'var(--amber)',  dot: '🟡' };
    return                           { text: 'OFFLINE',  color: 'var(--text-muted)', dot: '⚫' };
  }

  function _renderDevices(devices) {
    const list = document.getElementById('admin-device-list');
    const cnt  = document.getElementById('admin-device-count');
    if (!list) return;
    if (cnt) cnt.textContent = `${devices.length} ta qurilma`;

    if (devices.length === 0) {
      list.innerHTML = `<div style="text-align:center;padding:32px;color:var(--text-muted);font-family:var(--font-mono);font-size:11px;letter-spacing:0.1em">
        <div class="spinner" style="margin:0 auto 12px"></div>
        LAN skanerlanyapti...</div>`;
      return;
    }

    list.innerHTML = devices.map(d => {
      const s = _stateLabel(d.state || 'offline');
      return `
      <div class="admin-device-row" id="dev-${d.ip?.replace(/\./g,'-')}">
        <div class="admin-device-info">
          <div class="admin-device-name">${d.pc_name || d.ip}</div>
          <div class="admin-device-meta font-mono">${d.ip} &nbsp;·&nbsp; ${d.username || ''}</div>
        </div>
        <div class="admin-device-state" style="color:${s.color}">${s.dot} ${s.text}</div>
        <div class="admin-device-actions">
          ${d.state === 'disabled'
            ? `<button class="btn btn-sm btn-ghost" onclick="App.lanCmd('${d.ip}','enable')">▶ Enable</button>`
            : `<button class="btn btn-sm btn-ghost" onclick="App.lanCmd('${d.ip}','disable')">⏸ Disable</button>`
          }
          <button class="btn btn-sm btn-danger" onclick="App.lanCmdConfirm('${d.ip}','uninstall','${d.pc_name || d.ip}')">✕ Uninstall</button>
        </div>
      </div>`;
    }).join('');
  }

  async function lanCmd(ip, cmd) {
    await callApi('lan_command', ip, cmd);
  }

  function lanCmdConfirm(ip, cmd, name) {
    const modal = document.getElementById('admin-confirm-modal');
    const msg   = document.getElementById('admin-confirm-msg');
    if (msg) msg.textContent = `"${name}" PC dan agentni to'liq o'chirishni tasdiqlaysizmi?`;
    if (modal) {
      modal.style.display = 'flex';
      modal._ip  = ip;
      modal._cmd = cmd;
    }
  }

  async function adminConfirmYes() {
    const modal = document.getElementById('admin-confirm-modal');
    if (modal) {
      modal.style.display = 'none';
      await callApi('lan_command', modal._ip, modal._cmd);
    }
  }

  function adminConfirmNo() {
    const modal = document.getElementById('admin-confirm-modal');
    if (modal) modal.style.display = 'none';
  }

  async function lanCmdAll(cmd) {
    // Uninstall LAN orqali qo'llab-quvvatlanmaydi — faqat internet orqali
    if (cmd === 'uninstall') {
      console.warn('Uninstall LAN orqali mumkin emas');
      return;
    }
    await callApi('lan_command_all', cmd);
  }

  function onLanCommandResult(ip, cmd, ok) {
    console.log(`[lan] ${ip} → ${cmd}: ${ok}`);
    // UI dagi holat yangilanadi — discovery o'zi yangilaydi
  }

  function onLanCommandAllResult(raw) {
    console.log('[lan] all result:', raw);
  }

  /* ── Dev ─────────────────────────────────────────────────────── */
  async function devUnlock() {
    try { await pywebview.api.dev_unlock(); }
    catch(e) { onVerified(); }
  }
  async function devExit() {
    try { await pywebview.api.dev_exit(); }
    catch(e) { window.close(); }
  }

  /* ── Clock ───────────────────────────────────────────────────── */
  function startClock() {
    const el = document.getElementById('header-clock');
    const tick = () => {
      el.textContent = new Date().toLocaleTimeString('en-GB',
        { hour:'2-digit', minute:'2-digit', second:'2-digit' });
    };
    tick(); setInterval(tick, 1000);
  }

  /* ── Helpers ─────────────────────────────────────────────────── */
  function setInitStatus(text) {
    const el = document.getElementById('init-status');
    if (el) el.textContent = text;
  }

  function setStatus(state, text) { setFaceStatus(state, text); }

  async function callApi(method, ...args) {
    try {
      if (typeof pywebview !== 'undefined' && pywebview.api)
        return await pywebview.api[method](...args);
    } catch(e) { console.warn('API:', method, e); }
  }

  function sleep(ms) { return new Promise(r => setTimeout(r, ms)); }

  /* ── Boot ────────────────────────────────────────────────────── */
  window.addEventListener('DOMContentLoaded', init);

  /* ── Public ──────────────────────────────────────────────────── */
  return {
    // called by Python
    onSessionReady, onFaceRetry, onVerified, onError,
    renderQR, renderFaceQR,
    updateTimer, updateFaceTimer,
    onQRExpired, setStatus,
    onBlocked, onAutolockWarning, onOfflineRetry,
    onActivated, onSetupStatus, onSetupError,
    onInternetLost, onInternetRestored,
    onPersonalOfflineSet, onPersonalOfflineError,
    // Admin panel (called by Python)
    onAdminLoginOk, onAdminLoginFail,
    onLanDevicesUpdate, onLanCommandResult, onLanCommandAllResult,
    // called by HTML
    showScreen,
    selectMethod,
    showSetupOrg, showSetupPersonal,
    submitOrgActivation, submitPersonalActivation,
    submitOfflineSetup, skipOfflineSetup,
    submitAdminSetup,
    startFaceWebcam, startFaceQR,
    startFingerQR,
    captureFrame, goBack,
    extendSession,
    submitOfflineLogin,
    submitAdminOfflineLogin,
    // Admin panel (called by HTML)
    showAdminLogin,
    showScreen,
    submitAdminPanelLogin,
    lanCmd, lanCmdConfirm, lanCmdAll,
    adminConfirmYes, adminConfirmNo,
    devUnlock, devExit,
  };

})();