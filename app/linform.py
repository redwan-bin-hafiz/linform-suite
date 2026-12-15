#!/usr/bin/env python3
"""LinForm — native Linux form-filler & profile vault (Qt / PySide6).

* Profile editor + vault; the browser extension fills the pages. (An optional built-in browser exists: View menu.)
* Optional auto-type into ANY other window (xdotool / wtype / ydotool).
* Profiles stored in ~/.config/linform/vault.json, optionally AES-256-GCM encrypted.
"""
import base64, copy, getpass, json, os, re, shutil, subprocess, sys, time, uuid
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from PySide6.QtCore import QLockFile, Qt, QTimer, QUrl
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QMenu, QSystemTrayIcon, QFrame, QHeaderView, QScrollArea, QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolButton, QVBoxLayout, QWidget,
)

APP_DIR = Path(__file__).resolve().parent
IS_WIN = sys.platform.startswith("win")
if IS_WIN:
    CONF = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / "linform"
    DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "linform"
else:
    CONF = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linform"
    DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "linform"
DEFAULT_VAULT = CONF / "vault.json"
SYNC_NAME = "linform-vault.json"
# Standard custom rows, in this order: (Field name, Other matching strings). Values start empty.
STD_FIELDS = [("first name", ""), ("last name", ""), ("url", "website"), ("username", "name"), ("password", "userpass"),
              ("email", "e mail"), ("about me", "description"), ("phone", "mobile, number, telephone"),
              ("keyword", "title"), ("location", "country"), ("nickname", "")]
FILL_JS = (APP_DIR / "fill.js").read_text(encoding="utf-8")


def sock_path() -> str:
    if IS_WIN: return "linform-" + getpass.getuser()          # Qt turns this into \\.\pipe\linform-<user>
    rd = os.environ.get("XDG_RUNTIME_DIR")
    return str(Path(rd) / "linform.sock") if rd and os.path.isdir(rd) else str(CONF / "linform.sock")


def build_js(fields, custom, host, mode):
    call = "linformFill(%s,%s,%s,%s)" % (json.dumps(fields), json.dumps(custom), json.dumps(host), json.dumps(mode))
    if mode == "scan": call = "JSON.stringify(%s)" % call        # arrays of objects travel as JSON text
    return "(function(){\n%s\nreturn %s;\n})()" % (FILL_JS, call)

FIELDS = [      # same order as the Custom fields rows: first name, last name, url, username, password, email, about me, phone, keyword, location
    ("firstName", "First name"), ("lastName", "Last name"), ("website", "Website URL"), ("username", "Username"),
    ("password", "Password"), ("email", "Email"), ("bio", "Bio / Description"), ("phone", "Phone"),
    ("jobTitle", "Job title"), ("country", "Country"), ("city", "City"), ("state", "State / Division"),
    ("zip", "Postal code"), ("address", "Address"), ("company", "Company / Organization"), ("fullName", "Full name"),
]


# ───────────────────────── vault ─────────────────────────
def b64e(b: bytes) -> str: return base64.b64encode(b).decode()
def b64d(s: str) -> bytes: return base64.b64decode(s)
def derive(pw: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**15, r=8, p=1).derive(pw.encode())


# Typing a profile field's name as a VALUE (e.g. "username") stores a live reference "{username}" instead of a copy.
REF_MAP = {"fullname": "fullName", "firstname": "firstName", "givenname": "firstName", "lastname": "lastName", "surname": "lastName",
           "familyname": "lastName", "email": "email", "emailaddress": "email", "username": "username", "password": "password",
           "phone": "phone", "phonenumber": "phone", "website": "website", "websiteurl": "website", "company": "company",
           "companyorganization": "company", "organization": "company", "jobtitle": "jobTitle", "address": "address", "city": "city",
           "state": "state", "statedivision": "state", "zip": "zip", "zipcode": "zip", "postalcode": "zip", "country": "country",
           "bio": "bio", "biodescription": "bio"}


def norm_key(s) -> str: return re.sub(r"[^a-z0-9\u0980-\u09ff]+", "", str(s).lower())


def to_reference(value: str, custom_labels=()) -> str:
    v = (value or "").strip()
    if not v or (v.startswith("{") and v.endswith("}")): return value
    n = norm_key(v)
    if n in ("skip", "dontfill", "donotfill", "neverfill", "leaveblank", "ignore"): return "{skip}"     # a never-fill rule
    if n in REF_MAP: return "{" + REF_MAP[n] + "}"
    for lab in custom_labels:
        if norm_key(lab) == n: return "{" + lab.strip() + "}"
    return value


FIELD_LABELS = dict(FIELDS)


def effective_custom(p) -> list:
    """Custom rows + one hidden row per built-in field that was renamed or has 'other matching strings'
    (its value is a live {reference} to the field), so pages are matched by your own field names too."""
    out = list(p.get("custom", []))
    for k, default in FIELDS:
        label = (p.get("flabels") or {}).get(k, "").strip(); alt = (p.get("falt") or {}).get(k, "").strip()
        if (label or alt) and p["fields"].get(k):
            out.append({"label": label or default, "alt": alt, "value": "{%s}" % k, "site": "", "builtin": True, "bkey": k})
    return out


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_FILE = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "autostart" / "linform.desktop"


def autostart_command() -> list:
    """What the operating system runs when you sign in: LinForm, quietly in the tray (no console window on Windows)."""
    exe = Path(sys.executable)
    if IS_WIN and exe.with_name("pythonw.exe").exists(): exe = exe.with_name("pythonw.exe")
    return [str(exe), str(Path(__file__).resolve()), "--tray"]


def autostart_enabled() -> bool:
    if IS_WIN:
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k: winreg.QueryValueEx(k, "LinForm")
            return True
        except Exception:
            return False
    return AUTOSTART_FILE.exists()


def autostart_set(on: bool) -> bool:
    try:
        if IS_WIN:
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                if on: winreg.SetValueEx(k, "LinForm", 0, winreg.REG_SZ, " ".join('"%s"' % a for a in autostart_command()))
                else:
                    try: winreg.DeleteValue(k, "LinForm")
                    except FileNotFoundError: pass
        elif on:
            AUTOSTART_FILE.parent.mkdir(parents=True, exist_ok=True)
            cmd = " ".join('"%s"' % a.replace('"', '\\"') for a in autostart_command())
            AUTOSTART_FILE.write_text("[Desktop Entry]\nType=Application\nName=LinForm\nComment=Profile vault and form filler\n"
                                      f"Exec={cmd}\nIcon={APP_DIR / 'linform.png'}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n", encoding="utf-8")
        else:
            try: AUTOSTART_FILE.unlink()
            except FileNotFoundError: pass
        return True
    except Exception:
        return False


def now_ms() -> int: return int(time.time() * 1000)
def load_settings() -> dict:
    try: return json.loads((CONF / "settings.json").read_text(encoding="utf-8"))
    except Exception: return {}
def save_settings(d: dict):
    CONF.mkdir(parents=True, exist_ok=True); (CONF / "settings.json").write_text(json.dumps(d), encoding="utf-8")
def file_sig(p: Path):
    try: st = p.stat(); return (st.st_mtime_ns, st.st_size)
    except OSError: return None


def _dpapi(data: bytes, protect: bool) -> bytes:
    """Windows data protection (DPAPI): only the same Windows user on this computer can decrypt it."""
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), BLOB()
    fn = ctypes.windll.crypt32.CryptProtectData if protect else ctypes.windll.crypt32.CryptUnprotectData
    if not fn(ctypes.byref(src), None, None, None, None, 0x01, ctypes.byref(out)):     # 0x01 = no UI prompts
        raise OSError("Windows data protection failed")
    try: return ctypes.string_at(out.pbData, out.cbData)
    finally: ctypes.windll.kernel32.LocalFree(out.pbData)


