/* KÌ LẠ Studio — Compact Frontend Application Logic */

const state = {
  config: {},
  workspace: {},
  catalog: {
    tts_models: [],
    voices: [],
    agent_models: [],
    stages: [],
    default_style_instruction: '',
    default_voice_test_text: '',
  },
  queue: [],
  ledger: [],
  library: [],
  accounts: {
    active_account_id: '',
    last_logged_in_oauth_id: '',
    auto_failover_accounts: true,
    summary: {},
    active_account: null,
    accounts: [],
  },
  editingAccountId: null,
  accountFormAuthType: 'gemini_api',
  accountFormTab: 'single',
  accountSearch: '',
  accountFilter: 'all',
  queueFilter: 'all',
  ledgerSearch: '',
  librarySearch: '',
  libraryFilter: 'all',
  settingsTab: 'api',
  settingsDirty: false,
  wsHealthExpanded: false,
  logFilter: 'all',
  pipeline: { status: 'idle', logs: [], stage_statuses: {}, latest_seq: 0 },
  voiceFilterGender: 'all',
  voiceSearch: '',
  lastLogSeq: 0,
  toastTimer: null,
};

const $ = (id) => document.getElementById(id);

async function apiGet(url) {
  const res = await fetch(url, { cache: 'no-store' });
  const data = await res.json();
  if (!res.ok) throw new Error(data.message || `HTTP ${res.status}`);
  return data;
}

async function apiPost(url, body = {}) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok && data.ok === false) {
    throw new Error(data.message || `HTTP ${res.status}`);
  }
  return data;
}

function showToast(msg, type = 'info') {
  const el = $('toast');
  el.textContent = msg;
  el.className = `toast ${type}`;
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => el.classList.add('hidden'), 3200);
}

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/* -------------------------------------------------------------------------
   Navigation & Settings Sub-Tabs
------------------------------------------------------------------------- */
function switchView(viewName) {
  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.view === viewName);
  });
  document.querySelectorAll('.view').forEach((v) => {
    v.classList.toggle('active', v.id === `view-${viewName}`);
  });
  if (viewName === 'library') {
    refreshLibrary();
  } else if (viewName === 'queue') {
    refreshLedger();
  }
}

function switchSettingsTab(tabName) {
  state.settingsTab = tabName;
  document.querySelectorAll('.subtab-btn[data-settings-tab]').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.settingsTab === tabName);
  });
  ['api', 'voice', 'runtime'].forEach((name) => {
    const pane = $(`settingsTab-${name}`);
    if (pane) pane.classList.toggle('hidden', name !== tabName);
  });
}

function setSettingsDirty(dirty) {
  state.settingsDirty = Boolean(dirty);
  const badge = $('settingsDirtyBadge');
  if (badge) badge.classList.toggle('hidden', !state.settingsDirty);
}

/* -------------------------------------------------------------------------
   Workspace & Sidebar
------------------------------------------------------------------------- */
function renderWorkspace() {
  const ws = state.workspace || {};
  const cfg = state.config || {};
  $('wsPathText').textContent = ws.content_dir || cfg.content_dir || '';
  $('wsPathText').title = ws.content_dir || '';

  const allGood = ws.exists && ws.skills_ok && ws.engines_ok && ws.agy_ok && ws.ffmpeg_ok && ws.genai_ok;
  const badge = $('wsBadge');
  if (allGood) {
    badge.textContent = 'Sẵn sàng';
    badge.className = 'pill pill-ok pill-btn';
  } else if (ws.exists) {
    badge.textContent = 'Thiếu mục';
    badge.className = 'pill pill-amber pill-btn';
  } else {
    badge.textContent = 'Chưa hợp lệ';
    badge.className = 'pill pill-err pill-btn';
  }

  const hasKey = Boolean((cfg.api_key || '').trim());
  const checks = [
    { label: 'Skills KÌ LẠ', ok: ws.skills_ok },
    { label: 'Engine 2D & BGM', ok: ws.engines_ok },
    { label: 'Antigravity CLI', ok: ws.agy_ok },
    { label: 'FFmpeg', ok: ws.ffmpeg_ok },
    { label: 'Gemini SDK', ok: ws.genai_ok },
    { label: 'API Key', ok: hasKey },
  ];
  $('wsHealthList').innerHTML = checks
    .map(
      (c) =>
        `<div class="health-item ${c.ok ? 'ok' : 'warn'}"><span class="dot"></span><span>${c.label}</span></div>`
    )
    .join('');

  // Auto-expand health grid if any critical item is missing; otherwise obey user toggle
  const showHealth = !allGood || state.wsHealthExpanded;
  $('wsHealthList').classList.toggle('hidden', !showHealth);

  $('diskFreeText').textContent = ws.disk_free_gb ? `${ws.disk_free_gb} GB` : '-- GB';
  const effectiveModel = (cfg.custom_tts_model || '').trim() || cfg.tts_model || 'gemini-3.8-flash-tts';
  const effectiveVoice =
    cfg.voice_mode === 'custom' && (cfg.custom_voice_id || '').trim()
      ? cfg.custom_voice_id.trim()
      : cfg.voice_name || 'Enzo';
  $('activeVoiceSummary').textContent = effectiveVoice;
  $('activeModelSummary').textContent = effectiveModel;
  const activeAcc = getActiveAccountObj();
  $('activeAccountSummary').textContent = activeAcc ? activeAcc.name : '--';
  $('navLibCount').textContent = String(state.library.length || ws.video_count || 0);
  const outPath = cfg.output_dir || ws.output_dir || '';
  if ($('libraryOutputPath')) {
    $('libraryOutputPath').textContent = outPath
      ? `Thư mục xuất mặc định: ${outPath}`
      : '';
  }
}

/* -------------------------------------------------------------------------
   Mode 1 / Mode 2 & Limit Controls (Contextual Single-Deck)
------------------------------------------------------------------------- */
function renderModeControls() {
  const cfg = state.config;
  const mode = cfg.mode || 'queue';
  const isQueue = mode === 'queue';

  $('cardMode1').classList.toggle('active', isQueue);
  $('cardMode2').classList.toggle('active', !isQueue);
  $('mode1Body').classList.toggle('hidden', !isQueue);
  $('mode2Body').classList.toggle('hidden', isQueue);

  const limitEnabled = cfg.mode2_limit_enabled !== false;
  const maxVideos = Math.max(1, parseInt(cfg.mode2_max_videos || 3, 10));
  $('chkMode2Limit').checked = limitEnabled;

  if (document.activeElement !== $('inputMode2Limit')) {
    $('inputMode2Limit').value = String(maxVideos);
  }
  $('mode2LimitControls').classList.toggle('disabled-block', !limitEnabled);
  if (document.activeElement !== $('inputMode2Hint')) {
    $('inputMode2Hint').value = cfg.mode2_niche_hint || '';
  }

  const limitLabel = limitEnabled ? `${maxVideos} video` : 'Không giới hạn (∞)';
  $('limitStatePill').textContent = limitLabel;
  $('limitStatePill').className = limitEnabled ? 'pill pill-amber' : 'pill pill-info';
  $('statLimit').textContent = limitEnabled ? `${maxVideos} video` : '∞';

  document.querySelectorAll('.preset-btn').forEach((btn) => {
    btn.classList.toggle('active', parseInt(btn.dataset.limit, 10) === maxVideos);
  });

  const pendingCount = (state.queue || []).filter((q) => q.status === 'pending').length;
  $('mode1PendingInfo').textContent = `Đang có ${pendingCount} chủ đề chờ chạy`;
  $('navQueueCount').textContent = String(pendingCount);
  $('chkKeepAwakeTop').checked = cfg.keep_awake !== false;
}

async function saveQuickConfig(partial, silent = true) {
  try {
    const res = await apiPost('/api/config', partial);
    state.config = res.config;
    state.workspace = res.workspace;
    if (Array.isArray(res.library)) {
      state.library = res.library;
      renderLibrary();
    }
    renderModeControls();
    renderWorkspace();
    if (!silent) showToast('Đã lưu thiết lập', 'ok');
    return true;
  } catch (err) {
    showToast(err.message, 'err');
    return false;
  }
}

