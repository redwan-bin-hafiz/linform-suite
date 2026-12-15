import sys, os, json, tempfile
from pathlib import Path
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp + "/c", XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
sys.path.insert(0, "/home/claude/linform-suite/app")
import linform as L
from PySide6.QtWidgets import QApplication, QMessageBox, QInputDialog, QFileDialog
app = QApplication(sys.argv)
v = L.Vault(); v.load_plain(); w = L.MainWindow(v); w.show(); P = w.panel
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
P.edits["email"].setText("a@b.c"); P.save_btn.click()
ok("Saved" in P.save_btn.text() and P.save_note.text().startswith("✓ Saved "), f"local save: button '{P.save_btn.text()}', note '{P.save_note.text()}'")
ok("saved at" in w.statusBar().currentMessage(), f"status bar: {w.statusBar().currentMessage()}")
ok(json.load(open(L.DEFAULT_VAULT))["profiles"][0]["fields"]["email"] == "a@b.c", "value really written to the vault file")
P.save_note.setText(""); P.save_btn.click(); ok(P.save_note.text().startswith("✓ Saved"), "clicking Save with no changes still confirms")
w.statusBar().clearMessage(); next(a for a in w.menuBar().actions()[0].menu().actions() if a.text() == 'Save profile').trigger()
ok("saved at" in w.statusBar().currentMessage(), "Ctrl+S / File > Save profile also confirms")
scr = app.primaryScreen().availableGeometry(); ok(w.height() <= scr.height(), f"window height {w.height()} fits the screen height {scr.height()} (so the Save button isn't cut off)")
# synced vault wording
QMessageBox.information = staticmethod(lambda *a, **k: None); QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
shared = Path(tmp) / "Sync"; shared.mkdir(); answers = iter(["pw-123456", "pw-123456"])
QInputDialog.getText = staticmethod(lambda *a, **k: (next(answers), True)); QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: str(shared))
w.choose_vault(); P.edits["phone"].setText("123"); P.save_btn.click()
ok("shared folder" in P.save_note.text() and "Saved &" not in P.save_note.text(), f"synced vault wording is honest: '{P.save_note.text()}'")
print("ALL SAVE TESTS PASSED")

