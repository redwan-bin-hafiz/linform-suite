# Changelog

## 2.15.0
- **Scan works any time**: new fill.js mode `scanall` lists every empty field (status `needs` a rule / `handled` = LinForm would fill it, e.g. you cleared it) with what it would
  fill; the toolbar Scan panel groups them and the extension popup uses it too. The old `scan` mode (app dialog) is unchanged.
- **Auto-scan after Fill** (on by default; switch at the bottom of the Scan panel, saved as `autoScan`): after Fill, if something still needs a rule the Scan panel opens by itself.
- Radio groups are named after their `<legend>`.
- `install.sh` prints the right package command per distro (dnf / apt / pacman) and a GNOME tray hint; README has a Fedora section.
- Tests: `test_scanall.py`, `test_scan_toolbar.py`. The Windows installer exe was not rebuilt.

## 2.14.0
- **Customizable toolbar**: ⠿ button = customize mode; drag Search, Profile, Fill, Scan, Why?, Skip…, Save, Generate, Sync and the status text anywhere along the bar
  (free positions, no overlaps, snaps to the nearest free spot, Done / Esc / Reset layout). Saved in `chrome.storage.local` (`barLayout`), applied live in all tabs.
- **Bigger text (14px, was 12px)** with the same 31px bar height; panels use 13px.
- `LinForm-Setup.exe` was NOT rebuilt for this version (run `bash installer/build_installer.sh` when you need a new installer).
- Tests: `tests/test_toolbar_layout.py`.

## 2.13.0
- **Never-fill rules**: toolbar **Skip…** (click a field on the page), **Skip/Undo** buttons in Why?, and **Don't fill anything on this site** / **Turn LinForm back on**.
  Rules are Custom-fields rows with the value `{skip}` (site-specific or global; field name `*` = whole site off), saved in the vault and synced; typing
  *skip* / *don't fill* in a value cell creates one. They beat every other row and guess, and skipped fields are left out of Scan/Save suggestions.
- Bridge command `remove_custom`; fill.js modes `siteoff` and `describe`.
- A box labelled "Business / Company / Site description" is now recognised as the Bio (it used to be taken for the company name).
- Tests: `test_skip.py`, `test_skip_toolbar.py`.

## 2.12.0
- **Tray + start at sign-in (Windows and Linux)**: tray icon (Open / Lock now / Quit); closing the window hides to the tray; `--tray` starts quietly; Settings menu
  (start at sign-in, keep running in the tray, let the extension start LinForm). Windows: HKCU Run key; Linux: `~/.config/autostart/linform.desktop`.
  Installers enable it by default (Windows setup: tick box; `install.ps1 -NoAutostart`, `install.sh --no-autostart`); uninstallers remove it.
  One instance only (lock file); a second launch raises the running window.
- **The extension starts LinForm** when a user action (Fill/Scan/Why?/Save/Sync/popup) finds it not running (native helper launches it detached, at most once per 20 s,
  can be switched off). Passive page-load pings never start it.
- **After Fill, focus the next empty required box / captcha** and name it in the status line (`fill.js` mode `next`); **Alt+Shift+F** fills the page
  (works with the toolbar off). Tests: `test_background.py`, `test_next.py`, `test_toolbar_next.py`.

## 2.11.1
- The Save confirmation for a synced vault now says "✓ Saved to shared folder" (it used to say "Saved & synced", which wrongly suggested the other computer already had the file). README explains how Dropbox/Nextcloud (cloud copy) differ from Syncthing (direct) when a computer is off.

## 2.11.0
- **Autosave**: edits in Details / Custom fields / profile name are written ~1.5 s after you stop typing ("✓ Auto-saved"); no need to press Save before a power cut.
- **Crash-safe writes**: the vault is fsync'd before it replaces the old file; stale `.tmp` leftovers (older than 30 s) are removed at start-up.
- The status bar shows "file updated HH:MM:SS" for a synced vault. Tests: `tests/test_crash.py` (autosave, simulated power cut, laptop view, conflicts).

## 2.10.0
- **The built-in browser is gone from the default window**: LinForm opens as a compact profile editor (about 640 px wide). It is still available
  as an option (View → Show built-in browser) and is loaded only if you switch it on. Installs now use `PySide6-Essentials` (≈ 60% smaller) instead of the full
  PySide6; `browser_pane.py` holds the optional browser and needs `PySide6-Addons`.
- **Opens on the Details tab** (it used to open on Custom fields).
- Tests: `tests/test_layout.py`; `run_all.sh` sets `LINFORM_BROWSER=1` for the page-driven tests.

## 2.9.0
- **Why? button** on the toolbar: lists every visible field on the page and what LinForm does with it (fills what and why, or why it is skipped:
  disabled, read-only, bot trap, captcha-like, already has text, no value in profile…). Passwords are hidden.
- Fixed "Name (required)" / "Email address *" labels not matching: "(required)", "(optional)", "*" and trailing ":" are now ignored. A blank Full name
  falls back to first + last name, then the username.
- Fixed the email box getting the username: a visible label now outranks the name/id, `type=email` beats `autocomplete="username"`.
- Fixed long text (e.g. your Bio) going into single-line boxes / tag-chips boxes (Services, Tags…): never filled into one-line inputs if it has line
  breaks, is over 240 characters or exceeds maxlength; built-in guesses leave tag/chips widgets alone.
- Fixed "Confirm password" staying empty: read-only password boxes are filled, and Fill now runs a second pass 0.7 s later (toolbar and app) for boxes
  that switch on or get re-drawn after the first value goes in.
- Tests: `tests/test_sites.py` (look-alikes of the four reported pages), `tests/test_why.py`.

