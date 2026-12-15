import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); view = QWebEngineView(); view.resize(1300, 700); view.show()
open("/tmp/stb_case.html", "w").write("""<html><body><form><label for=u>Username *</label><input id=u><label for=e>Email *</label><input id=e><label for=f>Fax</label><input id=f></form></body></html>""")
open("/tmp/stb_done.html", "w").write("""<html><body><form><label for=u>Username *</label><input id=u><label for=e>Email *</label><input id=e></form></body></html>""")
profile = {"name": "R", "fields": {"username": "Vipwinpgcom", "email": "bank@example.com"}, "custom": []}
stub = "window.__LINFORM_TEST=true; window.__store={}; window.__ls=[]; const PROFILE=%s;\n" % json.dumps(profile) + """
window.chrome={runtime:{onMessage:{addListener(f){}},lastError:null,id:'x',sendMessage:(m,cb)=>{ const c=(m.linform||{}).cmd;
 setTimeout(()=>cb&&cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'R'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>{ const ks=Array.isArray(k)?k:[k]; const o={}; ks.forEach(x=>{ if(x in window.__store) o[x]=window.__store[x]; }); cb(o); },
  set:(o,cb)=>{ const ch={}; for(const k in o){ ch[k]={newValue:o[k]}; window.__store[k]=o[k]; } window.__ls.forEach(f=>f(ch)); cb&&cb(); }}, onChanged:{addListener:f=>window.__ls.push(f)}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const find = () => [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName)); const R = () => find().shadowRoot, $ = id => R().getElementById(id);
  const panel = () => { const p = R().getElementById('panel'); return p.hidden ? '' : p.textContent; };
  await sleep(300);
  // 1) Fill -> scans by itself and offers the field LinForm has no rule for
  $('fill').click(); await sleep(1600);
  out.autoStatus = $('st').textContent; out.autoPanel = panel();
  // 2) you clear a filled field with Backspace, press Scan: it is still offered (as already handled)
  document.getElementById('u').value = ''; $('scan').click(); await sleep(300);
  out.scanPanel = panel();
  // 3) switch the automatic scan off in the panel -> Fill no longer opens it
  const chk = [...R().querySelectorAll('#panel input[type=checkbox]')].pop(); chk.checked = false; chk.dispatchEvent(new Event('change')); out.stored = window.__store.autoScan;
  R().querySelector('#panel .foot button:last-child').click(); await sleep(50);
  document.getElementById('u').value = ''; document.getElementById('e').value = ''; $('fill').click(); await sleep(1600); out.offPanel = panel(); out.offStatus = $('st').textContent;
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
page = view.page(); lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.load(QUrl("file:///tmp/stb_case.html")); lp.exec()
page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: fin(r) if r else None)
def fin(r):
    tm.stop(); d = json.loads(r); bad = []
    def t(msg, good, info=""):
        print(("PASS " if good else "FAIL ") + msg + (f"   [{info}]" if not good and info else "")); (bad.append(msg) if not good else None)
    t("after Fill the scan runs by itself and says what needs a rule", "need" in d["autoStatus"] and "rule" in d["autoStatus"], d["autoStatus"])
    t("...and the panel lists the unknown field", "Fax" in d["autoPanel"] and "Teach LinForm" in d["autoPanel"], d["autoPanel"][:120])
    t("Scan after clearing a field lists it again (as already handled)", "Username" in d["scanPanel"] and "already fills" in d["scanPanel"] and "Vipwinpgcom" in d["scanPanel"], d["scanPanel"][:200])
    t("the switch 'Scan automatically after Fill' is saved", d["stored"] is False, d["stored"])
    t("with it off, Fill does not open the panel", d["offPanel"] == "" and "need" not in d["offStatus"], d["offStatus"])
    print("ALL SCAN TOOLBAR TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(45000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