class KeyStore:
    """Optionally remembers the vault KEY (not your password) on this computer so LinForm can open without asking.
    Windows: DPAPI-protected file. Linux: the system keyring if available, else a file only your user can read."""
    FILE_WIN = CONF / "remember.bin"
    FILE_PLAIN = CONF / "remember.key"

    @staticmethod
    def _keyring():
        try:
            import keyring
            from keyring.backends import fail
            return None if isinstance(keyring.get_keyring(), fail.Keyring) else keyring
        except Exception:
            return None

    @classmethod
    def where(cls) -> str:
        if IS_WIN: return "protected by Windows, tied to your Windows login"
        return "your system keyring" if cls._keyring() else "a private file that only your user account can read"

    @classmethod
    def save(cls, salt: bytes, key: bytes):
        blob = json.dumps({"salt": b64e(salt), "key": b64e(key)}).encode()
        try:
            CONF.mkdir(parents=True, exist_ok=True)
            if IS_WIN: cls.FILE_WIN.write_bytes(_dpapi(blob, True))
            elif cls._keyring(): cls._keyring().set_password("LinForm", "vault-key", blob.decode())
            else:
                fd = os.open(cls.FILE_PLAIN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "wb") as f: f.write(blob)
            return cls.where()
        except Exception:
            return None

    @classmethod
    def load(cls):
        try:
            if IS_WIN: raw = _dpapi(cls.FILE_WIN.read_bytes(), False) if cls.FILE_WIN.exists() else None
            elif cls._keyring():
                got = cls._keyring().get_password("LinForm", "vault-key"); raw = got.encode() if got else None
            else: raw = cls.FILE_PLAIN.read_bytes() if cls.FILE_PLAIN.exists() else None
            if raw is None: return None
            d = json.loads(raw); return b64d(d["salt"]), b64d(d["key"])
        except Exception:
            return None                                    # anything wrong -> just ask for the password

    @classmethod
    def forget(cls):
        for f in (cls.FILE_WIN, cls.FILE_PLAIN):
            try: f.unlink()
            except OSError: pass
        try:
            if cls._keyring(): cls._keyring().delete_password("LinForm", "vault-key")
        except Exception:
            pass

    @classmethod
    def exists(cls) -> bool: return cls.load() is not None


class NeedPassword(Exception): pass     # the file on disk is encrypted with a key we don't have
class BadPassword(Exception): pass


