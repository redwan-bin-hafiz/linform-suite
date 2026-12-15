# "PC suddenly shuts down, then I open LinForm on the laptop": autosave, durable writes, leftovers, and what the laptop sees.
import sys, os, json, tempfile, subprocess, time
from pathlib import Path
tmp = tempfile.mkdtemp(); shared = Path(tmp) / "Sync"; shared.mkdir()
env = dict(os.environ, XDG_CONFIG_HOME=tmp + "/pc-conf", XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp, QT_QPA_PLATFORM="offscreen")
os.environ.update(env); os.environ.pop("LINFORM_BROWSER", None)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QTimer, QEventLoop
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
def wait(ms): lp = QEventLoop(); QTimer.singleShot(ms, lp.quit); lp.exec()

# --- the synced vault as the PC created it
F = shared / L.SYNC_NAME
pc = L.Vault(); pc.path = F; p = L.Vault.new_profile("Redwan"); p["fields"]["email"] = "old@x.com"; pc.profiles = [p]; pc.set_password("master-pass-1")
os.makedirs(L.CONF, exist_ok=True); json.dump({"vault_path": str(F)}, open(L.CONF / "settings.json", "w"))

# 1) autosave: no Save click needed
v = L.Vault(); ok(v.unlock("master-pass-1"), "PC opens the synced vault"); w = L.MainWindow(v); w.show()
w.panel.edits["email"].setText("typed-without-saving@x.com"); wait(400)
fresh = L.Vault(); fresh.path = F; fresh.try_password("master-pass-1"); fresh.profiles, fresh.deleted = fresh._read(F)
ok(fresh.profiles[0]["fields"]["email"] == "old@x.com", "after 0.4 s the edit is still only in memory (autosave waits until you pause typing)")
wait(1800); fresh.profiles, fresh.deleted = fresh._read(F)
ok(fresh.profiles[0]["fields"]["email"] == "typed-without-saving@x.com", "1.5 s after you stop typing it is on disk without pressing Save")
ok("Auto-saved" in w.statusBar().currentMessage(), f"status bar: {w.statusBar().currentMessage()}")
ok("file updated" in w.sync_label.text(), f"status shows the shared file's time: {w.sync_label.text().split('·')[-1].strip()}")

# 2) power cut: a separate process edits, waits for autosave and is killed instantly (no clean exit, no Save click)
script = r'''
import sys, os
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv); v = L.Vault(); assert v.unlock("master-pass-1")
w = L.MainWindow(v); w.show(); w.panel.edits["phone"].setText("555-POWER-CUT")
QTimer.singleShot(2300, lambda: os._exit(9))              # like pulling the plug
app.exec()
'''
r = subprocess.run([sys.executable, "-c", script], env=env, timeout=60); ok(r.returncode == 9, "PC process killed abruptly (exit 9), no clean shutdown")
# 3) the laptop opens its vault afterwards
laptop = L.Vault(); laptop.path = F
ok(laptop.try_password("master-pass-1"), "laptop unlocks the same file with the same master password")
laptop.profiles, laptop.deleted = laptop._read(F)
ok(laptop.profiles[0]["fields"]["phone"] == "555-POWER-CUT" and laptop.profiles[0]["fields"]["email"] == "typed-without-saving@x.com", "laptop sees everything the PC had autosaved before the power cut")
ok(json.loads(F.read_text())["encrypted"], "the file is a complete, valid, encrypted vault (not truncated)")

# 4) leftovers from a crash between 'write temp' and 'swap'
tmpf = F.with_name(F.name + ".tmp"); tmpf.write_text("{ half written")
os.utime(tmpf, (time.time() - 120, time.time() - 120))
L.Vault.clean_leftovers(laptop); ok(not tmpf.exists(), "stale half-written .tmp file is removed")
tmpf.write_text("{ in progress"); L.Vault.clean_leftovers(laptop); ok(tmpf.exists(), "a fresh .tmp (another device writing right now) is left alone"); tmpf.unlink()
# 5) fsync really happens before the swap
calls = []; real = os.fsync; os.fsync = lambda fd: (calls.append(fd), real(fd))[1]
laptop.save(); os.fsync = real; ok(calls, "vault file is flushed to disk (fsync) before it replaces the old one")
# 6) laptop and PC both edited while apart -> nothing lost
pcv = L.Vault(); pcv.path = F; pcv.try_password("master-pass-1"); pcv.profiles, pcv.deleted = pcv._read(F); pcv._mark_synced()
lp = laptop.profiles[0]; lp["fields"]["city"] = "Narail"; L.Vault.touch(lp); laptop.save()
pp = pcv.profiles[0]; pp["fields"]["city"] = "Dhaka"; L.Vault.touch(pp)
# PC returns online, its (older-based) copy collides with the laptop's: simulate via conflict file the sync tool would leave
conflict = shared / "linform-vault.sync-conflict-20260101-000000-ABC.json"; pcv.path = conflict; pcv._write(); pcv.path = F
ok(laptop.absorb_conflicts(), "when the PC comes back, its offline edits are merged")
laptop.save(); names = sorted(x["name"] for x in laptop.profiles); ok(len(names) == 2 and any("conflict copy" in n for n in names), f"both versions kept: {names}")
print("ALL CRASH TESTS PASSED")

