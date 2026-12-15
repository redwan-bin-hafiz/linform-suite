import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); v.load_plain()
w = L.MainWindow(v); w.show()
# --- table layout + standard rows, in RoboForm order
hdr = [w.panel.table.horizontalHeaderItem(i).text() for i in range(4)]
rows = [(w.panel.table.item(r, 0).text(), w.panel.table.item(r, 2).text()) for r in range(w.panel.table.rowCount())]
print("columns:", hdr); print("seeded rows:", rows)
# fill in dummy values (NOT real data), add a site-scoped override
vals = {"first name": "Demo", "last name": "User", "url": "https://demo.example/", "username": "DemoUser01", "password": "Dummy#Pass1",
        "email": "demo@example.com", "about me": "About the demo site", "phone": "0123456789", "keyword": "Demo Title",
        "location": "Vietnam", "nickname": "Dem0"}
for r in range(w.panel.table.rowCount()):
    k = w.panel.table.item(r, 0).text(); w.panel.table.item(r, 1).setText(vals[k])
w.panel.commit(); p = w.panel.profile()
print("stored order:", [c["label"] for c in p["custom"]])
# "Add standard fields" is idempotent
w.panel.add_standard(); print("rows after Add standard fields again:", w.panel.table.rowCount())
view = w.browser.view(); loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/signup.html")); loop.exec()
w.fill_page()
dump = "JSON.stringify([...document.querySelectorAll('input,select,textarea')].map(e=>[e.id,e.value]))"
QTimer.singleShot(1200, lambda: view.page().runJavaScript(dump, 0, lambda r: (
    [print(f"   {i:4} -> {x}") for i, x in json.loads(r)], print("status:", w.statusBar().currentMessage()), app.quit())))
app.exec()

