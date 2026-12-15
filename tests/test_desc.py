import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show()
P = w.panel
for k, val in {"username": "redwanbinhhh", "password": "Dummy#Pass1", "email": "demo@example.com", "website": "www.x.com"}.items(): P.edits[k].setText(val)
P.commit()
view = w.browser.view(); loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/signup.html")); loop.exec()
dump = "JSON.stringify(Object.fromEntries(['u','p1','p2','w','t','c','d','e'].map(i=>[i,document.getElementById(i).value])))"
def stage1():
    w.fill_page(); QTimer.singleShot(900, lambda: view.page().runJavaScript(dump, 0, lambda r: (print("1) bio + job title EMPTY :", r), QTimer.singleShot(0, stage2))))
def stage2():
    P.edits["bio"].setPlainText("A short description of the site"); P.edits["jobTitle"].setText("Demo Title"); P.commit()
    lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.reload(); lp.exec()
    w.fill_page(); QTimer.singleShot(900, lambda: view.page().runJavaScript(dump, 0, lambda r: (print("2) bio + job title SET   :", r), app.quit())))
stage1(); app.exec()

