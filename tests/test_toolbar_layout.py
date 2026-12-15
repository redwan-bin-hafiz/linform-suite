import sys, os, json, tempfile
os.environ.pop("LINFORM_BROWSER", None)
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); view = QWebEngineView(); view.resize(1500, 700); view.show()
open("/tmp/tl_case.html", "w").write("<html><body style='margin:0'><h3>page</h3><input id=u></body></html>")
profile = {"name": "R", "fields": {"username": "u1"}, "custom": []}
stub = "window.__LINFORM_TEST=true; window.__msgs=[]; window.__store={}; window.__ls=[]; const PROFILE=%s;\n" % json.dumps(profile) + """
window.chrome={runtime:{onMessage:{addListener(f){}},lastError:null,id:'x',sendMessage:(m,cb)=>{ const q=m.linform||{}, c=q.cmd; window.__msgs.push(c);
 setTimeout(()=>cb&&cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'Redwan'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>{ const ks=Array.isArray(k)?k:[k]; const o={}; ks.forEach(x=>{ if(x in window.__store) o[x]=window.__store[x]; }); cb(o); },
  set:(o,cb)=>{ const ch={}; for(const k in o){ ch[k]={newValue:o[k]}; window.__store[k]=o[k]; } window.__ls.forEach(f=>f(ch)); cb&&cb(); }}, onChanged:{addListener:f=>window.__ls.push(f)}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const find = () => [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName));
  let host = find(), R = host.shadowRoot; const $ = id => find().shadowRoot.getElementById(id);
  const items = () => [...find().shadowRoot.querySelectorAll('.it')];
  const box = it => ({ id: it.dataset.id, x: parseFloat(it.style.left), w: it.offsetWidth });
  const overlaps = () => { const b = items().map(box); for (let i = 0; i < b.length; i++) for (let j = i + 1; j < b.length; j++) if (b[i].x < b[j].x + b[j].w && b[j].x < b[i].x + b[i].w) return b[i].id + '/' + b[j].id; return ''; };
  const X = id => box(items().find(i => i.dataset.id === id)).x;
  const drag = async (id, dx) => { const it = items().find(i => i.dataset.id === id), x0 = it.getBoundingClientRect().left + 5;
    const ev = (t, x, tgt) => tgt.dispatchEvent(new PointerEvent(t, { clientX: x, clientY: 10, button: 0, bubbles: true, composed: true, pointerId: 1 }));
    ev('pointerdown', x0, it); ev('pointermove', x0 + dx / 2, window); ev('pointermove', x0 + dx, window); ev('pointerup', x0 + dx, window); await sleep(60); };
  await sleep(400);
  // ---- look: bigger text, same height
  const bar = $('bar'), fill = $('fill');
  out.font = getComputedStyle(fill).fontSize; out.barH = bar.getBoundingClientRect().height; out.btnH = fill.getBoundingClientRect().height; out.hostH = find().getBoundingClientRect().height;
  out.defaultOverlap = overlaps(); out.defaultX = Object.fromEntries(items().map(i => [i.dataset.id, box(i).x]));
  const last = items().map(box).sort((a, b) => b.x - a.x)[0]; out.rightEdge = Math.round(last.x + last.w); out.barW = bar.clientWidth;
  // ---- customize mode: clicking buttons does nothing, dragging moves
  $('cust').click(); await sleep(100); out.editing = bar.classList.contains('editing'); out.helpPanel = (R = find().shadowRoot).getElementById('panel').textContent.includes('Customize');
  const before = window.__msgs.length; $('fill').dispatchEvent(new MouseEvent('click', { bubbles: true })); items().find(i => i.dataset.id === 'fill').dispatchEvent(new MouseEvent('click', { bubbles: true })); await sleep(300);
  out.noActionWhileEditing = !window.__msgs.slice(before).includes('get');
  const fx = X('fill'); await drag('fill', 450); out.fillMoved = X('fill') - fx; out.afterDragOverlap = overlaps();
  out.saved = Object.keys(window.__store.barLayout || {}).sort().join(',');
  const target = X('fill'); await drag('scan', target - X('scan')); out.scanSnapped = Math.abs(X('scan') - target) > 0 && overlaps() === '';
  out.fullyInside = items().map(box).every(b => b.x >= 92 && b.x + b.w <= bar.clientWidth - 90 + 1);
  // ---- Esc leaves customize mode; buttons work again
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); await sleep(50); out.escExits = !bar.classList.contains('editing');
  const b2 = window.__msgs.length; $('fill').click(); await sleep(400); out.fillWorksAgain = window.__msgs.slice(b2).includes('get');
  // ---- layout survives hiding/showing the bar and reaches other tabs
  const saved = Object.assign({}, window.__store.barLayout); $('sw').checked = false; $('sw').dispatchEvent(new Event('change')); await sleep(200);
  window.__store.barOn = true; window.__ls.forEach(f => f({ barOn: { newValue: true } })); await sleep(500);
  out.persisted = items().every(i => Math.abs(box(i).x - saved[i.dataset.id]) < 1.5);
  const other = Object.assign({}, saved, { sync: saved.sync + 0 }); other.fill = 300; window.__store.barLayout = other; window.__ls.forEach(f => f({ barLayout: { newValue: other } })); await sleep(100);
  out.otherTab = Math.abs(X('fill') - 300) < 1.5;
  // ---- reset
  $('cust').click(); await sleep(100); [...find().shadowRoot.querySelectorAll('#panel button')].find(b => b.textContent === 'Reset layout').click(); await sleep(200);
  out.resetX = Object.fromEntries(items().map(i => [i.dataset.id, box(i).x])); out.resetStore = JSON.stringify(window.__store.barLayout);
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.load(QUrl("file:///tmp/tl_case.html")); lp.exec()
page = view.page(); page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: fin(r) if r else None)
def fin(r):
    tm.stop(); d = json.loads(r); bad = []
    def t(msg, good, info=""):
        print(("PASS " if good else "FAIL ") + msg + (f"   [{info}]" if not good and info != "" else "")); (bad.append(msg) if not good else None)
    t("text is 14px (was 12px)", d["font"] == "14px", d["font"])
    t("toolbar height is unchanged (31px) and buttons fit inside it", abs(d["barH"] - 31) < 0.6 and abs(d["hostH"] - 31) < 1.6 and d["btnH"] <= 26, f"bar {d['barH']} host {d['hostH']} button {d['btnH']}")
    t("default layout: nothing overlaps and everything fits the window", d["defaultOverlap"] == "" and d["rightEdge"] <= d["barW"] - 90, f"{d['defaultOverlap']} edge {d['rightEdge']} of {d['barW']}")
    t("the ⠿ button switches customize mode on (with help)", d["editing"] and d["helpPanel"])
    t("buttons do nothing while customizing", d["noActionWhileEditing"])
    t("dragging moves a button to the empty space", d["fillMoved"] > 300 and d["afterDragOverlap"] == "", d["fillMoved"])
    t("layout of ALL items is saved", d["saved"] == "fill,gen,prof,q,save,scan,skip,st,sync,why", d["saved"])
    t("dropping on another item snaps to a free spot (no overlap)", d["scanSnapped"])
    t("items stay inside the bar", d["fullyInside"])
    t("Esc leaves customize mode and buttons work again", d["escExits"] and d["fillWorksAgain"])
    t("layout survives hiding and showing the toolbar", d["persisted"])
    t("a layout saved in another tab is applied live", d["otherTab"])
    t("Reset layout returns to the default positions and clears the saved layout", d["resetX"] == d["defaultX"] and d["resetStore"] == "{}", d["resetStore"])
    print("ALL TOOLBAR LAYOUT TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(45000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

