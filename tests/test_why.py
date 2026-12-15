import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = linform.Vault(); v.load_plain(); w = linform.MainWindow(v); w.show(); view = w.browser.view(); view.resize(1000, 800)
html = """<html><body><form>
<label for=u>Username:</label><input id=u name=reg_user>
<label for=e>Email:</label><input id=e name=username autocomplete="username">
<input id=p type=password placeholder="Password"><input id=c type=password placeholder="Confirm Password" disabled>
<label for=n>Notes</label><input id=n placeholder="anything">
<input id=t type=text value="typed already" placeholder="Name"><input name=honeypot_url id=h>
</form><script>p.addEventListener("input",()=>{c.disabled=false})</script></body></html>"""
open("/tmp/why_case.html", "w").write(html)
profile = {"name": "R", "fields": {"username": "Vipwinpgcom", "email": "bank@example.com", "password": "Dummy#Pass1", "fullName": "", "firstName": "", "lastName": ""}, "custom": []}
stub = "window.__LINFORM_TEST=true; window.__msgs=[]; const PROFILE=%s;\n" % json.dumps(profile) + """
window.chrome={runtime:{ onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}}, lastError:null,id:'x',sendMessage:(m,cb)=>{ const c=m.linform&&m.linform.cmd; setTimeout(()=>cb&&cb(c==='status'?{ok:true,locked:false}:c==='list'?{ok:true,current:'1',profiles:[{id:'1',name:'R'}]}:c==='get'?{ok:true,profile:PROFILE}:{ok:true}),5)}},
 storage:{local:{get:(k,cb)=>cb({}),set:(o,cb)=>cb&&cb()},onChanged:{addListener(){}}}};"""
test = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms)); const out = {};
  const host = [...document.querySelectorAll('*')].find(e => /^(LF|LINFORM|X)-/i.test(e.tagName)), R = host.shadowRoot, $ = id => R.getElementById(id);
  await sleep(300);
  $('why').click(); await sleep(200);
  out.why_before = [...R.querySelectorAll('#panel .wy')].map(e => e.children[0].textContent + '  =>  ' + e.children[1].textContent);
  $('fill').click(); await sleep(1500);                                   // first pass fills the password, which switches the confirm box on; second pass fills it
  out.values = Object.fromEntries(['u', 'e', 'p', 'c', 'n', 't'].map(i => [i, document.getElementById(i).value]));
  out.status = $('st').textContent;
  window.__out = JSON.stringify(out); window.__done = true;
})();
"""
loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/why_case.html")); loop.exec()
page = view.page(); page.runJavaScript(stub); page.runJavaScript(open("/home/claude/linform-suite/extension/fill.js").read()); page.runJavaScript(open("/home/claude/linform-suite/extension/content.js").read())
QTimer.singleShot(1500, lambda: page.runJavaScript(test))
def poll(): page.runJavaScript("window.__done ? window.__out : null", 0, lambda r: fin(r) if r else None)
def fin(r):
    tm.stop(); d = json.loads(r)
    print("WHY (before filling):"); [print("   ", x) for x in d["why_before"]]
    print("values after one click on Fill:", d["values"]); print("status:", d["status"])
    ok = d["values"] == {"u": "Vipwinpgcom", "e": "bank@example.com", "p": "Dummy#Pass1", "c": "Dummy#Pass1", "n": "", "t": "typed already"}
    print("PASS toolbar two-pass fill + Why?" if ok and any("disabled" in x for x in d["why_before"]) and any("bot trap" in x for x in d["why_before"]) else "FAIL why/fill"); app.quit()
tm = QTimer(); tm.timeout.connect(poll); QTimer.singleShot(2500, lambda: tm.start(300)); QTimer.singleShot(30000, lambda: (print("TIMEOUT"), app.quit()))
app.exec()

