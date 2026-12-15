import sys, os, json, tempfile
os.environ.pop("LINFORM_BROWSER", None)
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); view = QWebEngineView(); view.resize(900, 700); view.show()
PAGE = """<label for=u>Username *</label><input id=u><label for=e>Email *</label><input id=e><label for=f>Fax</label><input id=f>
<label for=pre>Pre-filled</label><input id=pre value="typed already"><div>Are you human? Please solve: 3 + 4 <input id=cap name=captcha_answer></div>
<label for=sk>Skipme</label><input id=sk><fieldset><legend>Gender</legend><label><input type=radio name=g value=m> Male</label><label><input type=radio name=g value=f> Female</label></fieldset>
<label><input type=checkbox id=agree> I agree to the forum rules</label><label for=c>Pick one</label><select id=c><option value="">Select</option><option>Vietnam</option></select>"""
open("/tmp/sa_case.html", "w").write("<html><body>" + PAGE + "</body></html>")
F = {"username": "Vipwinpgcom", "email": "bank@example.com"}
C = [{"label": "gender", "value": "Male", "alt": "", "site": ""}, {"label": "forum rules", "value": "yes", "alt": "", "site": ""}, {"label": "Skipme", "value": "{skip}", "alt": "", "site": ""}]
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
def js(expr): return "(function(){\n" + L.FILL_JS + "\nreturn JSON.stringify(" + expr + ");})()"
ARGS = f"{json.dumps(F)}, {json.dumps(C)}, 'x.com'"
steps = []
def run(expr, cb): view.page().runJavaScript(js(expr), 0, lambda r: (cb(json.loads(r)), QTimer.singleShot(0, nxt)))
def nxt():
    if steps: expr, cb = steps.pop(0); run(expr, cb)
    else: print("ALL SCAN-ALL TESTS PASSED"); app.quit()
lp = QEventLoop(); view.loadFinished.connect(lambda ok_: lp.quit()); view.load(QUrl("file:///tmp/sa_case.html")); lp.exec()
by = lambda rows: {r["alias"] or r["name"]: r for r in rows}
def t1(rows):
    b = {r["id"] if "id" in r else r["alias"]: r for r in rows}; names = {r["alias"]: r["status"] for r in rows}
    ok(names.get("Username") == "handled" and names.get("Email") == "handled", f"fields LinForm can fill are listed as 'handled': {names}")
    ok(names.get("Fax") == "needs" and names.get("Pick one") == "needs", "fields without a rule are listed as 'needs'")
    ok(names.get("Gender") == "handled" and any("I agree" in k and v == "handled" for k, v in names.items()), "a radio group and a checkbox with rules are 'handled'")
    ok(not any(k in names for k in ("Pre-filled", "Skipme")) and not any("human" in k.lower() or "captcha" in k.lower() for k in names), "typed-in, skip-ruled and captcha fields are not offered")
    u = next(r for r in rows if r["alias"] == "Username"); ok(u["preview"] == "Vipwinpgcom" and "built-in" in u["via"], f"shows what it would fill: {u['preview']} ({u['via']})")
steps.append((f"linformFill({ARGS}, 'scanall')", t1))
def after_fill(n): ok(n >= 2, f"Fill still works ({n} fields)")
steps.append((f"linformFill({ARGS}, 'fill')", after_fill))
steps.append(("(function(){ var u = document.getElementById('u'); u.value = ''; return linformFill(" + ARGS + ", 'scanall'); })()", lambda rows: (
    ok(next((r for r in rows if r["alias"] == "Username"), {}).get("status") == "handled", "YOUR CASE: after Fill + Backspace the cleared field is listed again (as handled)"),
    ok("Email" not in [r["alias"] for r in rows], "fields that are still filled are not listed"))))
steps.append((f"linformFill({ARGS}, 'scan')", lambda rows: ok("Username" not in [r["alias"] for r in rows] and "Fax" in [r["alias"] for r in rows], "the old 'scan' mode (app / old callers) is unchanged: unhandled only")))
nxt(); app.exec()

