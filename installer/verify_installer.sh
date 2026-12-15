#!/usr/bin/env bash
# Static checks of the built .exe (cannot run it: needs Windows). Needs: file, p7zip-full (7z), icoutils (wrestool).
set -u
cd "$(dirname "$0")/.."
X=LinForm-Setup.exe
echo "--- file type";            file "$X"
echo "--- size";                 ls -la "$X" | awk '{print $5 " bytes"}'
echo "--- embedded icons";       wrestool -l "$X" 2>/dev/null | grep -c "type=14" | sed 's/^/icon groups: /'
echo "--- payload (via 7z)";     7z l "$X" 2>/dev/null | grep -E "install\.ps1|uninstall\.ps1|linform\.py|fill\.js|linform_host\.py|linform\.ico|manifest\.json|content\.js|icon128\.png|ext_id\.txt" | awk '{print $NF}' | sort -u

