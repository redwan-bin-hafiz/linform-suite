import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp); os.environ["LINFORM_BROWSER"] = "1"
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = linform.Vault(); v.load_plain(); w = linform.MainWindow(v); w.show(); view = w.browser.view(); view.resize(1000, 800)
open("/tmp/tn_case.html", "w").write("""<html><body style="height:1800px"><form>
<label for=u>Username *</label><input id=u><label for=e>Email *</label><input id=e>
<label for=a>Company address *</label><input id=a><div style="margin-top:600px">Are you human? Please solve: 369 + 3 <input id=cap></div></form></body></html>""")
profile = {"name": "R", "fields": {"username": "Vipwinpgcom", "email": "bank@example.com"}, "custom": []}
stub = "window.__LINFORM_TEST=true; const PROFILE=%s;\n" % json.dumps(profile) + """
window.chrome={runtime:{onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}},lastError:null,id:'x',sendMessage:(m,cb)=>{const c=m.linform&&m.linform.cmd;
 setTimeout(()=>cb&&cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'R'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>cb({}),set:(o,cb)=>cb&&cb()},onChanged:{addListener(){}}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const host = [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName)), R = host.shadowRoot, $ = id => R.getElementById(id);
  await sleep(300);
  $('fill').click(); await sleep(1500);
  out.status = $('st').textContent; out.focus = document.activeElement.id;
  out.values = ['u', 'e', 'a', 'cap'].map(i => document.getElementById(i).value);
  // keyboard shortcut path with the toolbar switched OFF: fills + a toast, no toolbar needed
  ['u','e','a','cap'].forEach(i => document.getElementById(i).value = ''); document.activeElement.blur();
  window.__mh.forEach(f => f({ lfFill: true })); await sleep(1500);
  out.shortcutValues = ['u', 'e', 'a', 'cap'].map(i => document.getElementById(i).value); out.shortcutFocus = document.activeElement.id;
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/tn_case.html")); loop.exec()
page = view.page(); page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: fin(r) if r else None)
def fin(r):
    tm.stop(); d = json.loads(r); print("status:", d["status"]); print("values:", d["values"], "| focus:", d["focus"]); print("shortcut:", d["shortcutValues"], "| focus:", d["shortcutFocus"])
    ok = d["values"] == ["Vipwinpgcom", "bank@example.com", "", ""] and d["focus"] == "a" and "now type" in d["status"] and "Company address" in d["status"]
    ok2 = d["shortcutValues"][:2] == ["Vipwinpgcom", "bank@example.com"] and d["shortcutFocus"] == "a"
    print("PASS Fill jumps to the first empty required box and says so" if ok else "FAIL fill/next"); print("PASS Alt+Shift+F path fills and jumps too" if ok2 else "FAIL shortcut"); app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(30000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