class Vault:
    """Profiles on disk (optionally AES-256-GCM encrypted). Safe to keep in a folder that a sync tool shares between
    devices: changes made elsewhere are merged in, and edits made on two devices at once are never silently lost."""

    def __init__(self):
        vp = load_settings().get("vault_path")
        self.path = Path(vp) if vp else DEFAULT_VAULT
        self.profiles: list[dict] = []
        self.deleted: dict[str, int] = {}          # id -> time deleted (so deletions sync too)
        self.encrypted = False
        self.key: bytes | None = None
        self.salt: bytes | None = None
        self.base: dict[str, int] = {}             # profile id -> 'updated' at our last sync with the file
        self.sig = None                            # (mtime, size) of the file at our last read/write
        self.dirty = False                         # a save was postponed (file unreadable at that moment)
        self.need_password = None                  # UI callback(path) -> bool
        self.notes: list[str] = []

    @property
    def synced(self) -> bool: return self.path != DEFAULT_VAULT

    # ---- helpers
    @staticmethod
    def new_profile(name="New profile") -> dict:
        return {"id": str(uuid.uuid4()), "name": name, "fields": {k: "" for k, _ in FIELDS},
                "custom": [{"label": n, "value": "", "alt": a, "site": ""} for n, a in STD_FIELDS], "falt": {}, "flabels": {},
                "seq": "{username}{tab}{password}{enter}", "updated": now_ms()}

    @staticmethod
    def touch(p):
        """Mark a profile as edited now, remembering the version it came from (used to tell 'older' from 'concurrent')."""
        old = p.get("updated", 0)
        p["hist"] = (p.get("hist", []) + [old])[-40:]
        p["updated"] = max(now_ms(), old + 1)

    @staticmethod
    def standardize(custom):
        """Standard rows first, in STD_FIELDS order (reusing + keeping the values of rows you already have),
        then every other row in its existing order. Safe to run repeatedly."""
        rows = [dict(c) for c in custom]; used = set(); out = []
        for name, alt in STD_FIELDS:
            idx = next((i for i, c in enumerate(rows) if i not in used and not c.get("site") and
                        (c["label"].strip().lower() == name or (name == "password" and c["label"].strip().lower() == "userpass"))), None)
            if idx is None: out.append({"label": name, "value": "", "alt": alt, "site": ""}); continue
            used.add(idx); c = rows[idx]; c["label"] = name; c["alt"] = c.get("alt") or alt; out.append(c)
        return out + [c for i, c in enumerate(rows) if i not in used]

    @staticmethod
    def is_empty(p) -> bool: return not any(p["fields"].values()) and not any(c["value"] for c in p["custom"])

    @staticmethod
    def _content(p): return {k: p.get(k) for k in ("name", "fields", "custom", "seq", "falt", "flabels")}

    @staticmethod
    def _normalize(profiles, mtime_ms):
        for p in profiles:
            p.setdefault("id", str(uuid.uuid4())); p.setdefault("name", "Untitled")
            f = p.get("fields", {}); p["fields"] = {k: f.get(k, "") for k, _ in FIELDS}
            cs = []
            for c in p.get("custom", []):
                label, alt = str(c.get("label", "")), str(c.get("alt", ""))
                if "," in label and not alt:                       # older entries: "skype, discord" -> name + other strings
                    first, *rest = label.split(","); label, alt = first.strip(), ", ".join(x.strip() for x in rest)
                cs.append({"label": label, "value": c.get("value", ""), "alt": alt, "site": c.get("site", "")})
            p["custom"] = cs
            p["falt"] = {k: str(v).strip() for k, v in (p.get("falt") or {}).items() if k in FIELD_LABELS and str(v).strip()}
            p["flabels"] = {k: str(v).strip() for k, v in (p.get("flabels") or {}).items()
                            if k in FIELD_LABELS and str(v).strip() and str(v).strip() != FIELD_LABELS[k]}
            p.setdefault("seq", "{username}{tab}{password}{enter}"); p.setdefault("updated", mtime_ms)
        return profiles

    def on_disk_encrypted(self) -> bool:
        try: return bool(json.loads(self.path.read_text(encoding="utf-8")).get("encrypted"))
        except Exception: return False

    def _read(self, path: Path):
        raw = json.loads(path.read_text(encoding="utf-8"))
        mtime = int(path.stat().st_mtime * 1000)
        if raw.get("encrypted"):
            salt = b64d(raw["salt"])
            if self.key is None or self.salt != salt: raise NeedPassword(path)
            try: data = json.loads(AESGCM(self.key).decrypt(b64d(raw["nonce"]), b64d(raw["data"]), None))
            except InvalidTag: raise NeedPassword(path)
        else:
            data = raw
        if isinstance(data, list): data = {"profiles": data, "deleted": {}}        # format v1
        return self._normalize(data.get("profiles", []), mtime), dict(data.get("deleted", {}))

    def _mark_synced(self):
        self.sig = file_sig(self.path); self.base = {p["id"]: p["updated"] for p in self.profiles}; self.dirty = False

    # ---- opening
    def try_password(self, pw: str, path: Path | None = None) -> bool:
        path = path or self.path
        raw = json.loads(path.read_text(encoding="utf-8")); salt = b64d(raw["salt"]); key = derive(pw, salt)
        try: AESGCM(key).decrypt(b64d(raw["nonce"]), b64d(raw["data"]), None)
        except InvalidTag: return False
        self.key, self.salt, self.encrypted = key, salt, True
        return True

    def try_remembered(self) -> bool:
        """Open the vault with the key remembered on this computer (if it still matches the file)."""
        got = KeyStore.load()
        self.clean_leftovers()
        if not got or not self.path.exists(): return False
        salt, key = got
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not raw.get("encrypted") or b64d(raw["salt"]) != salt: return False        # password was changed elsewhere
            AESGCM(key).decrypt(b64d(raw["nonce"]), b64d(raw["data"]), None)
        except Exception:
            return False
        self.key, self.salt, self.encrypted = key, salt, True
        self.profiles, self.deleted = self._read(self.path); self._mark_synced()
        return True

    def unlock(self, pw: str) -> bool:
        self.clean_leftovers()
        if not self.try_password(pw): return False
        self.profiles, self.deleted = self._read(self.path); self._mark_synced(); return True

    def load_plain(self):
        self.clean_leftovers(); self.encrypted = False
        if self.path.exists(): self.profiles, self.deleted = self._read(self.path)
        self._mark_synced()

    def lock(self): self.profiles, self.key = [], None

    # ---- merging
    def merge(self, profiles, deleted) -> bool:
        """Merge another copy of the profiles (from disk / another device) into memory. True if memory changed."""
        snap = lambda: json.dumps([self.profiles, self.deleted], sort_keys=True)
        before = snap()
        local = {p["id"]: p for p in self.profiles}; remote = {p["id"]: p for p in profiles}
        tomb = dict(deleted)
        for k, v in self.deleted.items(): tomb[k] = max(v, tomb.get(k, 0))
        out = []
        for pid in [p["id"] for p in self.profiles] + [i for i in remote if i not in local]:
            L, R = local.get(pid), remote.get(pid)
            if L and R:
                if self._content(L) == self._content(R): out.append(L if L["updated"] >= R["updated"] else R); continue
                if R["updated"] in L.get("hist", []): out.append(L); continue        # R is just an older version of L
                if L["updated"] in R.get("hist", []): out.append(R); continue        # L is just an older version of R
                newer, older = (L, R) if L["updated"] >= R["updated"] else (R, L)     # truly concurrent edits: keep both
                c = copy.deepcopy(older); c["id"] = str(uuid.uuid4()); c["updated"] = now_ms(); c["hist"] = []
                c["name"] = f'{older["name"]} (conflict copy)'; out.append(c)
                self.notes.append(f'“{newer["name"]}” was edited on two devices — kept both versions.')
                out.append(newer)
            else:
                P = L or R
                if tomb.get(pid, 0) >= P["updated"]: continue          # deleted after its last edit
                out.append(P)
        alive = {p["id"] for p in out}; limit = now_ms() - 180 * 86400 * 1000
        self.profiles = out
        self.deleted = {k: v for k, v in tomb.items() if k not in alive and v > limit}
        return snap() != before

    def disk_changed(self) -> bool: return self.path.exists() and file_sig(self.path) != self.sig

    def sync_from_disk(self) -> bool:
        if not self.path.exists(): return False
        try: remote, rdel = self._read(self.path)
        except NeedPassword:
            if not (self.need_password and self.need_password(self.path)): raise
            remote, rdel = self._read(self.path)
        changed = self.merge(remote, rdel)
        self.sig = file_sig(self.path)
        return changed

    def conflict_files(self):
        if not self.path.parent.exists(): return []
        return [p for p in self.path.parent.glob(self.path.stem + "*")
                if p != self.path and p.suffix == ".json" and "conflict" in p.name.lower()]

    def absorb_conflicts(self) -> bool:
        """Sync tools (Syncthing, Dropbox, Nextcloud) leave a 'conflicted copy' when two devices edited offline."""
        changed = False
        for f in self.conflict_files():
            try: profiles, deleted = self._read(f)
            except (NeedPassword, ValueError, OSError): continue
            changed |= self.merge(profiles, deleted)
            try: f.rename(f.with_name(f.name + ".merged"))
            except OSError: pass
        return changed

    # ---- writing
    def save(self) -> bool:
        """Write to disk. If the file changed since we last read it, merge first so nothing from another device is lost."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.disk_changed():
            try: self.sync_from_disk()
            except (NeedPassword, ValueError, OSError): self.dirty = True; return False   # never overwrite what we can't read
        self._write(); return True

    def _write(self):
        payload = {"profiles": self.profiles, "deleted": self.deleted}
        if self.encrypted:
            nonce = os.urandom(12)
            ct = AESGCM(self.key).encrypt(nonce, json.dumps(payload).encode(), None)
            out = {"v": 2, "encrypted": True, "salt": b64e(self.salt), "nonce": b64e(nonce), "data": b64e(ct)}
        else:
            out = {"v": 2, "encrypted": False, **payload}
        tmp = self.path.with_name(self.path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(out, f); f.flush()
            try: os.fsync(f.fileno())                                     # really on disk before it replaces the good file
            except OSError: pass
        for _ in range(20):
            try: os.replace(tmp, self.path); break
            except PermissionError: time.sleep(0.1)                      # Windows: a sync client may hold the file briefly
        else: raise PermissionError(str(self.path))
        self._mark_synced()

    def clean_leftovers(self):
        """A crash between 'write temp file' and 'swap' leaves linform-vault.json.tmp behind: remove stale ones (never the real file)."""
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            if tmp.exists() and time.time() - tmp.stat().st_mtime > 30: tmp.unlink()
        except OSError:
            pass

    def set_password(self, pw: str):
        self.salt = os.urandom(16); self.key = derive(pw, self.salt); self.encrypted = True; self.save()

    def remove_password(self):
        self.encrypted, self.key, self.salt = False, None, None; self.save()

    # ---- moving / joining a synced vault
    def relocate(self, target: Path):
        old = self.path; self.path = target
        try: self._write(); self._read(target)
        except Exception: self.path = old; raise
        st = load_settings()
        if target == DEFAULT_VAULT: st.pop("vault_path", None)
        else: st["vault_path"] = str(target)
        save_settings(st)
        if old != target and old.exists():
            try: old.unlink()
            except OSError: pass

    def adopt(self, target: Path, pw: str):
        """Join an existing encrypted vault; non-empty local profiles are merged into it."""
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not raw.get("encrypted"): raise ValueError("That vault is not encrypted — open it on the device that created it and set a master password.")
        local = list(self.profiles); old = self.path
        if not self.try_password(pw, target): raise BadPassword()
        self.path = target
        self.profiles, self.deleted = self._read(target); self._mark_synced()
        self.merge([p for p in local if not self.is_empty(p)], {})
        self._write()
        save_settings({**load_settings(), "vault_path": str(target)})
        if old != target and old.exists():
            try: old.unlink()
            except OSError: pass


# ───────────────────────── profile panel ─────────────────────────
class ProfilePanel(QWidget):
    def __init__(self, vault: Vault):
        super().__init__()
        self.vault, self.cur_id, self._loading = vault, None, False
        self.combo = QComboBox(); self.combo.currentIndexChanged.connect(self._switch)
        new, delete = QPushButton("New"), QPushButton("Delete")
        new.clicked.connect(self.new_profile); delete.clicked.connect(self.delete_profile)
        top = QHBoxLayout(); top.addWidget(self.combo, 1); top.addWidget(new); top.addWidget(delete)

        self.name = QLineEdit(); self.name.setFrame(False)
        self.edits: dict[str, QWidget] = {}; self.alts: dict[str, QLineEdit] = {}
        rows = [("Profile name", None)] + [(label, k) for k, label in FIELDS]
        self.dt = QTableWidget(len(rows), 3); self.dt.setHorizontalHeaderLabels(["Field name", "Field value", "Other matching strings"])
        self.dt.verticalHeader().setDefaultSectionSize(30)
        for r, (label, k) in enumerate(rows):
            it = QTableWidgetItem(label)
            if k: it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable); it.setToolTip("Double-click to rename this field. Clear the text to restore the default name.")
            else: it.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.dt.setItem(r, 0, it)
            if k is None: w = self.name
            elif k == "bio": w = QPlainTextEdit(); w.setFrameShape(QFrame.Shape.NoFrame); self.dt.setRowHeight(r, 84)
            else: w = QLineEdit(); w.setFrame(False)
            if k == "password": w.setEchoMode(QLineEdit.EchoMode.Password)
            self.dt.setCellWidget(r, 1, w)
            if k:
                a = QLineEdit(); a.setFrame(False)
                a.setToolTip("Extra words that should also match this field on a web page (comma-separated).\nLeave empty to use LinForm's automatic detection.")
                self.edits[k], self.alts[k] = w, a; self.dt.setCellWidget(r, 2, a)
            else:
                blank = QTableWidgetItem(""); blank.setFlags(Qt.ItemFlag.NoItemFlags); self.dt.setItem(r, 2, blank)
        self.dt_keys = [None] + [k for k, _ in FIELDS]
        self.dt.itemChanged.connect(self._label_edited)
        hh = self.dt.horizontalHeader(); hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive); self.dt.setColumnWidth(0, 170)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch); hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.dt.setColumnWidth(2, 150)
        show = QCheckBox("Show password")
        show.toggled.connect(lambda on: self.edits["password"].setEchoMode(
            QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))

        self.table = QTableWidget(0, 4); self.table.setHorizontalHeaderLabels(["Field name", "Field value", "Other matching strings", "Site (optional)"])
        self.table.setToolTip("Field value: type text, or a profile field name (username, email, first name…) to link to it. {username} also works.")
        ch = self.table.horizontalHeader(); ch.setStretchLastSection(False)
        for c, mode in ((0, QHeaderView.ResizeMode.Interactive), (1, QHeaderView.ResizeMode.Stretch), (2, QHeaderView.ResizeMode.Interactive), (3, QHeaderView.ResizeMode.Interactive)):
            ch.setSectionResizeMode(c, mode)
        self.table.setColumnWidth(0, 120); self.table.setColumnWidth(2, 170); self.table.setColumnWidth(3, 110)
        self.table.verticalHeader().setDefaultSectionSize(30); self.table.setMinimumHeight(200)
        self.table.itemChanged.connect(self._value_edited)
        add, rem, std = QPushButton("+ Field"), QPushButton("− Field"), QPushButton("Add standard fields")
        std.setToolTip("Adds first name, last name, url, username, password, email, about me, phone, keyword, location, nickname (skips ones you already have)")
        std.clicked.connect(self.add_standard)
        add.clicked.connect(lambda: self.table.insertRow(self.table.rowCount()))
        rem.clicked.connect(lambda: self.table.removeRow(self.table.currentRow()))
        cb = QHBoxLayout(); cb.addWidget(add); cb.addWidget(rem); cb.addWidget(std); cb.addStretch()

        self.seq = QLineEdit("{username}{tab}{password}{enter}")
        self.save_btn = save = QPushButton("Save profile"); save.clicked.connect(self.save_clicked)
        self.save_note = QLabel(""); self.save_note.setStyleSheet("color:#15803d;font-weight:600")

        det = QWidget(); dl = QVBoxLayout(det)
        dinfo = QLabel("<b>Profile details</b> — your standard information. <i>Other matching strings</i> are extra words "
                       "(comma-separated) that should also match that field on a web page."); dinfo.setWordWrap(True)
        dl.addWidget(dinfo); dl.addWidget(self.dt, 1); dl.addWidget(show)
        cust = QWidget(); cl = QVBoxLayout(cust)
        info = QLabel("<b>Custom fields</b> — Field name + other matching strings (comma-separated). "
                      "A Site limits a row to one website. Rows with an empty value are ignored. "
                      "<b>Never fill a field:</b> give it the value <code>{skip}</code> (or type <i>skip</i>); use the field name <code>*</code> with a Site to switch LinForm off on that whole website."); info.setWordWrap(True)
        cl.addWidget(info); cl.addLayout(cb); cl.addWidget(self.table, 1)
        cl.addWidget(QLabel("<b>Auto-type sequence</b> (keys: {email} {username} {password} {tab} {enter} …)")); cl.addWidget(self.seq)
        tabs = QTabWidget(); tabs.addTab(det, "Details"); tabs.addTab(cust, "Custom fields"); tabs.setCurrentIndex(0)
        lay = QVBoxLayout(self); lay.addLayout(top); lay.addWidget(tabs, 1)
        bottom = QHBoxLayout(); bottom.addWidget(save, 1); bottom.addWidget(self.save_note); lay.addLayout(bottom)
        self._wire_autosave(); self.refresh()

    # data <-> UI
    def read_ui(self) -> dict:
        f = {}
        for k, _ in FIELDS:
            w = self.edits[k]
            f[k] = (w.toPlainText() if k == "bio" else w.text()).strip()
        if not f["fullName"] and (f["firstName"] or f["lastName"]):
            f["fullName"] = f"{f['firstName']} {f['lastName']}".strip()
        if f["fullName"] and not f["firstName"]:
            first, *rest = f["fullName"].split()
            f["firstName"], f["lastName"] = first, f["lastName"] or " ".join(rest)
        custom = []
        for r in range(self.table.rowCount()):
            a, b, alt, site = (self.table.item(r, i) for i in range(4))
            if a and a.text().strip():
                custom.append({"label": a.text().strip(), "value": b.text() if b else "",
                               "alt": alt.text().strip() if alt else "", "site": site.text().strip() if site else ""})
        falt = {k: a.text().strip() for k, a in self.alts.items() if a.text().strip()}
        return {"name": self.name.text().strip() or "Untitled", "fields": f, "custom": custom, "seq": self.seq.text(),
                "falt": falt, "flabels": self.flabels()}

    def profile(self):
        return next((p for p in self.vault.profiles if p["id"] == self.cur_id), None)

    def commit(self) -> bool:
        """Write the editor's contents into the profile and the vault file. True if anything had changed."""
        p = self.profile()
        if not p or self._loading: return False
        new = self.read_ui()
        if any(p.get(k) != new[k] for k in ("name", "fields", "custom", "seq", "falt", "flabels")):
            p.update(new); Vault.touch(p); self.vault.save()
            self._rebuild_combo(select=p["id"])
            return True
        return False

    def _wire_autosave(self):
        self._auto = QTimer(self); self._auto.setSingleShot(True); self._auto.setInterval(1500)
        self._auto.timeout.connect(self._autosave)
        sched = lambda *a: None if self._loading else self._auto.start()          # every change restarts the 1.5 s countdown
        for w in [self.name, self.seq, *self.edits.values(), *self.alts.values()]:
            (w.textChanged if hasattr(w, "textChanged") else w.textEdited).connect(sched)
        self.table.itemChanged.connect(sched); self.dt.itemChanged.connect(sched)

    def _autosave(self):
        if self._loading or (self.vault.encrypted and self.vault.key is None): return
        if self.commit():
            w = self.window()
            if hasattr(w, "_update_sync_label"): w._update_sync_label()
            self.statusBar_msg(f"✓ Auto-saved at {time.strftime('%H:%M:%S')}")

    def load_ui(self):
        self._loading = True
        p = self.profile() or {"name": "", "fields": {}, "custom": [], "seq": "{username}{tab}{password}{enter}"}
        self.name.setText(p["name"])
        for k, _ in FIELDS:
            w = self.edits[k]; v = p["fields"].get(k, "")
            w.setPlainText(v) if k == "bio" else w.setText(v)
            self.alts[k].setText((p.get("falt") or {}).get(k, ""))
            self.dt.item(self.dt_keys.index(k), 0).setText((p.get("flabels") or {}).get(k, FIELD_LABELS[k]))
        self.table.setRowCount(0)
        for c in p["custom"]:
            r = self.table.rowCount(); self.table.insertRow(r)
            for i, k in enumerate(("label", "value", "alt", "site")): self.table.setItem(r, i, QTableWidgetItem(c.get(k, "")))
        self.seq.setText(p.get("seq", "{username}{tab}{password}{enter}"))
        self._loading = False

    def _rebuild_combo(self, select=None):
        self._loading = True
        self.combo.clear()
        for p in self.vault.profiles: self.combo.addItem(p["name"], p["id"])
        if select: self.combo.setCurrentIndex(max(0, self.combo.findData(select)))
        self._loading = False

    def refresh(self):
        if not self.vault.profiles:
            self.vault.profiles.append(Vault.new_profile("My profile"))
        if not self.profile(): self.cur_id = self.vault.profiles[0]["id"]
        self._rebuild_combo(select=self.cur_id); self.load_ui()

    def _switch(self):
        if self._loading: return
        self.commit()
        self.cur_id = self.combo.currentData(); self.load_ui()

    def new_profile(self):
        self.commit()
        p = Vault.new_profile()
        self.vault.profiles.append(p); self.cur_id = p["id"]; self.vault.save()
        self._rebuild_combo(select=p["id"]); self.load_ui()

    def add_custom(self, entries):
        for e in entries:
            r = self.table.rowCount(); self.table.insertRow(r)
            for i, k in enumerate(("label", "value", "alt", "site")): self.table.setItem(r, i, QTableWidgetItem(e.get(k, "")))
        self.commit()

    def save_clicked(self):
        """Save button / Ctrl+S: save and tell the user clearly that it worked (where it was saved, and whether it synced)."""
        p = self.profile()
        if not p: return
        self.commit()
        v, name, when = self.vault, p["name"], time.strftime("%H:%M:%S")
        if v.dirty: note, bar = "⚠ Saved here, not synced yet", f"“{name}” is saved on this computer; the shared vault file could not be updated yet — LinForm will retry."
        elif v.synced: note, bar = f"✓ Saved to shared folder {when}", (f"✓ “{name}” saved to the shared folder ({v.path.parent}) at {when}. "
                                 "Your sync tool now copies it to your other computer; LinForm can't see when that finishes.")
        else: note, bar = f"✓ Saved {when}", f"✓ “{name}” saved at {when}."
        w = self.window()
        if hasattr(w, "_update_sync_label"): w._update_sync_label()
        self.save_note.setText(note); self.save_btn.setText("✓ Saved")
        QTimer.singleShot(2500, lambda: self.save_btn.setText("Save profile"))
        QTimer.singleShot(12000, lambda: self.save_note.setText("") if self.save_note.text() == note else None)
        self.statusBar_msg(bar)

    def _label_edited(self, it):
        """Details: an emptied field name goes back to the default name."""
        if self._loading or it.column() != 0 or it.row() == 0: return
        if not it.text().strip():
            self.dt.blockSignals(True); it.setText(FIELD_LABELS[self.dt_keys[it.row()]]); self.dt.blockSignals(False)

    def flabels(self) -> dict:
        out = {}
        for r, k in enumerate(self.dt_keys):
            if k and self.dt.item(r, 0):
                t = self.dt.item(r, 0).text().strip()
                if t and t != FIELD_LABELS[k]: out[k] = t
        return out

    def _value_edited(self, it):
        """Field value cell: typing a field name (username, email, first name, a custom row name…) links to it."""
        if self._loading or it.column() != 1: return
        own = (self.table.item(it.row(), 0).text() if self.table.item(it.row(), 0) else "").strip().lower()
        labels = [self.table.item(r, 0).text() for r in range(self.table.rowCount())
                  if r != it.row() and self.table.item(r, 0) and self.table.item(r, 0).text().strip().lower() != own]
        ref = to_reference(it.text(), labels + list(self.flabels().values()))
        if ref != it.text():
            self.table.blockSignals(True); it.setText(ref); self.table.blockSignals(False)
            self.statusBar_msg(f"“{ref}” is a link to that profile field and follows it when you change it.")

    def statusBar_msg(self, text):
        w = self.window()
        if hasattr(w, "statusBar"): w.statusBar().showMessage(text, 9000)

    def add_standard(self):
        """Put first name … nickname in the standard order, keeping the rows/values you already have."""
        self.commit(); p = self.profile()
        if not p: return
        p["custom"] = Vault.standardize(p["custom"]); Vault.touch(p); self.vault.save(); self.load_ui()

    def delete_profile(self):
        if QMessageBox.question(self, "Delete", "Delete this profile?") != QMessageBox.StandardButton.Yes: return
        self.vault.deleted[self.cur_id] = now_ms()
        self.vault.profiles = [p for p in self.vault.profiles if p["id"] != self.cur_id]
        self.cur_id = None; self.vault.save(); self.refresh()


