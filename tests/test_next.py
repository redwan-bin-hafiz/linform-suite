import sys, os, json, tempfile
os.environ.pop("LINFORM_BROWSER", None)
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); view = QWebEngineView(); view.resize(900, 700); view.show()
F = {"username": "u", "email": "a@b.com", "password": "pw"}
CASES = {
 "required box left empty (label has *)": ('<label for=a>Username *</label><input id=a value=x><label for=b>Phone *</label><input id=b><label for=c>Notes</label><input id=c>', "b"),
 "html required attribute": ('<input id=a value=x><input id=b required><input id=c>', "b"),
 "captcha without any required marker": ('<label for=a>Name (required)</label><input id=a value=x><div>Are you human? Please solve: 369 + 3 <input id=cap></div>', "cap"),
 "first empty one wins (DOM order)": ('<input id=a required><div>Are you human? Please solve: 1 + 1 <input id=cap></div>', "a"),
 "everything filled -> nothing to jump to": ('<input id=a required value=x><div>Are you human? <input id=cap value=3></div>', ""),
 "skips disabled, read-only, hidden, honeypot": ('<input id=d required disabled><input id=r required readonly><input id=h required style="display:none"><input id=hp name=honeypot_url required><input id=ok required>', "ok"),
 "required dropdown not chosen": ('<input id=a value=x><label for=s>Country *</label><select id=s><option value="">Select</option><option>Vietnam</option></select>', "s"),
 "optional empty boxes are not chased": ('<input id=a value=x><label for=n>Nickname</label><input id=n>', ""),
}
names = list(CASES); idx = [0]; bad = []
def nxt():
    if idx[0] >= len(names): print("ALL NEXT-BOX TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit(); return
    name = names[idx[0]]; idx[0] += 1; html, want = CASES[name]
    open("/tmp/next_case.html", "w").write("<html><body style='height:2000px'>" + html + "</body></html>")
    lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.load(QUrl("file:///tmp/next_case.html")); lp.exec()
    js = "(function(){var label=" + L.build_js(F, [], "x.com", "next").strip().removeprefix("(function(){").removesuffix("})()").replace("return ", "", 1).rstrip(";") + ";return JSON.stringify({label:label, active:document.activeElement&&document.activeElement.id||''});})()"
    view.page().runJavaScript(L.build_js(F, [], "x.com", "next"), 0, lambda label: view.page().runJavaScript("document.activeElement && document.activeElement.id || ''", 0, lambda act: done(name, want, label, act)))
def done(name, want, label, act):
    ok = (act == want) and (bool(label) == bool(want))
    print(("PASS " if ok else "FAIL ") + name + f"   -> focus '{act}', label '{label}'")
    if not ok: bad.append(name)
    QTimer.singleShot(0, nxt)
nxt(); app.exec()

