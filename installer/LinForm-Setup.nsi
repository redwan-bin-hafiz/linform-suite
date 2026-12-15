; LinForm Windows setup (built with NSIS on Linux/Windows):  makensis -DVERSION=2.8.0 LinForm-Setup.nsi
; A small, self-contained .exe: it unpacks the LinForm files to a temp folder and runs install.ps1 (per-user, no admin needed).
Unicode true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "Sections.nsh"

!ifndef VERSION
  !define VERSION "0.0.0"
!endif
!ifndef PAYLOAD
  !define PAYLOAD "payload"
!endif
!ifndef OUTFILE
  !define OUTFILE "LinForm-Setup.exe"
!endif

Name "LinForm ${VERSION}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\LinForm"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "LinForm ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "LinForm"
VIAddVersionKey "FileDescription" "LinForm setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "LinForm"

!define MUI_ICON "../assets/linform.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install LinForm"
!define MUI_WELCOMEPAGE_TEXT "This sets up LinForm for your Windows account (no administrator rights needed).$\r$\n$\r$\nIt installs the app, adds Start Menu and Desktop shortcuts and connects the browser extension. The first install downloads PySide6 (a few hundred MB) and needs Python 3.9+, which is installed automatically if it is missing, so keep the internet on.$\r$\n$\r$\nClick Next to start."
!insertmacro MUI_PAGE_WELCOME
!define MUI_COMPONENTSPAGE_TEXT_TOP "LinForm is installed for your Windows account. Untick the option below if you don't want it to start automatically."
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "LinForm is installed"
!define MUI_FINISHPAGE_TEXT "Next step: load the browser extension from$\r$\n$LOCALAPPDATA\Programs\LinForm\extension$\r$\n(Chrome / Edge / Brave: chrome://extensions > Developer mode > Load unpacked)."
!define MUI_FINISHPAGE_RUN "$LOCALAPPDATA\Programs\LinForm\venv\Scripts\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS "$\"$LOCALAPPDATA\Programs\LinForm\linform.py$\""
!define MUI_FINISHPAGE_RUN_TEXT "Start LinForm now"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

Section "LinForm (required)" SecMain
  SectionIn RO
  InitPluginsDir
  SetOutPath "$PLUGINSDIR\pkg"
  File /r "${PAYLOAD}/*.*"
  DetailPrint "Running the LinForm installer (the first time this can take several minutes)..."
  SectionGetFlags 1 $2                          ; section 1 = the optional start-at-sign-in box
  IntOp $2 $2 & ${SF_SELECTED}
  StrCpy $1 ""
  ${If} $2 == 0
    StrCpy $1 "-NoAutostart"
  ${EndIf}
  ${If} ${RunningX64}
    ${DisableX64FSRedirection}
  ${EndIf}
  nsExec::ExecToLog '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File "$PLUGINSDIR\pkg\install.ps1" $1'
  Pop $0
  ${If} ${RunningX64}
    ${EnableX64FSRedirection}
  ${EndIf}
  ${If} $0 != "0"
    MessageBox MB_ICONSTOP "LinForm setup did not finish (code $0).$\r$\n$\r$\nSee the log above for the reason. A common one: Python 3.9+ could not be installed automatically. Install it from python.org (tick 'Add python.exe to PATH') and run this setup again."
    Abort
  ${EndIf}
  DetailPrint "Finished."
SectionEnd

Section "Start LinForm when I sign in (recommended)" SecAuto
SectionEnd

