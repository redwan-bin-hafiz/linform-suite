#!/usr/bin/env bash
# Builds LinForm-Setup.exe (Windows) from this repo — works on Linux (apt install nsis icoutils p7zip-full) or Windows (NSIS).
#   bash installer/build_installer.sh            ->  ./LinForm-Setup.exe in the repo root
set -euo pipefail
cd "$(dirname "$0")/.."                              # repo root
VERSION=$(python3 -c "import json;print(json.load(open('extension/manifest.json'))['version'])")
rm -rf installer/payload && mkdir -p installer/payload
cp -r app extension install.ps1 uninstall.ps1 uninstall.bat ext_id.txt installer/payload/
find installer/payload -name '__pycache__' -prune -exec rm -rf {} +
( cd installer && makensis -V2 -DVERSION="$VERSION" -DPAYLOAD=payload -DOUTFILE="../LinForm-Setup.exe" LinForm-Setup.nsi )
rm -rf installer/payload
echo "Built LinForm-Setup.exe ($VERSION)"

