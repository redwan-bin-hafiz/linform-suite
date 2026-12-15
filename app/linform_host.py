#!/usr/bin/env python3
"""Native-messaging helper: browser extension <-> LinForm desktop app (Unix socket on Linux, named pipe on Windows)."""
import getpass, json, os, socket, struct, subprocess, sys, time
from pathlib import Path

IS_WIN = sys.platform.startswith("win")
if IS_WIN:
    import msvcrt
    msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)       # the protocol is raw bytes, not text
    msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)


def sock_path():
    if IS_WIN: return r"\\.\pipe\linform-" + getpass.getuser()
    rd = os.environ.get("XDG_RUNTIME_DIR")
    if rd and os.path.isdir(rd): return str(Path(rd) / "linform.sock")
    return str(Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linform" / "linform.sock")


def read_msg():
    raw = sys.stdin.buffer.read(4)
    if len(raw) < 4: return None
    return json.loads(sys.stdin.buffer.read(struct.unpack("=I", raw)[0]))


def send(obj):
    b = json.dumps(obj).encode()
    sys.stdout.buffer.write(struct.pack("=I", len(b)) + b); sys.stdout.buffer.flush()


def ask_windows(data):
    for attempt in range(5):
        try:
            with open(sock_path(), "r+b", buffering=0) as f:
                f.write(data); buf = b""
                while not buf.endswith(b"\n"):
                    chunk = f.read(65536)
                    if not chunk: break
                    buf += chunk
                return buf
        except FileNotFoundError: raise
        except OSError as e:
            if getattr(e, "winerror", None) == 231 and attempt < 4: time.sleep(0.15); continue    # all pipe instances busy
            raise


def ask(req):
    data = json.dumps(req).encode() + b"\n"
    if IS_WIN:
        return json.loads(ask_windows(data))
    s = socket.socket(socket.AF_UNIX); s.settimeout(120)   # long: the app may be showing an approval dialog
    s.connect(sock_path()); s.sendall(data)
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = s.recv(65536)
        if not chunk: break
        buf += chunk
    s.close()
    return json.loads(buf)


def conf_dir():
    if IS_WIN: return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "linform"
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "linform"


def setting(name, default):
    try: return json.loads((conf_dir() / "settings.json").read_text(encoding="utf-8")).get(name, default)
    except Exception: return default


def launch_app():
    """Start LinForm quietly in the tray. At most once per 20 s, so several messages never start several copies."""
    stamp = conf_dir() / "launch.stamp"
    try:
        if stamp.exists() and time.time() - stamp.stat().st_mtime < 20: return
        conf_dir().mkdir(parents=True, exist_ok=True); stamp.write_text(str(time.time()))
    except OSError:
        pass
    exe = Path(sys.executable)
    if IS_WIN and exe.with_name("pythonw.exe").exists(): exe = exe.with_name("pythonw.exe")      # no console window
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    if IS_WIN: kw["creationflags"] = 0x00000008 | 0x00000200 | 0x08000000       # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
    else: kw["start_new_session"] = True
    subprocess.Popen([str(exe), str(Path(__file__).resolve().parent / "linform.py"), "--tray"], **kw)


def wants_launch(req) -> bool:
    return bool(req.get("launch")) and bool(setting("ext_autolaunch", True))


def ask_launching(req):
    try: return ask(req)
    except (FileNotFoundError, ConnectionRefusedError):
        if not wants_launch(req): raise
    launch_app()
    last = None
    for _ in range(30):                                      # wait up to ~15 s for the app to come up
        time.sleep(0.5)
        try: return ask(req)
        except (FileNotFoundError, ConnectionRefusedError) as e: last = e
    raise last


def main():
    origin = next((a for a in sys.argv[1:] if a.startswith("chrome-extension://") or "@" in a), "")
    while (msg := read_msg()) is not None:
        msg["origin"] = origin
        try: send(ask_launching(msg))
        except (FileNotFoundError, ConnectionRefusedError):
            send({"ok": False, "error": ("LinForm is starting — if it asks for the master password, enter it, then click Sync." if wants_launch(msg)
                                         else "LinForm app is not running — start it first.")})
        except Exception as e: send({"ok": False, "error": f"Helper error: {e}"})


if __name__ == "__main__":
    main()

