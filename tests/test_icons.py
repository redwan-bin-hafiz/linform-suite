import sys, os, json, tempfile
from pathlib import Path
tmp = tempfile.mkdtemp(); os.environ.update(XDG_CONFIG_HOME=tmp, XDG_DATA_HOME=tmp, XDG_RUNTIME_DIR=tmp)
ROOT = Path("/home/claude/linform-suite"); sys.path.insert(0, str(ROOT / "app"))
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
ok = lambda c, m: print(("PASS " if c else "FAIL ") + m) or (c or sys.exit(1))
for f in ("app/linform.ico", "app/linform.png", "assets/linform.ico"):
    ok((ROOT / f).exists() and not QIcon(str(ROOT / f)).isNull(), f"{f} exists and loads as an icon")
m = json.load(open(ROOT / "extension/manifest.json"))
ok(all((ROOT / "extension" / p).exists() for p in list(m["icons"].values()) + list(m["action"]["default_icon"].values())), "every icon listed in the extension manifest exists")
ps = (ROOT / "install.ps1").read_text(encoding="utf-8")
ok("IconLocation" in ps and "linform.ico" in ps and "CurrentVersion\\Uninstall\\LinForm" in ps, "Windows installer sets the shortcut icon and the Apps & features entry")
exe = ROOT / "LinForm-Setup.exe"
if exe.exists():
    import subprocess
    out = subprocess.run(["wrestool", "-l", str(exe)], capture_output=True, text=True).stdout
    ok("--type=14" in out, "LinForm-Setup.exe has an embedded icon")
    ok(exe.read_bytes()[:2] == b"MZ", "LinForm-Setup.exe is a Windows executable (MZ header)")
print("ALL ICON TESTS PASSED")

