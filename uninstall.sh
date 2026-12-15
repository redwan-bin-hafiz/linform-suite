#!/usr/bin/env bash
# Removes LinForm (app, launcher, menu entry, browser-helper registration).
#   ./uninstall.sh            remove LinForm, KEEP your saved profiles
#   ./uninstall.sh --purge    also delete your profiles (vault) and app data — cannot be undone
#   ./uninstall.sh -y         don't ask for confirmation (with --purge)
set -uo pipefail

main() {
  local PURGE=0 YES=0 a
  for a in "$@"; do
    case "$a" in
      --purge) PURGE=1 ;;
      -y|--yes) YES=1 ;;
      -h|--help) sed -n '2,6p' "$0"; return 0 ;;
      *) echo "Unknown option: $a (try --help)"; return 1 ;;
    esac
  done
  [[ -n "${HOME:-}" && -d "$HOME" ]] || { echo "HOME is not set"; return 1; }

  local APP="$HOME/.local/share/linform-app"
  local CONF="${XDG_CONFIG_HOME:-$HOME/.config}/linform"
  local DATA="${XDG_DATA_HOME:-$HOME/.local/share}/linform"

  if [[ $PURGE -eq 1 && $YES -eq 0 ]]; then
    echo "--purge will PERMANENTLY delete:"
    echo "   $CONF   (your profiles / vault)"
    echo "   $DATA   (built-in browser cookies and cache)"
    if [[ ! -t 0 ]]; then echo "Not interactive: re-run with -y to confirm."; return 1; fi
    read -r -p 'Type DELETE to continue: ' ans
    [[ "$ans" == "DELETE" ]] || { echo "Cancelled. Nothing was removed."; return 1; }
  fi

  echo "• Stopping LinForm if it is running"
  pkill -f "$APP/linform.py" 2>/dev/null || true
  sleep 0.3

  echo "• Forgetting any remembered master password"
  [[ -x "$APP/venv/bin/python" ]] && "$APP/venv/bin/python" -c "import keyring; keyring.delete_password('LinForm','vault-key')" 2>/dev/null || true
  rm -f "$CONF/remember.key" "$CONF/remember.bin" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/linform.desktop"

  echo "• Removing app, launcher and menu entry"
  rm -rf "$APP"
  rm -f "$HOME/.local/bin/linform" "$HOME/.local/share/applications/linform.desktop"
  rm -f "${XDG_RUNTIME_DIR:-/nonexistent}/linform.sock" "$CONF/linform.sock"

  echo "• Removing browser helper registrations"
  local d
  for d in \
    "$HOME/.config/google-chrome" "$HOME/.config/google-chrome-beta" "$HOME/.config/google-chrome-unstable" \
    "$HOME/.config/chromium" "$HOME/.config/BraveSoftware/Brave-Browser" "$HOME/.config/microsoft-edge" \
    "$HOME/.config/vivaldi" "$HOME/.config/opera" \
    "$HOME/snap/chromium/common/chromium" "$HOME/.var/app/org.chromium.Chromium/config/chromium"; do
    rm -f "$d/NativeMessagingHosts/com.linform.host.json"
  done
  for d in "$HOME/.mozilla" "$HOME/.librewolf" "$HOME/snap/firefox/common/.mozilla" "$HOME/.var/app/org.mozilla.firefox/.mozilla"; do
    rm -f "$d/native-messaging-hosts/com.linform.host.json"
  done

  local SYNCED=""
  [[ -f "$CONF/settings.json" ]] && SYNCED="$(sed -n 's/.*"vault_path": *"\([^"]*\)".*/\1/p' "$CONF/settings.json")"
  rm -f "$CONF/approved.json"          # browser pairing; will be asked again after a reinstall
  if [[ $PURGE -eq 1 ]]; then
    echo "• Deleting profiles and app data (--purge)"
    rm -rf "$CONF" "$DATA"
  else
    echo "• Your profiles were kept in $CONF  (use --purge to delete them)"
  fi

  [[ -n "$SYNCED" ]] && echo "• Note: your SYNCED vault file was not touched: $SYNCED  (delete it yourself to remove it from all devices)"
  cat <<'MSG'

LinForm was removed from this computer.
One manual step is left: remove the browser extension itself.
  Chrome / Brave / Edge / Chromium:  chrome://extensions  →  LinForm  →  Remove
  Firefox:                           about:addons  →  LinForm  →  Remove
MSG
}
main "$@"
exit $?

