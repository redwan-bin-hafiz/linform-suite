# Look-alikes of four real signup pages the user reported (BuddyPress, a Pligg-style site, a tag-chips listing form, a React-style confirm box)
import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show(); P = w.panel
BIO = "789P builds a broad entertainment ecosystem, including Sports, Live Casino, Slot Games, and Lottery.\nContact: Brand: 789P Website: https://789p.example/ Hotline: 0938 625 714 Address: 49 Doan Hong Phuoc, Tan Phu, Ho Chi Minh, Vietnam Hashtags #789p #789ptours #livecasino #slotgame789p #thethao789p" * 2
for k, val in {"username": "Vipwinpgcom", "email": "bank@example.com", "password": "Dummy#Pass1", "bio": BIO, "website": "https://x.example"}.items():
    (P.edits[k].setPlainText if k == "bio" else P.edits[k].setText)(val)
t = P.table; r = [t.item(i, 0).text() for i in range(t.rowCount())].index("about me"); t.item(r, 1).setText("bio")     # custom row linked to the Bio (like the user's setup)
P.commit()
PAGES = {
 "1 BuddyPress: 'Name (required)'": ('<form><div><label for=u>Username (required)</label><input id=u name=signup_username></div><div><label for=e>Email address (required)</label><input id=e name=signup_email></div>'
   '<div><label for=p>Choose a password (required)</label><input id=p type=password name=signup_password></div><h4>Profile Details</h4><div><label for=n>Name (required)</label><input id=n name=field_1></div>'
   '<div>Are you human? Please solve: 369 + 3 <input id=cap name=captcha_answer></div></form>', {"u": "Vipwinpgcom", "e": "bank@example.com", "p": "Dummy#Pass1", "n": "Vipwinpgcom", "cap": ""}),
 "2a email box tagged autocomplete=username": ('<form><label for=u>Username:</label><input id=u name=reg_username><label for=e>Email:</label><input id=e name=reg_email autocomplete="username"></form>', {"u": "Vipwinpgcom", "e": "bank@example.com"}),
 "2b email box whose name attribute is 'username'": ('<form><label for=u>Username:</label><input id=u name=reg_user><label for=e>Email:</label><input id=e name=username></form>', {"u": "Vipwinpgcom", "e": "bank@example.com"}),
 "2c type=email + autocomplete=username": ('<form><label for=u>Username:</label><input id=u name=reg_user><label for=e>Email:</label><input id=e type=email autocomplete="username"></form>', {"u": "Vipwinpgcom", "e": "bank@example.com"}),
 "3a tag/chips box next to Business description": ('<div class="tagify"><label for=s>SERVICES</label><input id=s placeholder="e.g. Dental cleaning, Root canal, Aligners"></div>'
   '<label for=d>BUSINESS DESCRIPTION *</label><textarea id=d></textarea>', {"s": "", "d": BIO}),
 "3b plain input whose hint says 'description'": ('<div><label for=s>SERVICES</label><div class=hint>Short description of what you offer</div><input id=s placeholder="e.g. Dental cleaning"></div>'
   '<label for=d>BUSINESS DESCRIPTION *</label><textarea id=d></textarea>', {"s": "", "d": BIO}),
 "4a confirm password is read-only until focused": ('<form><input id=p type=password placeholder="Password"><input id=c type=password placeholder="Confirm Password" readonly onfocus="this.removeAttribute(\'readonly\')"></form>', {"p": "Dummy#Pass1", "c": "Dummy#Pass1"}),
 "4b confirm password disabled until you type": ('<form><input id=p type=password placeholder="Password"><input id=c type=password placeholder="Confirm Password" disabled></form>'
   '<script>p.addEventListener("input",()=>{c.disabled=false})</script>', {"p": "Dummy#Pass1", "c": "Dummy#Pass1"}),
 "4c confirm password box is re-drawn after typing": ('<form id=f><input id=p type=password placeholder="Password"><span id=slot><input id=c type=password placeholder="Confirm Password"></span></form>'
   '<script>p.addEventListener("input",()=>{slot.innerHTML=\'<input id=c type=password placeholder="Confirm Password">\'})</script>', {"p": "Dummy#Pass1", "c": "Dummy#Pass1"}),
}
view = w.browser.view(); names = list(PAGES); idx = [0]; bad = []
def nxt():
    if idx[0] >= len(names):
        print("ALL SITE TESTS PASSED" if not bad else "FAILED: " + "; ".join(bad)); app.quit(); return
    name = names[idx[0]]; idx[0] += 1; html, want = PAGES[name]
    open("/tmp/site_case.html", "w").write("<html><body>" + html + "</body></html>")
    lp = QEventLoop(); view.loadFinished.connect(lambda ok: lp.quit()); view.load(QUrl("file:///tmp/site_case.html")); lp.exec()
    w.fill_page()
    ids = json.dumps(list(want))
    def check():
        view.page().runJavaScript(f"JSON.stringify(Object.fromEntries({ids}.map(i=>[i,document.getElementById(i).value])))", 0, lambda r: done(name, want, json.loads(r)))
    QTimer.singleShot(1800, check)
def done(name, want, got):
    ok = got == want
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "\n   got:  " + json.dumps({k: (x[:25] if x else x) for k, x in got.items()}) + "\n   want: " + json.dumps({k: (x[:25] if x else x) for k, x in want.items()})))
    if not ok: bad.append(name)
    QTimer.singleShot(0, nxt)
nxt(); app.exec()