class ScanDialog(QDialog):
    """Lists page fields LinForm doesn't know yet; tick the ones to save as custom fields."""
    def __init__(self, rows, host, parent=None, labels=()):
        super().__init__(parent); self.setWindowTitle("Unhandled fields on this page"); self.resize(900, 460)
        self.rows = rows; self.labels = list(labels)
        self.t = QTableWidget(len(rows), 5)
        self.t.setHorizontalHeaderLabels(["Save", "Field on page", "Field name", "Field value", "Site"])
        for i, r in enumerate(rows):
            chk = QTableWidgetItem(); chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Unchecked); self.t.setItem(i, 0, chk)
            hint = r["label"] or r["name"]
            if r["options"]: hint += "  [" + " / ".join(r["options"][:6]) + (" …" if len(r["options"]) > 6 else "") + "]"
            it = QTableWidgetItem(f"{hint}  ({r['type']})"); it.setFlags(Qt.ItemFlag.ItemIsEnabled); self.t.setItem(i, 1, it)
            self.t.setItem(i, 2, QTableWidgetItem(r["alias"]))
            self.t.setItem(i, 3, QTableWidgetItem("yes" if r["type"] == "checkbox" else ""))
            self.t.setItem(i, 4, QTableWidgetItem(host))
        self.t.setColumnWidth(0, 45); self.t.setColumnWidth(1, 330); self.t.setColumnWidth(2, 170); self.t.setColumnWidth(3, 170)
        self.t.horizontalHeader().setStretchLastSection(True)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Tick a field, type the value to use, and keep the Site so it only applies to this forum "
                             "(clear Site to use it everywhere). Checkbox value: yes / no.\nTip: type a profile field name "
                             "(username, email, first name…) as the value to link to that field instead of copying it."))
        lay.addWidget(self.t); lay.addWidget(bb)

    def entries(self):
        out = []
        for i in range(self.t.rowCount()):
            if self.t.item(i, 0).checkState() == Qt.CheckState.Checked and self.t.item(i, 3).text().strip():
                raw = self.t.item(i, 3).text()
                val = raw if self.rows[i]["type"] in ("select", "checkbox", "radio") else to_reference(raw, self.labels)
                out.append({"label": self.t.item(i, 2).text().strip(), "value": val, "alt": "",
                            "site": self.t.item(i, 4).text().strip()})
        return out


