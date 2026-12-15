import sys, os, json, tempfile
os.environ.pop("LINFORM_BROWSER", None)                       # test the DEFAULT behaviour
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtWidgets import QApplication, QTabWidget
app = QApplication(sys.argv)
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show(); app.processEvents()
ok(w.browser is None and w.right is None, "no built-in browser by default")
ok("PySide6.QtWebEngineWidgets" not in sys.modules, "the web engine is not even loaded by default (faster start, less memory)")
tabs = w.panel.findChild(QTabWidget); ok(tabs.tabText(tabs.currentIndex()) == "Details", f"opens on the '{tabs.tabText(tabs.currentIndex())}' tab")
ok(w.width() <= 700, f"window is compact without the browser ({w.width()} px wide)")
ok(not any(a.isEnabled() for a in w.browser_actions), "browser-only menu items are greyed out")
ok(any(a.text().startswith("Show built-in browser") for m in w.menuBar().actions() for a in (m.menu().actions() if m.menu() else [])), "View menu offers the optional browser")
ok(L.load_settings().get("browser") is False, "choice saved (off)")
# switching it on / off
w.set_browser(True); app.processEvents(); app.processEvents()
ok(w.browser is not None and all(a.isEnabled() for a in w.browser_actions) and w.act_browser.isChecked(), "optional browser can be switched on")
ok(L.load_settings().get("browser") is True and w.width() > 700, "choice saved (on), window widens")
w.set_browser(False); app.processEvents(); app.processEvents()
ok(w.browser is None and not w.act_browser.isChecked() and w.width() <= 700 and L.load_settings().get("browser") is False, "and switched off again")
print("ALL LAYOUT TESTS PASSED")

