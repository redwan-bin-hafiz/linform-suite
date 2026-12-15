#!/usr/bin/env bash
# Installs the LinForm desktop app + browser-extension bridge for the current user (no root needed).
#   ./install.sh               install / update
#   ./uninstall.sh            remove (see its --help); ./install.sh --uninstall does the same
set -euo pipefail
EXT_ID="mhmmjjoejmdippklpjnglpkkfpgohogl"
APP="$HOME/.local/share/linform-app"
BIN="$HOME/.local/bin/linform"
DESK="$HOME/.local/share/applications/linform.desktop"
HOST="$APP/linform_host.py"
CHROMIUM_DIRS=("$HOME/.config/google-chrome" "$HOME/.config/chromium" "$HOME/.config/BraveSoftware/Brave-Browser"
               "$HOME/.config/microsoft-edge" "$HOME/.config/vivaldi" "$HOME/.config/opera")
FIREFOX_DIR="$HOME/.mozilla/native-messaging-hosts"

if [[ "${1:-}" == "--uninstall" ]]; then exec "$(dirname "$0")/uninstall.sh" "${@:2}"; fi
[[ -d "$APP" ]] && echo "Existing LinForm install found: updating it (your profiles are kept)."

# which command installs what LinForm needs on THIS distro (Fedora/RHEL: dnf, Debian/Ubuntu/Kali: apt, Arch: pacman)
pkg_hint() {
  if command -v dnf >/dev/null 2>&1; then echo "sudo dnf install python3 xcb-util-cursor"
  elif command -v apt-get >/dev/null 2>&1; then echo "sudo apt install python3 python3-venv libxcb-cursor0"
  elif command -v pacman >/dev/null 2>&1; then echo "sudo pacman -S python xcb-util-cursor"
  else echo "install Python 3.9+ (with venv) and the xcb-cursor library with your package manager"; fi
}

command -v python3 >/dev/null || { echo "python3 is required. Try:  $(pkg_hint)"; exit 1; }
python3 -c "import venv, ensurepip" 2>/dev/null || { echo "Python's venv module is missing. Try:  $(pkg_hint)"; exit 1; }
AUTOSTART=1; [[ "${1:-}" == "--no-autostart" ]] && AUTOSTART=0      # --no-autostart: don't start LinForm when you sign in
here="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$APP" "$(dirname "$BIN")" "$(dirname "$DESK")"
cp "$here"/app/{linform.py,browser_pane.py,fill.js,linform_host.py,requirements.txt,linform.png,linform.ico} "$APP/"
rm -rf "$APP/extension"; cp -r "$here/extension" "$APP/extension"
cp "$here/uninstall.sh" "$APP/uninstall.sh"; chmod +x "$APP/uninstall.sh"
chmod +x "$HOST"
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q --upgrade pip
"$APP/venv/bin/pip" install -q -r "$APP/requirements.txt"

printf '#!/usr/bin/env bash\nexec "%s/venv/bin/python" "%s/linform.py" "$@"\n' "$APP" "$APP" > "$BIN"; chmod +x "$BIN"
cat > "$DESK" <<DESKTOP
[Desktop Entry]
Type=Application
Name=LinForm
Comment=Profile vault and form filler
Exec=$BIN
Icon=$APP/linform.png
Categories=Utility;Network;
Terminal=false
DESKTOP

if [[ $AUTOSTART -eq 1 ]]; then "$APP/venv/bin/python" "$APP/linform.py" --autostart on >/dev/null; fi

# ---- native-messaging registration (lets the extension talk to the app)
registered=()
for d in "${CHROMIUM_DIRS[@]}"; do
  if [[ -d "$d" ]]; then
    mkdir -p "$d/NativeMessagingHosts"
    cat > "$d/NativeMessagingHosts/com.linform.host.json" <<JSON
{"name":"com.linform.host","description":"LinForm native bridge","path":"$HOST","type":"stdio","allowed_origins":["chrome-extension://$EXT_ID/"]}
JSON
    registered+=("$(basename "$d")")
  fi
done
if [[ -d "$HOME/.mozilla" ]]; then
  mkdir -p "$FIREFOX_DIR"
  cat > "$FIREFOX_DIR/com.linform.host.json" <<JSON
{"name":"com.linform.host","description":"LinForm native bridge","path":"$HOST","type":"stdio","allowed_extensions":["linform@local"]}
JSON
  registered+=("firefox")
fi

echo
echo "Installed. Start the app:  linform   (or from your app menu; ensure ~/.local/bin is in PATH)"
[[ $AUTOSTART -eq 1 ]] && echo "LinForm will start quietly in the tray when you sign in (LinForm > Settings turns this off)."
echo "If LinForm does not start (Qt 'xcb' plugin error) install the missing library:  $(pkg_hint)"
case "${XDG_CURRENT_DESKTOP:-}" in *GNOME*) echo "GNOME shows no tray icon by default: install/enable the AppIndicator extension (Fedora: sudo dnf install gnome-shell-extension-appindicator), otherwise closing the LinForm window quits it.";; esac
echo "Browsers registered: ${registered[*]:-none found (re-run after first launching your browser)}"
echo "Next: load (or, if updating, reload) the extension from  $APP/extension"
echo "Uninstall later with:  $APP/uninstall.sh   (add --purge to also delete your profiles)"
echo "  Chrome/Chromium/Brave/Edge: chrome://extensions → Developer mode → Load unpacked"
echo "  Firefox: about:debugging#/runtime/this-firefox → Load Temporary Add-on → manifest.json"
