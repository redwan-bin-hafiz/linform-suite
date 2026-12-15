# LinForm — desktop app + browser extension (Linux and Windows 10/11)

LinForm is a cross-platform desktop profile vault and browser extension for filling web forms. It supports optional AES-256-GCM vault encryption, browser approval prompts, and folder-based encrypted vault sync. This repository includes the full installation and usage guide below.

The **desktop app** holds your profiles (optionally encrypted). The **browser extension** fills
forms in your normal browser by asking the app for the profile through a small local helper.

    ./install.sh        # Linux: per-user, no root: app + venv + browser registration
    LinForm-Setup.exe   # Windows: double-click this (a real installer with the LinForm icon); install.bat / install.ps1 do the same
    #   Windows may show "Windows protected your PC" because the .exe is not code-signed: click More info > Run anyway.
    linform             # start the app (keep it running while you use the extension)
    ./install.sh --uninstall

Then load the extension from `~/.local/share/linform-app/extension`
(Chrome/Brave/Edge/Chromium: chrome://extensions → Developer mode → Load unpacked;
Firefox: about:debugging → Load Temporary Add-on → manifest.json).
The first time the extension asks for data, the app shows an approval prompt.

## Not asking for the master password every time
In the unlock window tick **Remember on this computer**, or use **Security → Remember master password on this computer** while the
app is open. LinForm then opens straight away on that computer. It stores the vault *key* (never the password):
Windows → protected by Windows (DPAPI, tied to your Windows login); Linux → the system keyring if one is running, otherwise a
private file only your user account can read. Untick the menu item (or remove the vault password) to forget it. It is per computer:
your other computer still asks until you tick it there. If you change the master password on another device, the old remembered
key is ignored and LinForm asks once, then remembers the new one. Anyone who can use your login on that computer can open LinForm,
so use it only on computers you trust; the synced vault file itself stays encrypted.

## Sync between your Windows PC and Linux laptop
LinForm keeps your profiles in one encrypted file, `linform-vault.json`. You put that file in a folder that a
sync tool already shares between the two computers; LinForm does the rest (merging, conflicts, deletions).

**One-time setup**
1. Install a sync tool on BOTH computers and share a folder, e.g. `LinFormSync`.
   Tools that exist for both Windows and Linux: **Syncthing** (free, direct device-to-device, no cloud; both
   computers must be online at the same time to sync), **Dropbox**, **Nextcloud**.
   (OneDrive and Google Drive have no official Linux client.)
2. On the computer where your profiles already are: LinForm → **Sync → Sync vault through a folder…** → pick the
   shared folder. If you haven't set a master password yet, LinForm asks for one (required: the folder may sit
   on a cloud server, so the file is always encrypted).
3. Wait until the file has appeared on the other computer. Install LinForm there, open it, choose
   **Sync → Sync vault through a folder…**, pick the same folder and enter the same master password.
   Profiles already on that computer are merged in.
4. Install the browser extension on each computer as usual. Each computer keeps its own app + extension.

**Day to day**
- Changes made on one computer appear on the other within a few seconds of the sync tool delivering the file
  (the app checks every 3 seconds; **Sync → Sync now** forces it). Keep LinForm running on both.
- Edited the same profile on both computers before they could sync? Nothing is lost: the newest edit stays and the
  other version is kept as "<name> (conflict copy)". Copies left behind by Syncthing/Dropbox/Nextcloud
  ("sync-conflict" / "conflicted copy" files) are merged automatically too.
- Deleting a profile on one computer deletes it on the other.
- If you change the master password on one computer, the other asks for the new one.
- **Sync → Stop syncing** keeps a local copy on that computer and leaves the shared file for the other.
- Clocks: "newest edit wins" relies on both computers having roughly correct time.

## Running in the background (tray), start at sign-in, and the extension starting LinForm
- **Tray:** closing the LinForm window now hides it to the system tray (one-time hint) so the browser extension keeps working. Click the tray
  icon to reopen, right-click → **Quit LinForm** to really quit. Launching LinForm again just brings the running window to the front.
  Desktops without a tray (for example plain GNOME without an AppIndicator extension) keep the old behaviour: closing the window quits.
- **Start at sign-in:** the installers switch this on (Windows setup has a tick box; `./install.sh --no-autostart` skips it). LinForm then starts
  quietly in the tray. Turn it on/off any time: **Settings → Start LinForm when I sign in**. Tip: tick *Remember on this computer* in the unlock
  window so it doesn't ask for the master password at sign-in.
- **The extension starts LinForm:** when you click Fill / Scan / Sync / the popup and LinForm isn't running, the extension starts it in the tray
  and continues (if LinForm asks for the master password, enter it, then click Sync). Page loads alone never start it.
  **Settings → Let the browser extension start LinForm when it needs it** switches this off. Settings menu items and the tray are the same on Windows and Linux.