class Bridge:
    """Local socket used by the browser-extension helper (linform_host.py)."""
    def __init__(self, win):
        self.win = win
        self.server = QLocalServer(win)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._new)
        self.ok = self.server.listen(sock_path())

    def _new(self):
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection(); buf = bytearray()
            def ready(sock=sock, buf=buf):
                buf.extend(sock.readAll().data())
                if b"\n" not in buf: return
                try: resp = self.handle(json.loads(bytes(buf).decode()))
                except Exception as e: resp = {"ok": False, "error": str(e)}
                buf.clear(); sock.write(json.dumps(resp).encode() + b"\n"); sock.flush(); sock.disconnectFromServer()
            sock.readyRead.connect(ready); sock.disconnected.connect(sock.deleteLater)

    def approved(self, origin: str) -> bool:
        f = CONF / "approved.json"
        ok = json.loads(f.read_text()) if f.exists() else []
        if origin in ok: return True
        r = QMessageBox.question(self.win, "LinForm", "Allow this browser extension to read your profiles?\n\n" + (origin or "unknown origin"))
        if r != QMessageBox.StandardButton.Yes: return False
        ok.append(origin); CONF.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(ok)); os.chmod(f, 0o600)
        return True

    def handle(self, req: dict) -> dict:
        w, v, cmd = self.win, self.win.vault, req.get("cmd")
        locked = v.encrypted and v.key is None
        if cmd == "show": QTimer.singleShot(0, w.show_window); return {"ok": True}
        if cmd == "status": return {"ok": True, "locked": locked}
        if locked: return {"ok": False, "error": "LinForm is locked — unlock it in the app."}
        if not self.approved(req.get("origin", "")): return {"ok": False, "error": "Access was denied in the LinForm app."}
        w.panel.commit()
        if cmd == "list":
            return {"ok": True, "current": w.panel.cur_id, "profiles": [{"id": p["id"], "name": p["name"]} for p in v.profiles]}
        p = next((x for x in v.profiles if x["id"] == req.get("id")), None)
        if not p: return {"ok": False, "error": "Profile not found."}
        if cmd == "get":
            w.statusBar().showMessage(f"Shared “{p['name']}” with the browser.", 5000)
            return {"ok": True, "profile": {"name": p["name"], "fields": p["fields"], "custom": effective_custom(p)}}
        if cmd == "remove_custom":
            label, site = str(req.get("label", "")).strip().lower(), str(req.get("site", "")).strip()
            before = len(p["custom"])
            p["custom"] = [c for c in p["custom"] if not (c["label"].strip().lower() == label and c.get("site", "") == site)]
            if len(p["custom"]) == before: return {"ok": False, "error": "Rule not found."}
            Vault.touch(p); v.save()
            if w.panel.cur_id == p["id"]: w.panel.load_ui()
            w.statusBar().showMessage(f"Removed the rule “{req.get('label', '')}”.", 5000)
            return {"ok": True}
        if cmd == "add_custom":
            label, site = str(req.get("label", "")).strip(), str(req.get("site", "")).strip()
            if not label: return {"ok": False, "error": "Empty label."}
            p["custom"] = [c for c in p["custom"] if not (c["label"].lower() == label.lower() and c.get("site", "") == site)]
            p["custom"].append({"label": label, "value": str(req.get("value", "")), "alt": str(req.get("alt", "")), "site": site}); Vault.touch(p)
            v.save()
            if w.panel.cur_id == p["id"]: w.panel.load_ui()
            w.statusBar().showMessage(f"Saved custom field “{label}”.", 5000)
            return {"ok": True}
        return {"ok": False, "error": "Unknown command."}