/* -------------------------------------------------------------------------
   Pipeline Status, Stages & Live Console
------------------------------------------------------------------------- */
function renderPipeline() {
  const p = state.pipeline || {};
  const status = p.status || 'idle';
  const dot = $('statusDot');
  dot.className = `status-dot ${status}`;

  const statusTitles = {
    idle: 'Sẵn sàng sản xuất',
    running: 'Đang chạy dây chuyền',
    paused: 'Đang tạm dừng',
    waiting_quota: 'Chờ đổi tài khoản (Hết quota)',
    stopping: 'Đang dừng khẩn cấp...',
    cooldown: `Nghỉ chuyển tập (${p.cooldown_remaining || 0}s)`,
  };
  $('statusTitle').textContent = statusTitles[status] || status;

  if (status === 'idle') {
    $('statusSub').textContent =
      state.config.mode === 'auto_niche'
        ? 'Chế độ 2 (Tự tìm ngách & làm video) đang được chọn'
        : 'Chế độ 1 (Làm video theo chủ đề đã chọn) đang được chọn';
  } else {
    const modeName =
      p.active_mode === 'auto_niche'
        ? 'Chế độ 2'
        : p.active_mode === 'resume'
        ? 'Checkpoint'
        : 'Chế độ 1';
    const accPart = p.active_account_name ? ` · ${p.active_account_name}` : '';
    $('statusSub').textContent = `${modeName}${accPart}${p.current_topic ? ' — ' + p.current_topic : ''}`;
  }

  const active = status !== 'idle';
  $('btnStart').classList.toggle('hidden', active);
  $('btnPause').classList.toggle('hidden', status !== 'running' && status !== 'cooldown');
  $('btnResume').classList.toggle('hidden', status !== 'paused' && status !== 'waiting_quota');
  $('btnStopGraceful').classList.toggle('hidden', !active || Boolean(p.stop_after_current));
  $('btnStopNow').classList.toggle('hidden', !active);

  $('statCompleted').textContent = String(p.session_completed || 0);
  $('statFailed').textContent = String(p.session_failed || 0);

  if (p.current_topic) {
    $('currentEpisodeInfo').textContent = p.current_folder
      ? `${p.current_topic}  (${p.current_folder})`
      : p.current_topic;
    $('currentEpisodeInfo').title = p.current_folder || p.current_topic;
  } else {
    $('currentEpisodeInfo').textContent = 'Chưa có tập phim nào đang chạy';
    $('currentEpisodeInfo').title = '';
  }
  $('btnOpenCurrentEp').classList.toggle('hidden', !p.current_folder);

  const ttsProg = p.tts_progress || { done: 0, total: 0 };
  const ttsBadge = $('ttsChunkBadge');
  if (ttsProg.total > 0 && (p.current_stage === 'tts' || p.stage_statuses?.tts === 'running')) {
    ttsBadge.textContent = `Voice TTS: ${ttsProg.done}/${ttsProg.total} đoạn`;
    ttsBadge.classList.remove('hidden');
  } else {
    ttsBadge.classList.add('hidden');
  }

  const cdBadge = $('cooldownBadge');
  if (status === 'cooldown' && p.cooldown_remaining > 0) {
    cdBadge.textContent = `Nghỉ chuyển tập: ${p.cooldown_remaining}s`;
    cdBadge.classList.remove('hidden');
  } else {
    cdBadge.classList.add('hidden');
  }

  const stages = state.catalog.stages || [];
  const stMap = p.stage_statuses || {};
  $('stageRail').innerHTML = stages
    .map((s) => {
      const st = stMap[s.id] || 'pending';
      const icon = st === 'done' ? '✓' : st === 'failed' ? '!' : st === 'running' ? '●' : String(s.index);
      const stateLabel =
        st === 'done' ? 'Hoàn tất' : st === 'running' ? 'Đang chạy' : st === 'failed' ? 'Gặp lỗi' : 'Chờ';
      return `
        <div class="stage-step ${st}" title="${escapeHtml(s.name)}">
          <div class="stage-circle">${icon}</div>
          <div class="stage-meta">
            <div class="stage-name">${s.index}. ${escapeHtml(s.short)}</div>
            <div class="stage-desc">${escapeHtml(stateLabel)}</div>
          </div>
        </div>
      `;
    })
    .join('');

  const quotaEl = $('quotaBanner');
  if (status === 'waiting_quota') {
    const stageText = p.quota_pause_stage ? ` (bước: ${p.quota_pause_stage})` : '';
    $('quotaBannerDetail').textContent = `${
      p.quota_pause_reason || 'Tài khoản hiện tại đã hết quota.'
    }${stageText}. Hãy chọn tài khoản khác rồi bấm Tiếp tục ngay.`;
    quotaEl.classList.remove('hidden');
  } else {
    quotaEl.classList.add('hidden');
  }

  const errEl = $('errorBanner');
  if (p.last_error) {
    errEl.textContent = `Lỗi gần nhất: ${p.last_error}`;
    errEl.classList.remove('hidden');
  } else {
    errEl.classList.add('hidden');
  }
}

/* -------------------------------------------------------------------------
   Antigravity Accounts Management & Switcher
------------------------------------------------------------------------- */
function getActiveAccountObj() {
  const list = state.accounts?.accounts || [];
  const activeId = state.accounts?.active_account_id;
  return list.find((a) => a.id === activeId) || state.accounts?.active_account || list[0] || null;
}

function getAccountStatusMeta(acc) {
  if (!acc) return ['Chưa rõ', 'pill-muted'];
  if (acc.enabled === false) return ['Đang tắt', 'pill-muted'];
  if (acc.status === 'needs_login') return ['Cần đăng nhập', 'pill-amber'];
  if (acc.status === 'quota_exhausted') return ['Hết quota', 'pill-err'];
  return ['Sẵn sàng', 'pill-ok'];
}

function getReadyBackupCount() {
  const list = state.accounts?.accounts || [];
  const activeId = state.accounts?.active_account_id;
  const lastOauth = state.accounts?.last_logged_in_oauth_id || '';
  return list.filter((a) => {
    if (a.id === activeId || a.enabled === false || a.status !== 'ready') return false;
    if (a.auth_type === 'oauth') return a.id === lastOauth;
    if (a.auth_type === 'adc') return Boolean(a.adc_credentials_path || a.adc_quota_project);
    return Boolean(a.has_api_key);
  }).length;
}

function switchAccountFormTab(tabName) {
  state.accountFormTab = tabName === 'bulk' ? 'bulk' : 'single';
  $('tabAccFormSingle').classList.toggle('active', state.accountFormTab === 'single');
  $('tabAccFormBulk').classList.toggle('active', state.accountFormTab === 'bulk');
  $('accFormSingleBox').classList.toggle('hidden', state.accountFormTab !== 'single');
  $('accFormBulkBox').classList.toggle('hidden', state.accountFormTab !== 'bulk');
}

function renderStudioAccountStrip() {
  const list = state.accounts?.accounts || [];
  const active = getActiveAccountObj();
  const sel = $('studioAccountSelect');
  if (!sel) return;

  const optsHtml = list
    .map((acc) => {
      const kind =
        acc.auth_type === 'gemini_api'
          ? 'API Key · 1-Click'
          : acc.auth_type === 'adc'
          ? 'Cloud ADC · 1-Click'
          : 'OAuth';
      const st =
        acc.enabled === false
          ? ' · Tắt'
          : acc.status === 'needs_login'
          ? ' · Cần đăng nhập'
          : acc.status === 'quota_exhausted'
          ? ' · Hết quota'
          : '';
      return `<option value="${escapeHtml(acc.id)}">${escapeHtml(acc.name)} (${kind}${st})</option>`;
    })
    .join('');
  if (sel.innerHTML !== optsHtml) {
    sel.innerHTML = optsHtml;
  }
  if (active) {
    sel.value = active.id;
  }

  const [stLabel, stCls] = getAccountStatusMeta(active);
  const pill = $('studioAccountStatusPill');
  pill.textContent = stLabel;
  pill.className = `pill ${stCls}`;

  const failoverPill = $('studioFailoverPill');
  if (failoverPill) {
    const autoOn = state.accounts?.auto_failover_accounts !== false;
    const backupCnt = getReadyBackupCount();
    if (!autoOn) {
      failoverPill.textContent = 'Dự phòng: Tắt';
      failoverPill.className = 'pill pill-muted';
    } else {
      failoverPill.textContent = `Dự phòng: ${backupCnt}`;
      failoverPill.className = backupCnt > 0 ? 'pill pill-info' : 'pill pill-muted';
    }
  }

  const isOauth = active && active.auth_type === 'oauth';
  $('btnStudioLaunchLogin').classList.toggle('hidden', !isOauth);
  $('btnStudioVerifyAccount').classList.toggle(
    'hidden',
    !active || (active.auth_type !== 'oauth' && active.status !== 'quota_exhausted')
  );

  const hintEl = $('studioAccountHint');
  if (active && active.auth_type === 'oauth' && active.status === 'needs_login') {
    hintEl.textContent =
      'Tài khoản OAuth cần đăng nhập lại trong agy.exe: bấm "Đăng nhập lại", gõ /logout nếu đang ở acc cũ, đăng nhập Google mới rồi bấm "Kiểm tra".';
    hintEl.classList.remove('hidden');
  } else if (active && active.status === 'quota_exhausted') {
    hintEl.textContent =
      'Tài khoản này vừa chạm giới hạn quota. Hãy chọn tài khoản khác hoặc đặt lại trạng thái nếu quota đã hồi.';
    hintEl.classList.remove('hidden');
  } else {
    hintEl.classList.add('hidden');
  }

  $('navAccountBadge').textContent = String(list.length || 0);
}

function renderAccountFormModelOptions(selectedModel = '') {
  const sel = $('selectAccModel');
  if (!sel) return;
  const models = state.catalog.agent_models || [];
  sel.innerHTML =
    '<option value="">Dùng model mặc định trong Cấu hình chung</option>' +
    models.map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join('');
  sel.value = selectedModel || '';
}

function setAccountFormAuthType(authType) {
  const t = authType === 'gemini_api' || authType === 'adc' ? authType : 'oauth';
  state.accountFormAuthType = t;
  $('tabAccOauth').classList.toggle('active', t === 'oauth');
  $('tabAccApiKey').classList.toggle('active', t === 'gemini_api');
  if ($('tabAccAdc')) $('tabAccAdc').classList.toggle('active', t === 'adc');
  $('accOauthOptions').classList.toggle('hidden', t !== 'oauth');
  $('accApiKeyOptions').classList.toggle('hidden', t !== 'gemini_api');
  if ($('accAdcOptions')) $('accAdcOptions').classList.toggle('hidden', t !== 'adc');
  if (!state.editingAccountId && $('selectAccTier')) {
    $('selectAccTier').value = t === 'adc' ? 'payg' : t === 'gemini_api' ? 'free' : 'pro';
  }
}

function resetAccountForm() {
  state.editingAccountId = null;
  $('accountFormTitle').textContent = 'Thêm tài khoản Antigravity mới';
  $('accountFormSub').textContent = 'Gemini API Key hoặc Cloud ADC chuyển đổi tức thì 1-Click';
  $('btnCancelEditAccount').classList.add('hidden');
  $('btnSaveAccount').textContent = 'Thêm tài khoản';
  $('accountTypeTabs').classList.remove('disabled-block');
  $('chkAccLaunchLoginWrap').classList.remove('hidden');
  $('accApiKeyEditHint').classList.add('hidden');

  $('inputAccName').value = '';
  $('inputAccEmailHint').value = '';
  $('inputAccNote').value = '';
  $('inputAccApiKey').value = '';
  if ($('inputAccAdcPath')) $('inputAccAdcPath').value = '';
  if ($('inputAccAdcProject')) $('inputAccAdcProject').value = '';
  if ($('inputAccAdcLocation')) $('inputAccAdcLocation').value = 'global';
  $('chkAccUseG1Credits').checked = false;
  $('chkAccUseForTts').checked = true;
  $('chkAccLaunchLogin').checked = true;
  renderAccountFormModelOptions('');
  setAccountFormAuthType('gemini_api');
}

