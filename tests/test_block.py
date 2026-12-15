import sys, os, tempfile, json
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = linform.Vault(); v.load_plain()
w = linform.MainWindow(v); w.resize(900, 700); w.show(); view = w.browser.view()
CSS = {
 "none": "",
 "A: id/div/inline-style filters (what hid the old bar)": "#linform-bar-host,div[id],[style*='z-index: 2147483647']{display:none!important;visibility:hidden!important;position:absolute!important}",
 "B: hides every <html> child except head/body": "html>:not(head):not(body){display:none!important;visibility:hidden!important}",
 "C: hides html children AND body children (total block)": "html>:not(head):not(body),body>*{display:none!important}",
}
stub = """window.__msgs=[]; window.chrome={runtime:{ onMessage:{addListener(f){(window.__mh=window.__mh||[]).push(f)}}, lastError:null,id:'x',sendMessage:(m,cb)=>{window.__msgs.push(m); cb&&setTimeout(()=>cb({ok:true,locked:false}),5)}},
 storage:{local:{get:(k,cb)=>cb({}),set:(o,cb)=>cb&&cb()},onChanged:{addListener(){}}}};"""
fill, content = open("/home/claude/linform-suite/extension/fill.js").read(), open("/home/claude/linform-suite/extension/content.js").read()
probe = """(()=>{const h=[...document.querySelectorAll('*')].find(e=>/^(LF|LINFORM|X)-/i.test(e.tagName)); if(!h) return 'no host';
 const r=h.getBoundingClientRect(), c=getComputedStyle(h); return JSON.stringify({tag:h.tagName.toLowerCase().replace(/[a-z0-9]{7}$/,'*'),parent:h.parentElement.tagName,height:r.height,display:c.display,blockedMsgs:window.__msgs.filter(m=>m.lfBlocked).length})})()"""
cases = list(CSS.items()); i = [0]
def run_next():
    if i[0] >= len(cases): app.quit(); return
    name, css = cases[i[0]]; i[0] += 1
    loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/forum2.html")); loop.exec()
    page = view.page()
    page.runJavaScript("var s=document.createElement('style');s.textContent=%s;document.head.appendChild(s);" % json.dumps(css))
    page.runJavaScript(stub); page.runJavaScript(fill); page.runJavaScript(content)
    QTimer.singleShot(2600, lambda: page.runJavaScript(probe, 0, lambda r: (print(f"[{name}]\n   ->", r), QTimer.singleShot(50, run_next))))
run_next(); app.exec()