# ───────────────────────── main window ─────────────────────────
def detect_typer():
    wayland = bool(os.environ.get("WAYLAND_DISPLAY"))
    order = ["wtype", "ydotool", "xdotool"] if wayland else ["xdotool", "wtype", "ydotool"]
    return next((t for t in order if shutil.which(t)), None)


def type_text(tool, text):
    cmds = {"xdotool": ["xdotool", "type", "--clearmodifiers", "--delay", "15", "--", text],
            "wtype": ["wtype", "--", text], "ydotool": ["ydotool", "type", "--", text]}
    subprocess.run(cmds[tool], check=False)


def press(tool, key):  # key: tab | enter
    cmds = {"xdotool": ["xdotool", "key", "Tab" if key == "tab" else "Return"],
            "wtype": ["wtype", "-k", "Tab" if key == "tab" else "Return"],
            "ydotool": ["ydotool", "key", "15:1", "15:0"] if key == "tab" else ["ydotool", "key", "28:1", "28:0"]}
    subprocess.run(cmds[tool], check=False)


class MainWindow(QMainWindow):
    def __init__(self, vault: Vault):
        super().__init__()
        self.vault = vault
        self.setWindowTitle("LinForm")
        self.panel, self.browser, self.right = ProfilePanel(vault), None, None
        self.panel.setMinimumWidth(500)
        self.split = QSplitter(); self.split.addWidget(self.panel); self.setCentralWidget(self.split)
        self._menus(); self.statusBar().showMessage("Ready")
        self.sync_label = QLabel(); self.statusBar().addPermanentWidget(self.sync_label); self._update_sync_label()
        vault.need_password = self._ask_password_for; self._nag_until = 0.0
        self._migrate_standard_fields()
        self.sync_timer = QTimer(self); self.sync_timer.timeout.connect(self.sync_tick); self.sync_timer.start(3000)
        self.bridge = Bridge(self)
        if not self.bridge.ok: self.statusBar().showMessage("Browser bridge unavailable: " + self.bridge.server.errorString())
        self.set_browser(os.environ.get("LINFORM_BROWSER") == "1" or bool(load_settings().get("browser")), quiet=True)
        self._quitting = False; self.tray = None; self._setup_tray()

    # ── tray / background
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.act_tray.setEnabled(False); self.act_tray.setChecked(False)
            self.act_tray.setToolTip("Your desktop has no system tray, so closing the window quits LinForm.")
            return
        icon = APP_DIR / ("linform.ico" if IS_WIN else "linform.png")
        t = QSystemTrayIcon(QIcon(str(icon)) if icon.exists() else self.windowIcon(), self); t.setToolTip("LinForm")
        m = QMenu(); m.addAction("Open LinForm", self.show_window); m.addAction("Lock now", self.lock); m.addSeparator()
        m.addAction("Quit LinForm", self.quit_app)
        t.setContextMenu(m); self._tray_menu = m
        t.activated.connect(lambda r: self.show_window() if r in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        t.show(); self.tray = t
        QApplication.setQuitOnLastWindowClosed(False)

    def show_window(self):
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show(); self.raise_(); self.activateWindow()

    def quit_app(self):
        self._quitting = True
        try: self.panel.commit()
        except Exception: pass
        if self.tray: self.tray.hide()
        QApplication.quit()

    def _toggle_autostart(self, on: bool):
        if not autostart_set(on):
            QMessageBox.warning(self, "LinForm", "Could not change the start-up setting for this account.")
        self.act_autostart.setChecked(autostart_enabled())

    def _toggle_setting(self, key: str, on: bool): save_settings({**load_settings(), key: on})

    def _fit_window(self, wide: bool):
        scr = QApplication.primaryScreen().availableGeometry() if QApplication.primaryScreen() else None
        w, h = (1250 if wide else 640), 780
        if scr: w, h = min(w, scr.width() - 40), min(h, scr.height() - 60)
        self.resize(w, h)

    def set_browser(self, on: bool, quiet: bool = False) -> bool:
        """The built-in browser is optional and off by default (the browser extension does the filling)."""
        if on and self.browser is None:
            try:
                from browser_pane import BrowserPane
            except ImportError:
                if not quiet:
                    QMessageBox.information(self, "Built-in browser", "The optional built-in browser needs the PySide6-Addons package.\n"
                        "Install it inside LinForm's environment (pip install PySide6-Addons) and try again.\n\n"
                        "Most people don't need it: the LinForm browser extension fills pages in Chrome, Edge, Brave and Firefox.")
                on = False
            else:
                self.browser = BrowserPane(DATA)
                right = QWidget(); rl = QVBoxLayout(right); rl.setContentsMargins(0, 0, 0, 0)
                fill = QPushButton("Fill this page  (Ctrl+Shift+F)"); fill.clicked.connect(self.fill_page)
                scan = QPushButton("Scan page fields…  (Ctrl+Shift+S)"); scan.clicked.connect(self.scan_page)
                row = QHBoxLayout(); row.addWidget(fill, 1); row.addWidget(scan, 1)
                rl.addLayout(row); rl.addWidget(self.browser, 1)
                self.right = right; self.split.addWidget(right); self.split.setSizes([640, 610])
        elif not on and self.browser is not None:
            self.right.setParent(None); self.right.deleteLater(); self.right = self.browser = None
        for a in self.browser_actions: a.setEnabled(on)
        self.act_browser.blockSignals(True); self.act_browser.setChecked(on); self.act_browser.blockSignals(False)
        if os.environ.get("LINFORM_BROWSER") != "1": save_settings({**load_settings(), "browser": on})
        QTimer.singleShot(0, lambda: self._fit_window(on))      # after Qt has re-laid-out the window (otherwise the old minimum width wins)
        return on

    def _menus(self):
        def act(menu, text, fn, key=None):
            a = QAction(text, self); a.triggered.connect(fn)
            if key: a.setShortcut(QKeySequence(key))
            menu.addAction(a); return a
        f = self.menuBar().addMenu("&File")
        if not IS_WIN: act(f, "Auto-type into other window", self.autotype, "Ctrl+Shift+T")
        self.browser_actions = [                              # these only work while the optional built-in browser is shown
            act(f, "Fill this page (built-in browser)", self.fill_page, "Ctrl+Shift+F"),
            act(f, "Scan page fields… (built-in browser)", self.scan_page, "Ctrl+Shift+S"),
            act(f, "New tab", lambda: self.browser.new_tab(QUrl("https://duckduckgo.com")), "Ctrl+T"),
            act(f, "Close tab", lambda: self.browser.close_tab(self.browser.tabs.currentIndex()), "Ctrl+W"),
            act(f, "Focus address bar", lambda: self.browser.url.setFocus(), "Ctrl+L")]
        f.addSeparator()
        act(f, "Save profile", self.panel.save_clicked, "Ctrl+S")
        f.addSeparator()
        act(f, "Export profiles…", self.export); act(f, "Import profiles…", self.import_)
        f.addSeparator(); act(f, "Quit LinForm", self.quit_app, "Ctrl+Q")
        sm = self.menuBar().addMenu("S&ettings")
        self.act_autostart = QAction("Start LinForm when I sign in (quietly, in the tray)", self, checkable=True)
        self.act_autostart.setChecked(autostart_enabled()); self.act_autostart.triggered.connect(self._toggle_autostart); sm.addAction(self.act_autostart)
        self.act_tray = QAction("Keep running in the tray when I close the window", self, checkable=True)
        self.act_tray.setChecked(bool(load_settings().get("tray_on_close", True)))
        self.act_tray.triggered.connect(lambda on: self._toggle_setting("tray_on_close", on)); sm.addAction(self.act_tray)
        self.act_extlaunch = QAction("Let the browser extension start LinForm when it needs it", self, checkable=True)
        self.act_extlaunch.setChecked(bool(load_settings().get("ext_autolaunch", True)))
        self.act_extlaunch.triggered.connect(lambda on: self._toggle_setting("ext_autolaunch", on)); sm.addAction(self.act_extlaunch)
        vm = self.menuBar().addMenu("&View")
        self.act_browser = QAction("Show built-in browser (optional)", self, checkable=True)
        self.act_browser.triggered.connect(lambda on: self.set_browser(on)); vm.addAction(self.act_browser)
        s = self.menuBar().addMenu("&Security")
        act(s, "Set / change master password…", self.set_pw)
        act(s, "Remove master password…", self.remove_pw)
        act(s, "Lock now", self.lock, "Ctrl+Shift+L")
        self.act_remember = QAction("Remember master password on this computer", self, checkable=True)
        self.act_remember.setChecked(KeyStore.exists()); self.act_remember.triggered.connect(self._toggle_remember)
        s.addAction(self.act_remember)
        sy = self.menuBar().addMenu("S&ync")
        act(sy, "Sync vault through a folder…", self.choose_vault)
        act(sy, "Stop syncing (use a local vault)", self.stop_sync)
        act(sy, "Sync now", self.sync_tick)

    # ── actions
    def fill_page(self):
        if not self.browser: return
        self.panel.commit(); p = self.panel.profile()
        js = build_js(p["fields"], effective_custom(p), self.browser.view().url().host(), "fill")
        def done(n):
            self.statusBar().showMessage(f"Filled {int(n)} field(s)." if n else "No matching empty fields in the main page.", 6000)
            def again():                                  # boxes that switch on / get re-drawn after the first fill (e.g. confirm password)
                self.browser.view().page().runJavaScript(js, 0, lambda m: self.statusBar().showMessage(f"Filled {int(n) + int(m)} field(s).", 6000) if m else None)
            QTimer.singleShot(700, again)
        self.browser.view().page().runJavaScript(js, 0, done)

    def scan_page(self):
        if not self.browser: return
        self.panel.commit(); p = self.panel.profile(); host = self.browser.view().url().host()
        js = build_js(p["fields"], effective_custom(p), host, "scan")
        def done(raw):
            rows = json.loads(raw) if raw else []
            if not rows: self.statusBar().showMessage("No unhandled fields found on this page.", 6000); return
            d = ScanDialog(rows, host.removeprefix("www."), self, [c["label"] for c in p["custom"]] + list((p.get("flabels") or {}).values()))
            if d.exec(): self.panel.add_custom(d.entries()); self.statusBar().showMessage("Saved. Click Fill again.", 6000)
        self.browser.view().page().runJavaScript(js, 0, done)

    def autotype(self):
        tool = detect_typer()
        if not tool:
            QMessageBox.warning(self, "Auto-type", "Install one of: xdotool (X11), wtype (wlroots Wayland) or ydotool."); return
        self.panel.commit(); p = self.panel.profile()
        self.statusBar().showMessage("Click into the target field in another window — typing starts in 4 s…", 4000)
        QTimer.singleShot(4000, lambda: self._run_autotype(tool, p))

    def _run_autotype(self, tool, p):
        for part in re.split(r"(\{\w+\})", p.get("seq", "")):
            m = re.fullmatch(r"\{(\w+)\}", part)
            if m and m.group(1) in ("tab", "enter"): press(tool, m.group(1))
            elif m: type_text(tool, p["fields"].get(m.group(1), ""))
            elif part: type_text(tool, part)
        self.statusBar().showMessage("Auto-type finished.", 4000)

    def export(self):
        self.panel.commit()
        if not self.vault.encrypted and QMessageBox.question(
                self, "Export", "The exported file will NOT be encrypted. Continue?") != QMessageBox.StandardButton.Yes: return
        path, _ = QFileDialog.getSaveFileName(self, "Export", "linform-profiles.json", "JSON (*.json)")
        if path: Path(path).write_text(json.dumps(self.vault.profiles, indent=2)); os.chmod(path, 0o600)

    def import_(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import", "", "JSON (*.json)")
        if not path: return
        try:
            for p in json.loads(Path(path).read_text()):
                n = Vault.new_profile(p.get("name", "Imported")); n["fields"].update(p.get("fields", {}))
                n["custom"] = Vault._normalize([{"custom": p.get("custom", [])}], 0)[0]["custom"]
                self.vault.profiles.append(n)
            self.vault.save(); self.panel.refresh()
        except Exception: QMessageBox.warning(self, "Import", "Invalid file.")

    def set_pw(self):
        pw, ok = QInputDialog.getText(self, "Master password", "New master password (min 8 chars):", QLineEdit.EchoMode.Password)
        if not ok: return
        if len(pw) < 8: QMessageBox.warning(self, "Too short", "Use at least 8 characters."); return
        pw2, ok = QInputDialog.getText(self, "Master password", "Repeat it:", QLineEdit.EchoMode.Password)
        if ok and pw == pw2:
            self.panel.commit(); self.vault.set_password(pw); self._refresh_remembered()
            QMessageBox.information(self, "Encrypted", "Vault encrypted. The password cannot be recovered if forgotten.")
        elif ok: QMessageBox.warning(self, "Mismatch", "Passwords did not match.")

    def remove_pw(self):
        if self.vault.synced:
            QMessageBox.information(self, "Synced vault", "A synced vault must stay encrypted. Use Sync → Stop syncing first."); return
        if self.vault.encrypted and QMessageBox.question(
                self, "Remove", "Store profiles unencrypted?") == QMessageBox.StandardButton.Yes:
            self.vault.remove_password(); KeyStore.forget(); self.act_remember.setChecked(False)

    def _migrate_standard_fields(self):
        st = load_settings()
        if st.get("std_fields_v1") or not self.vault.profiles or (self.vault.encrypted and self.vault.key is None): return
        for p in self.vault.profiles:
            new = Vault.standardize(p["custom"])
            if new != p["custom"]: p["custom"] = new; Vault.touch(p)
        self.vault.save(); self.panel.refresh(); save_settings({**load_settings(), "std_fields_v1": True})

    # ── sync
    def _update_sync_label(self):
        v = self.vault
        if not v.synced: self.sync_label.setText("Local vault (not synced)"); return
        try: extra = " · file updated " + time.strftime("%H:%M:%S", time.localtime(v.path.stat().st_mtime))
        except OSError: extra = " · file not found yet"
        self.sync_label.setText(f"Synced vault: {v.path.parent}{extra}")

    def _toggle_remember(self, on: bool):
        if on:
            if not (self.vault.encrypted and self.vault.key):
                QMessageBox.information(self, "Remember", "Set a master password first (Security → Set / change master password)."); self.act_remember.setChecked(False); return
            if not remember_now(self.vault, self): self.act_remember.setChecked(False)
        else:
            KeyStore.forget(); self.statusBar().showMessage("Forgot the remembered password: LinForm will ask for it at start-up again.", 8000)

    def _refresh_remembered(self):
        """The key changed (new password / joined a vault / password changed elsewhere): keep the remembered copy current."""
        if self.vault.key and self.act_remember.isChecked(): KeyStore.save(self.vault.salt, self.vault.key)

    def _ask_password_for(self, path) -> bool:
        pw, ok = QInputDialog.getText(self, "LinForm sync", "The vault was re-encrypted on another device.\n"
                                      "Enter its (new) master password:", QLineEdit.EchoMode.Password)
        good = bool(ok and self.vault.try_password(pw, path))
        if good: self._refresh_remembered()
        return good

    def sync_tick(self):
        v = self.vault
        self._update_sync_label()
        if (v.encrypted and v.key is None) or not v.profiles and not v.path.exists(): return
        try:
            changed = False
            if v.dirty: v.save()
            if v.conflict_files():
                self.panel.commit(); changed |= v.absorb_conflicts()
            if v.disk_changed():
                self.panel.commit(); changed |= v.sync_from_disk()
            if changed:
                v.save(); self.panel.refresh()
                self.statusBar().showMessage("Synced changes from another device.", 6000)
            for n in v.notes: self.statusBar().showMessage(n, 12000)
            v.notes.clear()
        except NeedPassword:
            if time.time() > self._nag_until:
                self._nag_until = time.time() + 300
                self.statusBar().showMessage("Sync paused: the vault was re-encrypted elsewhere. Use Sync → Sync now.", 15000)
        except (ValueError, OSError):
            pass                                  # file mid-sync / unreadable right now: try again in 3 s

    def choose_vault(self):
        self.panel.commit()
        d = QFileDialog.getExistingDirectory(self, "Choose the folder your sync tool shares between your devices")
        if not d: return
        target = Path(d) / SYNC_NAME
        try:
            if target.exists():
                pw, ok = QInputDialog.getText(self, "Join synced vault", "A LinForm vault already exists in that folder.\n"
                                              "Enter its master password:", QLineEdit.EchoMode.Password)
                if not ok: return
                self.vault.adopt(target, pw)
                msg = "Joined the synced vault. Any profiles you already had here were merged into it."
            else:
                if not self.vault.encrypted:
                    QMessageBox.information(self, "Master password needed",
                        "A synced vault must be encrypted, because your sync folder may be stored by a cloud provider.\n"
                        "Choose a master password now (use the same one on every device).")
                    self.set_pw()
                    if not self.vault.encrypted: return
                self.vault.relocate(target)
                msg = ("The vault now lives in that folder. On your other device: wait until the folder has synced, "
                       "then choose Sync → Sync vault through a folder… and enter the same master password.")
        except BadPassword:
            QMessageBox.warning(self, "LinForm", "Wrong password."); return
        except Exception as e:
            QMessageBox.warning(self, "LinForm", f"Could not use that folder:\n{e}"); return
        self.panel.cur_id = None; self.panel.refresh(); self._update_sync_label(); self._refresh_remembered()
        QMessageBox.information(self, "Sync", msg)

    def stop_sync(self):
        if not self.vault.synced:
            QMessageBox.information(self, "Sync", "This vault is already local."); return
        if QMessageBox.question(self, "Stop syncing", "Keep a local copy and stop syncing this device?\n"
                                "(The shared file stays in the folder for your other devices.)") != QMessageBox.StandardButton.Yes: return
        old = self.vault.path
        try:
            self.vault.path = DEFAULT_VAULT; self.vault._write()          # copy only; do not delete the shared file
            st = load_settings(); st.pop("vault_path", None); save_settings(st)
        except Exception as e:
            self.vault.path = old; QMessageBox.warning(self, "LinForm", str(e)); return
        self._update_sync_label()

    def lock(self):
        if not self.vault.encrypted:
            QMessageBox.information(self, "Lock", "Set a master password first."); return
        self.panel.commit(); self.vault.lock(); self.hide()
        if unlock_dialog(self.vault): self.panel.cur_id = None; self.panel.refresh(); self.show()
        else: QApplication.quit()

    def closeEvent(self, e):
        if self.vault.profiles or self.vault.key: self.panel.commit()
        if self.tray and not self._quitting and self.act_tray.isChecked():
            e.ignore(); self.hide()                          # keep running in the tray so the browser extension keeps working
            st = load_settings()
            if not st.get("tray_hint_shown"):
                self.tray.showMessage("LinForm is still running", "It keeps working in the tray for your browser extension.\n"
                                      "Click the tray icon to open it, or right-click → Quit LinForm.", QSystemTrayIcon.MessageIcon.Information, 8000)
                save_settings({**st, "tray_hint_shown": True})
            return
        super().closeEvent(e)
        if self.tray: QTimer.singleShot(0, self.quit_app)        # tray icon exists, so Qt would otherwise keep the process alive


class UnlockDialog(QDialog):
    def __init__(self, parent=None, title="LinForm locked", text="Master password:"):
        super().__init__(parent); self.setWindowTitle(title)
        self.pw = QLineEdit(); self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.rem = QCheckBox("Remember on this computer (don't ask me again here)")
        self.rem.setToolTip("Stores the vault key on this computer, protected by your Windows/Linux login.\n"
                            "Anyone who can use your account on this computer can then open LinForm.")
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self); lay.addWidget(QLabel(text)); lay.addWidget(self.pw); lay.addWidget(self.rem); lay.addWidget(bb)
        self.setMinimumWidth(360); self.pw.setFocus()

    def values(self): return self.pw.text(), self.rem.isChecked()


def remember_now(vault: Vault, parent=None) -> bool:
    where = KeyStore.save(vault.salt, vault.key)
    if where:
        QMessageBox.information(parent, "LinForm", f"Remembered on this computer ({where}).\nLinForm won't ask for the master "
                                "password here again. Undo it any time: Security → untick “Remember master password on this computer”.")
    else:
        QMessageBox.warning(parent, "LinForm", "Could not remember the password on this computer; LinForm will keep asking.")
    return bool(where)


def unlock_dialog(vault: Vault, parent=None) -> bool:
    for _ in range(5):
        d = UnlockDialog(parent)
        if not d.exec(): return False
        pw, remember = d.values()
        if vault.unlock(pw):
            if remember: remember_now(vault, parent)
            return True
        QMessageBox.warning(parent, "LinForm", "Wrong password.")
    return False


def open_vault(vault: Vault) -> bool:
    """Start-up: use the remembered key if there is one, otherwise ask for the master password."""
    if vault.on_disk_encrypted(): return vault.try_remembered() or unlock_dialog(vault)
    vault.load_plain(); return True


def main():
    if "--autostart" in sys.argv:                          # used by the installers: linform.py --autostart on|off|status
        i = sys.argv.index("--autostart"); val = sys.argv[i + 1] if i + 1 < len(sys.argv) else "status"
        if val in ("on", "off"): print("ok" if autostart_set(val == "on") else "failed")
        else: print("on" if autostart_enabled() else "off")
        return 0
    app = QApplication(sys.argv); app.setApplicationName("LinForm")
    icon = APP_DIR / ("linform.ico" if IS_WIN else "linform.png")
    if icon.exists(): app.setWindowIcon(QIcon(str(icon)))
    if IS_WIN:
        try:                                              # lets the taskbar show LinForm's own icon, not Python's
            import ctypes; ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LinForm.App")
        except Exception:
            pass
    CONF.mkdir(parents=True, exist_ok=True); os.chmod(CONF, 0o700)
    lock = QLockFile(str(CONF / "linform.lock")); lock.setStaleLockTime(0)
    if not lock.tryLock(300):                              # LinForm is already running (or still starting): bring its window up
        probe = QLocalSocket(); probe.connectToServer(sock_path())
        if probe.waitForConnected(500):
            probe.write(b'{"cmd": "show"}\n'); probe.flush(); probe.waitForReadyRead(1500)
        print("LinForm is already running."); return 0
    QLocalServer.removeServer(sock_path())     # stale socket from a crash
    vault = Vault()
    while vault.synced and not vault.path.exists():
        box = QMessageBox(QMessageBox.Icon.Warning, "LinForm", f"The synced vault was not found:\n{vault.path}\n\n"
                          "Your sync folder may not be mounted or synced yet.")
        retry = box.addButton("Retry", QMessageBox.ButtonRole.AcceptRole)
        local = box.addButton("Use a local vault instead", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Quit", QMessageBox.ButtonRole.RejectRole); box.exec()
        if box.clickedButton() is retry: continue
        if box.clickedButton() is local:
            st = load_settings(); st.pop("vault_path", None); save_settings(st); vault = Vault(); break
        return 1
    if not open_vault(vault): return 1
    w = MainWindow(vault)
    if "--tray" in sys.argv and w.tray: pass               # started at sign-in: sit quietly in the tray
    elif "--tray" in sys.argv: w.showMinimized()
    else: w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