function startEditAccount(acc) {
  if (!acc) return;
  switchAccountFormTab('single');
  state.editingAccountId = acc.id;
  $('accountFormTitle').textContent = `Sửa: ${acc.name}`;
  $('accountFormSub').textContent =
    acc.auth_type === 'gemini_api'
      ? 'Tài khoản Gemini API Key (1-Click)'
      : acc.auth_type === 'adc'
      ? 'Tài khoản Google Cloud ADC (1-Click)'
      : 'Tài khoản Google OAuth (agy.exe)';
  $('btnCancelEditAccount').classList.remove('hidden');
  $('btnSaveAccount').textContent = 'Lưu thay đổi';
  $('accountTypeTabs').classList.add('disabled-block');
  $('chkAccLaunchLoginWrap').classList.add('hidden');
  $('accApiKeyEditHint').classList.toggle('hidden', acc.auth_type !== 'gemini_api');

  setAccountFormAuthType(acc.auth_type);
  $('inputAccName').value = acc.name || '';
  $('inputAccEmailHint').value = acc.email_hint || '';
  $('inputAccNote').value = acc.note || '';
  $('inputAccApiKey').value = '';
  if ($('selectAccTier')) $('selectAccTier').value = acc.tier || 'free';
  if ($('inputAccAdcPath')) $('inputAccAdcPath').value = acc.adc_credentials_path || '';
  if ($('inputAccAdcProject')) $('inputAccAdcProject').value = acc.adc_quota_project || '';
  if ($('inputAccAdcLocation')) $('inputAccAdcLocation').value = acc.adc_location || 'global';
  $('chkAccUseG1Credits').checked = Boolean(acc.use_g1_credits);
  $('chkAccUseForTts').checked = Boolean(acc.use_for_tts);
  renderAccountFormModelOptions(acc.preferred_model || '');
  $('accountFormPanel').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderAccountsList() {
  const list = state.accounts?.accounts || [];
  const activeId = state.accounts?.active_account_id;
  const summary = state.accounts?.summary || {};
  const wrap = $('accountList');
  if (!wrap) return;

  $('accStatTotal').textContent = String(summary.total ?? list.length);
  $('accStatReady').textContent = String(
    summary.ready ?? list.filter((a) => a.enabled !== false && a.status === 'ready').length
  );
  if ($('accStatInstant')) {
    $('accStatInstant').textContent = String(
      summary.instant_switch_count ?? list.filter((a) => a.enabled !== false && a.instant_switch).length
    );
  }
  $('accStatQuota').textContent = String(
    summary.quota_exhausted ?? list.filter((a) => a.status === 'quota_exhausted').length
  );
  if ($('chkAutoFailover')) {
    $('chkAutoFailover').checked = state.accounts?.auto_failover_accounts !== false;
  }
  if ($('selectRotationStrategy')) {
    $('selectRotationStrategy').value = state.accounts?.rotation_strategy || 'priority';
  }
  if ($('inputQuotaCooldownMin') && document.activeElement !== $('inputQuotaCooldownMin')) {
    $('inputQuotaCooldownMin').value = String(state.accounts?.quota_cooldown_minutes || 30);
  }

  const q = (state.accountSearch || '').trim().toLowerCase();
  const filt = state.accountFilter || 'all';
  const filtered = list
    .map((acc, idx) => ({ acc, idx }))
    .filter(({ acc }) => {
      if (filt === 'ready' && (acc.enabled === false || acc.status !== 'ready')) return false;
      if (filt === 'gemini_api' && acc.auth_type !== 'gemini_api') return false;
      if (filt === 'adc' && acc.auth_type !== 'adc') return false;
      if (filt === 'oauth' && acc.auth_type !== 'oauth') return false;
      if (filt === 'quota_exhausted' && acc.status !== 'quota_exhausted') return false;
      if (q) {
        const hay = `${acc.name} ${acc.email_hint} ${acc.note} ${acc.preferred_model} ${acc.tier}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

  if (!filtered.length) {
    wrap.innerHTML = '<div class="empty-state">Không có tài khoản nào khớp bộ lọc hiện tại.</div>';
    return;
  }

  wrap.innerHTML = filtered
    .map(({ acc, idx }) => {
      const isActive = acc.id === activeId;
      const isDisabled = acc.enabled === false;
      const [stLabel, stCls] = getAccountStatusMeta(acc);
      const typePill =
        acc.auth_type === 'gemini_api'
          ? '<span class="pill pill-info">API Key · 1-Click</span>'
          : acc.auth_type === 'adc'
          ? '<span class="pill pill-info">Cloud ADC · 1-Click</span>'
          : '<span class="pill pill-muted">OAuth</span>';
      const tierMap = { ultra: 'ULTRA', pro: 'PRO', payg: 'CLOUD', free: 'FREE' };
      const tierBadge = `<span class="pill pill-muted">${tierMap[acc.tier] || 'FREE'}</span>`;
      const activePill = isActive ? '<span class="pill pill-amber">Đang chọn</span>' : '';
      const cdSec = Number(acc.cooldown_remaining_sec || 0);
      const cdPill = cdSec > 0 ? `<span class="pill pill-amber">Hồi sau ${Math.ceil(cdSec / 60)}p</span>` : '';

      const metaParts = [];
      if (acc.email_hint) metaParts.push(acc.email_hint);
      if (acc.gemini_api_key_masked) metaParts.push(`Key: ${acc.gemini_api_key_masked}`);
      if (acc.adc_quota_project) metaParts.push(`Project: ${acc.adc_quota_project}`);
      if (acc.preferred_model) metaParts.push(acc.preferred_model);
      if (acc.use_g1_credits) metaParts.push('AI Credits');
      if (acc.use_for_tts) metaParts.push('TTS');
      if (acc.last_verified_at) metaParts.push(`Check: ${acc.last_verified_at}`);

      const statsText = `Chạy: ${acc.runs_count || 0} · Video xong: ${acc.videos_completed || 0} · Quota: ${acc.quota_hits || 0}`;

      return `
        <article class="account-card ${isActive ? 'active' : ''} ${isDisabled ? 'disabled-acc' : ''}">
          <div class="account-card-head">
            <div class="account-title-row">
              <span class="account-priority-idx">#${idx + 1}</span>
              <strong>${escapeHtml(acc.name)}</strong>
              ${activePill}
              ${typePill}
              ${tierBadge}
              <span class="pill ${stCls}">${stLabel}</span>
              ${cdPill}
            </div>
            <div class="account-meta">${escapeHtml(metaParts.join(' · ') || 'Cấu hình mặc định')}</div>
            <div class="account-stats-row">${escapeHtml(statsText)}</div>
            ${acc.note ? `<div class="queue-note">${escapeHtml(acc.note)}</div>` : ''}
            ${acc.last_error ? `<div class="queue-error">Lỗi: ${escapeHtml(acc.last_error)}</div>` : ''}
          </div>
          <div class="account-card-actions">
            ${!isActive ? `<button class="btn btn-amber btn-xs" data-acc-act="select" data-id="${escapeHtml(acc.id)}" type="button">Chọn chạy</button>` : ''}
            ${acc.auth_type === 'oauth' ? `<button class="btn btn-subtle btn-xs" data-acc-act="login" data-id="${escapeHtml(acc.id)}" type="button">Đăng nhập lại</button>` : ''}
            <button class="btn btn-subtle btn-xs" data-acc-act="verify" data-id="${escapeHtml(acc.id)}" type="button">Kiểm tra</button>
            ${acc.status === 'quota_exhausted' ? `<button class="btn btn-subtle btn-xs" data-acc-act="reset" data-id="${escapeHtml(acc.id)}" type="button">Reset quota</button>` : ''}
            <button class="btn btn-ghost btn-xs" data-acc-act="toggle" data-id="${escapeHtml(acc.id)}" type="button">${isDisabled ? 'Bật' : 'Tắt'}</button>
            <button class="btn btn-ghost btn-xs" data-acc-act="up" data-id="${escapeHtml(acc.id)}" title="Tăng ưu tiên">↑</button>
            <button class="btn btn-ghost btn-xs" data-acc-act="down" data-id="${escapeHtml(acc.id)}" title="Giảm ưu tiên">↓</button>
            <button class="btn btn-ghost btn-xs" data-acc-act="edit" data-id="${escapeHtml(acc.id)}" type="button">Sửa</button>
            ${list.length > 1 ? `<button class="btn btn-ghost btn-xs danger-text" data-acc-act="delete" data-id="${escapeHtml(acc.id)}" type="button">Xóa</button>` : ''}
          </div>
        </article>
      `;
    })
    .join('');

  wrap.querySelectorAll('[data-acc-act]').forEach((btn) => {
    btn.addEventListener('click', () => handleAccountAction(btn.dataset.accAct, btn.dataset.id, btn));
  });
}

async function handleSelectAccount(accountId) {
  try {
    const res = await apiPost('/api/accounts/select', { id: accountId });
    state.accounts = res.accounts;
    renderStudioAccountStrip();
    renderAccountsList();
    renderWorkspace();
    showToast(res.message, res.needs_login ? 'warn' : 'ok');
  } catch (err) {
    showToast(err.message, 'err');
  }
}

async function handleLaunchAccountLogin(accountId) {
  try {
    const res = await apiPost('/api/accounts/launch-login', { id: accountId });
    state.accounts = res.accounts;
    renderStudioAccountStrip();
    renderAccountsList();
    renderWorkspace();
    showToast(res.message, 'info');
  } catch (err) {
    showToast(err.message, 'err');
  }
}

async function handleVerifyAccount(accountId, btnEl = null) {
  const prevText = btnEl ? btnEl.textContent : '';
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = 'Đang kiểm tra...';
  }
  try {
    const res = await apiPost('/api/accounts/verify', { id: accountId });
    state.accounts = res.accounts;
    if (res.models && res.models.length) {
      state.catalog.agent_models = res.models;
      renderSettings();
      renderAccountFormModelOptions($('selectAccModel')?.value || '');
    }
    renderStudioAccountStrip();
    renderAccountsList();
    renderWorkspace();
    showToast(res.message || 'Kết nối tài khoản thành công!', 'ok');
  } catch (err) {
    showToast(err.message, 'err');
  } finally {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = prevText;
    }
  }
}

async function handleAccountAction(act, accId, btnEl) {
  const acc = (state.accounts?.accounts || []).find((a) => a.id === accId);
  if (act === 'select') {
    await handleSelectAccount(accId);
  } else if (act === 'login') {
    await handleLaunchAccountLogin(accId);
  } else if (act === 'verify') {
    await handleVerifyAccount(accId, btnEl);
  } else if (act === 'edit') {
    startEditAccount(acc);
  } else if (act === 'up' || act === 'down') {
    try {
      const res = await apiPost('/api/accounts/move', { id: accId, direction: act });
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
    } catch (err) {
      showToast(err.message, 'err');
    }
  } else if (act === 'toggle') {
    try {
      const res = await apiPost('/api/accounts/toggle', { id: accId });
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
      showToast(res.message, 'info');
    } catch (err) {
      showToast(err.message, 'err');
    }
  } else if (act === 'reset') {
    try {
      const res = await apiPost('/api/accounts/reset-status', { id: accId });
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
      showToast(res.message, 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    }
  } else if (act === 'delete') {
    if (!confirm(`Xóa tài khoản "${acc?.name || accId}" khỏi danh sách?`)) return;
    try {
      const res = await apiPost('/api/accounts/delete', { id: accId });
      state.accounts = res.accounts;
      if (state.editingAccountId === accId) resetAccountForm();
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
      showToast(res.message || 'Đã xóa tài khoản', 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    }
  }
}

/* -------------------------------------------------------------------------
   Live Console & Log Filtering
------------------------------------------------------------------------- */
function appendLogs(newLogs) {
  if (!newLogs || !newLogs.length) return;
  const out = $('consoleOutput');
  const empty = out.querySelector('.log-empty');
  if (empty) empty.remove();

  const frag = document.createDocumentFragment();
  for (const item of newLogs) {
    const row = document.createElement('div');
    row.className = `log-row log-${item.level || 'info'}`;
    row.innerHTML = `<span class="log-time">${escapeHtml(item.time)}</span><span class="log-lvl">${escapeHtml(
      (item.level || 'info').toUpperCase()
    )}</span><span class="log-msg">${escapeHtml(item.message)}</span>`;
    frag.appendChild(row);
  }
  out.appendChild(frag);
  while (out.children.length > 500) {
    out.removeChild(out.firstChild);
  }
  if ($('chkAutoScroll').checked) {
    out.scrollTop = out.scrollHeight;
  }
}

function setLogFilter(filter) {
  state.logFilter = filter;
  const out = $('consoleOutput');
  out.classList.remove('filter-warn', 'filter-agent');
  if (filter === 'warn') out.classList.add('filter-warn');
  if (filter === 'agent') out.classList.add('filter-agent');
  document.querySelectorAll('.chip-btn[data-log-filter]').forEach((b) => {
    b.classList.toggle('active', b.dataset.logFilter === filter);
  });
}

/* -------------------------------------------------------------------------
   Settings View: API Key, Models, Voices, Style Instruction
------------------------------------------------------------------------- */
function renderSettings() {
  const cfg = state.config;
  $('inputApiKey').value = cfg.api_key || '';

  const ttsSel = $('selectTtsModel');
  ttsSel.innerHTML = (state.catalog.tts_models || [])
    .map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`)
    .join('');
  ttsSel.value = cfg.tts_model || 'gemini-3.8-flash-tts';
  updateTtsModelNote();
  $('inputCustomTtsModel').value = cfg.custom_tts_model || '';

  const agySel = $('selectAgentModel');
  agySel.innerHTML = (state.catalog.agent_models || [])
    .map((m) => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`)
    .join('');
  if (cfg.agent_model && [...agySel.options].some((o) => o.value === cfg.agent_model)) {
    agySel.value = cfg.agent_model;
  }
  $('inputAgyExe').value = cfg.agy_exe || '';

  $('textareaStyle').value = cfg.style_instruction || state.catalog.default_style_instruction || '';
  updateStyleCounter();

  const vmode = cfg.voice_mode || 'prebuilt';
  setVoiceModeUI(vmode);
  $('inputDirectVoiceName').value = cfg.voice_name || 'Enzo';
  $('selectedVoiceBadge').textContent = cfg.voice_name || 'Enzo';
  $('inputCustomVoiceId').value = cfg.custom_voice_id || '';
  renderVoiceGrid();

  if (!$('textareaTestSample').value.trim()) {
    $('textareaTestSample').value = state.catalog.default_voice_test_text || '';
  }

  const durMode = (cfg.duration_mode || 'auto').toLowerCase() === 'fixed' ? 'fixed' : 'auto';
  $('selectDurationMode').value = durMode;
  $('inputMinDuration').value = String(cfg.min_duration_min || 10);
  $('inputMaxDuration').value = String(Math.min(25, cfg.max_duration_min || 25));
  $('inputTargetDuration').value = String(Math.min(25, cfg.target_duration_min || 15));
  updateDurationModeUI();
  $('inputOutputDir').value = cfg.output_dir || state.workspace?.output_dir || '';
  $('inputChunkWords').value = String(cfg.chunk_max_words || 720);
  $('inputChunkPause').value = String(cfg.chunk_pause_sec ?? 0.45);
  $('inputCooldown').value = String(cfg.cooldown_seconds || 90);
  $('inputMinFreeGb').value = String(cfg.min_free_gb || 10);
  $('chkKeepAwakeSettings').checked = cfg.keep_awake !== false;
  $('chkMirrorVoice').checked = Boolean(cfg.mirror_voice_to_content_root);
  $('chkCleanSegments').checked = Boolean(cfg.clean_temp_segments);
  $('chkAutoUploadDrive').checked = cfg.auto_upload_drive !== false;
  $('inputDriveFolderName').value = cfg.drive_folder_name || 'Kila_Videos';
  $('inputDriveFolderId').value = cfg.drive_folder_id || '';
  $('selectDrivePublicRole').value = cfg.drive_public_role || 'writer';
  setSettingsDirty(false);
}

function updateTtsModelNote() {
  const id = $('selectTtsModel').value;
  const found = (state.catalog.tts_models || []).find((m) => m.id === id);
  $('ttsModelNote').textContent = found ? found.note : '';
}

function updateDurationModeUI() {
  const mode = $('selectDurationMode').value === 'fixed' ? 'fixed' : 'auto';
  const hint = $('targetDurationHint');
  const tgtInput = $('inputTargetDuration');
  if (hint) {
    hint.textContent =
      mode === 'auto'
        ? 'Ở chế độ Linh hoạt, AI tự chọn độ dài hay nhất trong khung Min–Max (tối đa 25p).'
        : 'Video sẽ bám sát số phút mục tiêu này (khóa trần cứng ≤ 25 phút).';
  }
  if (tgtInput) {
    tgtInput.style.opacity = mode === 'auto' ? '0.78' : '1';
  }
}

function updateStyleCounter() {
  $('styleCharCount').textContent = `${($('textareaStyle').value || '').length} ký tự`;
}

function setVoiceModeUI(mode) {
  state.config.voice_mode = mode;
  $('tabVoicePrebuilt').classList.toggle('active', mode === 'prebuilt');
  $('tabVoiceCustom').classList.toggle('active', mode === 'custom');
  $('voicePrebuiltBox').classList.toggle('hidden', mode !== 'prebuilt');
  $('voiceCustomBox').classList.toggle('hidden', mode !== 'custom');
}

function renderVoiceGrid() {
  const selected = (state.config.voice_name || 'Enzo').trim();
  const q = (state.voiceSearch || '').trim().toLowerCase();
  const gender = state.voiceFilterGender;
  const list = (state.catalog.voices || []).filter((v) => {
    if (gender !== 'all' && v.gender !== gender) return false;
    if (q && !v.id.toLowerCase().includes(q) && !v.tone.toLowerCase().includes(q)) return false;
    return true;
  });

  $('voiceGrid').innerHTML = list
    .map(
      (v) => `
      <button type="button" class="voice-card ${v.id.toLowerCase() === selected.toLowerCase() ? 'selected' : ''}" data-voice="${escapeHtml(v.id)}">
        <div class="voice-card-top">
          <strong>${escapeHtml(v.id)}</strong>
          <div class="voice-tags">
            ${v.recommended ? '<span class="vtag vtag-rec">Hợp KÌ LẠ</span>' : ''}
            <span class="vtag">${escapeHtml(v.gender)}</span>
          </div>
        </div>
        <div class="voice-tone">${escapeHtml(v.tone)}</div>
      </button>
    `
    )
    .join('');

  $('voiceGrid').querySelectorAll('.voice-card').forEach((card) => {
    card.addEventListener('click', () => {
      state.config.voice_name = card.dataset.voice;
      $('inputDirectVoiceName').value = card.dataset.voice;
      $('selectedVoiceBadge').textContent = card.dataset.voice;
      setSettingsDirty(true);
      renderVoiceGrid();
      renderWorkspace();
    });
  });
}

function collectSettingsForm() {
  const typedVoice = ($('inputDirectVoiceName').value || '').trim();
  const durMode = $('selectDurationMode').value === 'fixed' ? 'fixed' : 'auto';
  const maxDur = Math.min(25, Math.max(10, parseInt($('inputMaxDuration').value || '25', 10) || 25));
  const minDur = Math.min(maxDur, Math.max(5, parseInt($('inputMinDuration').value || '10', 10) || 10));
  const tgtDur = Math.min(maxDur, Math.max(minDur, parseInt($('inputTargetDuration').value || '15', 10) || 15));
  return {
    api_key: $('inputApiKey').value.trim(),
    tts_model: $('selectTtsModel').value,
    custom_tts_model: $('inputCustomTtsModel').value.trim(),
    agent_model: $('selectAgentModel').value,
    agy_exe: $('inputAgyExe').value.trim(),
    voice_mode: state.config.voice_mode || 'prebuilt',
    voice_name: typedVoice || state.config.voice_name || 'Enzo',
    custom_voice_id: $('inputCustomVoiceId').value.trim(),
    style_instruction: $('textareaStyle').value.trim(),
    output_dir: $('inputOutputDir').value.trim(),
    duration_mode: durMode,
    min_duration_min: minDur,
    max_duration_min: maxDur,
    target_duration_min: tgtDur,
    chunk_max_words: Math.max(250, parseInt($('inputChunkWords').value || '720', 10)),
    chunk_pause_sec: Math.max(0, parseFloat($('inputChunkPause').value || '0.45')),
    cooldown_seconds: Math.max(5, parseInt($('inputCooldown').value || '90', 10)),
    min_free_gb: Math.max(2, parseFloat($('inputMinFreeGb').value || '10')),
    keep_awake: $('chkKeepAwakeSettings').checked,
    mirror_voice_to_content_root: $('chkMirrorVoice').checked,
    clean_temp_segments: $('chkCleanSegments').checked,
    auto_upload_drive: $('chkAutoUploadDrive').checked,
    drive_folder_name: ($('inputDriveFolderName').value || 'Kila_Videos').trim(),
    drive_folder_id: ($('inputDriveFolderId').value || '').trim(),
    drive_public_role: $('selectDrivePublicRole').value || 'writer',
  };
}

/* -------------------------------------------------------------------------
   Queue & Ledger View
------------------------------------------------------------------------- */
function renderQueue() {
  const items = state.queue || [];
  const pending = items.filter((i) => i.status === 'pending').length;
  const done = items.filter((i) => i.status === 'done').length;
  $('queueStatsText').textContent = `${items.length} tổng · ${pending} chờ · ${done} xong`;

  const filt = state.queueFilter || 'all';
  const filtered = items
    .map((it, idx) => ({ it, idx }))
    .filter(({ it }) => filt === 'all' || it.status === filt);

  if (!items.length) {
    $('queueList').innerHTML =
      '<div class="empty-state">Chưa có chủ đề nào trong hàng đợi. Hãy thêm chủ đề ở trên để chạy Chế độ 1.</div>';
    return;
  }

  if (!filtered.length) {
    $('queueList').innerHTML = '<div class="empty-state">Không có mục nào khớp bộ lọc trạng thái này.</div>';
    return;
  }

  const badgeMap = {
    pending: ['Chờ chạy', 'pill-muted'],
    running: ['Đang làm', 'pill-info'],
    done: ['Hoàn tất', 'pill-ok'],
    failed: ['Gặp lỗi', 'pill-err'],
  };

  $('queueList').innerHTML = filtered
    .map(({ it, idx }) => {
      const [label, cls] = badgeMap[it.status] || ['Chờ', 'pill-muted'];
      return `
        <div class="queue-item">
          <div class="queue-item-main">
            <div class="queue-title-row">
              <span class="queue-idx">#${idx + 1}</span>
              <strong>${escapeHtml(it.title)}</strong>
              <span class="pill ${cls}">${label}</span>
            </div>
            ${it.note ? `<div class="queue-note">${escapeHtml(it.note)}</div>` : ''}
            ${it.error ? `<div class="queue-error">${escapeHtml(it.error)}</div>` : ''}
            ${it.folder ? `<div class="queue-folder" title="${escapeHtml(it.folder)}">${escapeHtml(it.folder)}</div>` : ''}
          </div>
          <div class="queue-item-actions">
            ${it.status === 'failed' || it.status === 'done' || (it.status === 'running' && state.pipeline.status === 'idle') ? `<button class="btn btn-subtle btn-xs" data-qact="reset" data-id="${it.id}">Chạy lại</button>` : ''}
            ${it.folder ? `<button class="btn btn-subtle btn-xs" data-qact="open" data-folder="${escapeHtml(it.folder)}">Mở</button>` : ''}
            <button class="btn btn-ghost btn-xs" data-qact="up" data-id="${it.id}" title="Đẩy lên">↑</button>
            <button class="btn btn-ghost btn-xs" data-qact="down" data-id="${it.id}" title="Đẩy xuống">↓</button>
            <button class="btn btn-ghost btn-xs danger-text" data-qact="del" data-id="${it.id}">Xóa</button>
          </div>
        </div>
      `;
    })
    .join('');

  $('queueList').querySelectorAll('[data-qact]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const act = btn.dataset.qact;
      const id = btn.dataset.id;
      try {
        if (act === 'del') {
          const r = await apiPost('/api/queue/delete', { id });
          state.queue = r.queue;
        } else if (act === 'up' || act === 'down') {
          const r = await apiPost('/api/queue/move', { id, direction: act });
          state.queue = r.queue;
        } else if (act === 'reset') {
          const r = await apiPost('/api/queue/reset', { id });
          state.queue = r.queue;
        } else if (act === 'open') {
          await apiPost('/api/open-folder', { path: btn.dataset.folder });
          return;
        }
        renderQueue();
        renderModeControls();
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  });
}

async function refreshLedger() {
  try {
    const res = await apiGet('/api/ledger');
    state.ledger = res.items || [];
    renderLedger();
  } catch (_) {}
}

function renderLedger() {
  const items = state.ledger || [];
  if (!items.length) {
    $('ledgerList').innerHTML =
      '<div class="empty-state">Chưa ghi nhận tập nào qua sổ cái tự động. (Hệ thống vẫn tự quét thư mục videos/ để tránh trùng.)</div>';
    return;
  }
  const q = (state.ledgerSearch || '').trim().toLowerCase();
  const filtered = q
    ? items.filter((it) => `${it.title} ${it.folder_name} ${it.pillar}`.toLowerCase().includes(q))
    : items;

  if (!filtered.length) {
    $('ledgerList').innerHTML = '<div class="empty-state">Không có mục nào khớp từ khóa tìm kiếm.</div>';
    return;
  }

  $('ledgerList').innerHTML = filtered
    .map(
      (it) => `
      <div class="ledger-item">
        <div>
          <strong>${escapeHtml(it.title)}</strong>
          <div class="panel-sub">${escapeHtml(it.folder_name)} · ${escapeHtml(it.completed_at || '')}</div>
        </div>
        ${it.pillar ? `<span class="pill pill-muted">${escapeHtml(it.pillar)}</span>` : ''}
      </div>
    `
    )
    .join('');
}

/* -------------------------------------------------------------------------
   Exported Video Library View
------------------------------------------------------------------------- */
async function refreshLibrary() {
  try {
    const res = await apiGet('/api/library');
    state.library = res.items || [];
    renderLibrary();
    renderWorkspace();
  } catch (_) {}
}

function renderLibrary() {
  const items = state.library || [];
  const outDir = state.config?.output_dir || state.workspace?.output_dir || 'Documents/Kila_Video';
  if (!items.length) {
    $('libraryGrid').innerHTML =
      `<div class="empty-state">Chưa tìm thấy tập phim nào trong ${escapeHtml(outDir)} hoặc videos/ cũ.</div>`;
    return;
  }

  const q = (state.librarySearch || '').trim().toLowerCase();
  const filt = state.libraryFilter || 'all';
  const filtered = items
    .map((ep, idx) => ({ ep, idx }))
    .filter(({ ep }) => {
      if (filt === 'complete' && !ep.complete) return false;
      if (filt === 'incomplete' && ep.complete) return false;
      if (q && !`${ep.title} ${ep.folder_name} ${ep.pillar || ''}`.toLowerCase().includes(q)) return false;
      return true;
    });

  if (!filtered.length) {
    $('libraryGrid').innerHTML = '<div class="empty-state">Không có video nào khớp bộ lọc tìm kiếm.</div>';
    return;
  }

  $('libraryGrid').innerHTML = filtered
    .map(({ ep, idx }) => {
      const thumbUrl = ep.thumbnail
        ? `/api/library/media?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.thumbnail)}`
        : '';
      const statusPill = ep.complete
        ? '<span class="pill pill-ok">Hoàn tất</span>'
        : '<span class="pill pill-amber">Đang dở</span>';
      return `
        <article class="ep-card">
          <div class="ep-thumb-wrap">
            ${
              thumbUrl
                ? `<img src="${thumbUrl}" alt="${escapeHtml(ep.title)}" loading="lazy" />`
                : `<div class="ep-thumb-placeholder">Chưa có Thumbnail</div>`
            }
            <div class="ep-thumb-overlay">
              ${statusPill}
              ${ep.mp4_size_mb ? `<span class="pill pill-dark">${ep.mp4_size_mb} MB</span>` : ''}
            </div>
          </div>
          <div class="ep-body">
            <h3 title="${escapeHtml(ep.title)}">${escapeHtml(ep.title)}</h3>
            <div class="ep-meta" title="${escapeHtml(ep.folder_name)}">${escapeHtml(ep.folder_name)} · ${escapeHtml(ep.modified_at)}</div>
            <div class="ep-files-pills">
              <span class="ftag ${ep.script_file ? 'on' : ''}">Kịch bản</span>
              <span class="ftag ${ep.voice ? 'on' : ''}">Voice</span>
              <span class="ftag ${ep.mp4 ? 'on' : ''}">MP4</span>
              <span class="ftag ${ep.thumbnail ? 'on' : ''}">Thumb</span>
              <span class="ftag ${ep.caption_file ? 'on' : ''}">Caption</span>
            </div>
            <div class="ep-actions">
              <button class="btn btn-amber btn-xs" data-ep-open="${idx}" type="button">Xem & Phát</button>
              <button class="btn btn-subtle btn-xs" data-ep-folder="${escapeHtml(ep.folder_path)}" type="button">Mở thư mục</button>
              ${
                !ep.complete
                  ? `<button class="btn btn-ghost btn-xs" data-ep-resume="${escapeHtml(ep.folder_path)}" type="button">Chạy tiếp</button>`
                  : ''
              }
            </div>
          </div>
        </article>
      `;
    })
    .join('');

  $('libraryGrid').querySelectorAll('[data-ep-open]').forEach((btn) => {
    btn.addEventListener('click', () => openEpisodeModal(state.library[parseInt(btn.dataset.epOpen, 10)]));
  });
  $('libraryGrid').querySelectorAll('[data-ep-folder]').forEach((btn) => {
    btn.addEventListener('click', () => apiPost('/api/open-folder', { path: btn.dataset.epFolder }));
  });
  $('libraryGrid').querySelectorAll('[data-ep-resume]').forEach((btn) => {
    btn.addEventListener('click', async () => {
      try {
        await apiPost('/api/pipeline/start', { resume_folder: btn.dataset.epResume });
        showToast('Đã khởi chạy tiếp từ checkpoint!', 'ok');
        switchView('studio');
        pollState();
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  });
}

function closeEpisodeModal() {
  $('episodeModal').classList.add('hidden');
  $('modalMediaCol').innerHTML = '';
}

async function openEpisodeModal(ep) {
  if (!ep) return;
  $('modalTitle').textContent = ep.title;
  $('modalPath').textContent = ep.folder_path;

  const mediaParts = [];
  if (ep.mp4) {
    const mp4Url = `/api/library/media?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.mp4)}`;
    mediaParts.push(`
      <div class="modal-block">
        <div class="modal-block-title">Video 1080p (${ep.mp4_size_mb} MB)</div>
        <video controls class="modal-video" src="${mp4Url}"></video>
      </div>
    `);
  }
  if (ep.thumbnail) {
    const tUrl = `/api/library/media?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.thumbnail)}`;
    mediaParts.push(`
      <div class="modal-block">
        <div class="modal-block-title">Thumbnail Gemini</div>
        <img class="modal-thumb" src="${tUrl}" alt="Thumbnail" />
      </div>
    `);
  }
  if (ep.voice) {
    const vUrl = `/api/library/media?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.voice)}`;
    mediaParts.push(`
      <div class="modal-block">
        <div class="modal-block-title">File Voice (${escapeHtml(ep.voice)})</div>
        <audio controls class="audio-player" src="${vUrl}"></audio>
      </div>
    `);
  }
  $('modalMediaCol').innerHTML = mediaParts.join('') || '<div class="empty-state">Chưa có tệp media nào.</div>';

  $('modalInfoCol').innerHTML = '<div class="empty-state">Đang tải Caption & Kịch bản...</div>';
  $('episodeModal').classList.remove('hidden');

  const infoParts = [];
  let loadedCaptionText = '';
  if (ep.caption_file) {
    try {
      const cap = await apiGet(
        `/api/library/text?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.caption_file)}`
      );
      loadedCaptionText = cap.text || '';
      infoParts.push(`
        <div class="modal-block">
          <div class="modal-block-head">
            <div class="modal-block-title">Tiêu đề & Caption (${escapeHtml(ep.caption_file)})</div>
            <button id="btnCopyCaption" class="btn btn-amber btn-xs" type="button">Sao chép Caption</button>
          </div>
          <pre class="modal-pre">${escapeHtml(loadedCaptionText)}</pre>
        </div>
      `);
    } catch (_) {}
  }
  if (ep.script_file) {
    try {
      const scr = await apiGet(
        `/api/library/text?folder=${encodeURIComponent(ep.folder_name)}&file=${encodeURIComponent(ep.script_file)}`
      );
      infoParts.push(`
        <div class="modal-block">
          <div class="modal-block-title">Kịch bản Google AI Studio (${escapeHtml(ep.script_file)})</div>
          <pre class="modal-pre">${escapeHtml(scr.text)}</pre>
        </div>
      `);
    } catch (_) {}
  }
  $('modalInfoCol').innerHTML = infoParts.join('') || '<div class="empty-state">Chưa có file Caption hoặc Kịch bản.</div>';

  const copyCapBtn = $('btnCopyCaption');
  if (copyCapBtn) {
    copyCapBtn.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(loadedCaptionText);
        showToast('Đã sao chép toàn bộ Caption!', 'ok');
      } catch (_) {
        showToast('Không thể sao chép tự động — hãy bôi đen thủ công.', 'warn');
      }
    });
  }
}

/* -------------------------------------------------------------------------
   Polling Loop
------------------------------------------------------------------------- */
let pollHandle = null;
async function pollState() {
  try {
    const res = await apiGet(`/api/state?since=${state.lastLogSeq}`);
    state.pipeline = res.pipeline;
    state.workspace = res.workspace;
    state.queue = res.queue || [];
    if (res.accounts) {
      state.accounts = res.accounts;
    }
    if (res.pipeline.logs && res.pipeline.logs.length) {
      appendLogs(res.pipeline.logs);
    }
    state.lastLogSeq = res.pipeline.latest_seq || state.lastLogSeq;
    renderPipeline();
    renderWorkspace();
    renderModeControls();
    renderStudioAccountStrip();
    if ($('view-queue').classList.contains('active')) {
      renderQueue();
    }
    if ($('view-accounts').classList.contains('active')) {
      renderAccountsList();
    }
  } catch (_) {}
}

/* -------------------------------------------------------------------------
   Event Wiring & Bootstrap
------------------------------------------------------------------------- */
function wireEvents() {
  // Navigation
  document.querySelectorAll('.nav-item').forEach((btn) => {
    btn.addEventListener('click', () => switchView(btn.dataset.view));
  });
  document.querySelectorAll('[data-jump]').forEach((btn) => {
    btn.addEventListener('click', () => switchView(btn.dataset.jump));
  });

  // Settings Sub-Tabs & Dirty Tracking
  document.querySelectorAll('.subtab-btn[data-settings-tab]').forEach((btn) => {
    btn.addEventListener('click', () => switchSettingsTab(btn.dataset.settingsTab));
  });
  $('view-settings').addEventListener('input', (e) => {
    if (e.target.closest('#textareaTestSample, #voiceSearchInput')) return;
    setSettingsDirty(true);
  });
  $('view-settings').addEventListener('change', (e) => {
    if (e.target.closest('#textareaTestSample, #voiceSearchInput')) return;
    setSettingsDirty(true);
  });

  // Workspace Badge Toggle Health Details
  $('wsBadge').addEventListener('click', () => {
    state.wsHealthExpanded = !state.wsHealthExpanded;
    renderWorkspace();
  });

  // Folder Picker & Open Explorer
  $('btnPickFolder').addEventListener('click', async () => {
    $('btnPickFolder').disabled = true;
    $('btnPickFolder').textContent = 'Đang mở...';
    try {
      const res = await apiPost('/api/pick-folder');
      if (res.ok) {
        state.config = res.config;
        state.workspace = res.workspace;
        state.library = res.library || [];
        renderWorkspace();
        renderLibrary();
        $('brandLogo').src = `/brand/watermark.png?t=${Date.now()}`;
        showToast(`Đã chọn thư mục nguồn: ${res.content_dir}`, 'ok');
      }
    } catch (err) {
      showToast(err.message, 'err');
    } finally {
      $('btnPickFolder').disabled = false;
      $('btnPickFolder').textContent = 'Đổi thư mục';
    }
  });

  $('btnOpenWorkspace').addEventListener('click', () => {
    apiPost('/api/open-folder', { path: state.config.content_dir });
  });
  $('btnOpenVideosRoot').addEventListener('click', () => {
    const outDir = state.config.output_dir || state.workspace?.output_dir || `${state.config.content_dir}\\videos`;
    apiPost('/api/open-folder', { path: outDir });
  });
  $('btnPickOutputDir').addEventListener('click', async () => {
    $('btnPickOutputDir').disabled = true;
    $('btnPickOutputDir').textContent = 'Đang mở...';
    try {
      const res = await apiPost('/api/pick-output-folder');
      if (res.ok) {
        state.config = res.config;
        state.workspace = res.workspace;
        state.library = res.library || [];
        renderWorkspace();
        renderSettings();
        renderLibrary();
        showToast(`Đã chọn thư mục xuất video: ${res.output_dir}`, 'ok');
      }
    } catch (err) {
      showToast(err.message, 'err');
    } finally {
      $('btnPickOutputDir').disabled = false;
      $('btnPickOutputDir').textContent = 'Chọn thư mục';
    }
  });
  $('btnOpenOutputDir').addEventListener('click', () => {
    const outDir = $('inputOutputDir').value.trim() || state.config.output_dir || state.workspace?.output_dir || '';
    if (outDir) apiPost('/api/open-folder', { path: outDir });
  });
  $('btnOpenCurrentEp').addEventListener('click', () => {
    if (state.pipeline.current_folder) {
      apiPost('/api/open-folder', { path: state.pipeline.current_folder });
    }
  });

  // Mode Selection
  ['cardMode1', 'cardMode2'].forEach((id) => {
    $(id).addEventListener('click', () => {
      const chosen = $(id).dataset.mode;
      if (state.config.mode !== chosen) {
        saveQuickConfig({ mode: chosen });
      }
    });
  });

  // Mode 1 Quick Add (+ Enter key support)
  const submitQuickTopic = async () => {
    const title = $('quickTopicTitle').value.trim();
    const note = $('quickTopicNote').value.trim();
    if (!title) return showToast('Vui lòng nhập tên chủ đề trước.', 'warn');
    try {
      const res = await apiPost('/api/queue/add', { title, note });
      state.queue = res.queue;
      $('quickTopicTitle').value = '';
      $('quickTopicNote').value = '';
      if (state.config.mode !== 'queue') await saveQuickConfig({ mode: 'queue' });
      renderModeControls();
      renderQueue();
      showToast(`Đã thêm "${title}" vào hàng đợi`, 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    }
  };
  $('btnQuickAddTopic').addEventListener('click', submitQuickTopic);
  ['quickTopicTitle', 'quickTopicNote'].forEach((id) => {
    $(id).addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        submitQuickTopic();
      }
    });
  });

  // Mode 2 Limit Toggle, Presets & Stepper
  $('chkMode2Limit').addEventListener('change', () => {
    saveQuickConfig({ mode: 'auto_niche', mode2_limit_enabled: $('chkMode2Limit').checked });
  });
  document.querySelectorAll('.preset-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      const n = parseInt(btn.dataset.limit, 10);
      saveQuickConfig({ mode: 'auto_niche', mode2_limit_enabled: true, mode2_max_videos: n });
    });
  });
  $('btnLimitMinus').addEventListener('click', () => {
    const n = Math.max(1, parseInt($('inputMode2Limit').value || '1', 10) - 1);
    saveQuickConfig({ mode: 'auto_niche', mode2_limit_enabled: true, mode2_max_videos: n });
  });
  $('btnLimitPlus').addEventListener('click', () => {
    const n = Math.min(500, parseInt($('inputMode2Limit').value || '1', 10) + 1);
    saveQuickConfig({ mode: 'auto_niche', mode2_limit_enabled: true, mode2_max_videos: n });
  });
  $('inputMode2Limit').addEventListener('change', () => {
    const n = Math.max(1, Math.min(500, parseInt($('inputMode2Limit').value || '1', 10)));
    saveQuickConfig({ mode: 'auto_niche', mode2_limit_enabled: true, mode2_max_videos: n });
  });
  $('inputMode2Hint').addEventListener('change', () => {
    saveQuickConfig({ mode2_niche_hint: $('inputMode2Hint').value.trim() });
  });

  // Topbar Keep-Awake
  $('chkKeepAwakeTop').addEventListener('change', () => {
    const val = $('chkKeepAwakeTop').checked;
    $('chkKeepAwakeSettings').checked = val;
    saveQuickConfig({ keep_awake: val });
  });

  // Transport Actions
  $('btnStart').addEventListener('click', async () => {
    try {
      const payload = {
        mode: state.config.mode,
        mode2_limit_enabled: $('chkMode2Limit').checked,
        mode2_max_videos: Math.max(1, parseInt($('inputMode2Limit').value || '3', 10)),
        mode2_niche_hint: $('inputMode2Hint').value.trim(),
        keep_awake: $('chkKeepAwakeTop').checked,
        account_id: $('studioAccountSelect').value || state.accounts?.active_account_id || '',
      };
      const res = await apiPost('/api/pipeline/start', payload);
      showToast(res.message || 'Đã bắt đầu chạy!', 'ok');
      pollState();
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnPause').addEventListener('click', async () => {
    try {
      const res = await apiPost('/api/pipeline/pause');
      showToast(res.message, 'warn');
      pollState();
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnResume').addEventListener('click', async () => {
    try {
      const res = await apiPost('/api/pipeline/resume');
      showToast(res.message, 'ok');
      pollState();
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnQuotaResume').addEventListener('click', async () => {
    try {
      const res = await apiPost('/api/pipeline/resume');
      showToast(res.message, 'ok');
      pollState();
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnQuotaManageAccounts').addEventListener('click', () => switchView('accounts'));

  // Console Filters, Copy, Expand, Clear
  document.querySelectorAll('.chip-btn[data-log-filter]').forEach((btn) => {
    btn.addEventListener('click', () => setLogFilter(btn.dataset.logFilter));
  });
  $('btnToggleConsoleSize').addEventListener('click', () => {
    const out = $('consoleOutput');
    const expanded = out.classList.toggle('expanded');
    $('btnToggleConsoleSize').textContent = expanded ? 'Thu gọn' : 'Mở rộng';
  });
  $('btnCopyLogs').addEventListener('click', async () => {
    const rows = [...$('consoleOutput').querySelectorAll('.log-row')];
    if (!rows.length) return showToast('Chưa có nhật ký để sao chép.', 'warn');
    const txt = rows.map((r) => r.textContent.trim()).join('\n');
    try {
      await navigator.clipboard.writeText(txt);
      showToast(`Đã sao chép ${rows.length} dòng nhật ký`, 'ok');
    } catch (_) {
      showToast('Không thể sao chép nhật ký.', 'err');
    }
  });
  $('btnClearLogs').addEventListener('click', async () => {
    await apiPost('/api/logs/clear');
    $('consoleOutput').innerHTML = '<div class="log-empty">Đã xóa nhật ký màn hình.</div>';
  });

  // Studio Account Strip & Accounts View
  $('studioAccountSelect').addEventListener('change', (e) => {
    handleSelectAccount(e.target.value);
  });
  $('btnStudioLaunchLogin').addEventListener('click', () => {
    const active = getActiveAccountObj();
    if (active) handleLaunchAccountLogin(active.id);
  });
  $('btnStudioVerifyAccount').addEventListener('click', () => {
    const active = getActiveAccountObj();
    if (active) handleVerifyAccount(active.id, $('btnStudioVerifyAccount'));
  });
  $('btnRefreshAccounts').addEventListener('click', async () => {
    try {
      state.accounts = await apiGet('/api/accounts');
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
      showToast('Đã làm mới danh sách tài khoản', 'info');
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('chkAutoFailover').addEventListener('change', async () => {
    try {
      const res = await apiPost('/api/accounts/settings', {
        auto_failover_accounts: $('chkAutoFailover').checked,
      });
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
      showToast(
        $('chkAutoFailover').checked
          ? 'Đã bật tự động chuyển tài khoản dự phòng khi hết quota'
          : 'Đã tắt tự động chuyển tài khoản dự phòng',
        'info'
      );
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnVerifyAllAccounts').addEventListener('click', async () => {
    const btn = $('btnVerifyAllAccounts');
    btn.disabled = true;
    btn.textContent = 'Đang kiểm tra...';
    try {
      const res = await apiPost('/api/accounts/verify-all');
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
      showToast(res.message || 'Đã kiểm tra xong toàn bộ tài khoản', res.verified_fail > 0 ? 'warn' : 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Kiểm tra tất cả';
    }
  });
  $('btnResetAllQuota').addEventListener('click', async () => {
    try {
      const res = await apiPost('/api/accounts/reset-status', {});
      state.accounts = res.accounts;
      renderStudioAccountStrip();
      renderAccountsList();
      showToast(res.message, res.reset_count > 0 ? 'ok' : 'info');
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('inputAccountSearch').addEventListener('input', (e) => {
    state.accountSearch = e.target.value;
    renderAccountsList();
  });
  document.querySelectorAll('.chip-btn[data-afilt]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.accountFilter = btn.dataset.afilt;
      document.querySelectorAll('.chip-btn[data-afilt]').forEach((b) => b.classList.toggle('active', b === btn));
      renderAccountsList();
    });
  });
  $('tabAccFormSingle').addEventListener('click', () => switchAccountFormTab('single'));
  $('tabAccFormBulk').addEventListener('click', () => switchAccountFormTab('bulk'));
  $('btnBulkImportKeys').addEventListener('click', async () => {
    const text = $('textareaBulkApiKeys').value.trim();
    if (!text) return showToast('Vui lòng dán ít nhất 1 Gemini API Key.', 'warn');
    const btn = $('btnBulkImportKeys');
    btn.disabled = true;
    try {
      const res = await apiPost('/api/accounts/import-keys', {
        text,
        use_for_tts: $('chkBulkUseForTts').checked,
        preferred_model: $('selectAccModel').value,
      });
      state.accounts = res.accounts;
      $('textareaBulkApiKeys').value = '';
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
      showToast(res.message, 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    } finally {
      btn.disabled = false;
    }
  });
  $('tabAccOauth').addEventListener('click', () => setAccountFormAuthType('oauth'));
  $('tabAccApiKey').addEventListener('click', () => setAccountFormAuthType('gemini_api'));
  if ($('tabAccAdc')) $('tabAccAdc').addEventListener('click', () => setAccountFormAuthType('adc'));

  if ($('selectRotationStrategy')) {
    $('selectRotationStrategy').addEventListener('change', async () => {
      try {
        const res = await apiPost('/api/accounts/settings', {
          rotation_strategy: $('selectRotationStrategy').value,
        });
        state.accounts = res.accounts;
        showToast('Đã cập nhật chiến lược xoay vòng tài khoản.', 'ok');
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  }
  if ($('inputQuotaCooldownMin')) {
    $('inputQuotaCooldownMin').addEventListener('change', async () => {
      try {
        const res = await apiPost('/api/accounts/settings', {
          quota_cooldown_minutes: parseInt($('inputQuotaCooldownMin').value || '30', 10),
        });
        state.accounts = res.accounts;
        showToast('Đã lưu thời gian tự phục hồi quota.', 'ok');
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  }
  if ($('btnPickBestAccount')) {
    $('btnPickBestAccount').addEventListener('click', async () => {
      try {
        const res = await apiPost('/api/accounts/pick-best', {});
        state.accounts = res.accounts;
        renderStudioAccountStrip();
        renderAccountsList();
        renderWorkspace();
        showToast(res.message, 'ok');
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  }
  if ($('btnExportAccounts')) {
    $('btnExportAccounts').addEventListener('click', async () => {
      try {
        const payload = await apiGet('/api/accounts/export');
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `kila_accounts_${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
        showToast('Đã xuất hồ sơ tài khoản ra file JSON.', 'ok');
      } catch (err) {
        showToast(err.message, 'err');
      }
    });
  }
  if ($('btnImportAccounts') && $('inputImportAccountsFile')) {
    $('btnImportAccounts').addEventListener('click', () => $('inputImportAccountsFile').click());
    $('inputImportAccountsFile').addEventListener('change', async (e) => {
      const file = e.target.files?.[0];
      e.target.value = '';
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        const res = await apiPost('/api/accounts/import', parsed);
        state.accounts = res.accounts;
        renderStudioAccountStrip();
        renderAccountsList();
        renderWorkspace();
        showToast(res.message, 'ok');
      } catch (err) {
        showToast(err.message || 'Không đọc được file JSON.', 'err');
      }
    });
  }
  $('btnToggleAccKey').addEventListener('click', () => {
    const inp = $('inputAccApiKey');
    const hidden = inp.type === 'password';
    inp.type = hidden ? 'text' : 'password';
    $('btnToggleAccKey').textContent = hidden ? 'Ẩn' : 'Hiện';
  });
  $('btnCancelEditAccount').addEventListener('click', resetAccountForm);
  $('btnSaveAccount').addEventListener('click', async () => {
    const name = $('inputAccName').value.trim();
    if (!name) return showToast('Vui lòng nhập tên gợi nhớ cho tài khoản.', 'warn');
    const payload = {
      name,
      auth_type: state.accountFormAuthType,
      tier: $('selectAccTier')?.value || 'free',
      email_hint: $('inputAccEmailHint').value.trim(),
      preferred_model: $('selectAccModel').value,
      note: $('inputAccNote').value.trim(),
      use_g1_credits: $('chkAccUseG1Credits').checked,
      use_for_tts: $('chkAccUseForTts').checked,
      gemini_api_key: $('inputAccApiKey').value.trim(),
      adc_credentials_path: $('inputAccAdcPath')?.value.trim() || '',
      adc_quota_project: $('inputAccAdcProject')?.value.trim() || '',
      adc_location: $('inputAccAdcLocation')?.value.trim() || 'global',
    };
    try {
      if (state.editingAccountId) {
        const res = await apiPost('/api/accounts/update', { id: state.editingAccountId, ...payload });
        state.accounts = res.accounts;
        resetAccountForm();
        showToast(res.message || 'Đã cập nhật tài khoản', 'ok');
      } else {
        if (payload.auth_type === 'gemini_api' && !payload.gemini_api_key) {
          return showToast('Vui lòng nhập Gemini API Key.', 'warn');
        }
        if (payload.auth_type === 'adc' && !payload.adc_credentials_path && !payload.adc_quota_project) {
          return showToast('Vui lòng nhập file Credentials JSON hoặc Project ID cho Cloud ADC.', 'warn');
        }
        const launchLogin = payload.auth_type === 'oauth' && $('chkAccLaunchLogin').checked;
        const res = await apiPost('/api/accounts/add', {
          ...payload,
          select_now: launchLogin || payload.auth_type === 'gemini_api' || payload.auth_type === 'adc',
          launch_login: launchLogin,
        });
        state.accounts = res.accounts;
        resetAccountForm();
        showToast(res.message || 'Đã thêm tài khoản', res.login_launched ? 'info' : 'ok');
      }
      renderStudioAccountStrip();
      renderAccountsList();
      renderWorkspace();
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  $('btnStopGraceful').addEventListener('click', async () => {
    const res = await apiPost('/api/pipeline/stop-graceful');
    showToast(res.message, 'warn');
    pollState();
  });
  $('btnStopNow').addEventListener('click', async () => {
    if (!confirm('Dừng khẩn cấp tiến trình hiện tại? Các bước đã hoàn tất trước đó vẫn được lưu checkpoint.')) return;
    const res = await apiPost('/api/pipeline/stop-now');
    showToast(res.message, 'warn');
    pollState();
  });

  // Settings View
  $('btnToggleKey').addEventListener('click', () => {
    const inp = $('inputApiKey');
    const hidden = inp.type === 'password';
    inp.type = hidden ? 'text' : 'password';
    $('btnToggleKey').textContent = hidden ? 'Ẩn' : 'Hiện';
  });

  $('btnTestApi').addEventListener('click', async () => {
    const key = $('inputApiKey').value.trim();
    const fb = $('apiTestResult');
    fb.className = 'inline-feedback';
    fb.textContent = 'Đang kiểm tra kết nối tới Google Gemini API...';
    try {
      const res = await apiPost('/api/test-api', { api_key: key });
      fb.className = `inline-feedback ${res.ok ? 'ok' : 'err'}`;
      const modelsHint = res.tts_models?.length ? ` · TTS khả dụng: ${res.tts_models.join(', ')}` : '';
      fb.textContent = `${res.message}${modelsHint}`;
    } catch (err) {
      fb.className = 'inline-feedback err';
      fb.textContent = err.message;
    }
  });

  $('selectTtsModel').addEventListener('change', updateTtsModelNote);
  $('selectDurationMode').addEventListener('change', updateDurationModeUI);
  $('textareaStyle').addEventListener('input', updateStyleCounter);
  $('btnResetStyle').addEventListener('click', () => {
    $('textareaStyle').value = state.catalog.default_style_instruction || '';
    updateStyleCounter();
    setSettingsDirty(true);
    showToast('Đã khôi phục Style Instruction mặc định của KÌ LẠ', 'info');
  });

  $('tabVoicePrebuilt').addEventListener('click', () => {
    setVoiceModeUI('prebuilt');
    setSettingsDirty(true);
  });
  $('tabVoiceCustom').addEventListener('click', () => {
    setVoiceModeUI('custom');
    setSettingsDirty(true);
  });
  $('inputDirectVoiceName').addEventListener('input', (e) => {
    const val = e.target.value.trim();
    state.config.voice_name = val || 'Enzo';
    $('selectedVoiceBadge').textContent = state.config.voice_name;
    renderVoiceGrid();
    renderWorkspace();
  });
  $('voiceSearchInput').addEventListener('input', (e) => {
    state.voiceSearch = e.target.value;
    renderVoiceGrid();
  });
  document.querySelectorAll('.chip-btn[data-gender]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.voiceFilterGender = btn.dataset.gender;
      document.querySelectorAll('.chip-btn[data-gender]').forEach((b) => b.classList.toggle('active', b === btn));
      renderVoiceGrid();
    });
  });

  $('btnTestVoice').addEventListener('click', async () => {
    const btn = $('btnTestVoice');
    const st = $('voiceTestStatus');
    const player = $('audioPreviewPlayer');
    const payload = {
      ...collectSettingsForm(),
      sample_text: $('textareaTestSample').value.trim(),
    };
    if (!payload.api_key) {
      showToast('Hãy dán Gemini API Key trước khi nghe thử giọng.', 'warn');
      return;
    }
    btn.disabled = true;
    btn.textContent = 'Đang tạo...';
    st.textContent = 'Đang gọi Gemini TTS API...';
    st.className = 'inline-feedback-sm';
    try {
      const res = await apiPost('/api/test-voice', payload);
      player.src = `${res.url}?t=${Date.now()}`;
      player.classList.remove('hidden');
      player.play().catch(() => {});
      st.textContent = `Xong (${res.duration_sec}s · ${res.model} · ${res.voice})`;
      st.className = 'inline-feedback-sm ok';
    } catch (err) {
      st.textContent = err.message;
      st.className = 'inline-feedback-sm err';
    } finally {
      btn.disabled = false;
      btn.textContent = 'Tạo & nghe thử giọng';
    }
  });

  $('btnSaveSettings').addEventListener('click', async () => {
    const updates = collectSettingsForm();
    const ok = await saveQuickConfig(updates, false);
    if (ok) renderSettings();
  });

  // Queue Batch Add + Queue/Ledger Filters
  $('btnAddBatchTopics').addEventListener('click', async () => {
    const lines = ($('textareaBatchTopics').value || '')
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);
    const note = $('inputBatchNote').value.trim();
    if (!lines.length) return showToast('Vui lòng nhập ít nhất 1 chủ đề.', 'warn');
    try {
      const res = await apiPost('/api/queue/add', {
        items: lines.map((t) => ({ title: t, note })),
      });
      state.queue = res.queue;
      $('textareaBatchTopics').value = '';
      $('inputBatchNote').value = '';
      renderQueue();
      renderModeControls();
      showToast(`Đã thêm ${lines.length} chủ đề vào hàng đợi!`, 'ok');
    } catch (err) {
      showToast(err.message, 'err');
    }
  });
  document.querySelectorAll('.chip-btn[data-qfilt]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.queueFilter = btn.dataset.qfilt;
      document.querySelectorAll('.chip-btn[data-qfilt]').forEach((b) => b.classList.toggle('active', b === btn));
      renderQueue();
    });
  });
  $('inputLedgerSearch').addEventListener('input', (e) => {
    state.ledgerSearch = e.target.value;
    renderLedger();
  });

  // Library Search, Filter, Refresh & Modal close
  $('inputLibrarySearch').addEventListener('input', (e) => {
    state.librarySearch = e.target.value;
    renderLibrary();
  });
  document.querySelectorAll('.chip-btn[data-lfilt]').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.libraryFilter = btn.dataset.lfilt;
      document.querySelectorAll('.chip-btn[data-lfilt]').forEach((b) => b.classList.toggle('active', b === btn));
      renderLibrary();
    });
  });
  $('btnRefreshLibrary').addEventListener('click', refreshLibrary);
  $('btnCloseModal').addEventListener('click', closeEpisodeModal);
  $('episodeModal').addEventListener('click', (e) => {
    if (e.target === $('episodeModal')) closeEpisodeModal();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !$('episodeModal').classList.contains('hidden')) {
      closeEpisodeModal();
    }
  });
}

async function bootstrap() {
  try {
    const data = await apiGet('/api/bootstrap');
    state.config = data.config || {};
    state.workspace = data.workspace || {};
    state.catalog = data.catalog || state.catalog;
    state.queue = data.queue || [];
    state.ledger = data.ledger || [];
    state.library = data.library || [];
    state.accounts = data.accounts || state.accounts;
    state.pipeline = data.pipeline || state.pipeline;
    state.lastLogSeq = state.pipeline.latest_seq || 0;

    renderWorkspace();
    renderModeControls();
    renderStudioAccountStrip();
    resetAccountForm();
    switchAccountFormTab('single');
    switchSettingsTab('api');
    renderAccountsList();
    renderSettings();
    renderQueue();
    renderLedger();
    renderLibrary();
    renderPipeline();
    if (state.pipeline.logs?.length) {
      appendLogs(state.pipeline.logs);
    }

    wireEvents();
    pollHandle = setInterval(pollState, 2200);
  } catch (err) {
    showToast(`Không thể tải dữ liệu khởi tạo: ${err.message}`, 'err');
  }
}

document.addEventListener('DOMContentLoaded', bootstrap);
