/* ArxivDigest-Pro · Universal edition extra panels
 * Loaded after the main UI script. Adds four modules:
 *   学科画像 profile · 研究工坊 research · 平台导航 platforms · 账号与飞书 sync
 * Works for both desktop (window.ADP_EXTRA + MODULES) and mobile (window.ADP_EXTRA_MOBILE).
 */
(function () {
  'use strict';

  const MCTX = window.ADP_MOBILE_CTX || null;
  const IS_MOBILE = !!MCTX;
  const $ = (s, r) => (r || document).querySelector(s);
  const $$ = (s, r) => Array.from((r || document).querySelectorAll(s));
  const TOKEN_KEY = 'adp_account_token';
  const CLUSTER_COLORS = ['#38bdf8', '#a78bfa', '#34d399', '#fbbf24', '#fb7185', '#22d3ee', '#f472b6', '#84cc16'];
  const MODULE_META = {
    profile: { icon: '🧭', name: '学科画像', sub: '全学科 · 推荐流 · 学术演进地图' },
    research: { icon: '🛠️', name: '研究工坊', sub: '源码复现 · 保排版翻译 · 论文播客' },
    platforms: { icon: '🧰', name: '平台导航', sub: '中外学术数据库一站检索' },
    sync: { icon: '🔗', name: '账号与飞书', sub: '邮箱验证码登录 · 多维表格' }
  };

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function latex(t) {
    try {
      if (MCTX && typeof MCTX.renderLatex === 'function') return MCTX.renderLatex(t);
      if (typeof renderLatex === 'function') return renderLatex(t);
    } catch (e) { /* ignore */ }
    return esc(t).replace(/\n/g, '<br>');
  }
  function toastMsg(msg, ms) {
    try {
      if (MCTX && typeof MCTX.toast === 'function') return MCTX.toast(msg, ms || 2600);
      if (typeof toast === 'function') return toast(msg, ms || 2600);
    } catch (e) { /* ignore */ }
    console.log('[adp]', msg);
  }
  function token() { try { return localStorage.getItem(TOKEN_KEY) || ''; } catch (e) { return ''; } }
  function setToken(v) {
    try { v ? localStorage.setItem(TOKEN_KEY, v) : localStorage.removeItem(TOKEN_KEY); } catch (e) { /* ignore */ }
  }
  async function req(path, opts) {
    opts = opts || {};
    const headers = {};
    if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
    const tk = token();
    if (tk) headers['X-ADP-Token'] = tk;
    const r = await fetch(path, {
      method: opts.method || 'GET',
      headers: headers,
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
      cache: 'no-store'
    });
    const ct = r.headers.get('content-type') || '';
    let data = null;
    try { data = ct.indexOf('json') >= 0 ? await r.json() : await r.text(); } catch (e) { data = null; }
    if (!r.ok) {
      const detail = data && typeof data === 'object' ? (data.detail || data.message || JSON.stringify(data)) : String(data || '');
      throw new Error(detail || ('HTTP ' + r.status));
    }
    return data;
  }

  function injectCss() {
    if (document.getElementById('adpExtraCss')) return;
    const st = document.createElement('style');
    st.id = 'adpExtraCss';
    st.textContent = `
      .adp-x-card{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);border-radius:16px;padding:14px;margin-bottom:12px}
      .adp-x-card.tight{padding:11px 12px}
      .adp-x-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
      .adp-x-btn{padding:7px 12px;border-radius:10px;border:1px solid rgba(255,255,255,.22);background:#2563eb;color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;text-decoration:none;display:inline-block;line-height:1.2}
      .adp-x-btn.ghost{background:rgba(255,255,255,.13)}
      .adp-x-btn.green{background:#059669}.adp-x-btn.red{background:#dc2626}.adp-x-btn.amber{background:#d97706}.adp-x-btn.violet{background:#7c3aed}
      .adp-x-btn:disabled{opacity:.55;cursor:not-allowed}
      .adp-x-btn.sm{padding:5px 9px;font-size:11.5px;border-radius:9px}
      .adp-x-input{width:100%;padding:9px 11px;border-radius:10px;background:rgba(15,23,42,.65);border:1px solid rgba(255,255,255,.2);color:#fff;font-size:13px;font-family:inherit;box-sizing:border-box}
      .adp-x-input:focus{outline:none;border-color:#38bdf8}
      textarea.adp-x-input{min-height:76px;resize:vertical;line-height:1.5}
      .adp-x-muted{font-size:12.5px;color:rgba(203,213,225,.82);line-height:1.6}
      .adp-x-h{font-size:13px;font-weight:700;color:#e2e8f0;margin:0 0 6px}
      .adp-x-badge{display:inline-block;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;background:rgba(16,185,129,.25);color:#6ee7b7;border:1px solid rgba(16,185,129,.42);margin:0 4px 4px 0}
      .adp-x-badge.blue{background:rgba(56,189,248,.24);color:#7dd3fc;border-color:rgba(56,189,248,.45)}
      .adp-x-badge.amber{background:rgba(245,158,11,.22);color:#fcd34d;border-color:rgba(245,158,11,.45)}
      .adp-x-badge.red{background:rgba(239,68,68,.22);color:#fca5a5;border-color:rgba(239,68,68,.45)}
      .adp-x-badge.violet{background:rgba(139,92,246,.24);color:#c4b5fd;border-color:rgba(139,92,246,.45)}
      .adp-x-chip{display:inline-block;padding:5px 10px;margin:3px 4px 3px 0;border-radius:999px;font-size:12px;background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.2);color:#e2e8f0;cursor:pointer;user-select:none}
      .adp-x-chip.on{background:rgba(56,189,248,.3);border-color:#38bdf8;color:#fff}
      .adp-x-tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px}
      .adp-x-tab{padding:7px 12px;border-radius:999px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);color:#cbd5e1;font-size:12.5px;cursor:pointer}
      .adp-x-tab.on{background:rgba(56,189,248,.28);border-color:#38bdf8;color:#fff}
      .adp-x-pre{white-space:pre-wrap;word-break:break-word;font-size:11.5px;line-height:1.5;background:rgba(2,6,23,.65);border:1px solid rgba(255,255,255,.14);border-radius:10px;padding:10px;max-height:240px;overflow:auto;color:#cbd5e1;font-family:ui-monospace,Menlo,Consolas,monospace}
      .adp-x-bar{height:6px;border-radius:999px;background:rgba(255,255,255,.12);overflow:hidden;margin-top:4px}
      .adp-x-bar>i{display:block;height:100%;background:linear-gradient(90deg,#38bdf8,#a78bfa)}
      .adp-x-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:10px}
      .adp-x-mini{background:rgba(15,23,42,.45);border:1px solid rgba(255,255,255,.12);border-radius:12px;padding:10px}
      .adp-x-mapwrap{position:relative}
      .adp-x-map{width:100%;height:280px;display:block;border-radius:12px;background:radial-gradient(circle at 50% 45%,rgba(56,189,248,.10),rgba(2,6,23,.55) 70%);border:1px solid rgba(255,255,255,.12)}
      .adp-x-tip{position:absolute;pointer-events:none;padding:4px 8px;border-radius:8px;background:rgba(2,6,23,.92);border:1px solid rgba(56,189,248,.5);color:#e2e8f0;font-size:11.5px;max-width:240px;display:none;z-index:5}
      .adp-x-kv{display:flex;justify-content:space-between;gap:10px;font-size:12.5px;padding:3px 0;border-bottom:1px dashed rgba(255,255,255,.08)}
      .adp-x-kv b{color:#93c5fd;font-weight:600}
      .adp-x-audio{width:100%;margin-top:8px}
      .adp-x-sep{height:1px;background:rgba(255,255,255,.12);margin:10px 0}
      .adp-x-avatar{width:56px;height:56px;border-radius:16px;object-fit:cover;border:1px solid rgba(255,255,255,.3);background:rgba(255,255,255,.1);display:flex;align-items:center;justify-content:center;font-size:28px}
      .adp-x-pill{font-size:11px;padding:1px 7px;border-radius:999px;background:rgba(255,255,255,.12);color:#cbd5e1}
    `;
    document.head.appendChild(st);
  }

  function fmtDur(sec) {
    sec = Math.round(sec || 0);
    if (!sec) return '—';
    const m = Math.floor(sec / 60), s = sec % 60;
    return m + ':' + String(s).padStart(2, '0');
  }
  function spinnerHtml(text) {
    return '<div class="adp-x-card"><div class="adp-x-muted">⏳ ' + esc(text) + '</div></div>';
  }

  /* ================================================================= 学科画像 */
  async function coreProfile(body, head) {
    injectCss();
    head(MODULE_META.profile.icon, MODULE_META.profile.name, MODULE_META.profile.sub);
    body.innerHTML = spinnerHtml('正在加载全学科目录与个人画像…');
    let disc, prof, streams, mapData = null;
    try {
      const res = await Promise.all([
        req('/api/disciplines'), req('/api/profile'), req('/api/rec/streams')
      ]);
      disc = res[0]; prof = res[1]; streams = res[2];
    } catch (e) {
      body.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">加载失败：' + esc(e.message) + '</div></div>';
      return;
    }
    const P = prof.profile || {};
    const sel = {
      fields: new Set(P.fields || []),
      majors: new Set(P.majors || []),
      subs: new Set(P.subfields || [])
    };
    const allMajors = {};
    (disc.fields || []).forEach(f => { allMajors[f.field] = Object.keys(f.majors || {}); });

    body.innerHTML = `
      <div class="adp-x-card">
        <div class="adp-x-h">🌐 全学科通用版</div>
        <div class="adp-x-muted">覆盖 <b>${disc.total_fields}</b> 个门类 · <b>${disc.total_majors}</b> 个一级学科 · <b>${disc.total_subfields}</b> 个二级方向。先选专业，再用一句话描述你要追的方向，系统会把它翻译成 arXiv 分类 + 检索关键词。</div>
        <div class="adp-x-row" style="margin-top:10px">
          <span class="adp-x-badge">AI / 数学 / 文史 / 医学 全部通用</span>
          <span class="adp-x-badge blue">推荐流按课题隔离</span>
          <span class="adp-x-badge violet">学术地图显示阅读盲区</span>
        </div>
      </div>

      <div class="adp-x-card">
        <div class="adp-x-h">① 选择专业（可多选）</div>
        <div class="adp-x-muted" id="pfSummary">${esc(prof.summary || '尚未设置专业画像')}</div>
        <div style="margin-top:10px"><select class="adp-x-input" id="pfFieldSel">
          <option value="">＋ 添加一个门类（可重复选择多个门类）</option>
          ${(disc.fields || []).map(f => `<option value="${esc(f.field)}">${esc(f.field)} · ${f.major_count} 个一级学科</option>`).join('')}
        </select></div>
        <div style="margin-top:8px" id="pfFieldChips"></div>
        <div class="adp-x-sep"></div>
        <div class="adp-x-h">② 选择一级学科</div>
        <div id="pfMajorChips" class="adp-x-muted">先选择门类后出现学科</div>
        <div class="adp-x-sep"></div>
        <div class="adp-x-h">③ 选择二级方向（可多选，也可留空）</div>
        <div id="pfSubChips" class="adp-x-muted">选择一级学科后出现方向</div>
        <div style="margin-top:10px"><textarea class="adp-x-input" id="pfNl" placeholder="用自然语言描述你要追的具体方向，例如：关注多模态大模型在医学影像分割中的小样本泛化与可解释性，偏方法创新，不看纯工程拼接。">${esc(P.nl || '')}</textarea></div>
        <div class="adp-x-row" style="margin-top:10px">
          <button class="adp-x-btn green" id="pfSaveApply">💾 保存并设为默认订阅</button>
          <button class="adp-x-btn ghost" id="pfSave">仅保存画像</button>
        </div>
        <div class="adp-x-muted" id="pfSaveMsg" style="margin-top:8px;min-height:16px"></div>
      </div>

      <div class="adp-x-card">
        <div class="adp-x-h">④ 我的推荐流（每个课题一条，互不污染）</div>
        <div id="pfStreamList"></div>
        <div class="adp-x-sep"></div>
        <div class="adp-x-row">
          <input class="adp-x-input" id="pfStreamName" style="flex:1;min-width:160px" placeholder="新课题名称，如：小样本医学分割">
          <input class="adp-x-input" id="pfStreamNl" style="flex:2;min-width:200px" placeholder="该课题的关注点（可选）">
          <button class="adp-x-btn" id="pfStreamCreate">＋ 新建推荐流</button>
        </div>
      </div>

      <div class="adp-x-card">
        <div class="adp-x-h">⑤ 个人学术演进地图 <span class="adp-x-pill" id="pfMapStat">—</span></div>
        <div class="adp-x-muted">基于已抓取论文的 TF-IDF 向量 + 三维投影聚类。蓝色=已读/收藏，粉色环=点赞，灰点=尚未覆盖 → 这些就是你的知识盲区。</div>
        <div class="adp-x-mapwrap" style="margin-top:8px">
          <canvas class="adp-x-map" id="pfMapCanvas"></canvas>
          <div class="adp-x-tip" id="pfMapTip"></div>
        </div>
        <div id="pfGaps" style="margin-top:10px"></div>
      </div>

      <div class="adp-x-card">
        <div class="adp-x-h">⑥ 推荐预览（按当前推荐流打分）</div>
        <div id="pfTop" class="adp-x-muted">正在加分…</div>
      </div>
    `;

    function fieldChips() {
      const box = $('#pfFieldChips');
      box.innerHTML = Array.from(sel.fields).map(f =>
        `<span class="adp-x-chip on" data-dropfield="${esc(f)}">${esc(f)} ✕</span>`).join('') || '<span class="adp-x-muted">尚未选择门类</span>';
      $$('[data-dropfield]', box).forEach(c => c.addEventListener('click', () => {
        sel.fields.delete(c.dataset.dropfield);
        // 移除该门类下的一级学科
        (allMajors[c.dataset.dropfield] || []).forEach(m => sel.majors.delete(m));
        syncSubs(); fieldChips(); majorChips(); subChips();
      }));
    }
    function majorChips() {
      const box = $('#pfMajorChips');
      let majors = [];
      sel.fields.forEach(f => { majors = majors.concat(allMajors[f] || []); });
      if (!majors.length) { box.innerHTML = '<span class="adp-x-muted">先选择门类后出现学科</span>'; return; }
      box.innerHTML = majors.map(m => `<span class="adp-x-chip ${sel.majors.has(m) ? 'on' : ''}" data-major="${esc(m)}">${esc(m)}</span>`).join('');
      $$('[data-major]', box).forEach(c => c.addEventListener('click', () => {
        const m = c.dataset.major;
        if (sel.majors.has(m)) { sel.majors.delete(m); } else { sel.majors.add(m); }
        syncSubs(); majorChips(); subChips();
      }));
    }
    function syncSubs() {
      // 丢弃不再属于所选一级学科的方向
      const allowed = new Set();
      const all = {};
      (disc.fields || []).forEach(f => Object.assign(all, f.majors || {}));
      sel.majors.forEach(m => (all[m] || []).forEach(s => allowed.add(s)));
      Array.from(sel.subs).forEach(s => { if (!allowed.has(s)) sel.subs.delete(s); });
    }
    function subChips() {
      const box = $('#pfSubChips');
      const all = {};
      (disc.fields || []).forEach(f => Object.assign(all, f.majors || {}));
      let subs = [];
      sel.majors.forEach(m => { subs = subs.concat(all[m] || []); });
      subs = Array.from(new Set(subs));
      if (!subs.length) { box.innerHTML = '<span class="adp-x-muted">选择一级学科后出现方向</span>'; return; }
      box.innerHTML = subs.map(s => `<span class="adp-x-chip ${sel.subs.has(s) ? 'on' : ''}" data-sub="${esc(s)}">${esc(s)}</span>`).join('');
      $$('[data-sub]', box).forEach(c => c.addEventListener('click', () => {
        const s = c.dataset.sub;
        if (sel.subs.has(s)) sel.subs.delete(s); else sel.subs.add(s);
        subChips();
      }));
    }

    $('#pfFieldSel').addEventListener('change', e => {
      const f = e.target.value;
      if (f) sel.fields.add(f);
      e.target.value = '';
      fieldChips(); majorChips(); subChips();
    });

    fieldChips(); majorChips(); subChips();

    async function saveProfile(apply) {
      const btn = $('#pfSaveApply');
      const msg = $('#pfSaveMsg');
      if (btn) btn.disabled = true;
      msg.textContent = '正在保存…';
      try {
        const r = await req('/api/profile', {
          method: 'POST',
          body: {
            fields: Array.from(sel.fields), majors: Array.from(sel.majors),
            subfields: Array.from(sel.subs), nl: $('#pfNl').value, apply: !!apply
          }
        });
        $('#pfSummary').textContent = r.summary || '已保存';
        msg.innerHTML = '✅ 已保存' + (apply ? '，并已把 arXiv 分类与研究方向写入默认订阅（' + esc((r.arxiv_categories || []).join(', ')) + '）' : '');
        toastMsg(apply ? '画像已应用为默认订阅' : '画像已保存');
      } catch (e) {
        msg.textContent = '❌ ' + e.message;
      } finally {
        if (btn) btn.disabled = false;
      }
    }
    $('#pfSaveApply').addEventListener('click', () => saveProfile(true));
    $('#pfSave').addEventListener('click', () => saveProfile(false));

    // ---------------- streams ----------------
    let activeStream = streams.active || (streams.streams && streams.streams[0] && streams.streams[0].id) || '';
    let streamData = streams;
    function renderStreams() {
      const list = streamData.streams || [];
      const box = $('#pfStreamList');
      if (!list.length) { box.innerHTML = '<div class="adp-x-muted">还没有推荐流</div>'; return; }
      box.innerHTML = list.map(s => `
        <div class="adp-x-mini" style="margin-bottom:8px;${s.id === activeStream ? 'border-color:#38bdf8' : ''}">
          <div class="adp-x-row" style="justify-content:space-between">
            <div><b>${esc(s.name)}</b> ${s.id === activeStream ? '<span class="adp-x-badge">当前</span>' : ''}</div>
            <div class="adp-x-row">
              ${s.id === activeStream ? '' : `<button class="adp-x-btn sm" data-use="${esc(s.id)}">启用</button>`}
              ${list.length > 1 ? `<button class="adp-x-btn red sm" data-del="${esc(s.id)}">删除</button>` : ''}
            </div>
          </div>
          <div class="adp-x-muted" style="margin-top:4px">👍 ${s.liked || 0} · 👎 ${s.disliked || 0} · 已见 ${s.seen || 0}${s.nl ? ' · ' + esc(String(s.nl).slice(0, 60)) : ''}</div>
        </div>`).join('');
      $$('[data-use]', box).forEach(b => b.addEventListener('click', async () => {
        try { const r = await req('/api/rec/streams/' + encodeURIComponent(b.dataset.use) + '/select', { method: 'POST', body: {} }); streamData = r; activeStream = r.active || b.dataset.use; renderStreams(); loadTop(); toastMsg('已切换推荐流'); }
        catch (e) { toastMsg('切换失败：' + e.message); }
      }));
      $$('[data-del]', box).forEach(b => b.addEventListener('click', async () => {
        if (!confirm('删除这个推荐流？该流的点赞/点踩学习记录会一并清除。')) return;
        try { const r = await req('/api/rec/streams/' + encodeURIComponent(b.dataset.del), { method: 'DELETE' }); streamData = r; activeStream = r.active || ''; renderStreams(); loadTop(); toastMsg('已删除'); }
        catch (e) { toastMsg('删除失败：' + e.message); }
      }));
    }
    $('#pfStreamCreate').addEventListener('click', async () => {
      const name = ($('#pfStreamName').value || '').trim();
      if (!name) { toastMsg('请填写课题名称'); return; }
      const nl = ($('#pfStreamNl').value || '').trim();
      try {
        const r = await req('/api/rec/streams', { method: 'POST', body: { name: name, nl: nl, fields: Array.from(sel.fields), majors: Array.from(sel.majors), subfields: Array.from(sel.subs) } });
        streamData = r; activeStream = (r.stream && r.stream.id) || r.active || activeStream;
        $('#pfStreamName').value = ''; $('#pfStreamNl').value = '';
        renderStreams(); loadTop(); toastMsg('推荐流已创建并启用');
      } catch (e) { toastMsg('创建失败：' + e.message); }
    });
    renderStreams();

    // ---------------- academic map ----------------
    function drawMap() {
      const canvas = $('#pfMapCanvas');
      if (!canvas) return;
      const nodes = (mapData && mapData.nodes) || [];
      const dpr = window.devicePixelRatio || 1;
      const W = canvas.clientWidth || 560, H = canvas.clientHeight || 280;
      canvas.width = W * dpr; canvas.height = H * dpr;
      const c = canvas.getContext('2d');
      c.setTransform(dpr, 0, 0, dpr, 0, 0);
      c.clearRect(0, 0, W, H);
      // grid
      c.strokeStyle = 'rgba(148,163,184,.12)'; c.lineWidth = 1;
      for (let i = 1; i < 4; i++) { c.beginPath(); c.moveTo(W * i / 4, 0); c.lineTo(W * i / 4, H); c.stroke(); }
      for (let j = 1; j < 3; j++) { c.beginPath(); c.moveTo(0, H * j / 3); c.lineTo(W, H * j / 3); c.stroke(); }
      const pts = nodes.map(n => {
        const px = W / 2 + n.x * W * 0.42 + n.z * W * 0.10;
        const py = H / 2 - n.y * H * 0.40 + n.z * H * 0.05;
        return { n: n, x: px, y: py, r: 2.4 + (n.z + 1) * 2.2 };
      }).sort((a, b) => a.n.z - b.n.z);
      pts.forEach(p => {
        const col = CLUSTER_COLORS[Math.abs(p.n.cluster || 0) % CLUSTER_COLORS.length];
        c.beginPath(); c.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        c.fillStyle = p.n.read || p.n.liked ? col : 'rgba(148,163,184,.5)';
        c.globalAlpha = p.n.read || p.n.liked ? 0.95 : 0.55;
        c.fill(); c.globalAlpha = 1;
        if (p.n.liked) {
          c.beginPath(); c.arc(p.x, p.y, p.r + 2.4, 0, Math.PI * 2);
          c.strokeStyle = '#fb7185'; c.lineWidth = 1.4; c.stroke();
        }
      });
      // labels for top read nodes
      c.font = '10px ui-sans-serif,system-ui,sans-serif'; c.fillStyle = 'rgba(226,232,240,.72)';
      pts.filter(p => p.n.read || p.n.liked).slice(-10).forEach(p => {
        c.fillText(String(p.n.title || '').slice(0, 22), Math.min(W - 90, p.x + 5), Math.max(10, p.y - 5));
      });
      canvas._adpPts = pts;
      const tip = $('#pfMapTip');
      canvas.onmousemove = ev => {
        const rect = canvas.getBoundingClientRect();
        const mx = ev.clientX - rect.left, my = ev.clientY - rect.top;
        let best = null, bd = 100;
        (canvas._adpPts || []).forEach(p => {
          const d = (p.x - mx) * (p.x - mx) + (p.y - my) * (p.y - my);
          if (d < bd) { bd = d; best = p; }
        });
        if (best && bd < 64) {
          tip.style.display = 'block';
          tip.style.left = Math.min(rect.width - 200, mx + 10) + 'px';
          tip.style.top = Math.max(2, my - 28) + 'px';
          tip.textContent = best.n.title || best.n.id;
        } else { tip.style.display = 'none'; }
      };
      canvas.onmouseleave = () => { if (tip) tip.style.display = 'none'; };
    }
    async function loadMap() {
      $('#pfGaps').innerHTML = '<div class="adp-x-muted">正在把论文投影到三维空间并统计知识盲区…</div>';
      try { mapData = await req('/api/map?limit=300'); }
      catch (e) { $('#pfGaps').textContent = '地图加载失败：' + e.message; return; }
      const st = (mapData && mapData.stats) || {};
      $('#pfMapStat').textContent = `${st.papers || 0} 篇 · 已读 ${st.read || 0} · 点赞 ${st.liked || 0}`;
      const gaps = (mapData && mapData.gaps) || [];
      $('#pfGaps').innerHTML = gaps.length ? gaps.slice(0, 8).map(g => `
        <div style="margin-bottom:6px">
          <div class="adp-x-row" style="justify-content:space-between"><span>${esc(g.field)}</span><span class="adp-x-muted">已读 ${g.read}/${g.total} · 覆盖率 ${(g.coverage * 100).toFixed(0)}%</span></div>
          <div class="adp-x-bar"><i style="width:${Math.round(g.coverage * 100)}%"></i></div>
        </div>`).join('') : '<div class="adp-x-muted">暂无阅读记录，先去「抖音模式」点赞几篇论文，地图会随阅读自动生长。</div>';
      requestAnimationFrame(drawMap);
    }
    loadMap();
    window.addEventListener('resize', () => { if ($('#pfMapCanvas') && mapData) drawMap(); });

    // ---------------- top recommendations ----------------
    async function loadTop() {
      const box = $('#pfTop');
      if (!box) return;
      box.innerHTML = '正在按推荐流打分…';
      try {
        const r = await req('/api/rec/feed?page=0&page_size=12&stream_id=' + encodeURIComponent(activeStream || ''));
        const items = (r.items || []).slice(0, 8);
        if (!items.length) { box.innerHTML = '论文流为空，请确认网络或到设置里刷新论文流。'; return; }
        box.innerHTML = items.map(p => {
          const sc = p.rec_score != null ? p.rec_score : 0;
          const reasons = ((p.rec && p.rec.reasons) || []).slice(0, 3).map(x => `<span class="adp-x-badge blue">${esc(x.term)} ${x.weight > 0 ? '+' : ''}${x.weight}</span>`).join('');
          const url = p.main_page || p.pdf || '';
          return `<div class="adp-x-mini" style="margin-bottom:8px">
            <div style="font-size:13px;color:#e2e8f0;line-height:1.4">${latex(String(p.title || '').slice(0, 160))}</div>
            <div class="adp-x-row" style="margin-top:4px"><span class="adp-x-badge">score ${Number(sc).toFixed(2)}</span>${reasons}</div>
            ${url ? `<a class="adp-x-btn ghost sm" style="margin-top:6px" href="${esc(url)}" target="_blank" rel="noopener">打开论文 ↗</a>` : ''}
          </div>`;
        }).join('');
      } catch (e) { box.textContent = '推荐预览失败：' + e.message; }
    }
    loadTop();
  }

  /* ================================================================= 研究工坊 */
  async function coreResearch(body, head) {
    injectCss();
    head(MODULE_META.research.icon, MODULE_META.research.name, MODULE_META.research.sub);
    body.innerHTML = `
      <div class="adp-x-tabs" id="rsTabs">
        <button class="adp-x-tab on" data-rtab="repro">🧪 源码复现</button>
        <button class="adp-x-tab" data-rtab="trans">🌍 保排版翻译</button>
        <button class="adp-x-tab" data-rtab="pod">🎧 论文播客</button>
      </div>
      <div id="rsPane"></div>
    `;
    const pane = $('#rsPane');
    function pick(tab) {
      $$('#rsTabs .adp-x-tab').forEach(b => b.classList.toggle('on', b.dataset.rtab === tab));
      if (tab === 'repro') renderRepro();
      else if (tab === 'trans') renderTranslate();
      else renderPodcast();
    }
    $$('#rsTabs .adp-x-tab').forEach(b => b.addEventListener('click', () => pick(b.dataset.rtab)));

    // ------------------------------ 源码复现
    function renderRepro() {
      pane.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-h">🧬 静态代码解析 · 架构图（不靠大模型猜）</div>
          <div class="adp-x-muted">参考 DeepWiki / GitDiagram，但用 Python AST + 正则做真实解析：模块、依赖边、扇入扇出、循环依赖、热点文件都来自源码本身，杜绝幻觉。</div>
          <div class="adp-x-row" style="margin-top:10px">
            <input class="adp-x-input" id="rsRepo" style="flex:1;min-width:220px" placeholder="owner/repo 或 https://github.com/owner/repo">
            <button class="adp-x-btn" id="rsAnalyze">解析架构</button>
          </div>
        </div>
        <div id="rsRepoOut"></div>

        <div class="adp-x-card">
          <div class="adp-x-h">🤖 Paper2Code · 三智能体复现脚手架</div>
          <div class="adp-x-muted">不做「一次性生成整个仓库」：先规划步骤 → 分析接口/shape → 只生成核心模块与 pytest 单测，shape 断言优先，训练循环留待人工在环确认。</div>
          <div class="adp-x-row" style="margin-top:10px">
            <input class="adp-x-input" id="rsPaperId" style="flex:1;min-width:160px" placeholder="论文 ID（可选，填了会自动取标题/摘要）">
            <input class="adp-x-input" id="rsRepo2" style="flex:1;min-width:160px" placeholder="参考仓库 owner/repo（可选）">
          </div>
          <div style="margin-top:8px"><input class="adp-x-input" id="rsTitle" placeholder="论文标题（未填 ID 时手填）"></div>
          <div style="margin-top:8px"><textarea class="adp-x-input" id="rsAbstract" placeholder="论文摘要 / 方法要点（未填 ID 时手填）"></textarea></div>
          <div class="adp-x-row" style="margin-top:10px"><button class="adp-x-btn violet" id="rsScaffold">生成复现脚手架 ZIP</button></div>
        </div>
        <div id="rsScaffoldOut"></div>
      `;
      $('#rsAnalyze').addEventListener('click', async () => {
        const repo = ($('#rsRepo').value || '').trim();
        if (!repo) { toastMsg('请填写仓库地址'); return; }
        const out = $('#rsRepoOut');
        out.innerHTML = spinnerHtml('正在拉取仓库并做静态解析…');
        const btn = $('#rsAnalyze'); btn.disabled = true;
        try {
          const r = await req('/api/research/analyze', { method: 'POST', body: { repo: repo } });
          renderRepoAnalysis(out, r);
        } catch (e) {
          out.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">解析失败：' + esc(e.message) + '</div></div>';
        } finally { btn.disabled = false; }
      });
      $('#rsScaffold').addEventListener('click', async () => {
        const body = {
          paper_id: ($('#rsPaperId').value || '').trim(),
          repo: ($('#rsRepo2').value || '').trim(),
          title: ($('#rsTitle').value || '').trim(),
          abstract: ($('#rsAbstract').value || '').trim()
        };
        if (!body.paper_id && !body.title) { toastMsg('请填写论文 ID 或标题'); return; }
        const out = $('#rsScaffoldOut');
        out.innerHTML = spinnerHtml('三个智能体正在规划 → 分析接口 → 生成核心模块与单测…');
        const btn = $('#rsScaffold'); btn.disabled = true;
        try {
          const r = await req('/api/research/scaffold', { method: 'POST', body: body });
          const files = r.files || [];
          out.innerHTML = `
            <div class="adp-x-card">
              <div class="adp-x-h">${esc(r.title || '复现脚手架')} ${r.degraded ? '<span class="adp-x-badge amber">离线确定性骨架</span>' : '<span class="adp-x-badge">LLM 三智能体</span>'}</div>
              <div class="adp-x-muted">${esc((r.policy && r.policy.note) || '')}</div>
              <div class="adp-x-row" style="margin-top:8px">${(r.stages || []).map(s => `<span class="adp-x-badge ${s.ok ? '' : 'red'}">${esc(s.agent)} ${s.ok ? '✓' : '✗'}</span>`).join('')}</div>
              ${r.degraded_reason ? `<div class="adp-x-muted" style="margin-top:6px;color:#fcd34d">${esc(r.degraded_reason)}</div>` : ''}
              ${r.download ? `<div style="margin-top:10px"><a class="adp-x-btn green" href="${esc(r.download)}">⬇ 下载 ZIP（含 PLAN.json 与测试）</a></div>` : ''}
            </div>
            <div class="adp-x-card">
              <div class="adp-x-h">生成文件</div>
              ${files.map(f => `<div class="adp-x-kv"><b>${esc(f.path)}</b><span class="adp-x-muted">${esc(f.purpose || '')}</span></div>`).join('') || '<div class="adp-x-muted">无</div>'}
            </div>
            ${files.length ? `<div class="adp-x-card"><div class="adp-x-h">核心模块预览</div><pre class="adp-x-pre">${esc(files[0].code || '')}</pre></div>` : ''}
          `;
        } catch (e) {
          out.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">生成失败：' + esc(e.message) + '</div></div>';
        } finally { btn.disabled = false; }
      });
    }

    function renderRepoAnalysis(out, r) {
      const st = r.stats || {};
      const mods = r.modules || [];
      out.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-h">📦 ${esc(r.repo || '')} <span class="adp-x-pill">${esc(r.kind || '')}</span></div>
          <div class="adp-x-row">
            <span class="adp-x-badge blue">${st.files} 文件</span>
            <span class="adp-x-badge blue">${st.modules} 模块</span>
            <span class="adp-x-badge">${st.loc} LOC</span>
            <span class="adp-x-badge">${st.edges} 依赖边</span>
            <span class="adp-x-badge ${st.cycles ? 'red' : ''}">${st.cycles} 循环依赖</span>
          </div>
          <div class="adp-x-muted" style="margin-top:6px">入口：${esc((r.entrypoints || []).join(', ') || '未识别')} · 测试：${esc((r.tests || []).join(', ') || '无')} · 清单：${esc((r.manifests || []).join(', ') || '无')}</div>
        </div>
        <div class="adp-x-card">
          <div class="adp-x-h">🕸 模块依赖图（前 28 个模块）</div>
          <svg id="rsGraph" width="100%" height="260" style="background:rgba(2,6,23,.45);border-radius:12px;border:1px solid rgba(255,255,255,.12)"></svg>
          <details style="margin-top:8px"><summary class="adp-x-muted" style="cursor:pointer">查看 Mermaid 源码（可粘贴到 GitDiagram / mermaid.live）</summary><pre class="adp-x-pre" id="rsMermaid">${esc(r.graph_mermaid || '')}</pre><div class="adp-x-row" style="margin-top:6px"><button class="adp-x-btn ghost sm" id="rsCopyMermaid">复制 Mermaid</button></div></details>
        </div>
        <div class="adp-x-card">
          <div class="adp-x-h">🔥 热点模块（按扇入扇出排序）</div>
          ${(r.hotspots || []).slice(0, 8).map(h => `<div class="adp-x-kv"><b>${esc(h.module)}</b><span class="adp-x-muted">in ${h.fan_in} · out ${h.fan_out} · ${h.loc} LOC</span></div>`).join('') || '<div class="adp-x-muted">无</div>'}
        </div>
        ${(r.cycles || []).length ? `<div class="adp-x-card"><div class="adp-x-h">⚠️ 双向依赖</div>${r.cycles.map(c => `<div class="adp-x-muted">${esc(c[0])} ⇄ ${esc(c[1])}</div>`).join('')}</div>` : ''}
        <div class="adp-x-card">
          <div class="adp-x-h">📚 模块清单</div>
          <div class="adp-x-pre">${esc(mods.map(m => `${m.path}  (${m.loc} LOC, ↑${m.fan_in} ↓${m.fan_out})${m.doc ? '\n    ' + m.doc.slice(0, 90) : ''}`).join('\n'))}</div>
        </div>
        ${r.readme ? `<div class="adp-x-card"><div class="adp-x-h">README 片段</div><pre class="adp-x-pre">${esc(r.readme)}</pre></div>` : ''}
      `;
      drawModuleGraph(mods);
      const cp = $('#rsCopyMermaid');
      if (cp) cp.addEventListener('click', () => {
        navigator.clipboard && navigator.clipboard.writeText(r.graph_mermaid || '');
        toastMsg('Mermaid 源码已复制');
      });
    }

    function drawModuleGraph(mods) {
      const svg = $('#rsGraph');
      if (!svg || !mods.length) return;
      const W = svg.clientWidth || 600, H = 260;
      const cx = W / 2, cy = H / 2, R = Math.min(W, H) * 0.38;
      const pos = {};
      mods.forEach((m, i) => {
        const ang = (i / mods.length) * Math.PI * 2 - Math.PI / 2;
        pos[m.name] = [cx + Math.cos(ang) * R, cy + Math.sin(ang) * R];
      });
      const NS = 'http://www.w3.org/2000/svg';
      const frag = document.createDocumentFragment();
      mods.forEach(m => (m.imports || []).forEach(t => {
        if (!pos[t]) return;
        const a = pos[m.name], b = pos[t];
        const ln = document.createElementNS(NS, 'line');
        ln.setAttribute('x1', a[0]); ln.setAttribute('y1', a[1]);
        ln.setAttribute('x2', b[0]); ln.setAttribute('y2', b[1]);
        ln.setAttribute('stroke', 'rgba(56,189,248,.28)'); ln.setAttribute('stroke-width', '1');
        frag.appendChild(ln);
      }));
      mods.forEach(m => {
        const p = pos[m.name];
        const g = document.createElementNS(NS, 'g');
        const r = 4 + Math.min(10, Math.sqrt(m.loc || 1));
        const c = document.createElementNS(NS, 'circle');
        c.setAttribute('cx', p[0]); c.setAttribute('cy', p[1]); c.setAttribute('r', r);
        c.setAttribute('fill', m.fan_in > 1 ? '#a78bfa' : '#38bdf8');
        c.setAttribute('fill-opacity', '.85');
        g.appendChild(c);
        const t = document.createElementNS(NS, 'text');
        t.setAttribute('x', p[0] + r + 3); t.setAttribute('y', p[1] + 3);
        t.setAttribute('fill', 'rgba(226,232,240,.7)'); t.setAttribute('font-size', '8.5');
        t.textContent = String(m.name).split('.').pop().slice(0, 14);
        g.appendChild(t);
        frag.appendChild(g);
      });
      svg.appendChild(frag);
    }

    // ------------------------------ 保排版翻译
    function renderTranslate() {
      pane.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-h">🌍 魔法级「保排版」双语翻译</div>
          <div class="adp-x-muted">思路同 PDFMathTranslate-next：抽取每个文本块的原始坐标与字号 → LLM 逐块翻译 → 用内置 CJK 字体把译文写回同一矩形并按高度自适应缩放，版面、公式、图表位置都不动。</div>
          <div class="adp-x-row" style="margin-top:10px">
            <input class="adp-x-input" id="trPaper" style="flex:1;min-width:180px" placeholder="论文 ID（如 2401.12345）">
            <input class="adp-x-input" id="trUrl" style="flex:1;min-width:180px" placeholder="或直接填 PDF 链接">
          </div>
          <div class="adp-x-row" style="margin-top:8px">
            <select class="adp-x-input" id="trMode" style="flex:1;min-width:140px">
              <option value="overlay">译文覆盖（原版面替换）</option>
              <option value="bilingual">逐页双语（原页 + 译页）</option>
              <option value="notes">原文 + 译文附录</option>
            </select>
            <select class="adp-x-input" id="trLang" style="flex:1;min-width:120px">
              <option value="zh">译成中文</option>
              <option value="en">译成英文</option>
            </select>
            <input class="adp-x-input" id="trPages" type="number" min="1" max="60" value="18" style="width:110px" title="最多翻译前 N 页">
          </div>
          <div class="adp-x-row" style="margin-top:10px"><button class="adp-x-btn green" id="trRun">开始翻译</button></div>
          <div class="adp-x-muted" style="margin-top:8px">没有配置 API Key 时会生成带【离线草稿】标记的保排版 PDF，保证功能不报错；配置后可得到真实译文。</div>
        </div>
        <div id="trOut"></div>
        <div class="adp-x-card">
          <div class="adp-x-h">🧩 替代方案：ar5iv + 沉浸式翻译</div>
          <div class="adp-x-muted">遇到扫描版/复杂公式 PDF 时，翻译 HTML 往往比翻译 PDF 更稳。先取 ar5iv 镜像，再用浏览器的「沉浸式翻译」整页双语对照。</div>
          <div class="adp-x-row" style="margin-top:8px"><input class="adp-x-input" id="trAr5ivId" style="flex:1;min-width:180px" placeholder="论文 ID 或 arXiv 链接"><button class="adp-x-btn ghost" id="trAr5iv">生成 ar5iv 链接</button></div>
          <div id="trAr5ivOut" class="adp-x-muted" style="margin-top:8px"></div>
        </div>
      `;
      $('#trRun').addEventListener('click', async () => {
        const paper = ($('#trPaper').value || '').trim();
        const url = ($('#trUrl').value || '').trim();
        if (!paper && !url) { toastMsg('请填写论文 ID 或 PDF 链接'); return; }
        const out = $('#trOut');
        out.innerHTML = spinnerHtml('正在下载 PDF、逐块翻译并回写版面，长文可能需要 1–3 分钟…');
        const btn = $('#trRun'); btn.disabled = true;
        try {
          const r = await req('/api/translate/pdf', {
            method: 'POST',
            body: { paper_id: paper, url: url, mode: $('#trMode').value, lang: $('#trLang').value, max_pages: parseInt($('#trPages').value || '18', 10) }
          });
          out.innerHTML = `
            <div class="adp-x-card">
              <div class="adp-x-h">✅ 翻译完成 <span class="adp-x-badge ${r.engine === 'llm' ? '' : 'amber'}">${r.engine === 'llm' ? 'LLM 译文' : '离线草稿'}</span></div>
              <div class="adp-x-row">
                <span class="adp-x-badge blue">${r.pages} 页</span>
                <span class="adp-x-badge blue">${r.blocks} 文本块</span>
                <span class="adp-x-badge">${r.painted} 块已回写</span>
                <span class="adp-x-badge">${r.llm_calls} 次 LLM 调用</span>
              </div>
              <div class="adp-x-row" style="margin-top:10px">
                <a class="adp-x-btn green" href="${esc(r.view_url)}" target="_blank" rel="noopener">👀 在线预览</a>
                <a class="adp-x-btn" href="${esc(r.download_url)}">⬇ 下载 PDF</a>
                <a class="adp-x-btn ghost" href="${esc(r.source_url)}" target="_blank" rel="noopener">原文 PDF ↗</a>
              </div>
              ${r.ar5iv ? `<div class="adp-x-muted" style="margin-top:8px">HTML 双语镜像：<a href="${esc(r.ar5iv)}" target="_blank" rel="noopener" style="color:#7dd3fc">${esc(r.ar5iv)}</a></div>` : ''}
            </div>`;
          toastMsg('翻译完成');
        } catch (e) {
          out.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">翻译失败：' + esc(e.message) + '</div></div>';
        } finally { btn.disabled = false; }
      });
      $('#trAr5iv').addEventListener('click', async () => {
        const v = ($('#trAr5ivId').value || '').trim();
        if (!v) { toastMsg('请填写论文 ID 或链接'); return; }
        try {
          const r = await req('/api/translate/ar5iv?paper_id=' + encodeURIComponent(v));
          $('#trAr5ivOut').innerHTML = r.ar5iv ? `🔗 <a href="${esc(r.ar5iv)}" target="_blank" rel="noopener" style="color:#7dd3fc">${esc(r.ar5iv)}</a><br><span class="adp-x-muted">${esc(r.hint || '')}</span>` : '未能识别 arXiv 编号';
        } catch (e) { $('#trAr5ivOut').textContent = e.message; }
      });
    }

    // ------------------------------ 论文播客
    function renderPodcast() {
      pane.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-h">🎧 论文播客歌单</div>
          <div class="adp-x-muted">LLM 把论文改写成 3–5 分钟双人对谈脚本，再用 Edge-TTS 双声道合成 MP3（无需 API Key）。脚本严格基于论文标题/摘要/评审，不编造实验结果。</div>
          <div class="adp-x-row" style="margin-top:10px">
            <input class="adp-x-input" id="pdPaper" style="flex:1;min-width:180px" placeholder="论文 ID（优先）">
            <input class="adp-x-input" id="pdTitle" style="flex:1;min-width:180px" placeholder="或手填标题">
          </div>
          <div style="margin-top:8px"><textarea class="adp-x-input" id="pdSummary" placeholder="手填摘要（未填论文 ID 时使用）"></textarea></div>
          <div class="adp-x-row" style="margin-top:8px">
            <select class="adp-x-input" id="pdVoiceA" style="flex:1;min-width:130px">
              <option value="female">主持人 A · 晓晓（女）</option>
              <option value="male">主持人 A · 云希（男）</option>
            </select>
            <select class="adp-x-input" id="pdVoiceB" style="flex:1;min-width:130px">
              <option value="male">嘉宾 B · 云希（男）</option>
              <option value="male2">嘉宾 B · 云健（男）</option>
              <option value="female">嘉宾 B · 晓晓（女）</option>
            </select>
            <label class="adp-x-muted" style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="pdAudio" checked> 合成音频</label>
          </div>
          <div class="adp-x-row" style="margin-top:10px"><button class="adp-x-btn violet" id="pdGen">生成播客</button></div>
        </div>
        <div id="pdOut"></div>
        <div class="adp-x-card"><div class="adp-x-h">📻 我的播客歌单</div><div id="pdList" class="adp-x-muted">加载中…</div></div>
      `;
      $('#pdGen').addEventListener('click', async () => {
        const id = ($('#pdPaper').value || '').trim();
        const title = ($('#pdTitle').value || '').trim();
        const summary = ($('#pdSummary').value || '').trim();
        if (!id && !title) { toastMsg('请填写论文 ID 或标题'); return; }
        const out = $('#pdOut');
        out.innerHTML = spinnerHtml('正在写脚本并合成双人语音…');
        const btn = $('#pdGen'); btn.disabled = true;
        try {
          const r = await req('/api/podcast/generate', {
            method: 'POST',
            body: {
              paper_id: id, title: title, summary: summary,
              voices: [$('#pdVoiceA').value, $('#pdVoiceB').value],
              with_audio: $('#pdAudio').checked
            }
          });
          out.innerHTML = `
            <div class="adp-x-card">
              <div class="adp-x-h">🎙 ${esc(r.title || '')} <span class="adp-x-badge ${r.engine === 'llm' ? '' : 'amber'}">${r.engine === 'llm' ? 'LLM 脚本' : '模板脚本'}</span></div>
              ${r.audio_ok ? `<audio class="adp-x-audio" controls src="${esc(r.audio_url)}"></audio><div class="adp-x-muted" style="margin-top:4px">时长 ${fmtDur(r.duration)}</div>` : `<div class="adp-x-muted" style="color:#fcd34d">音频未生成：${esc(r.audio_error || 'edge-tts / ffmpeg 不可用')}</div>`}
              <details style="margin-top:8px"><summary class="adp-x-muted" style="cursor:pointer">查看对谈脚本</summary>
                <div style="margin-top:6px">${(r.segments || []).map(s => `<div class="adp-x-kv"><b>${s.speaker === 'B' ? '嘉宾 B' : '主持 A'}</b><span style="flex:1;margin-left:8px">${esc(s.text)}</span></div>`).join('')}</div>
              </details>
            </div>`;
          toastMsg('播客已生成');
          loadPodList();
        } catch (e) {
          out.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">生成失败：' + esc(e.message) + '</div></div>';
        } finally { btn.disabled = false; }
      });
      async function loadPodList() {
        const box = $('#pdList');
        if (!box) return;
        try {
          const r = await req('/api/podcast/list');
          const items = r.items || [];
          if (!items.length) { box.innerHTML = '还没有播客，先生成一条吧。'; return; }
          box.innerHTML = items.map(p => `
            <div class="adp-x-mini" style="margin-bottom:8px">
              <div class="adp-x-row" style="justify-content:space-between">
                <b style="font-size:12.5px">${esc(String(p.title || '').slice(0, 70))}</b>
                <button class="adp-x-btn red sm" data-pddel="${esc(p.id)}">删除</button>
              </div>
              <div class="adp-x-muted" style="margin-top:3px">${fmtDur(p.duration)} · ${esc(p.engine || '')}</div>
              ${p.audio_url ? `<audio class="adp-x-audio" controls preload="none" src="${esc(p.audio_url)}"></audio>` : `<div class="adp-x-muted">无音频</div>`}
            </div>`).join('');
          $$('[data-pddel]', box).forEach(b => b.addEventListener('click', async () => {
            try { await req('/api/podcast/' + encodeURIComponent(b.dataset.pddel), { method: 'DELETE' }); toastMsg('已删除'); loadPodList(); }
            catch (e) { toastMsg('删除失败：' + e.message); }
          }));
        } catch (e) { box.textContent = '列表加载失败：' + e.message; }
      }
      loadPodList();
    }

    pick('repro');
  }

  /* ================================================================= 平台导航 */
  async function corePlatforms(body, head) {
    injectCss();
    head(MODULE_META.platforms.icon, MODULE_META.platforms.name, MODULE_META.platforms.sub);
    body.innerHTML = spinnerHtml('正在加载学术平台目录…');
    let data;
    try { data = await req('/api/platforms'); }
    catch (e) { body.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">加载失败：' + esc(e.message) + '</div></div>'; return; }
    const groups = data.groups || [];
    const cats = data.categories || [];
    body.innerHTML = `
      <div class="adp-x-card">
        <div class="adp-x-h">🧰 ${data.total || 0} 个中外学术平台 · 一站跳转</div>
        <div class="adp-x-muted">CNKI / 万方 / 维普 / 百度学术 / Web of Science / Scopus / ScienceDirect / SpringerLink / Wiley / ProQuest / Semantic Scholar / MathSciNet / zbMATH / IEEE / ACM / DBLP / OpenReview / PubMed / Embase / Cochrane / JSTOR / Project MUSE / 北大法宝 / arXiv / bioRxiv / SSRN / OSF / ChinaXiv / DOAJ / Unpaywall …</div>
        <div class="adp-x-row" style="margin-top:10px">
          <input class="adp-x-input" id="plQ" style="flex:1;min-width:200px" placeholder="输入关键词，生成各平台检索链接">
          <button class="adp-x-btn" id="plSearch">跨站检索</button>
        </div>
        <div id="plCats" class="adp-x-row" style="margin-top:8px"></div>
      </div>
      <div id="plOut"></div>
    `;
    let activeCat = '';
    function catChips() {
      const box = $('#plCats');
      box.innerHTML = ['全部'].concat(cats).map(c =>
        `<span class="adp-x-chip ${(c === '全部' ? '' : c) === activeCat ? 'on' : ''}" data-cat="${esc(c === '全部' ? '' : c)}">${esc(c)}</span>`).join('');
      $$('[data-cat]', box).forEach(ch => ch.addEventListener('click', () => { activeCat = ch.dataset.cat; catChips(); renderGroups(); }));
    }
    function renderGroups() {
      const out = $('#plOut');
      let html = '';
      groups.forEach(g => {
        const items = (g.items || []).filter(it => !activeCat || (it.category || '') === activeCat);
        if (!items.length) return;
        html += `<div class="adp-x-card"><div class="adp-x-h">${esc(g.category)} <span class="adp-x-pill">${items.length}</span></div><div class="adp-x-grid">`;
        items.forEach(it => {
          html += `<div class="adp-x-mini">
            <div class="adp-x-row" style="justify-content:space-between"><b style="font-size:13px">${esc(it.name)}</b><span class="adp-x-pill">${esc(it.region || '')}</span></div>
            <div class="adp-x-muted" style="margin:4px 0 8px">${esc(it.desc || '')}</div>
            <div class="adp-x-row">
              <button class="adp-x-btn sm" data-pl="${esc(it.name)}">检索 ↗</button>
              <button class="adp-x-btn ghost sm" data-plhome="${esc(it.url)}">主页</button>
            </div>
          </div>`;
        });
        html += '</div></div>';
      });
      out.innerHTML = html || '<div class="adp-x-card"><div class="adp-x-muted">该分类下暂无平台</div></div>';
      $$('[data-plhome]', out).forEach(b => b.addEventListener('click', () => window.open(b.dataset.plhome, '_blank', 'noopener')));
      $$('[data-pl]', out).forEach(b => b.addEventListener('click', async () => {
        const q = ($('#plQ').value || '').trim();
        if (!q) { toastMsg('先在顶部输入关键词'); return; }
        try {
          const r = await req('/api/platforms/link?name=' + encodeURIComponent(b.dataset.pl) + '&q=' + encodeURIComponent(q));
          if (r.url) window.open(r.url, '_blank', 'noopener');
        } catch (e) { toastMsg('生成链接失败：' + e.message); }
      }));
    }
    $('#plSearch').addEventListener('click', async () => {
      const q = ($('#plQ').value || '').trim();
      if (!q) { toastMsg('请输入关键词'); return; }
      const out = $('#plOut');
      out.innerHTML = spinnerHtml('正在生成各平台检索链接…');
      try {
        const r = await req('/api/platforms/search?q=' + encodeURIComponent(q) + (activeCat ? '&category=' + encodeURIComponent(activeCat) : ''));
        const items = r.items || [];
        out.innerHTML = `<div class="adp-x-card"><div class="adp-x-h">“${esc(q)}” 跨平台检索</div><div class="adp-x-grid">${items.map(it => `
          <div class="adp-x-mini">
            <div class="adp-x-row" style="justify-content:space-between"><b>${esc(it.name)}</b><span class="adp-x-pill">${esc(it.region || '')}</span></div>
            <div class="adp-x-muted" style="margin:4px 0 8px">${esc(it.desc || '')}</div>
            <a class="adp-x-btn sm" href="${esc(it.link)}" target="_blank" rel="noopener">打开检索结果 ↗</a>
          </div>`).join('')}</div></div>`;
      } catch (e) { out.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">检索失败：' + esc(e.message) + '</div></div>'; }
    });
    catChips(); renderGroups();
  }

  /* ================================================================= 账号与飞书 */
  async function coreSync(body, head) {
    injectCss();
    head(MODULE_META.sync.icon, MODULE_META.sync.name, MODULE_META.sync.sub);
    body.innerHTML = `<div id="acctCard">${spinnerHtml('正在读取账号状态…')}</div><div id="fsCard">${spinnerHtml('正在读取飞书配置…')}</div>`;
    await renderAccount();
    await renderFeishu();

    // ------------------------------ account
    async function renderAccount() {
      const box = $('#acctCard');
      const tk = token();
      if (!tk) {
        box.innerHTML = `
          <div class="adp-x-card">
            <div class="adp-x-h">👤 个人账号 · 邮箱验证码登录</div>
            <div class="adp-x-muted">输入邮箱 → 服务器自动发送 6 位密钥 → 输入密钥即完成注册/登录（无需管理员审批）。登录后可改昵称、头像与简介。</div>
            <div class="adp-x-row" style="margin-top:10px">
              <input class="adp-x-input" id="acEmail" style="flex:1;min-width:200px" placeholder="you@example.com" type="email" autocomplete="email">
              <button class="adp-x-btn" id="acSend">获取验证码</button>
            </div>
            <div id="acHint" class="adp-x-muted" style="margin-top:8px;min-height:16px"></div>
            <div class="adp-x-row" style="margin-top:6px">
              <input class="adp-x-input" id="acCode" style="width:150px" inputmode="numeric" maxlength="6" placeholder="6 位验证码">
              <button class="adp-x-btn green" id="acVerify">登录</button>
            </div>
          </div>`;
        $('#acSend').addEventListener('click', async () => {
          const email = ($('#acEmail').value || '').trim();
          if (!email) { toastMsg('请输入邮箱'); return; }
          const btn = $('#acSend'); btn.disabled = true;
          $('#acHint').textContent = '正在发送验证码…';
          try {
            const r = await req('/api/account/request-code', { method: 'POST', body: { email: email } });
            if (r.delivered) {
              $('#acHint').innerHTML = '📧 验证码已发送到 <b>' + esc(r.email) + '</b>（' + esc((r.channels || []).join('/')) + '），10 分钟内有效。';
            } else {
              $('#acHint').innerHTML = '⚠️ ' + esc(r.hint || '邮件通道不可用') + '<br>验证码：<b style="font-size:18px;letter-spacing:4px;color:#7dd3fc">' + esc(r.code_preview || '') + '</b>';
              if (r.code_preview) $('#acCode').value = r.code_preview;
            }
          } catch (e) { $('#acHint').textContent = '发送失败：' + e.message; }
          finally { btn.disabled = false; }
        });
        $('#acVerify').addEventListener('click', async () => {
          const email = ($('#acEmail').value || '').trim();
          const code = ($('#acCode').value || '').trim();
          if (!email || !code) { toastMsg('请填写邮箱和验证码'); return; }
          const btn = $('#acVerify'); btn.disabled = true;
          try {
            const r = await req('/api/account/verify', { method: 'POST', body: { email: email, code: code } });
            setToken(r.token || '');
            toastMsg(r.created ? '注册并登录成功' : '登录成功');
            renderAccount();
          } catch (e) { toastMsg('登录失败：' + e.message); }
          finally { btn.disabled = false; }
        });
        return;
      }

      box.innerHTML = spinnerHtml('正在加载账号资料…');
      let user = null;
      try { const r = await req('/api/account/me'); user = r.user; }
      catch (e) {
        setToken('');
        box.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">登录已过期（' + esc(e.message) + '），请重新登录。</div></div>';
        setTimeout(renderAccount, 600);
        return;
      }
      let emojis = [];
      try { emojis = (await req('/api/account/emojis')).emojis || []; } catch (e) { /* ignore */ }
      const avatarHtml = user.avatar_file
        ? `<img class="adp-x-avatar" src="/api/account/avatar/${esc(user.id)}?v=${Date.now()}" alt="avatar">`
        : `<div class="adp-x-avatar">${esc(user.avatar_emoji || '🎓')}</div>`;
      box.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-row" style="align-items:flex-start;gap:14px">
            ${avatarHtml}
            <div style="flex:1;min-width:180px">
              <div style="font-size:16px;font-weight:700">${esc(user.name || '未命名')}</div>
              <div class="adp-x-muted">${esc(user.email_masked || '')} · 登录 ${user.login_count || 1} 次</div>
              <div class="adp-x-muted" style="margin-top:4px">${esc(user.bio || '还没有简介')}</div>
            </div>
            <button class="adp-x-btn ghost sm" id="acLogout">退出</button>
          </div>
          <div class="adp-x-sep"></div>
          <div class="adp-x-h">编辑资料</div>
          <div class="adp-x-row">
            <input class="adp-x-input" id="acName" style="flex:1;min-width:160px" value="${esc(user.name || '')}" placeholder="昵称">
            <label class="adp-x-btn ghost sm" style="cursor:pointer">上传头像<input type="file" id="acFile" accept="image/*" style="display:none"></label>
          </div>
          <div style="margin-top:8px"><input class="adp-x-input" id="acBio" value="${esc(user.bio || '')}" placeholder="一句话简介，如：做多模态检索与医学影像"></div>
          <div style="margin-top:8px"><input class="adp-x-input" id="acResearch" value="${esc(typeof user.research === 'string' ? user.research : '')}" placeholder="研究方向（会显示在资料卡）"></div>
          <div class="adp-x-row" style="margin-top:8px" id="acEmojis">${emojis.map(e => `<span class="adp-x-chip ${e === user.avatar_emoji ? 'on' : ''}" data-emo="${esc(e)}" style="font-size:16px">${esc(e)}</span>`).join('')}</div>
          <div class="adp-x-row" style="margin-top:10px"><button class="adp-x-btn green" id="acSave">保存资料</button></div>
          <div class="adp-x-muted" id="acMsg" style="margin-top:6px;min-height:14px"></div>
        </div>`;
      let chosenEmoji = user.avatar_emoji || '';
      $$('#acEmojis [data-emo]').forEach(c => c.addEventListener('click', () => {
        chosenEmoji = c.dataset.emo;
        $$('#acEmojis .adp-x-chip').forEach(x => x.classList.toggle('on', x === c));
      }));
      $('#acLogout').addEventListener('click', async () => {
        try { await req('/api/account/logout', { method: 'POST', body: {} }); } catch (e) { /* ignore */ }
        setToken(''); toastMsg('已退出登录'); renderAccount();
      });
      $('#acSave').addEventListener('click', async () => {
        const msg = $('#acMsg'); msg.textContent = '保存中…';
        try {
          await req('/api/account/update', {
            method: 'POST',
            body: {
              name: $('#acName').value, avatar_emoji: chosenEmoji || undefined,
              bio: $('#acBio').value, research: $('#acResearch').value
            }
          });
          msg.textContent = '✅ 已保存';
          toastMsg('资料已更新');
        } catch (e) { msg.textContent = '❌ ' + e.message; }
      });
      $('#acFile').addEventListener('change', ev => {
        const f = ev.target.files && ev.target.files[0];
        if (!f) return;
        if (f.size > 3 * 1024 * 1024) { toastMsg('图片不能超过 3MB'); return; }
        const rd = new FileReader();
        rd.onload = async () => {
          try {
            await req('/api/account/avatar', { method: 'POST', body: { data_url: rd.result } });
            toastMsg('头像已更新');
            renderAccount();
          } catch (e) { toastMsg('上传失败：' + e.message); }
        };
        rd.readAsDataURL(f);
      });
    }

    // ------------------------------ feishu
    async function renderFeishu() {
      const box = $('#fsCard');
      let s = null;
      try { s = await req('/api/feishu/status'); }
      catch (e) { box.innerHTML = '<div class="adp-x-card"><div class="adp-x-muted">飞书状态读取失败：' + esc(e.message) + '</div></div>'; return; }
      const badge = (ok, text) => `<span class="adp-x-badge ${ok ? '' : 'amber'}">${text}${ok ? ' ✓' : ''}</span>`;
      box.innerHTML = `
        <div class="adp-x-card">
          <div class="adp-x-h">🪶 飞书 / Lark 同步</div>
          <div class="adp-x-muted">群机器人推送交互卡片（标题/日期/AI 摘要/方向/PDF/主页/代码按钮），并把论文写入多维表格（Bitable）作为文献库。参考 ArXivToday-Lark、ArxivWatcher、Arxiv-Daily-LLM、PaperRobot 的用法。</div>
          <div class="adp-x-row" style="margin-top:8px">
            ${badge(s.webhook_configured, 'Webhook')}
            ${badge(s.secret_configured, '签名')}
            ${badge(s.bitable_configured, '多维表格')}
            ${badge(s.app_configured, '应用鉴权')}
          </div>
          <div style="margin-top:10px"><input class="adp-x-input" id="fsHook" value="${esc('')}" placeholder="机器人 Webhook（如 https://open.feishu.cn/open-apis/bot/v2/hook/xxxx，已配置则留空不改）" autocomplete="off"></div>
          <div class="adp-x-row" style="margin-top:8px">
            <input class="adp-x-input" id="fsSecret" style="flex:1;min-width:160px" placeholder="签名密钥 Secret（可选）" autocomplete="off">
            <input class="adp-x-input" id="fsAppId" style="flex:1;min-width:160px" placeholder="App ID（多维表格用）">
            <input class="adp-x-input" id="fsAppSecret" style="flex:1;min-width:160px" placeholder="App Secret">
          </div>
          <div class="adp-x-row" style="margin-top:8px">
            <input class="adp-x-input" id="fsAppToken" style="flex:1;min-width:180px" placeholder="Bitable App Token（多维表格）">
            <input class="adp-x-input" id="fsTableId" style="flex:1;min-width:160px" placeholder="Table ID">
          </div>
          <div class="adp-x-row" style="margin-top:10px">
            <button class="adp-x-btn green" id="fsSave">保存配置</button>
            <button class="adp-x-btn ghost" id="fsTest">发送测试消息</button>
            <label class="adp-x-muted" style="display:flex;align-items:center;gap:6px"><input type="checkbox" id="fsBitable"> 同时写入多维表格</label>
            <input class="adp-x-input" id="fsTopK" type="number" min="1" max="20" value="5" style="width:90px" title="推送篇数">
            <button class="adp-x-btn violet" id="fsPush">推送今日精选</button>
          </div>
          <div class="adp-x-muted" id="fsMsg" style="margin-top:8px;min-height:16px">${s.last_push ? '上次推送：' + esc(s.last_push) : ''}</div>
          <details style="margin-top:6px"><summary class="adp-x-muted" style="cursor:pointer">多维表格字段映射</summary><pre class="adp-x-pre">${esc(JSON.stringify(s.fields || {}, null, 2))}</pre></details>
        </div>`;
      function collect() {
        const body = {};
        [['fsHook', 'webhook'], ['fsSecret', 'secret'], ['fsAppId', 'app_id'], ['fsAppSecret', 'app_secret'],
         ['fsAppToken', 'bitable_app_token'], ['fsTableId', 'bitable_table_id']].forEach(([id, key]) => {
          const v = ($('#' + id).value || '').trim();
          if (v) body[key] = v;
        });
        return body;
      }
      $('#fsSave').addEventListener('click', async () => {
        const msg = $('#fsMsg'); msg.textContent = '保存中…';
        try {
          const r = await req('/api/feishu/config', { method: 'POST', body: collect() });
          msg.textContent = '✅ 已保存';
          toastMsg('飞书配置已保存');
          renderFeishu();
        } catch (e) { msg.textContent = '❌ ' + e.message; }
      });
      $('#fsTest').addEventListener('click', async () => {
        const msg = $('#fsMsg'); msg.textContent = '正在发送测试消息…';
        try {
          const r = await req('/api/feishu/test', { method: 'POST', body: {} });
          msg.textContent = r.ok ? '✅ 测试消息已发送，请查看飞书群' : ('❌ 发送失败：' + JSON.stringify(r.response || {}));
        } catch (e) { msg.textContent = '❌ ' + e.message; }
      });
      $('#fsPush').addEventListener('click', async () => {
        const msg = $('#fsMsg'); msg.textContent = '正在推送精选论文卡片…';
        try {
          const r = await req('/api/feishu/push', {
            method: 'POST',
            body: { top_k: parseInt($('#fsTopK').value || '5', 10), bitable: $('#fsBitable').checked }
          });
          const ok = r.card && r.card.ok;
          msg.innerHTML = ok ? '✅ 卡片已推送' + (r.bitable ? '；多维表格：' + (r.bitable.ok ? '写入成功' : ('失败 ' + esc(r.bitable.error || ''))) : '') : '❌ 推送失败：' + esc(JSON.stringify((r.card && r.card.response) || {}));
        } catch (e) { msg.textContent = '❌ ' + e.message; }
      });
    }
  }

  /* ================================================================= register */
  window.ADP_EXTRA = {
    profile: (body, setHead) => coreProfile(body, setHead),
    research: (body, setHead) => coreResearch(body, setHead),
    platforms: (body, setHead) => corePlatforms(body, setHead),
    sync: (body, setHead) => coreSync(body, setHead)
  };
  window.ADP_EXTRA_MOBILE = {
    profile: (body, setTitle) => coreProfile(body, (i, t) => setTitle(t)),
    research: (body, setTitle) => coreResearch(body, (i, t) => setTitle(t)),
    platforms: (body, setTitle) => corePlatforms(body, (i, t) => setTitle(t)),
    sync: (body, setTitle) => coreSync(body, (i, t) => setTitle(t))
  };

  // Desktop: append the four modules to the carousel and rebuild it once.
  if (!IS_MOBILE && typeof MODULES !== 'undefined' && Array.isArray(MODULES)) {
    const extras = [
      { key: 'profile', name: '学科画像', sub: '全学科 · 推荐流 · 演进地图', icon: '🧭', orb: 'mesh' },
      { key: 'research', name: '研究工坊', sub: '源码复现 · 保排版翻译 · 播客', icon: '🛠️', orb: 'assistant' },
      { key: 'platforms', name: '平台导航', sub: '中外数据库一站检索', icon: '🧰', orb: 'lotus' },
      { key: 'sync', name: '账号与飞书', sub: '验证码登录 · 多维表格', icon: '🔗', orb: 'rings' }
    ];
    let added = false;
    extras.forEach(m => { if (!MODULES.some(x => x.key === m.key)) { MODULES.push(m); added = true; } });
    if (added && typeof initCarousel === 'function') {
      try { initCarousel(); } catch (e) { console.warn('carousel refresh failed', e); }
    }
  }
})();
