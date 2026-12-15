// Shared by the desktop app and the browser extension. Injected into the page: must be self-contained.
// mode "fill" -> number of fields filled; "scan" -> fields the profile can't fill yet; "capture" -> fields the user typed that the profile doesn't know;
// "expand" / "reference" -> resolve / create {field} references in the strings of `extra` (no page access).
function linformFill(fields, custom, host, mode, extra) {
  host = String(host || '').toLowerCase().replace(/^www\./, '');
  mode = mode || 'fill';
  fields = fields || {};
  const clean = s => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const tidyLabel = s => clean(s).replace(/\s*[\(\[]\s*(required|optional|mandatory)\s*[\)\]]/gi, '').replace(/\s*\*+\s*/g, ' ').replace(/[:：]+\s*$/, '').trim();
  const norm = s => String(s == null ? '' : s).toLowerCase().replace(/[^a-z0-9\u0980-\u09ff]+/g, '');
  const truthy = v => /^(1|y|yes|true|on|checked|agree|✓)$/i.test(clean(v));

  const AC = {
    'email':'email','username':'username','new-password':'password','current-password':'password',
    'given-name':'firstName','family-name':'lastName','name':'fullName','tel':'phone','url':'website',
    'organization':'company','organization-title':'jobTitle','street-address':'address',
    'address-line1':'address','address-level2':'city','address-level1':'state',
    'postal-code':'zip','country-name':'country','country':'country'
  };
  const RULES = [
    ['email', /e.?mail/i], ['password', /pass(word)?|pwd/i],
    ['firstName', /first.?name|fname|given.?name/i], ['lastName', /last.?name|lname|surname|family.?name/i],
    ['username', /user.?name|user.?id|login|handle|nick/i], ['phone', /phone|mobile|\btel\b|whatsapp/i],
    ['website', /website|web.?site|\burl\b|homepage|web.?address/i], ['bio', /(business|company|organi[sz]ation|site|server|service|product|listing)s?\s+(description|summary|overview)/i],   // "Business description" is a bio, not a company name
    ['company', /company|organi[sz]ation|business/i],
    ['jobTitle', /job|\btitle\b|position|occupation/i], ['zip', /zip|postal|post.?code/i],
    ['city', /city|town/i], ['state', /state|province|division|region/i], ['country', /country|nation/i],
    ['address', /address|street/i], ['fullName', /full.?name|your.?name|real.?name|display.?name/i],
    ['bio', /\bbio\b|about|description|summary|message|tell us|signature/i]
  ];
  const SKIP = ['hidden','submit','button','reset','file','image','range','color','search'];
  const CAPTCHA = /captcha|security.?code|verification.?code|one.?time|\botp\b/i;
  const HONEY = /honey|(^|[_\-])hp([_\-]|$)|\btrap\b|do.?not.?fill|leave.?blank|ohnohoney/i;

  // ---- custom entries applicable to this site (site-specific ones win)
  const applicable = (custom || [])
    .filter(c => c && c.label && c.value !== undefined && c.value !== null && String(c.value) !== '')   // empty rows are ignored
    .filter(c => !c.site || host.includes(String(c.site).toLowerCase().replace(/^www\./, '').trim()))
    .sort((a, b) => (b.site ? 1 : 0) - (a.site ? 1 : 0));
  const isSkip = c => String(c.value).trim().toLowerCase() === '{skip}';
  const skipRows = applicable.filter(isSkip), fillRows = applicable.filter(c => !isSkip(c));
  const siteOff = skipRows.some(c => String(c.label).trim() === '*');          // "*" + {skip} + this site = LinForm does nothing here
  // Field name + "other matching strings" (comma-separated). Best match wins, not the first row in the list.
  const aliases = c => (String(c.label) + ',' + String(c.alt || '')).split(',').map(norm).filter(a => a.length >= 2);
  function score(parts, c) {
    let best = 0;
    for (const raw of parts) {
      const p = norm(raw); if (!p) continue;
      for (const a of aliases(c)) {
        const sc = p === a ? 100 + a.length                                   // field is named exactly this
          : a.length <= 4 ? 0                                                  // very short words (name, url…) only match exactly
          : (p.startsWith(a) || p.endsWith(a)) ? 50 + a.length
          : p.includes(a) ? 10 + a.length : 0;
        if (sc > best) best = sc;
      }
    }
    return best;
  }
  function matchIn(rows, src) {
    const parts = Array.isArray(src) ? src : [src];
    let best = null, top = 0;
    for (const c of rows) { const sc = score(parts, c); if (sc > top) { top = sc; best = c; } }      // ties: site-specific rows first, then list order
    return best;
  }
  const matchCustom = src => matchIn(fillRows, src);
  const fieldSkips = skipRows.filter(c => String(c.label).trim() !== '*');
  function skipRuleFor(el, type) {          // the "never fill this field here" row that matches this element (null = none)
    if (!fieldSkips.length) return null;
    return type === 'radio' ? matchIn(fieldSkips, groupText(el)) : (matchIn(fieldSkips, parts(el)) || matchIn(fieldSkips, near(el)));
  }

  // ---- value references: "{username}", "{first name}", "{nickname}" are replaced by the CURRENT profile value
  const REF = { fullname:'fullName', firstname:'firstName', givenname:'firstName', lastname:'lastName', surname:'lastName',
    familyname:'lastName', email:'email', emailaddress:'email', username:'username', password:'password', phone:'phone',
    phonenumber:'phone', website:'website', websiteurl:'website', company:'company', companyorganization:'company',
    organization:'company', jobtitle:'jobTitle', address:'address', city:'city', state:'state', statedivision:'state',
    zip:'zip', zipcode:'zip', postalcode:'zip', country:'country', bio:'bio', biodescription:'bio' };
  function lookup(token, depth) {
    const n = norm(token), key = REF[n];
    if (key && fields[key]) return expand(fields[key], depth + 1);
    const c = fillRows.find(x => norm(x.label) === n && String(x.value) !== '' && x.value !== '{' + token + '}');
    if (c) return expand(c.value, depth + 1);
    return key ? '' : null;                              // known field with no value -> empty; unknown name -> leave text alone
  }
  function expand(v, depth) {
    v = String(v == null ? '' : v);
    if (depth > 3 || v.indexOf('{') < 0) return v;
    return v.replace(/\{([^{}]+)\}/g, (m, t) => { const r = lookup(t.trim(), depth); return r == null ? m : r; });
  }
  function toRef(v) {                                    // bare "username" -> "{username}" (only for exact field names)
    const t = String(v == null ? '' : v).trim(), n = norm(t);
    if (!t || /^\{.*\}$/.test(t)) return v;
    if (REF[n]) return '{' + REF[n] + '}';
    if (/^(skip|dontfill|donotfill|neverfill|leaveblank|ignore)$/.test(n)) return '{skip}';        // typed "skip" -> a never-fill rule
    const c = fillRows.find(x => norm(x.label) === n && String(x.value) !== '');
    return c ? '{' + clean(c.label) + '}' : v;
  }
  if (mode === 'expand') return (extra || []).map(v => expand(v, 0));
  if (mode === 'reference') return (extra || []).map(toRef);

  // ---- text around a field
  function visible(el) {
    const r = el.getBoundingClientRect();
    if (!r.width && !r.height) return false;
    const cs = getComputedStyle(el);
    return !(cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0');
  }
  function usable(el) {
    if (visible(el)) return true;
    const t = (el.type || '').toLowerCase();
    return (t === 'checkbox' || t === 'radio') && [...(el.labels || [])].some(visible);
  }
  function labelsOf(el) {
    const out = [];
    if (el.labels) for (const l of el.labels) out.push(tidyLabel(l.textContent));
    const lb = el.getAttribute('aria-labelledby');
    if (lb) lb.split(/\s+/).forEach(i => { const n = document.getElementById(i); if (n) out.push(tidyLabel(n.textContent)); });
    return out.filter(Boolean);
  }
  const parts = el => [el.name, el.id, el.placeholder, el.getAttribute('aria-label'), el.title, ...labelsOf(el)].filter(Boolean);
  const hay = el => parts(el).join(' ').replace(/[_\-\[\]]/g, ' ');
  function near(el) {           // labels in table / dl / div layouts that aren't linked with for=""
    const out = [];
    const grab = n => {
      if (!n) return; const t = tidyLabel(n.textContent);
      if (t && t.length <= 80 && !n.querySelector('input,select,textarea')) out.push(t);
    };
    let n = el;
    for (let i = 0; i < 4 && n && n !== document.body; i++) {
      grab(n.previousElementSibling);
      n = n.parentElement;
      // a wrapper's own label only counts when the wrapper holds just this one field (not a whole flat form)
      if (n && n.querySelectorAll('input:not([type=hidden]),select,textarea').length === 1) {
        const l = n.querySelector(':scope > label, :scope > dt, :scope > th, :scope > legend'); if (l && !l.contains(el)) grab(l);
      }
    }
    const td = el.closest('td'); if (td) grab(td.previousElementSibling);
    const dd = el.closest('dd'); if (dd) grab(dd.previousElementSibling);
    return out;
  }
  function groupText(r) {
    const fs = r.closest('fieldset'), lg = fs && fs.querySelector('legend');
    return [r.name, lg && clean(lg.textContent), ...near(fs || r.parentElement || r)].filter(Boolean);
  }
  const optLabel = el => labelsOf(el).join(' ') || el.value;

  function textGuess(el) {            // what do the words around the field say? (visible label first, then aria, name/id, placeholder, nearby text)
    const tidy = x => String(x || '').replace(/[_\-\[\]]/g, ' ');
    const named = [['label', labelsOf(el).join(' ')], ['aria label', [el.getAttribute('aria-label'), el.title].filter(Boolean).join(' ')],
                   ['name/id', [el.name, el.id].filter(Boolean).join(' ')], ['placeholder', el.placeholder], ['nearby text', near(el).join(' ')]];
    for (const [src, raw] of named) {
      const txt = tidy(raw); if (!txt.trim()) continue;
      for (const [k, re] of RULES) if (re.test(txt)) { textGuess.src = src; return k; }
    }
    const ps = [el.name, el.id, el.placeholder, el.getAttribute('aria-label'), ...labelsOf(el), ...near(el)];
    if (ps.some(x => norm(x) === 'name')) { textGuess.src = 'field called "name"'; return 'fullName'; }
    textGuess.src = ''; return null;
  }
  function classify(el) {
    classify.src = '';
    const t = (el.type || '').toLowerCase();
    if (t === 'email') { classify.src = 'email box'; return 'email'; }
    if (t === 'password') { classify.src = 'password box'; return 'password'; }
    const tg = textGuess(el), tsrc = textGuess.src;
    const ac = (el.getAttribute('autocomplete') || '').split(/\s+/).pop();
    if (AC[ac] && !(AC[ac] === 'username' && tg === 'email')) { classify.src = 'autocomplete=' + ac; return AC[ac]; }   // sites often tag the email box autocomplete="username"
    if (t === 'tel') { classify.src = 'phone box'; return 'phone'; }
    if (t === 'url') { classify.src = 'url box'; return 'website'; }
    classify.src = tsrc; return tg;
  }
  const TAGBOX = '[class*="tagify" i],[class*="tagsinput" i],[class*="tags-input" i],[class*="tag-input" i],[class*="taginput" i],[class*="chips" i],[class*="select2" i],[class*="selectize" i],[class*="multiselect" i]';
  const tooLongFor = (el, v) => el.tagName === 'INPUT' && (/\n/.test(v) || v.length > 240 || (el.maxLength > 0 && v.length > el.maxLength));
  const KEYNAME = { fullName: 'Full name', firstName: 'First name', lastName: 'Last name', email: 'Email', username: 'Username', password: 'Password',
    phone: 'Phone', website: 'Website', company: 'Company', jobTitle: 'Job title', address: 'Address', city: 'City', state: 'State', zip: 'Postal code', country: 'Country', bio: 'Bio' };
  function builtinValue(k) {          // a blank "Full name" falls back to first + last name, then the username
    let v = expand(fields[k], 0);
    if (!v && k === 'fullName') v = (expand(fields.firstName, 0) + ' ' + expand(fields.lastName, 0)).trim() || expand(fields.username, 0);
    return v;
  }

  // ---- what would we do with this element?  null = nothing
  function plan(el, type) {
    plan.why = '';
    if (siteOff) return { act: 'none', skipped: true, off: true, why: 'you switched LinForm off for this site' };
    const sk = skipRuleFor(el, type);
    if (sk) return { act: 'none', skipped: true, why: `you told LinForm not to fill this here (rule “${sk.label}”)`, rule: sk.label };
    if (type === 'checkbox') {
      const c = matchCustom(parts(el)) || matchCustom(near(el));
      if (!c) { plan.why = 'no custom row matches this checkbox'; return null; }
      return { act: 'check', want: truthy(c.value), via: `custom row "${c.label}"` };
    }
    if (type === 'radio') {
      const c = matchCustom(groupText(el));
      if (!c) { plan.why = 'no custom row matches this radio group'; return null; }
      const want = norm(c.value);
      return (norm(optLabel(el)) === want || norm(el.value) === want) ? { act: 'radio', via: `custom row "${c.label}"` } : { act: 'none', why: 'another option of this group is chosen' };
    }
    if (el.value && el.tagName !== 'SELECT') return { act: 'none', why: 'it already contains text (LinForm never overwrites)' };
    const c = matchCustom(parts(el)) || matchCustom(near(el));
    if (c) {
      const v = expand(c.value, 0);
      if (v) {
        if (tooLongFor(el, v)) return { act: 'none', why: `row "${c.label}" matches, but its value is too long for a single-line box` };
        return { act: 'set', value: v, via: c.builtin ? `your name "${c.label}"` : `custom row "${c.label}"`, secret: !!fields.password && v === expand(fields.password, 0) };
      }
    }
    const k = classify(el), src = classify.src;
    if (!k) { plan.why = 'no custom row and no built-in guess matches this field'; return null; }
    const fv = builtinValue(k);
    if (!fv) { plan.why = `looks like "${KEYNAME[k]}" (${src}) but your profile has no value for it`; return null; }
    if (el.closest(TAGBOX)) return { act: 'none', why: `looks like "${KEYNAME[k]}" but it sits in a tag/chips box, which LinForm leaves alone` };
    if (tooLongFor(el, fv)) return { act: 'none', why: `looks like "${KEYNAME[k]}" (${src}) but the value is too long for a single-line box` };
    return { act: 'set', value: fv, via: `built-in ${KEYNAME[k]} (${src})`, secret: k === 'password' };
  }
  function setVal(el, v) {
    if (el.tagName === 'SELECT') {
      const want = clean(v).toLowerCase(), o = [...el.options];
      let j = o.findIndex(x => clean(x.text).toLowerCase() === want || x.value.toLowerCase() === want);
      if (j < 0) j = o.findIndex(x => clean(x.text).toLowerCase().includes(want));
      if (j < 0) return false;
      el.selectedIndex = j;
    } else {
      const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(el, v);
    }
    ['input', 'change', 'blur'].forEach(e => el.dispatchEvent(new Event(e, { bubbles: true })));
    return true;
  }

  function describe(el, type) {
    const lg = type === 'radio' && el.closest('fieldset') && el.closest('fieldset').querySelector('legend');
    let label = type === 'radio' ? (lg ? tidyLabel(lg.textContent) : clean(near(el.closest('fieldset') || el.parentElement || el)[0] || el.name))
      : (labelsOf(el)[0] || clean(el.getAttribute('aria-label')) || clean(el.placeholder) || near(el)[0] || el.name || el.id || '');
    label = clean(label).replace(/[*:：]+$/, '').trim();
    const rowType = el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : type || 'text';
    const options = type === 'radio'
      ? [...document.querySelectorAll('input[type=radio]')].filter(r => r.name === el.name).map(optLabel)
      : el.tagName === 'SELECT' ? [...el.options].map(o => clean(o.text)).filter(Boolean).slice(0, 40) : [];
    return { label, name: el.name || el.id || '', type: rowType, options,
             alias: label && label.length <= 40 ? label : (el.name || el.id || label) };
  }
  function known(el, type) {          // would the profile fill this field if it were empty?
    if (type === 'checkbox') return !!(matchCustom(parts(el)) || matchCustom(near(el)));
    if (type === 'radio') return !!matchCustom(groupText(el));
    if (matchCustom(parts(el)) || matchCustom(near(el))) return true;
    const k = classify(el); return !!(k && fields[k]);
  }

  if (mode === 'siteoff') return siteOff;                              // is LinForm switched off for this site?
  if (mode === 'describe') return describe(extra, (extra.type || '').toLowerCase());     // label / name / alias of ONE element (used by the "Skip…" picker)

  if (mode === 'next') {
    if (siteOff) return '';            // after a fill: jump to the first empty REQUIRED box or captcha so you can just type it
    const REQ = /\*|\(\s*required\s*\)|\brequired\b|mandatory/i, HUMAN = /captcha|human|robot|security.?code|verification|solve|prove/i;
    const raw = el => [...(el.labels || [])].map(l => l.textContent).join(' ') + ' ' + [el.getAttribute('aria-label'), el.placeholder].filter(Boolean).join(' ') + ' ' +
      (el.closest('td') && el.closest('td').previousElementSibling ? el.closest('td').previousElementSibling.textContent : '') + ' ' +
      (el.previousElementSibling && !el.previousElementSibling.querySelector('input,select,textarea') ? el.previousElementSibling.textContent : '') + ' ' +
      (el.parentElement && el.parentElement.querySelectorAll('input,select,textarea').length === 1 ? clean(el.parentElement.textContent).slice(0, 160) : '');   // "Are you human? Solve 3+4 [box]"
    for (const el of document.querySelectorAll('input, textarea, select')) {
      const type = (el.type || '').toLowerCase();
      if (el.disabled || el.readOnly || SKIP.includes(type) || type === 'checkbox' || type === 'radio' || !usable(el)) continue;
      if (HONEY.test((el.name || '') + ' ' + (el.id || '')) || skipRuleFor(el, type)) continue;
      const empty = el.tagName === 'SELECT' ? (el.selectedIndex <= 0 && (!el.value || /^(select|choose|please|-)/i.test(clean((el.options[el.selectedIndex] || {}).text)))) : !el.value;
      if (!empty) continue;
      const text = raw(el) + ' ' + near(el).join(' ');
      if (!(el.required || el.getAttribute('aria-required') === 'true' || REQ.test(raw(el)) || HUMAN.test(text) || CAPTCHA.test(hay(el)))) continue;
      el.scrollIntoView({ block: 'center', behavior: 'smooth' });
      try { el.focus({ preventScroll: true }); } catch (e) {}
      const old = el.style.outline; el.style.outline = '2px solid #2563eb'; setTimeout(() => { el.style.outline = old; }, 2500);
      const d = describe(el, type), pt = el.parentElement && el.parentElement.querySelectorAll('input,select,textarea').length === 1 ? clean(el.parentElement.textContent).slice(0, 60) : '';
      return (d.label && d.label !== el.name && d.label !== el.id ? d.label : (pt || el.placeholder || d.label)) || 'the next box';
    }
    return '';
  }

  if (mode === 'scanall') {          // every empty field on the page: 'needs' a rule, or 'handled' (LinForm would fill it; you may have cleared it)
    const out = [], seen = new Set();
    for (const el of document.querySelectorAll('input, textarea, select')) {
      const type = (el.type || '').toLowerCase();
      if (el.disabled || SKIP.includes(type) || !usable(el) || HONEY.test((el.name || '') + ' ' + (el.id || '')) || CAPTCHA.test(hay(el))) continue;
      if (type !== 'checkbox' && type !== 'radio' && type !== 'password' && el.readOnly) continue;
      if (type === 'radio') {
        const gk = (el.form ? 'f' : '') + el.name; if (seen.has(gk)) continue; seen.add(gk);
        if ([...document.querySelectorAll('input[type=radio]')].some(r => r.name === el.name && r.checked)) continue;
      } else if (type === 'checkbox') { if (el.checked) continue; }
      else if (el.tagName === 'SELECT') { if (!(el.selectedIndex <= 0 && (!el.value || /^(select|choose|please|-)/i.test(clean((el.options[el.selectedIndex] || {}).text))))) continue; }
      else if (el.value) continue;
      const p = plan(el, type);
      if (p && p.skipped) continue;
      const d = describe(el, type); let status = 'needs', via = '', preview = '', note = '';
      if (type === 'radio') { const c = matchCustom(groupText(el)); if (c) { status = 'handled'; via = `custom row "${c.label}"`; preview = clean(c.value); } }
      else if (p && (p.act === 'set' || p.act === 'check')) { status = 'handled'; via = p.via; preview = p.act === 'set' ? (p.secret ? '••••••••' : String(p.value).replace(/\s+/g, ' ').slice(0, 30)) : (p.want ? 'tick' : 'untick'); }
      else if (p && p.act === 'none') note = p.why;
      out.push(Object.assign(d, { status, via, preview, note }));
    }
    return out;
  }

  if (mode === 'explain') {
    const out = [];
    for (const el of document.querySelectorAll('input, textarea, select')) {
      const type = (el.type || '').toLowerCase();
      if (SKIP.includes(type) || !usable(el)) continue;
      const d = describe(el, type); let why, p = null;
      if (el.disabled) why = '✗ skipped: the page has this field disabled (it may switch on after you fill another box — click Fill again)';
      else if (HONEY.test((el.name || '') + ' ' + (el.id || ''))) why = '✗ skipped: looks like a hidden bot trap';
      else if (type !== 'checkbox' && type !== 'radio' && type !== 'password' && el.readOnly) why = '✗ skipped: read-only field';
      else if (CAPTCHA.test(hay(el))) why = '✗ skipped: looks like a captcha / code field';
      else {
        p = plan(el, type);
        if (p && p.act === 'set') why = `✓ fills ${p.secret ? '••••••••' : '“' + String(p.value).replace(/\s+/g, ' ').slice(0, 30) + '”'} — ${p.via}`;
        else if (p && (p.act === 'check' || p.act === 'radio')) why = `✓ ${p.act === 'check' ? (p.want ? 'ticks' : 'unticks') : 'chooses'} it — ${p.via}`;
        else if (p && p.act === 'none') why = '– left alone: ' + p.why;
        else why = '– nothing to fill: ' + plan.why;
      }
      out.push({ label: d.label || d.name || '(unnamed)', type: d.type, why, alias: d.alias || d.name || '', rule: (p && p.rule) || '', off: !!(p && p.off), nm: d.name || '' });
    }
    return out;
  }

  let n = 0; const rows = []; const seenRadio = new Set();
  for (const el of document.querySelectorAll('input, textarea, select')) {
    const type = (el.type || '').toLowerCase();
    if (el.disabled || SKIP.includes(type) || !usable(el) || HONEY.test((el.name || '') + ' ' + (el.id || ''))) continue;
    if (type !== 'checkbox' && type !== 'radio' && type !== 'password' && el.readOnly) continue;
    if (CAPTCHA.test(hay(el))) continue;

    if (mode === 'capture') {         // what did the user type that the profile doesn't know?
      if (type === 'password') continue;
      let val = '';
      if (type === 'checkbox') { if (!el.checked) continue; val = 'yes'; }
      else if (type === 'radio') { if (!el.checked) continue; val = optLabel(el); }
      else if (el.tagName === 'SELECT') { if (el.selectedIndex <= 0 || !clean(el.value)) continue; val = clean(el.options[el.selectedIndex].text); }
      else { val = clean(el.value); if (!val) continue; }
      if (siteOff || skipRuleFor(el, type) || known(el, type)) continue;
      rows.push(Object.assign(describe(el, type), { value: val }));
      continue;
    }

    const p = plan(el, type);
    if (mode === 'fill') {
      if (!p || p.act === 'none') continue;
      if (p.act === 'check') { if (el.checked !== p.want) el.click(); n++; }
      else if (p.act === 'radio') { if (!el.checked) el.click(); n++; }
      else if (setVal(el, p.value)) n++;
      continue;
    }
    // ---- scan mode
    if (p && p.skipped) continue;                                              // you said never to fill it: don't offer it
    if (type === 'radio' && matchCustom(groupText(el))) continue;             // group already has a rule
    if (p && p.act !== 'none') continue;                                       // already handled
    if (type === 'radio') {
      const gk = (el.form ? 'f' : '') + el.name; if (seenRadio.has(gk)) continue; seenRadio.add(gk);
    } else if (el.value && el.tagName !== 'SELECT') continue;
    rows.push(describe(el, type));
  }
  return mode === 'fill' ? n : rows;
}

