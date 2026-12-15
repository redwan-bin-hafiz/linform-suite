const HOST = 'com.linform.host';
const $ = id => document.getElementById(id);
const native = msg => new Promise(res => chrome.runtime.sendNativeMessage(HOST, msg, r => {
  const e = chrome.runtime.lastError;
  res(e ? { ok: false, error: 'Helper not reachable: ' + e.message + ' (run install.sh and restart the browser)' } : r);
}));
const activeTab = () => new Promise(res => chrome.tabs.query({ active: true, currentWindow: true }, t => res(t[0])));
const inject = (tabId, args) => new Promise((res, rej) =>
  chrome.scripting.executeScript({ target: { tabId }, func: linformFill, args }, r => {
    const e = chrome.runtime.lastError; e ? rej(new Error(e.message)) : res(r && r[0] ? r[0].result : null);
  }));
const say = t => { $('msg').textContent = t; };
const hostOf = u => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return ''; } };

async function getProfile() {
  const r = await native({ cmd: 'get', id: $('profile').value });
  if (!r.ok) throw new Error(r.error); return r.profile;
}

async function init() {
  const st = await native({ cmd: 'status', launch: true });
  if (!st.ok) { $('dot').className = 'bad'; $('connText').textContent = st.error; return; }
  if (st.locked) { $('dot').className = 'bad'; $('connText').textContent = 'LinForm is locked — unlock it in the app.'; return; }
  const l = await native({ cmd: 'list' });
  if (!l.ok) { $('dot').className = 'bad'; $('connText').textContent = l.error; return; }
  $('dot').className = 'ok'; $('connText').textContent = 'Connected to LinForm app';
  $('ui').classList.remove('hidden');
  for (const p of l.profiles) { const o = document.createElement('option'); o.value = p.id; o.textContent = p.name; $('profile').appendChild(o); }
  const { last } = await new Promise(r => chrome.storage.local.get('last', r));
  $('profile').value = l.profiles.some(p => p.id === last) ? last : l.current;
}
$('profile').onchange = () => chrome.storage.local.set({ last: $('profile').value });

$('fill').onclick = async () => {
  try {
    const p = await getProfile(), tab = await activeTab();
    const n = await inject(tab.id, [p.fields, p.custom, hostOf(tab.url), 'fill']);
    say(n ? `Filled ${n} field${n > 1 ? 's' : ''}.` : 'Nothing to fill. Try "Scan page fields" to teach LinForm this form.');
  } catch (e) { say(e.message); }
};

$('scan').onclick = async () => {
  try {
    const p = await getProfile(), tab = await activeTab(), host = hostOf(tab.url);
    const rows = await inject(tab.id, [p.fields, p.custom, host, 'scanall']) || [];
    $('rows').innerHTML = ''; $('scanBox').classList.remove('hidden');
    if (!rows.length) { say('No unhandled fields on this page.'); return; }
    say(`${rows.filter(r => r.status === 'needs').length} field(s) need a rule, ${rows.filter(r => r.status === 'handled').length} already handled (empty).`);
    rows.forEach(r => $('rows').appendChild(rowUI(r, host, p)));
  } catch (e) { say(e.message); }
};

function rowUI(r, host, p) {
  const d = document.createElement('div'); d.className = 'r';
  const t = document.createElement('b'); t.textContent = r.label || r.name || '(unnamed)';
  const meta = document.createElement('small'); meta.textContent = `${r.type}${r.name ? ' · ' + r.name : ''}` + (r.status === 'handled' ? ` · LinForm fills “${r.preview}” (${r.via})` : '');
  d.append(t, meta);
  const alias = document.createElement('input'); alias.value = r.alias; alias.title = 'Match words (comma-separated)';
  let value;
  if (r.type === 'checkbox') { value = document.createElement('select'); ['yes', 'no'].forEach(v => value.add(new Option(v, v))); }
  else if (r.options && r.options.length) {
    value = document.createElement('select'); value.add(new Option('— choose —', ''));
    r.options.forEach(o => value.add(new Option(o, o)));
  } else { value = document.createElement('input'); value.placeholder = 'Value, or a field name e.g. username'; }
  const call = (m, arr) => linformFill(p.fields, p.custom, host, m, arr);
  const isText = value.tagName === 'INPUT', pv = document.createElement('small'); pv.style.cssText = 'display:block;color:#2563eb';
  if (isText) value.addEventListener('input', () => {
    const ref = call('reference', [value.value])[0], res = call('expand', [ref])[0];
    pv.textContent = !/\{[^{}]+\}/.test(ref) ? '' : res === ref ? '→ unknown field name' : `→ ${ref} = ${/\{password\}/i.test(ref) ? '••••••••' : res || '(empty in your profile)'}`;
  });
  const l1 = document.createElement('div'); l1.className = 'line'; l1.append(alias, value);
  const lab = document.createElement('label'), site = document.createElement('input');
  site.type = 'checkbox'; site.checked = true; lab.append(site, `Only on ${host || 'this site'}`);
  const save = document.createElement('button'); save.textContent = 'Save to profile';
  save.onclick = async () => {
    if (!value.value.trim() || !alias.value.trim()) { say('Enter match words and a value first.'); return; }
    const res = await native({ cmd: 'add_custom', id: $('profile').value, label: alias.value.trim(), value: isText ? call('reference', [value.value])[0] : value.value, site: site.checked ? host : '' });
    if (res.ok) { save.textContent = 'Saved ✓'; save.disabled = true; say('Saved. Click "Fill this page".'); } else say(res.error);
  };
  d.append(l1, pv, lab, save); return d;
}
async function initToggle() {
  const { barOn = true } = await new Promise(r => chrome.storage.local.get('barOn', r));
  $('barOn').checked = barOn;
  $('barOn').onchange = () => chrome.storage.local.set({ barOn: $('barOn').checked });
}
initToggle();
init();


