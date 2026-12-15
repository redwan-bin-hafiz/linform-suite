import sys, os, tempfile, json
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp + "/c", XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QTabWidget
app = QApplication(sys.argv); os.makedirs(L.CONF, exist_ok=True)
v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.resize(1250, 820); w.show()
P = w.panel
for k, val in {"fullName": "Demo User", "firstName": "Demo", "lastName": "User", "email": "demo@example.com", "username": "demouser", "password": "Dummy#Pass1",
               "phone": "0123456789", "website": "https://demo.example/", "company": "DEMO", "country": "Vietnam", "bio": "Short demo bio\nsecond line"}.items():
    w_ = P.edits[k]; (w_.setPlainText if k == "bio" else w_.setText)(val)
P.alts["username"].setText("callsign, login"); P.alts["phone"].setText("mobile, telephone")
P.commit(); tabs = P.findChild(QTabWidget); tabs.setCurrentIndex(0); app.processEvents(); w.grab().save("/tmp/details.png")
# functional: a field called "Callsign" gets the username through the built-in field's extra matching string
html = '<html><body><label for=a>Callsign</label><input id=a name=cs><label for=b>Mobile</label><input id=b name=mb><label for=c>Nickname for badge</label><input id=c name=nn></body></html>'
open("/tmp/alt.html", "w").write(html)
view = w.browser.view(); loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/alt.html")); loop.exec()
w.fill_page()
QTimer.singleShot(1000, lambda: view.page().runJavaScript("JSON.stringify(['a','b','c'].map(i=>document.getElementById(i).value))", 0, lambda r: (print("filled [callsign, mobile, unknown]:", r), print("stored falt:", P.profile()["falt"]), print("bridge sees hidden rows:", [c["label"] for c in L.effective_custom(P.profile()) if c.get("builtin")]), app.quit())))
app.exec()