## Scan (teach LinForm), any time
**Scan** now lists every *empty* field on the page, not only the ones LinForm has no rule for: first the fields that **need a rule**, then the ones LinForm
**already fills** (for example a field you cleared with Backspace; it shows what LinForm would put there). Type a value to teach a field or to use something different
on this site, tick it, Save. After every **Fill**, LinForm scans by itself and opens the panel if something still needs a rule; untick *Scan automatically after Fill*
at the bottom of the panel to stop that. Captcha, hidden, skipped and already-filled fields are never listed.

## Installing on Fedora (and other Linux distros)
1. `sudo dnf install python3 xcb-util-cursor` (Python 3.9+ with venv; the Qt library Fedora doesn't install by default). Debian/Ubuntu/Kali: `sudo apt install python3 python3-venv libxcb-cursor0`.
2. `tar xzf linform-suite.tar.gz && cd linform-suite && ./install.sh` (add `--no-autostart` if you don't want it to start at sign-in). `./install.sh` prints the right package command for your distro if something is missing.
3. Run `linform` (or open LinForm from the app menu). Fedora's GNOME has no tray icon by default: install `gnome-shell-extension-appindicator` and enable it in *Extensions*, otherwise closing the window quits LinForm.
4. Load the extension from `~/.local/share/linform-app/extension`: Chrome/Chromium/Brave → `chrome://extensions` → Developer mode → Load unpacked. Firefox → `about:debugging#/runtime/this-firefox` → Load Temporary Add-on → `manifest.json` (Firefox forgets it on restart).
5. The browser helper is registered for browsers whose settings folder exists, so start your browser once before installing (or re-run `./install.sh`). Flatpak/Snap browsers can't run it.

## Arranging the toolbar
Click the **⠿** button at the right end of the toolbar to customize it: the buttons, the search box, the profile list and the status text get a dashed
outline and you can **drag each one anywhere along the bar** (empty space included). Items never overlap: if you drop one on another it snaps to the nearest
free spot. While customizing, the buttons don't act. **Done** (or Esc, or ⠿ again) finishes; **Reset layout** restores the default order. The layout is saved
per browser and applies to every tab at once. The text is 14px and the bar is still 31px tall. The ⠿ button, the on/off switch and the LinForm logo stay put.
On very narrow windows items are pulled left to stay inside the bar; widen the window or drag items closer together.

## Telling LinForm not to fill something
- **Skip a field on a website:** click **Skip…** on the toolbar, then click the field on the page (it turns red as you hover). LinForm saves a rule for
  that site and will never fill that field there. Esc cancels. Boxes inside tag/chips widgets can be clicked too.
- **From the Why? panel:** every field has a **Skip** button; fields blocked by one of your rules show **Undo**.
- **Switch LinForm off for a whole website:** Why? → **Don't fill anything on this site** (and **Turn LinForm back on** to undo). Fill then says it is switched off;
  Alt+Shift+F does nothing there either.
- **How the rules are stored:** as rows in your Custom fields table with the value `{skip}` (you can add one by hand: type *skip* as the value; leave Site
  empty to apply to every website; the field name `*` plus a Site switches off a whole site). They live in your vault, so they sync to your other computer
  and you can edit or delete them in the app. A skip rule always wins over any row or built-in guess that would fill the field.

## After Fill: jump to the next box, and Alt+Shift+F
After filling, LinForm scrolls to and focuses the first **empty required box or captcha** (marked with `*`, "(required)", the `required` attribute,
or "Are you human? …") and says so in the status line: `Filled 7 fields — now type: “Are you human? Please solve: 369 + 3”`. Press **Alt+Shift+F** to Fill the current
page without touching the mouse (works even with the toolbar switched off; change it at `chrome://extensions/shortcuts`).

## If a computer shuts down suddenly
- **Your edits:** LinForm autosaves about 1.5 seconds after you stop typing (status bar: "✓ Auto-saved"), and each save is flushed to disk before it
  replaces the old file, so a power cut can lose at most the last second or two of typing, and never leaves a half-written vault.
- **The other computer:** it opens normally with whatever reached the shared folder. If the PC died before your sync tool copied the newest file
  (Syncthing needs both computers online at the same moment; Dropbox/Nextcloud need the PC to have uploaded it), the laptop shows the
  previous version until the PC is back online and the tool catches up. Nothing is lost: the newest edit of each profile wins and, if both
  computers changed the same profile while apart, both versions are kept ("… (conflict copy)").
- The status bar shows when the shared vault file was last updated, so you can see whether the laptop has the PC's latest. A stale half-written
  `.tmp` file left by a crash is cleaned up automatically.

## Bottom toolbar (RoboForm-style) — always on, with an on/off switch
The toolbar shows on every web page. Controls: **Search** (click a result to insert it into the field you last
clicked) · **Profile** picker · **▶ Fill** · **Scan** (teach unknown fields) · **Save** (remember answers you typed
by hand; passwords/captcha fields are never captured) · **Generate** (password generator) · **Sync** ·
and a **switch** at the right end.
- **Hide it:** flip the switch off — the toolbar vanishes on all pages.
- **Show it again:** click the LinForm toolbar icon and turn on *Show toolbar on all pages*, or press **Alt+Shift+L**
  (this shortcut also hides it; change it in your browser's extension-shortcuts page).
The dot shows whether the app is reachable. Firefox: allow the extension on all sites
(about:addons → LinForm → Permissions).

**Toolbar not showing?** Reload the extension on chrome://extensions after every update, then refresh the page.
Ad blockers (e.g. Stands AdBlocker, uBlock) can hide page overlays: if a red "!" appears on the LinForm icon, the toolbar
is being hidden on that page. Pause the blocker for that site (or allow-list it); the icon popup works either way.

**Rename fields:** double-click a *Field name* in the Details table to call it whatever you like (e.g. Job title → Keyword).
Pages are then matched by your name too. Clear the cell to get the default name back.

**One site wants something different?** Add a Custom fields row with a *Site*. Example: Field name `title`, Field value
`website`, Site `minecraft-servers-list.org` makes the "Title" box on that site use your Website URL while other sites keep
using their normal guess. (Or use Scan, tick the field, type `website`, keep "Only on this site", Save.)

## The app and the optional built-in browser
LinForm now opens as a compact profile editor on the **Details** tab; your browser extension does the filling. The old built-in browser is
optional and off by default: **View → Show built-in browser (optional)** (needs the `PySide6-Addons` package; new installs only download
`PySide6-Essentials`, which is much smaller and starts faster). Its menu items (Fill this page, Scan page fields, tabs) are greyed out
while it is off. Auto-type into other windows (Linux) is under File.

## Why did LinForm fill (or skip) that field?
Click **Why?** on the toolbar. Every visible field is listed with the decision: `✓ fills “…” — built-in Email (label)`,
`✗ skipped: read-only / disabled / bot trap / captcha-like`, `– left alone: already contains text / tag box / value too long`,
`– nothing to fill: …`. Fill runs twice (0.7 s apart) so boxes that switch on after you fill another one (confirm password) get filled too.

## Custom fields (RoboForm-style table)
Every profile has a **Custom fields** table with the same columns as RoboForm's Custom identity:

| Field name | Field value | Other matching strings | Site (optional) |
|---|---|---|---|
| username | MyName | name | |
| phone | 0123… | mobile, number, telephone | |

New profiles start with the standard rows in this order: first name, last name, url, username, password, email,
about me, phone, keyword, location, nickname (values empty). **Add standard fields** adds any that are missing to an
existing profile. Rows with an empty value are ignored.
- **Matching:** a field is compared with the page field's label, name, id and placeholder (and nearby text). The row with the
  *best* match wins, not the first in the list: exact > starts/ends with > contains. Very short words (4 letters or
  fewer, like `name` or `url`) only match when the field is named exactly that, so "name" will not hijack "pet's name".
- **Other matching strings:** comma-separated extra words that should also match this row.
- **Site:** limits a row to one website (e.g. `forum.example.com`); site rows override general ones.
- Checkboxes: value `yes`/`no`. Radio buttons: field name = the question, value = the option text. Dropdowns: value = option text.
- **Linking to other fields (references):** in *Field value* (table, Scan, Save) type the name of another profile field —
  `username`, `email`, `first name`, `password`, `city`… or the name of another custom row such as `nickname` — and LinForm stores a
  live link like `{username}` instead of a copy. Change your username once and every form that links to it follows. You can also
  mix text: `{firstName}.{lastName}@gmail.com`, `{username}2026`. In the Scan panel you get suggestions while typing and a
  preview line (`→ {username} = sunwin18app`; passwords are masked). Literal values like "Vietnam" are saved as typed. Unknown
  `{names}` are left as plain text; a link to an empty field fills nothing.
- Scan / Save (toolbar or popup) add rows for fields LinForm doesn't know yet. Hidden honeypot fields are never filled.

## Notes / limits
- The extension needs the app running (and unlocked, if you set a master password).
- Fill works on the page's main document, not inside cross-site iframes or rich-text (WYSIWYG) editors.
- The bridge is a user-only Unix socket plus a per-extension approval. It stops casual access but is not
  a defence against malware already running as you.
- **Windows:** auto-type into other windows is Linux-only for now (the button is hidden on Windows); the built-in
  browser, the extension and the toolbar work the same. The Windows installer is new and lightly tested.
- Snap/Flatpak browsers are sandboxed and usually can't launch the helper. Use a non-sandboxed
  browser or the app's built-in browser.
- Captchas and email-confirmation links still need you. Check each forum's rules about automated signups.

## Uninstall
Windows: run `uninstall.bat` (or `uninstall.ps1 -Purge -Yes`). Your synced vault file in the shared folder is never
deleted by the uninstaller. Linux:
    ./uninstall.sh            # removes the app, menu entry, browser helper; KEEPS your profiles
    ./uninstall.sh --purge    # also deletes your profiles/vault and app data (asks you to type DELETE)
    ./uninstall.sh --purge -y # same, no prompt
Also available later as `~/.local/share/linform-app/uninstall.sh`. Finally remove the extension from your
browser (chrome://extensions or about:addons). Installing again over an old version just updates it.

