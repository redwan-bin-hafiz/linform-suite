// LinForm bottom toolbar — injected on pages that contain a form.
(() => {
  'use strict';
  if (window.top !== window || document.__linformBar) return;
  document.__linformBar = true;                      // expando is private to the extension's world (no id/attribute for filters to match)
  if (!/^(https?|file):$/.test(location.protocol)) return;
  const HOST = location.hostname.replace(/^www\./, '') || 'local-file';
  const TEST = window.__LINFORM_TEST === true;            // only settable from the extension's own world
  const BUILTIN = [['firstName','First name'],['lastName','Last name'],['website','Website'],['username','Username'],
    ['password','Password'],['email','Email'],['bio','Bio'],['phone','Phone'],['jobTitle','Job title'],['country','Country'],
    ['city','City'],['state','State'],['zip','Postal code'],['address','Address'],['company','Company'],['fullName','Full name']];

  const isSkipRow = c => String(c.value).trim().toLowerCase() === '{skip}';
  const bg = linform => new Promise(res => {
    try { chrome.runtime.sendMessage({ linform }, r => { const e = chrome.runtime.lastError;
      res(e ? { ok: false, error: e.message } : (r || { ok: false, error: 'No response from LinForm.' })); }); }
    catch { res({ ok: false, error: 'Extension was reloaded — refresh this page.' }); }
  });
  const store = { get: k => new Promise(r => chrome.storage.local.get(k, r)), set: o => new Promise(r => chrome.storage.local.set(o, r)) };

  let autoScan = true;                                    // run Scan by itself after Fill (switch in the Scan panel)
  let layout = {}, editing = false;                       // layout = { itemId: x in px } once you have customised the bar
  let hostEl = null, root = null, saved = '', profiles = [], activeId = null, cache = null, lastFocus = null, connected = false;

  // ---------- when to show: always, unless the global switch is off
  const rnd = () => Math.random().toString(36).slice(2, 9);
  const TAGS = ['lf-', 'linform-', 'x-'];               // random, unregistered custom-element names: nothing static for a filter to match
  async function evaluate() {
    const { barOn = true } = await store.get('barOn');
    if (barOn && !hostEl) mount(); else if (!barOn && hostEl) unmount();
  }
  function toast(msg) {
    const h = document.createElement('lft-' + rnd());
    const r = h.attachShadow({ mode: 'closed' });
    r.innerHTML = '<style>:host{all:initial;display:block;position:fixed;right:14px;bottom:14px;z-index:2147483646}</style>' +
      '<div style="font:13px system-ui,sans-serif;background:#27272a;color:#fff;padding:10px 14px;border-radius:8px;box-shadow:0 4px 14px #0005;max-width:330px"></div>';
    r.lastChild.textContent = msg; document.documentElement.appendChild(h); setTimeout(() => h.remove(), 6000);
  }

  // ---------- UI
  const $ = id => root.getElementById(id);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const say = (t, ms) => root ? st(t, ms) : toast(t);            // status line when the toolbar is shown, a small toast when it is switched off
  const st = (t, ms = 6000) => { if (!root) return; $('st').textContent = t; $('st').title = t; clearTimeout(st.t); if (ms) st.t = setTimeout(() => { if (root) $('st').textContent = ''; }, ms); };

  function mount(attempt = 0) {
    hostEl = document.createElement(TAGS[attempt % TAGS.length] + rnd());
    root = hostEl.attachShadow({ mode: TEST ? 'open' : 'closed' });
    root.innerHTML = `<style>
      :host{all:initial;display:block;position:fixed;left:0;right:0;bottom:0;z-index:2147483647}
      *{box-sizing:border-box;font:14px system-ui,sans-serif}
      #bar{position:relative;height:31px;padding:0;background:#f4f4f5;color:#18181b;border-top:1px solid #d4d4d8;box-shadow:0 -2px 8px #0002}
      #logo{position:absolute;left:8px;top:0;height:31px;display:flex;align-items:center;gap:4px;font-weight:700;color:#2563eb}
      #dot{width:8px;height:8px;border-radius:50%;background:#9ca3af}#dot.ok{background:#16a34a}#dot.bad{background:#dc2626}
      input,select,button{color:inherit;background:#fff;border:1px solid #c4c4cc;border-radius:5px;padding:0 8px;height:24px}
      button{cursor:pointer}button:hover{background:#e5e7eb}button.pri{background:#2563eb;border-color:#2563eb;color:#fff}button.pri:hover{background:#1d4ed8}
      .it{position:absolute;top:3px;height:24px;display:flex;align-items:center}
      .it[data-id=q]{width:160px}.it[data-id=prof]{width:150px}.it[data-id=st]{width:260px}.it input,.it select{width:100%}
      #st{display:block;width:100%;line-height:24px;color:#52525b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      #right{position:absolute;right:8px;top:0;height:31px;display:flex;align-items:center;gap:8px}#cust{width:26px;padding:0;font-size:16px;line-height:22px}
      #bar.editing .it{outline:1px dashed #2563eb;border-radius:5px;cursor:grab}#bar.editing .it::after{content:"";position:absolute;inset:0;cursor:grab}
      .it.dragging{z-index:5;opacity:.85;cursor:grabbing}
      .sw{position:relative;display:inline-block;width:30px;height:16px;flex:none;margin-left:4px}
      .sw input{position:absolute;opacity:0;width:0;height:0;padding:0;border:0}
      .sw span{position:absolute;inset:0;background:#2563eb;border-radius:16px;cursor:pointer;transition:.15s}
      .sw span::before{content:"";position:absolute;width:12px;height:12px;left:16px;top:2px;background:#fff;border-radius:50%;transition:.15s}
      .sw input:not(:checked)+span{background:#a1a1aa}.sw input:not(:checked)+span::before{left:2px}
      #panel{position:absolute;bottom:35px;left:10px;width:min(560px,94vw);max-height:62vh;overflow:auto;background:#fff;color:#18181b;border:1px solid #c4c4cc;border-radius:8px;box-shadow:0 4px 18px #0004;padding:8px}
      #panel[hidden]{display:none}
      .phead{font-weight:600;margin-bottom:6px}.sub{color:#71717a;font-size:13px;margin:2px 0 6px}
      .item{display:flex;justify-content:space-between;gap:12px;padding:6px 8px;border-radius:5px;cursor:pointer}.item:hover{background:#e0e7ff}.item span:last-child{color:#71717a;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
      .row{display:grid;grid-template-columns:22px 1fr 1fr;gap:6px;align-items:center;border-top:1px solid #e4e4e7;padding:6px 0}
      .row .t{grid-column:2/4;font-size:13px;color:#52525b}.row .pv{grid-column:2/4;font-size:13px;color:#2563eb;min-height:0}.row .pv:empty{display:none}.row input[type=text],.row select{width:100%}
      .wy{display:grid;grid-template-columns:150px 1fr auto;gap:8px;align-items:start;padding:5px 2px;border-top:1px solid #e4e4e7;font-size:13px}.wy .ok{color:#15803d}.wy .no{color:#b91c1c}.wy .na{color:#71717a}
      .foot{display:flex;gap:6px;align-items:center;margin-top:8px}.foot label{flex:1}
      .gen input[type=text]{width:100%;font-family:monospace}.gen .opts{display:flex;gap:10px;flex-wrap:wrap;margin:6px 0}
      @media (prefers-color-scheme:dark){#bar{background:#27272a;color:#f4f4f5;border-color:#3f3f46}input,select,button{background:#18181b;border-color:#52525b}
        button:hover{background:#3f3f46}#panel{background:#27272a;color:#f4f4f5;border-color:#52525b}.item:hover{background:#3730a3}.row{border-color:#3f3f46}#st{color:#a1a1aa}}
    </style>
    <div id="panel" hidden></div>
    <div id="bar">
      <span id="logo" title="LinForm">LinForm <i id="dot"></i></span>
      <div class="it" data-id="q"><input id="q" placeholder="Search…" autocomplete="off" title="Search your profile values, then click one to insert it into the field you last clicked"></div>
      <div class="it" data-id="prof"><select id="prof" title="Profile"></select></div>
      <div class="it" data-id="fill"><button id="fill" class="pri" title="Fill this page">▶ Fill</button></div>
      <div class="it" data-id="scan"><button id="scan" title="Teach LinForm fields it doesn't know">Scan</button></div>
      <div class="it" data-id="why"><button id="why" title="Explain what LinForm does with each field on this page">Why?</button></div>
      <div class="it" data-id="skip"><button id="skip" title="Click a field on the page that LinForm must never fill on this site">Skip…</button></div>
      <div class="it" data-id="save"><button id="save" title="Save what you typed on this page to your profile">Save</button></div>
      <div class="it" data-id="gen"><button id="gen" title="Password generator">Generate</button></div>
      <div class="it" data-id="sync"><button id="sync" title="Reload profiles from the app">Sync</button></div>
      <div class="it" data-id="st"><span id="st"></span></div>
      <div id="right"><button id="cust" title="Customize the toolbar: move the buttons where you like">⠿</button>
        <label class="sw" title="Toolbar on. Switch off to hide it (turn back on from the LinForm icon or Alt+Shift+L)"><input type="checkbox" id="sw" checked><span></span></label></div>
    </div>`;
    (attempt === 1 && document.body ? document.body : document.documentElement).appendChild(hostEl);
    saved = document.documentElement.style.paddingBottom; document.documentElement.style.setProperty('padding-bottom', '33px', 'important');
    for (const ev of ['keydown', 'keyup', 'keypress']) hostEl.addEventListener(ev, e => e.stopPropagation());

    $('fill').onclick = doFill; $('scan').onclick = () => doRows('scan'); $('why').onclick = doWhy; $('skip').onclick = startPick; $('save').onclick = () => doRows('capture');
    $('gen').onclick = showGenerator; $('sync').onclick = async () => { cache = null; st((await connect()) ? 'Synced.' : ''); };
    $('sw').onchange = async () => {
      if ($('sw').checked) return;
      toast('LinForm toolbar hidden. Turn it back on from the LinForm toolbar icon, or press Alt+Shift+L.');
      await store.set({ barOn: false }); evaluate();
    };
    $('prof').onchange = () => { activeId = $('prof').value; cache = null; store.set({ last: activeId }); };
    $('q').oninput = runSearch; $('q').onfocus = runSearch;
    $('q').onkeydown = e => { if (e.key === 'Enter') { const f = root.querySelector('#panel .item'); if (f) f.click(); } if (e.key === 'Escape') closePanel(); };
    store.get(['cache', 'last']).then(({ cache: c, last }) => {          // instant dropdown, no app call yet
      if (!root) return;
      if (!profiles.length && c) { profiles = c.profiles; activeId = profiles.some(p => p.id === last) ? last : c.current; }
      if (profiles.length) fillSelect();
    });
    $('prof').onmousedown = () => { if (!connected) connect(); };
    $('cust').onclick = () => setEditing(!editing); wireDrag(); applyLayout();
    store.get('barLayout').then(({ barLayout }) => { if (root && barLayout) { layout = barLayout; applyLayout(); } });
    store.get('autoScan').then(r => { if (r.autoScan === false) autoScan = false; });
    verify(attempt);
    bg({ cmd: 'status' }).then(r => { if (!root) return;
      $('dot').className = r.ok && !r.locked ? 'ok' : 'bad';
      if (!r.ok) st(r.error, 0); else if (r.locked) st('LinForm is locked — unlock it in the app, then click Sync.', 0); });
  }
  // If a blocker/cosmetic filter still hides the bar, retry in a different place with a different name; then flag it.
  function verify(attempt) {
    setTimeout(() => {
      if (!hostEl) return;
      const r = hostEl.getBoundingClientRect(), c = getComputedStyle(hostEl);
      if (r.height > 10 && c.display !== 'none' && c.visibility !== 'hidden') return;
      if (attempt < 2) { unmount(); mount(attempt + 1); return; }
      console.warn('[LinForm] The toolbar is being hidden on this page by another extension or the site (ad-blocker / cosmetic filter?). Use the LinForm icon in the browser toolbar instead.');
      try { chrome.runtime.sendMessage({ lfBlocked: true }); } catch {}
    }, 700);
  }
  function fillSelect() { if (!root) return; const sel = $('prof'); sel.replaceChildren(); for (const p of profiles) sel.add(new Option(p.name, p.id)); sel.value = activeId; }
  function unmount() {
    if (!hostEl) return; hostEl.remove(); hostEl = root = null; editing = false;
    document.documentElement.style.paddingBottom = saved;
  }
  const closePanel = () => { if (root) $('panel').hidden = true; };
  const openPanel = node => { const p = $('panel'); p.replaceChildren(node); p.hidden = false; };

  // ---------- layout: drag the items anywhere along the bar (Customize = the ⠿ button)
  const ITEMS = ['q', 'prof', 'fill', 'scan', 'why', 'skip', 'save', 'gen', 'sync', 'st'], GAP = 5, LEFT0 = 92, RIGHT = 90;
  const itemEl = id => root.querySelector('.it[data-id="' + id + '"]');
  const curX = id => parseFloat(itemEl(id).style.left) || 0;
  const maxX = id => Math.max(LEFT0, $('bar').clientWidth - RIGHT - itemEl(id).offsetWidth);
  function applyLayout() {                                // default = one after another; after customising = your saved positions (clamped to the window)
    if (!root) return;
    const full = ITEMS.every(id => typeof layout[id] === 'number'); let x = LEFT0;
    for (const id of ITEMS) {
      const e = itemEl(id); let want = full ? layout[id] : x; if (!full) x += e.offsetWidth + GAP;
      e.style.left = Math.max(LEFT0, Math.min(want, maxX(id))) + 'px';
    }
  }
  const saveLayout = () => store.set({ barLayout: layout });
  function drop(id, x) {                                  // never overlap: snap to the nearest free spot (or back where it was)
    const w = itemEl(id).offsetWidth, others = ITEMS.filter(o => o !== id).map(o => ({ x: curX(o), w: itemEl(o).offsetWidth }));
    const free = cx => others.every(o => cx + w + GAP <= o.x || cx >= o.x + o.w + GAP);
    const cands = [x, ...others.flatMap(o => [o.x - w - GAP, o.x + o.w + GAP])].map(c => Math.max(LEFT0, Math.min(c, maxX(id)))).filter(free)
      .sort((a, b) => Math.abs(a - x) - Math.abs(b - x));
    if (!cands.length) { applyLayout(); return; }
    for (const o of ITEMS) if (typeof layout[o] !== 'number') layout[o] = curX(o);
    layout[id] = Math.round(cands[0]); applyLayout(); saveLayout();
  }
  function wireDrag() {
    // while customizing, buttons / search / profile list must not act (the capture listener also covers keyboard and scripted clicks)
    for (const t of ['click', 'mousedown', 'focusin', 'keydown']) $('bar').addEventListener(t, e => { if (editing && e.target.closest && e.target.closest('.it')) { e.stopPropagation(); e.preventDefault(); } }, true);
    $('bar').addEventListener('pointerdown', e => {
      if (!editing || e.button > 0) return;
      const item = e.target.closest && e.target.closest('.it'); if (!item) return;
      e.preventDefault();
      const id = item.dataset.id, startX = e.clientX, x0 = curX(id); item.classList.add('dragging');
      const move = ev => { item.style.left = Math.max(LEFT0, Math.min(x0 + ev.clientX - startX, maxX(id))) + 'px'; };
      const up = () => { for (const t of ['pointermove', 'pointerup', 'pointercancel']) window.removeEventListener(t, t === 'pointermove' ? move : up, true);
                         item.classList.remove('dragging'); drop(id, curX(id)); };
      window.addEventListener('pointermove', move, true); window.addEventListener('pointerup', up, true); window.addEventListener('pointercancel', up, true);
    });
  }
  function setEditing(on) {
    editing = on; if (!root) return;
    $('bar').classList.toggle('editing', on); $('cust').classList.toggle('pri', on); closePanel();
    if (!on) return;
    const box = el('div'); box.append(el('div', 'phead', 'Customize the toolbar'),
      el('div', 'sub', 'Drag the buttons, the search box, the profile list or the status text anywhere along the bar. Items never overlap: drop one on another and it snaps to the nearest free spot.'));
    const foot = el('div', 'foot'), done = el('button', 'pri', 'Done'), reset = el('button', null, 'Reset layout');
    done.onclick = () => setEditing(false);
    reset.onclick = async () => { layout = {}; applyLayout(); await store.set({ barLayout: {} }); };
    foot.append(done, reset); box.append(foot); openPanel(box);
  }

  // ---------- app connection
  async function connect() {
    const bad = m => { if (root) $('dot').className = 'bad'; connected = false; say(m, 0); return false; };
    const s = await bg({ cmd: 'status', launch: true });          // a user action: LinForm may be started if it isn't running
    if (!s.ok) return bad(s.error);
    if (s.locked) return bad('LinForm is locked — unlock it in the app, then click Sync.');
    const l = await bg({ cmd: 'list' });
    if (!l.ok) return bad(l.error + ' Click Sync to retry.');
    profiles = l.profiles; const { last } = await store.get('last');
    activeId = profiles.some(p => p.id === last) ? last : l.current;
    fillSelect(); store.set({ cache: { profiles, current: l.current } });
    if (root) { $('dot').className = 'ok'; st('', 1); } connected = true;
    return true;
  }
  async function getProfile() {
    if (cache && Date.now() - cache.t < 60000 && cache.id === activeId) return cache.p;
    if (!connected && !(await connect())) return null;
    const r = await bg({ cmd: 'get', id: activeId });
    if (!r.ok) { st(r.error, 0); return null; }
    cache = { p: r.profile, id: activeId, t: Date.now() }; return r.profile;
  }

  // ---------- actions
  async function doFill() {
    closePanel(); const p = await getProfile(); if (!p) return;
    if (linformFill(p.fields, p.custom, HOST, 'siteoff')) { say('LinForm is switched off for this site — open Why? to turn it on again.'); return; }
    const n = linformFill(p.fields, p.custom, HOST, 'fill');
    say(n ? `Filled ${n} field${n > 1 ? 's' : ''}.` : 'Nothing to fill — click Why? to see what LinForm thinks of each field, or Scan to teach it.');
    setTimeout(() => {                                   // pages often enable / re-draw boxes after the first value goes in
      const m = linformFill(p.fields, p.custom, HOST, 'fill'), total = n + m;
      const next = linformFill(p.fields, p.custom, HOST, 'next');       // focus the first empty required box / captcha: just type it
      const rows = autoScan && root ? linformFill(p.fields, p.custom, HOST, 'scanall') : [], needs = rows.filter(r => r.status === 'needs').length;
      say((total ? `Filled ${total} field${total > 1 ? 's' : ''}` : 'Nothing to fill') + (next ? ` — now type: “${String(next).slice(0, 40)}”` : '.') +
          (needs ? ` ${needs} field${needs > 1 ? 's need' : ' needs'} a rule (Scan panel).` : ''));
      if (needs) showRows(rows, 'scan', p);                              // auto-scan: offer to teach what is still empty
    }, 700);
  }
  async function doWhy() {
    closePanel(); const p = await getProfile(); if (!p) return;
    const rows = linformFill(p.fields, p.custom, HOST, 'explain'), off = linformFill(p.fields, p.custom, HOST, 'siteoff'), box = el('div');
    const act = async (cmd, extra) => { const r = await bg({ cmd, id: activeId, ...extra }); cache = null; if (!r.ok) st(r.error, 0); doWhy(); };
    box.append(el('div', 'phead', 'What LinForm does with each field on this page'),
               el('div', 'sub', 'Passwords are hidden. Use Skip to make LinForm never fill a field here; Undo to allow it again.'));
    const site = el('button', off ? 'pri' : null, off ? `Turn LinForm back on for ${HOST}` : `Don't fill anything on ${HOST}`);
    site.onclick = () => off ? act('remove_custom', { label: '*', site: HOST }) : act('add_custom', { label: '*', value: '{skip}', site: HOST });
    box.append(site);
    if (!rows.length) box.append(el('div', 'sub', 'No visible form fields found.'));
    for (const r of rows) {
      const line = el('div', 'wy'), cls = r.why.startsWith('✓') ? 'ok' : r.why.startsWith('✗') ? 'no' : 'na';
      line.append(el('div', null, `${r.label} · ${r.type}`), el('div', cls, r.why));
      if (r.rule) {                                               // blocked by one of YOUR rules -> Undo
        const row = p.custom.find(c => c.label === r.rule && isSkipRow(c)), b = el('button', null, 'Undo');
        b.onclick = () => act('remove_custom', { label: r.rule, site: row ? row.site || '' : HOST }); line.append(b);
      } else if (!off && r.alias && !r.why.startsWith('✗')) {      // otherwise offer to skip it
        const b = el('button', null, 'Skip');
        b.onclick = () => act('add_custom', { label: r.alias, alt: r.nm && r.nm !== r.alias ? r.nm : '', value: '{skip}', site: HOST }); line.append(b);
      } else line.append(el('span'));
      box.append(line);
    }
    const foot = el('div', 'foot'), close = el('button', null, 'Close'); close.onclick = closePanel; foot.append(close); box.append(foot); openPanel(box);
  }

  // ---- "Skip…": click the field LinForm must never fill on this site
  let stopPicking = null;
  function startPick() {
    if (stopPicking) { stopPicking(); return; }
    closePanel(); st('Click the field LinForm must never fill on this site (Esc cancels)…', 0);
    const control = t => {
      if (!t || !t.closest || t === hostEl) return null;
      const lab = t.closest('label'), direct = t.closest('input,textarea,select') || (lab && lab.control);
      const wrap = !direct && t.closest('div,section,li,td,fieldset'), inner = wrap && wrap.querySelectorAll('input:not([type=hidden]),textarea,select');
      const c = direct || (inner && inner.length === 1 ? inner[0] : null);
      return c && !['hidden', 'submit', 'button', 'reset', 'image'].includes((c.type || '').toLowerCase()) ? c : null;
    };
    let last = null;
    const unmark = () => { if (last) { last.style.outline = last.__lfOut || ''; last = null; } };
    const over = e => { const c = control(e.target); if (c === last) return; unmark(); if (c) { last = c; c.__lfOut = c.style.outline; c.style.outline = '3px solid #dc2626'; } };
    const click = async e => { const c = control(e.target); if (!c) return; e.preventDefault(); e.stopPropagation(); unmark(); stop(); await skipField(c); };
    const key = e => { if (e.key === 'Escape') { stop(); st('Cancelled.'); } };
    const stop = () => { document.removeEventListener('mouseover', over, true); document.removeEventListener('click', click, true); document.removeEventListener('keydown', key, true); unmark(); stopPicking = null; };
    document.addEventListener('mouseover', over, true); document.addEventListener('click', click, true); document.addEventListener('keydown', key, true);
    stopPicking = stop;
  }
  async function skipField(c) {
    const p = await getProfile(); if (!p) return;
    const d = linformFill(p.fields, p.custom, HOST, 'describe', c), alias = d.alias || d.name;
    if (!alias) { st('LinForm could not name that field.', 0); return; }
    const r = await bg({ cmd: 'add_custom', id: activeId, label: alias, alt: d.name && d.name !== alias ? d.name : '', value: '{skip}', site: HOST });
    cache = null; st(r.ok ? `LinForm will never fill “${alias}” on ${HOST}. (Why? → Undo)` : r.error, 9000);
  }

  function showRows(rows, mode, p) {
    const box = el('div'); const captured = mode === 'capture';
    const call = (m, arr) => linformFill(p.fields, p.custom, HOST, m, arr);
    const dl = document.createElement('datalist'); dl.id = 'lfrefs';                       // suggestions: type "user" -> {username}
    const ren = {}; for (const c of p.custom) if (c.builtin && c.bkey) ren[c.bkey] = c.label;
    for (const [k, label0] of BUILTIN) if (p.fields[k]) { const label = ren[k] || label0; const o = document.createElement('option'); o.value = '{' + k + '}';
      o.label = k === 'password' ? label : `${label} = ${String(p.fields[k]).slice(0, 28)}`; dl.append(o); }
    for (const c of p.custom) if (c.value && !c.site && !c.builtin && !isSkipRow(c)) { const o = document.createElement('option'); o.value = '{' + String(c.label).trim() + '}';
      o.label = String(c.label).trim(); dl.append(o); }
    box.append(dl);
    box.append(el('div', 'phead', captured ? 'Save what you typed on this page' : 'Teach LinForm these fields'),
               el('div', 'sub', captured ? 'Tick the answers to remember. Passwords are never captured.' : 'Tick a field, enter the value to use, then Save. Typing a profile field name (username, email, first name…) links to that field, so it stays up to date.'));
    const items = []; let headed = '';
    if (!captured) rows = [...rows].sort((a, b) => (a.status === 'handled') - (b.status === 'handled'));
    const anyHandled = rows.some(r => r.status === 'handled'), anyNeeds = rows.some(r => r.status === 'needs');
    for (const r of rows) {
      if (!captured && anyHandled && anyNeeds && r.status !== headed) {
        headed = r.status; box.append(el('div', 'sub', r.status === 'needs' ? 'LinForm has no rule for these:' : 'LinForm already fills these (e.g. you cleared them). Type a value only to use a different one here:'));
      }
      const row = el('div', 'row'), tick = document.createElement('input'); tick.type = 'checkbox'; tick.checked = captured;
      const alias = document.createElement('input'); alias.type = 'text'; alias.value = r.alias; alias.title = 'Match words (comma-separated)';
      let val;
      if (r.type === 'checkbox') { val = document.createElement('select'); ['yes', 'no'].forEach(v => val.add(new Option(v, v))); }
      else if (r.options && r.options.length) { val = document.createElement('select'); val.add(new Option('— choose —', '')); r.options.forEach(o => val.add(new Option(o, o))); }
      else { val = document.createElement('input'); val.type = 'text'; val.placeholder = 'Value, or a field name e.g. username'; val.setAttribute('list', 'lfrefs'); }
      if (r.value) { if (val.tagName === 'SELECT' && ![...val.options].some(o => o.value === r.value)) val.add(new Option(r.value, r.value)); val.value = r.value; }
      const pv = el('div', 'pv'), isText = val.tagName === 'INPUT';
      if (isText) {
        const refresh = () => {
          const raw = val.value, ref = call('reference', [raw])[0], res = call('expand', [ref])[0];
          pv.textContent = !/\{[^{}]+\}/.test(ref) ? '' : res === ref ? '→ unknown field name' : `→ ${ref}  =  ${/\{password\}/i.test(ref) ? '••••••••' : res || '(empty in your profile)'}`;
        };
        val.addEventListener('input', refresh); refresh();
      }
      row.append(tick, alias, val, el('div', 't', `${r.label || r.name || '(unnamed)'} · ${r.type}` + (r.status === 'handled' ? ` — fills “${r.preview}” (${r.via})` : r.note ? ` — ${r.note}` : '')), pv);
      box.append(row); items.push({ tick, alias, val, isText });
    }
    const foot = el('div', 'foot'), lab = el('label'), site = document.createElement('input'); site.type = 'checkbox'; site.checked = true;
    lab.append(site, ` Only on ${HOST}`);
    const go = el('button', 'pri', 'Save selected'), close = el('button', null, 'Close'); close.onclick = closePanel;
    go.onclick = async () => {
      let ok = 0;
      for (const it of items) {
        if (!it.tick.checked || !it.alias.value.trim() || !it.val.value.trim()) continue;
        const r = await bg({ cmd: 'add_custom', id: activeId, label: it.alias.value.trim(), value: it.isText ? call('reference', [it.val.value])[0] : it.val.value, site: site.checked ? HOST : '' });
        if (!r.ok) { st(r.error, 0); return; } ok++;
      }
      cache = null; closePanel(); st(ok ? `Saved ${ok} field${ok > 1 ? 's' : ''} to your profile.` : 'Nothing ticked / no value entered.');
    };
    foot.append(lab, go, close); box.append(foot);
    if (!captured) {
      const arow = el('label', 'sub'), auto = document.createElement('input'); auto.type = 'checkbox'; auto.checked = autoScan;
      auto.onchange = () => { autoScan = auto.checked; store.set({ autoScan }); };
      arow.append(auto, ' Scan automatically after Fill'); box.append(arow);
    }
    openPanel(box);
  }
  async function doRows(mode) {
    closePanel(); const p = await getProfile(); if (!p) return;
    const rows = linformFill(p.fields, p.custom, HOST, mode === 'scan' ? 'scanall' : mode);
    if (!rows.length) { st(mode === 'scan' ? 'No empty fields left on this page.' : 'Nothing new to save — type some answers first.'); return; }
    showRows(rows, mode, p);
  }

  // ---------- search → insert into last clicked field
  const mask = (k, v) => k === 'password' ? '••••••••' : String(v).slice(0, 40);
  async function runSearch() {
    const p = await getProfile(); if (!p || !root) return;
    const q = $('q').value.trim().toLowerCase(), out = [];
    const ren = {}; for (const c of p.custom) if (c.builtin && c.bkey) ren[c.bkey] = c.label;     // names you gave the Details fields
    for (const [k, label] of BUILTIN) if (p.fields[k]) out.push({ label: ren[k] || label, k, v: p.fields[k], all: label });
    for (const c of p.custom) {
      if (!c.value || c.builtin || isSkipRow(c)) continue;
      if (c.site && !HOST.includes(String(c.site).toLowerCase().replace(/^www\./, '').trim())) continue;
      out.push({ label: String(c.label).split(',')[0].trim(), k: 'custom', v: c.value, all: c.label + ' ' + (c.alt || '') });
    }
    const hits = out.filter(o => !q || (o.label + ' ' + (o.all || '')).toLowerCase().includes(q)).slice(0, 12);
    if (!hits.length) { closePanel(); return; }
    const resolved = linformFill(p.fields, p.custom, HOST, 'expand', hits.map(h => h.v)), box = el('div');
    hits.forEach((h, i) => {
      const it = el('div', 'item'), secret = h.k === 'password' || /\{password\}/i.test(h.v);
      it.append(el('span', null, h.label), el('span', null, secret ? '••••••••' : String(resolved[i]).slice(0, 40)));
      it.onclick = () => insert(resolved[i]); box.append(it);
    });
    openPanel(box);
  }
  function setVal(t, v) {
    if (t.tagName === 'SELECT') {
      const w = String(v).toLowerCase(), o = [...t.options];
      let j = o.findIndex(x => x.text.trim().toLowerCase() === w || x.value.toLowerCase() === w);
      if (j < 0) j = o.findIndex(x => x.text.toLowerCase().includes(w)); if (j < 0) return false; t.selectedIndex = j;
    } else {
      const proto = t.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(t, v);
    }
    ['input', 'change'].forEach(e => t.dispatchEvent(new Event(e, { bubbles: true }))); return true;
  }
  function insert(v) {
    closePanel();
    if (lastFocus && document.contains(lastFocus) && setVal(lastFocus, v)) { st('Inserted.'); return; }
    navigator.clipboard.writeText(String(v)).then(() => st('Click a field first — value copied to clipboard instead.'), () => st('Click a field on the page first.'));
  }
  document.addEventListener('focusin', e => { const t = e.target; if (t && t !== hostEl && t.matches && t.matches('input,textarea,select')) lastFocus = t; }, true);
  document.addEventListener('mousedown', e => { if (root && e.target !== hostEl) closePanel(); }, true);

  // ---------- password generator
  function showGenerator() {
    const box = el('div', 'gen'); box.append(el('div', 'phead', 'Password generator'));
    const out = document.createElement('input'); out.type = 'text'; out.readOnly = true;
    const len = document.createElement('input'); len.type = 'range'; len.min = 8; len.max = 64; len.value = 16;
    const lenL = el('span', null, '16'); const opts = el('div', 'opts');
    const sets = { 'A-Z': 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'a-z': 'abcdefghijklmnopqrstuvwxyz', '0-9': '0123456789', '!@#': '!@#$%^&*()-_=+[]{};:,.?' };
    const boxes = {}; for (const k in sets) { const l = el('label'), c = document.createElement('input'); c.type = 'checkbox'; c.checked = true; boxes[k] = c; l.append(c, ' ' + k); opts.append(l); }
    const rnd = n => { const b = new Uint32Array(1), lim = Math.floor(0xFFFFFFFF / n) * n; do crypto.getRandomValues(b); while (b[0] >= lim); return b[0] % n; };
    const gen = () => {
      const on = Object.keys(sets).filter(k => boxes[k].checked); if (!on.length) { out.value = ''; return; }
      const all = on.map(k => sets[k]).join(''), L = +len.value, chars = on.map(k => sets[k][rnd(sets[k].length)]);
      while (chars.length < L) chars.push(all[rnd(all.length)]);
      for (let i = chars.length - 1; i > 0; i--) { const j = rnd(i + 1); [chars[i], chars[j]] = [chars[j], chars[i]]; }
      out.value = chars.join(''); lenL.textContent = L;
    };
    len.oninput = gen; Object.values(boxes).forEach(c => c.onchange = gen);
    const foot = el('div', 'foot'), again = el('button', null, 'Regenerate'), copy = el('button', null, 'Copy'), use = el('button', 'pri', 'Fill password fields');
    again.onclick = gen;
    copy.onclick = () => navigator.clipboard.writeText(out.value).then(() => st('Copied (clear your clipboard when done).'), () => st('Copy failed.'));
    use.onclick = () => {
      let n = 0;
      for (const f of document.querySelectorAll('input[type=password]')) { const r = f.getBoundingClientRect(); if (r.width && r.height && !f.disabled && !f.readOnly && setVal(f, out.value)) n++; }
      closePanel(); st(n ? `Put the password in ${n} field${n > 1 ? 's' : ''}. Save it somewhere before you submit!` : 'No password field found.');
    };
    foot.append(again, copy, use); const row = el('div'); row.append('Length ', lenL, len);
    box.append(out, row, opts, foot); gen(); openPanel(box);
  }

  // ---------- lifecycle
  chrome.storage.onChanged.addListener(ch => { if (ch.barOn) evaluate(); if (ch.barLayout) { layout = ch.barLayout.newValue || {}; applyLayout(); } if (ch.autoScan) autoScan = ch.autoScan.newValue !== false; });
  window.addEventListener('resize', () => applyLayout());
  document.addEventListener('keydown', e => { if (editing && e.key === 'Escape') setEditing(false); }, true);
  chrome.runtime.onMessage.addListener(m => { if (m && m.lfFill) doFill(); });          // Alt+Shift+F (works with the toolbar off too)
  evaluate();
})();

