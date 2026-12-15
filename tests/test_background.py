# Start-at-sign-in (Linux file + Windows registry branch), tray behaviour, one-instance + "show", and the extension starting the app.
import sys, os, json, tempfile, subprocess, time, types, struct
from pathlib import Path
os.environ.pop("LINFORM_BROWSER", None)
tmp = tempfile.mkdtemp(); env = dict(os.environ, XDG_CONFIG_HOME=tmp + "/conf", XDG_DATA_HOME=tmp + "/data", XDG_RUNTIME_DIR=tmp, QT_QPA_PLATFORM="offscreen", HOME=tmp)
os.makedirs(tmp + "/conf", exist_ok=True); os.makedirs(tmp + "/data", exist_ok=True); os.environ.update(env)
APP = "/home/claude/linform-suite/app"; sys.path.insert(0, APP)
import linform as L
from PySide6.QtWidgets import QApplication
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))

# ---- 1) Linux autostart file
ok(not L.autostart_enabled(), "start-at-sign-in is off to begin with")
ok(L.autostart_set(True) and L.autostart_enabled(), "switched on (~/.config/autostart/linform.desktop)")
txt = L.AUTOSTART_FILE.read_text(); ok("--tray" in txt and "linform.py" in txt and txt.startswith("[Desktop Entry]") and "Icon=" in txt, "entry starts LinForm quietly in the tray")
ok(L.autostart_set(False) and not L.autostart_enabled() and L.autostart_set(False), "switched off (and switching off twice is harmless)")

# ---- 2) Windows branch with a fake registry
store = {}
class Key:
    def __enter__(self): return self
    def __exit__(self, *a): return False
fake = types.SimpleNamespace(HKEY_CURRENT_USER="HKCU", REG_SZ=1, OpenKey=lambda h, p: Key() if "LinForm" in store else (_ for _ in ()).throw(OSError()),
    QueryValueEx=lambda k, n: (store["LinForm"], 1), CreateKey=lambda h, p: Key(), SetValueEx=lambda k, n, r, t, v: store.__setitem__(n, v),
    DeleteValue=lambda k, n: store.pop(n) if n in store else (_ for _ in ()).throw(FileNotFoundError()))
sys.modules["winreg"] = fake; L.IS_WIN = True
ok(not L.autostart_enabled() and L.autostart_set(True) and L.autostart_enabled(), "Windows: Run-key entry created")
ok(store["LinForm"].count('"') >= 6 and "linform.py" in store["LinForm"] and "--tray" in store["LinForm"], f"Windows: command is quoted and quiet: {store['LinForm'][-60:]}")
ok(L.autostart_set(False) and not L.autostart_enabled(), "Windows: entry removed"); L.IS_WIN = False; del sys.modules["winreg"]

# ---- 3) the installers' command line switch
run = lambda *a: subprocess.run([sys.executable, APP + "/linform.py", *a], env=env, capture_output=True, text=True, timeout=60).stdout.strip()
ok(run("--autostart", "on") == "ok" and run("--autostart", "status") == "on" and L.AUTOSTART_FILE.exists(), "linform.py --autostart on (used by install.sh / install.ps1)")
ok(run("--autostart", "off") == "ok" and run("--autostart", "status") == "off", "linform.py --autostart off")

# ---- 4) tray: closing hides to the tray, once-only hint, real quit when 'keep running' is off
app = QApplication(sys.argv); v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show()
class FakeTray:
    def __init__(self): self.msgs, self.hidden = [], False
    def showMessage(self, *a): self.msgs.append(a)
    def hide(self): self.hidden = True
quits = []; L.QApplication.quit = staticmethod(lambda: quits.append(1))
w.tray = FakeTray(); w.act_tray.setEnabled(True); w.act_tray.setChecked(True)
w.close(); app.processEvents(); ok(not w.isVisible() and not quits, "closing the window hides it to the tray (app keeps running)")
ok(len(w.tray.msgs) == 1, "a one-time 'still running in the tray' hint is shown")
w.show_window(); app.processEvents(); ok(w.isVisible(), "tray click / second launch brings the window back")
w.close(); app.processEvents(); ok(len(w.tray.msgs) == 1 and not quits, "hint is not repeated")
w.hide(); w.bridge.handle({"cmd": "show"}); app.processEvents(); ok(w.isVisible(), "'show' command (second launch) raises the window")
w.act_tray.setChecked(False); w.show(); w.close(); app.processEvents(); app.processEvents(); ok(quits, "with 'keep running in the tray' OFF, closing the window quits")
quits.clear(); w.act_tray.setChecked(True); w.quit_app(); ok(quits and w.tray.hidden, "Quit LinForm really quits")

# ---- 5) one instance + the extension starting the app (real processes; own socket directory so this test's window can't answer)
os.makedirs(tmp + "/run2", exist_ok=True); env = dict(env, XDG_RUNTIME_DIR=tmp + "/run2")
def msg(cmd, **kw): return json.dumps({"cmd": cmd, **kw}).encode()
def host(req, wait=40):
    p = subprocess.run([sys.executable, APP + "/linform_host.py", "chrome-extension://test/"], input=struct.pack("=I", len(msg(**req))) + msg(**req), env=env, capture_output=True, timeout=wait)
    return json.loads(p.stdout[4:4 + struct.unpack("=I", p.stdout[:4])[0]])
def app_pid():
    try: return int(open(tmp + "/conf/linform/linform.lock").read().split()[0])
    except Exception: return None
def stop_app():
    pid = app_pid()
    if pid:
        try: os.kill(pid, 9)
        except OSError: pass
    time.sleep(0.5)
    for f in ("linform.lock", "launch.stamp"):
        try: os.remove(tmp + f"/conf/linform/{f}")
        except OSError: pass
    try: os.remove(os.path.join(tmp, "run2", "linform.sock"))
    except OSError: pass
r = host({"cmd": "status"}); ok(not r["ok"] and "not running" in r["error"], f"passive status ping does NOT start the app: {r['error']}")
t0 = time.time(); r = host({"cmd": "status", "launch": True}); ok(r["ok"] and r.get("locked") is False and app_pid(), f"user action starts LinForm in the background and gets an answer ({time.time() - t0:.1f}s)")
second = subprocess.run([sys.executable, APP + "/linform.py"], env=env, capture_output=True, text=True, timeout=30)
ok(second.returncode == 0 and "already running" in second.stdout, "launching LinForm again does not start a second copy")
ok(host({"cmd": "status"})["ok"], "the helper now reaches the running app without launching anything")
stop_app()
json.dump({"ext_autolaunch": False}, open(tmp + "/conf/linform/settings.json", "w"))
r = host({"cmd": "status", "launch": True}); ok(not r["ok"] and "not running" in r["error"] and not app_pid(), "with 'let the extension start LinForm' OFF nothing is started")
print("ALL BACKGROUND TESTS PASSED")