## 2.8.0
- **`LinForm-Setup.exe`**: a real Windows installer (NSIS, per-user, no admin) with the LinForm icon. It wraps `install.ps1`, which now also
  installs Python via winget when missing, creates Start Menu **and Desktop** shortcuts with the icon, and adds LinForm to Settings > Apps.
  `uninstall.ps1` removes all of that. Build/verify scripts in `installer/`. Built on Linux, so it has NOT been run on Windows yet.
- **LinForm icon** (form card with a check badge) for the app window/taskbar, the extension (toolbar + extensions page) and the Linux menu entry.

## 2.7.0
- **Remember this computer**: tick "Remember on this computer" in the unlock window, or Security → "Remember master password on this
  computer", and LinForm opens without asking for the master password. Stores the vault key only (Windows DPAPI; Linux keyring, else a
  0600 file). Stale/wrong keys are ignored (e.g. after a password change on another device), the key follows password changes,
  failures just fall back to asking, uninstallers forget it. `requirements.txt` gains `keyring` (re-run the installer on Linux to get it).

## 2.6.2
- Bottom toolbar is about 18% shorter (31px instead of 38px): slimmer buttons, 12px text, smaller on/off switch; the page's bottom spacing and the pop-up panels were adjusted to match.

## 2.6.1
- **Save profile now confirms**: the button briefly turns into "✓ Saved", a green note next to it says "✓ Saved 12:34:56"
  (or "Saved & synced" when the vault is in a synced folder, or a warning if the shared file couldn't be updated yet), and the status
  bar repeats it. Works with no changes too. New shortcut **Ctrl+S** (File > Save profile).
- The window now opens no taller than your screen, so the Save button is no longer cut off.

## 2.6.0
- **Details field names are editable** (double-click a name; clear it to restore the default). Names are saved per profile,
  synced, and used for matching on web pages and in the extension's search/suggestions; typing a renamed field's name as a
  value links to it, like the default names.
- Added `tests/` (headless regression suite + fixtures, `tests/run_all.sh`) and `HANDOFF.md` / `CONTINUE_PROMPT.md`.

## 2.5.3
- Fixed a wrong guess: a field whose placeholder said "Site or Server Description" / "Site or Server Name" was filled with the
  website URL. Automatic detection now trusts the field's name/id and visible label before its placeholder, and the bare word
  "site" no longer means website. A field detected as Bio/Job title with no value in your profile is now left empty.

## 2.5.2
- Details tab (and toolbar search) now use the same order as the Custom fields rows: first name, last name, website URL, username, password, email, bio, phone, job title, country, then city, state, postal code, address, company, full name.

## 2.5.1
- **Details tab is now a table** like Custom fields (Field name | Field value | Other matching strings), with a numbered,
  compact layout. Built-in fields can have their own "other matching strings" (they work on web pages and in the extension).
- Wider left panel; Custom fields table columns resize like the Details table.

## 2.5.0
- **Value references**: type a profile field name (username, email, first name, a custom row name…) as a value in Scan,
  Save, the extension popup or the Custom fields table and it is stored as a live link `{username}`; mixed text like
  `{firstName}.{lastName}` works too. Links are resolved when a form is filled, so editing the profile updates every form.
- Scan/Save panels: suggestions while typing and a live preview of what will be filled (passwords masked).
- Toolbar search shows and inserts resolved values.

## 2.4.1
- Profile panel now has two tabs: **Details** and **Custom fields** (opens on Custom fields). The table buttons
  (+ Field, − Field, Add standard fields) sit above the table so they're always visible.
- Existing profiles are brought into the standard row order automatically once (your values and other rows are kept;
  an old "Userpass" row becomes the "password" row). **Add standard fields** does the same on demand and is repeatable.

## 2.4.0
- Custom fields table now matches RoboForm's Custom identity: Field name | Field value | Other matching strings
  (+ optional Site). New profiles get the standard rows in that order; "Add standard fields" button for old profiles.
- Best-match scoring (exact > starts/ends > contains) instead of first row wins; short words match exactly only.
- Empty-valued rows are ignored; old entries like "skype, discord" are split into name + other strings automatically.
- Fixed nearby-label detection on flat forms (a field could pick up the first label of the whole form).

## 2.3.1
- Toolbar is no longer hidden by ad-blocker cosmetic filters that matched its old id/inline style: it now attaches
  under a random element name with no id or inline style, retries in another place if it still gets hidden, and puts
  a red "!" on the extension icon when a blocker wins (the icon popup still works then).

## 2.3.0
- **Cross-device sync** through any synced folder (Syncthing, Dropbox, Nextcloud…): encrypted vault file,
  automatic pick-up of changes from the other device, per-profile merge, conflict copies instead of data loss,
  deletions that sync, handling of the sync tool's own conflict files, re-prompt after a password change.
- New **Sync** menu: join/move vault, stop syncing, sync now. Status bar shows where the vault lives.
- **Windows 10/11 support**: install.ps1 / uninstall.ps1 (+ .bat wrappers), named-pipe bridge for the extension.
- Vault format v2 (old vaults open and are upgraded automatically).

## 2.2.0
- Toolbar now shows on every page (no longer only on pages with forms).
- New on/off switch in the toolbar; the same switch in the extension popup; Alt+Shift+L shortcut.
- Toolbar only pings the app on page load; profiles are loaded on first use (fewer helper launches).
- New `uninstall.sh` (keeps profiles by default, `--purge` deletes them). `install.sh` updates in place.

## 2.1.0
- Bottom toolbar: search/insert, profile picker, Fill, Scan, Save, Generate, Sync.
- 'capture' mode so Save remembers typed answers.

## 2.0.0
- Extension talks to the desktop app (native messaging); scan/teach custom forum fields.
