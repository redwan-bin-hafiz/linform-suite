import sys, os, json, tempfile
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QUrl, QEventLoop, QTimer, Qt
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show(); P = w.panel; dt = P.dt
row = lambda k: P.dt_keys.index(k)
print("name cells editable:", bool(dt.item(row("jobTitle"), 0).flags() & Qt.ItemFlag.ItemIsEditable), "| profile-name row editable:", bool(dt.item(0, 0).flags() & Qt.ItemFlag.ItemIsEditable))
P.edits["jobTitle"].setText("My Keyword"); P.edits["website"].setText("www.x.com")
dt.item(row("jobTitle"), 0).setText("Keyword"); dt.item(row("website"), 0).setText("Site address")
P.commit(); p = P.profile(); print("stored flabels:", p["flabels"])
dt.item(row("website"), 0).setText("   ");  print("emptied name restores default ->", dt.item(row("website"), 0).text())
dt.item(row("website"), 0).setText("Site address"); P.commit()
# reload from disk: names persist
v2 = L.Vault(); v2.load_plain(); print("after reload:", v2.profiles[0]["flabels"])
print("hidden matching rows:", [(c["label"], c["bkey"], c["value"]) for c in L.effective_custom(P.profile()) if c.get("builtin")])
# a page that uses MY names: "Keyword" and "Site address"; plus the user's case: Title on one site only
html = '<html><body><label for=a>Keyword</label><input id=a><label for=b>Site address</label><input id=b><label for=c>Title</label><input id=c placeholder="Site or Server Name"><label for=d>Description</label><textarea id=d placeholder="Site or Server Description"></textarea></body></html>'
open("/tmp/mynames.html", "w").write(html)
view = w.browser.view(); loop = QEventLoop(); view.loadFinished.connect(lambda ok: loop.quit()); view.load(QUrl("file:///tmp/mynames.html")); loop.exec()
dump = "JSON.stringify(['a','b','c','d'].map(i=>document.getElementById(i).value))"
fields = P.profile()["fields"]
def run(custom, host, label, then):
    view.page().runJavaScript("['a','b','c','d'].forEach(i=>document.getElementById(i).value='')")
    view.page().runJavaScript(L.build_js(fields, custom, host, "fill"), 0, lambda n: view.page().runJavaScript(dump, 0, lambda r: (print(label, r), QTimer.singleShot(0, then))))
site_row = {"label": "title", "value": "{website}", "alt": "", "site": "minecraft-servers-list.org"}
def s1(): run(L.effective_custom(P.profile()), "example.com", "[1] other site, no title rule      ->", s2)
def s2(): run(L.effective_custom(P.profile()) + [site_row], "minecraft-servers-list.org", "[2] that site WITH the title rule ->", s3)
def s3(): run(L.effective_custom(P.profile()) + [site_row], "example.com", "[3] other site WITH the title rule ->", app.quit)
s1(); app.exec()

