import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show()
w.panel.edits["username"].setText("first_value"); t = w.panel.table
def setrow(name, val): r = [t.item(i, 0).text() for i in range(t.rowCount())].index(name); t.item(r, 1).setText(val)
setrow("nickname", "username"); setrow("location", "{firstName}-{lastName}"); w.panel.edits["firstName"].setText("Sun"); w.panel.edits["lastName"].setText("Win")
w.panel.commit()
view = w.browser.view(); loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/signup.html")); loop.exec()
dump = "JSON.stringify(Object.fromEntries(['nk','lo'].map(i=>[i,document.getElementById(i).value])))"
def after_first(r):
    print("first fill :", r); QTimer.singleShot(0, stage2)
def stage2():
    # change the username in the profile -> a NEW page fill follows the change (live link)
    w.panel.edits["username"].setText("changed_value"); w.panel.commit()
    lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.reload(); lp.exec()
    w.fill_page(); QTimer.singleShot(1000, lambda: view.page().runJavaScript(dump, 0, lambda r2: (print("after edit :", r2), app.quit())))
w.fill_page(); QTimer.singleShot(1000, lambda: view.page().runJavaScript(dump, 0, after_first)); app.exec()

