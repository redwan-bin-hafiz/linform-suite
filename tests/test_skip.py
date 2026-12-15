# "Never fill this field / this site": rules are custom rows with value {skip}
import sys, os, json, tempfile
os.environ.pop("LINFORM_BROWSER", None)
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication(sys.argv); view = QWebEngineView(); view.resize(900, 700); view.show()
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))

# ---- python side: typed words and the bridge
ok(all(L.to_reference(x) == "{skip}" for x in ["skip", "Don't fill", "never fill", "Do not fill", "ignore"]), "typing skip / don't fill / never fill in a value cell becomes {skip}")
ok(L.to_reference("Vietnam") == "Vietnam" and L.to_reference("username") == "{username}", "ordinary values and field links are unchanged")
v = L.Vault(); v.load_plain(); w = L.MainWindow(v); P = w.panel; pid = P.cur_id
P.add_custom([{"label": "Username", "value": "{skip}", "alt": "", "site": "example.com"}, {"label": "*", "value": "{skip}", "alt": "", "site": "off.org"}])
w.bridge.approved = lambda origin: True
r = w.bridge.handle({"cmd": "remove_custom", "id": pid, "label": "username", "site": "example.com"})
ok(r["ok"] and not any(c["label"] == "Username" for c in w.panel.profile()["custom"]), "bridge: remove_custom deletes the rule (and is case-insensitive)")
ok(not w.bridge.handle({"cmd": "remove_custom", "id": pid, "label": "nope", "site": ""})["ok"], "bridge: removing a rule that does not exist is reported")
ok(any(c["label"] == "*" for c in json.load(open(L.DEFAULT_VAULT))["profiles"][0]["custom"]), "rules are saved in the vault (so they sync to your other computer)")

# ---- fill engine
PAGE = '''<label for=u>Username *</label><input id=u name=reg_user><label for=e>Email *</label><input id=e name=reg_email>
<div class="tagify"><label for=s>SERVICES</label><input id=s placeholder="e.g. Dental cleaning"></div>
<label for=d>BUSINESS DESCRIPTION</label><textarea id=d></textarea><label for=f>Fax</label><input id=f>'''
open("/tmp/skip_case.html", "w").write("<html><body>" + PAGE + "</body></html>")
F = {"username": "Vipwinpgcom", "email": "bank@example.com", "bio": "Short bio"}
SK = lambda label, site="", alt="": {"label": label, "value": "{skip}", "alt": alt, "site": site}
CASES = [
 ("no rules: everything fills",                      [], "example.com", {"u": "Vipwinpgcom", "e": "bank@example.com", "s": "", "d": "Short bio"}),
 ("skip rule for this site -> Username untouched",    [SK("Username", "example.com")], "example.com", {"u": "", "e": "bank@example.com", "s": "", "d": "Short bio"}),
 ("same rule, another site -> still fills",          [SK("Username", "example.com")], "other.org", {"u": "Vipwinpgcom", "e": "bank@example.com", "s": "", "d": "Short bio"}),
 ("global rule (no site) -> skipped everywhere",     [SK("BUSINESS DESCRIPTION")], "any.net", {"u": "Vipwinpgcom", "e": "bank@example.com", "s": "", "d": ""}),
 ("a skip rule beats a row that would fill it",      [{"label": "Email", "value": "x@y.z", "alt": "", "site": ""}, SK("Email", "example.com")], "example.com", {"u": "Vipwinpgcom", "e": "", "s": "", "d": "Short bio"}),
 ("rule found through the name attribute (alt)",     [SK("Totally different label", "example.com", "reg_email")], "example.com", {"u": "Vipwinpgcom", "e": "", "s": "", "d": "Short bio"}),
 ("'*' rule switches LinForm off for the whole site", [SK("*", "example.com")], "example.com", {"u": "", "e": "", "s": "", "d": ""}),
 ("...but only that site",                           [SK("*", "example.com")], "other.org", {"u": "Vipwinpgcom", "e": "bank@example.com", "s": "", "d": "Short bio"}),
]
jsf = lambda custom, host, mode, expr="": L.build_js(F, custom, host, mode)
idx = [0]; bad = []
def run():
    if idx[0] >= len(CASES): QTimer.singleShot(0, extras); return
    name, custom, host, want = CASES[idx[0]]; idx[0] += 1
    lp = QEventLoop(); view.loadFinished.connect(lambda ok_: lp.quit()); view.load(QUrl("file:///tmp/skip_case.html")); lp.exec()
    view.page().runJavaScript(L.build_js(F, custom, host, "fill"), 0, lambda n: view.page().runJavaScript(
        "JSON.stringify(Object.fromEntries(['u','e','s','d'].map(i=>[i,document.getElementById(i).value])))", 0, lambda r: check(name, want, json.loads(r))))
def check(name, want, got):
    good = got == want; print(("PASS " if good else "FAIL ") + name + ("" if good else f"\n   got {got}\n   want {want}"))
    if not good: bad.append(name)
    QTimer.singleShot(0, run)
def evaljs(expr, cb): view.page().runJavaScript("(function(){\n" + L.FILL_JS + "\nreturn JSON.stringify(" + expr + ");})()", 0, lambda r: cb(json.loads(r)))
def extras():
    rules = json.dumps([SK("Username", "example.com"), SK("*", "off.org")]); args = f"{json.dumps(F)}, {rules}"
    lp = QEventLoop(); view.loadFinished.connect(lambda ok_: lp.quit()); view.load(QUrl("file:///tmp/skip_case.html")); lp.exec()
    steps = [
      (f"linformFill({args}, 'example.com', 'scan')", lambda r: tick("scan does not offer a field you said to skip (but still offers unknown ones)", "Username" not in [x["label"] for x in r] and "Fax" in [x["label"] for x in r])),
      (f"linformFill({args}, 'example.com', 'explain').filter(x => x.alias === 'Username')[0]", lambda r: tick("Why? names the rule that blocks it (so it can be undone)", r["rule"] == "Username" and "told LinForm" in r["why"])),
      (f"linformFill({args}, 'off.org', 'explain')[0]", lambda r: tick("Why? says the site is switched off", r["off"] and "switched LinForm off" in r["why"])),
      (f"linformFill({args}, 'off.org', 'siteoff')", lambda r: tick("siteoff mode reports it", r is True)),
      (f"linformFill({args}, 'example.com', 'siteoff')", lambda r: tick("...and false elsewhere", r is False)),
      (f"linformFill({args}, 'example.com', 'describe', document.getElementById('s'))", lambda r: tick("describe mode names a clicked field for the picker", r["alias"] == "SERVICES")),
    ]
    def step(i=0):
        if i >= len(steps): print("ALL SKIP TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit(); return
        expr, cb = steps[i]; evaljs(expr, lambda r: (cb(r), QTimer.singleShot(0, lambda: step(i + 1))))
    step()
def tick(msg, good):
    print(("PASS " if good else "FAIL ") + msg)
    if not good: bad.append(msg)
run(); app.exec()

