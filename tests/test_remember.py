import sys, os, json, tempfile, stat
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp + "/c", XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from pathlib import Path
from PySide6.QtWidgets import QApplication, QMessageBox, QInputDialog
app = QApplication(sys.argv)
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
QMessageBox.information = staticmethod(lambda *a, **k: None); QMessageBox.warning = staticmethod(lambda *a, **k: None)
salt, key = os.urandom(16), os.urandom(32)

# 1) no system keyring here -> private 0600 file; save / load / forget
ok(L.KeyStore._keyring() is None and "private file" in L.KeyStore.where(), "no keyring in this sandbox -> falls back to a private file")
ok(L.KeyStore.save(salt, key) is not None and L.KeyStore.load() == (salt, key), "file backend: save + load round-trip")
ok(stat.S_IMODE(os.stat(L.KeyStore.FILE_PLAIN).st_mode) == 0o600, "remember file is readable only by the owner (0600)")
L.KeyStore.forget(); ok(L.KeyStore.load() is None and not L.KeyStore.exists(), "forget removes it")

# 2) a usable system keyring is preferred over the file
import keyring, keyring.backend
class Mem(keyring.backend.KeyringBackend):
    priority = 1; store = {}
    def get_password(self, s, u): return self.store.get((s, u))
    def set_password(self, s, u, p): self.store[(s, u)] = p
    def delete_password(self, s, u): self.store.pop((s, u), None)
keyring.set_keyring(Mem())
ok("keyring" in L.KeyStore.where(), "usable keyring detected")
L.KeyStore.save(salt, key); ok(L.KeyStore.load() == (salt, key) and not L.KeyStore.FILE_PLAIN.exists(), "keyring backend used, no file written")
L.KeyStore.forget(); ok(L.KeyStore.load() is None, "keyring entry removed on forget")
keyring.set_keyring(__import__("keyring.backends.fail", fromlist=["Keyring"]).Keyring())

# 3) Vault.try_remembered
vp = Path(tmp) / "vault.json"
def new_vault():
    v = L.Vault(); v.path = vp; return v
v = new_vault(); v.profiles = [L.Vault.new_profile("P1")]; v.set_password("master-pass-1")
ok(not new_vault().try_remembered(), "nothing remembered yet -> must ask")
L.KeyStore.save(v.salt, v.key)
v2 = new_vault(); ok(v2.try_remembered() and v2.profiles[0]["name"] == "P1" and v2.encrypted, "remembered key opens the vault without a password")
v.set_password("master-pass-2")                                   # password changed (new salt) on another device
ok(not new_vault().try_remembered(), "stale remembered key (password changed) is NOT used -> asks again")
L.KeyStore.save(os.urandom(16), os.urandom(32)); ok(not new_vault().try_remembered(), "wrong/tampered key is rejected")

# 4) start-up flow: first start asks (and remembers), second start is silent
L.KeyStore.forget(); asked = []
class FakeDlg:
    def __init__(self, *a, **k): asked.append(1)
    def exec(self): return True
    def values(self): return "master-pass-2", True
L.UnlockDialog = FakeDlg
ok(L.open_vault(new_vault()) and len(asked) == 1 and L.KeyStore.exists(), "first start: asked once, ticked 'remember' -> stored")
class NoDlg:
    def __init__(self, *a, **k): raise AssertionError("password prompt must not appear")
L.UnlockDialog = NoDlg
ok(L.open_vault(new_vault()), "next start: opens with NO password prompt")
L.KeyStore.forget()
class FakeNo(FakeDlg):
    def values(self): return "master-pass-2", False
L.UnlockDialog = FakeNo; asked.clear()
ok(L.open_vault(new_vault()) and not L.KeyStore.exists(), "not ticked -> nothing remembered")
ok(L.open_vault(new_vault()) and len(asked) == 2, "...and it keeps asking")

# 5) failure-safe on Windows-style errors: never locks you out, just asks
L.IS_WIN = True
def boom(*a, **k): raise OSError("dpapi unavailable")
L._dpapi = boom
ok(L.KeyStore.save(salt, key) is None and L.KeyStore.load() is None and not new_vault().try_remembered(), "Windows protection failing -> not remembered, no crash, app just asks")
L.IS_WIN = False

# 6) Security menu toggle + key refresh when the password changes
v = new_vault(); v.load_plain() if False else None
v = new_vault(); assert v.try_remembered() is False
v.unlock("master-pass-2"); w = L.MainWindow(v); w.show()
ok(not w.act_remember.isChecked(), "menu item starts unticked")
w.act_remember.setChecked(True); w.act_remember.trigger() if False else w._toggle_remember(True)
ok(L.KeyStore.exists() and L.KeyStore.load()[1] == v.key, "ticking the menu item remembers the current key")
answers = iter(["new-master-3", "new-master-3"]); QInputDialog.getText = staticmethod(lambda *a, **k: (next(answers), True))
w.set_pw(); ok(L.KeyStore.load() == (v.salt, v.key), "changing the master password updates the remembered key")
ok(new_vault().try_remembered(), "next start still opens silently after the password change")
w.act_remember.setChecked(False); w._toggle_remember(False); ok(not L.KeyStore.exists(), "unticking forgets it")
print("ALL REMEMBER TESTS PASSED")

