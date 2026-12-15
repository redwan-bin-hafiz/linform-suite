#!/usr/bin/env bash
# Headless regression tests (Linux). Assumes the repo is extracted to /home/claude/linform-suite (paths are absolute).
#   python3 -m venv /home/claude/qtenv && /home/claude/qtenv/bin/pip install PySide6 cryptography
#   bash /home/claude/linform-suite/tests/run_all.sh
set -u
cd "$(dirname "$0")"
cp fixtures/*.html /tmp/                         # the scripts load file:///tmp/<fixture>.html
PY=${PY:-/home/claude/qtenv/bin/python}
export LINFORM_BROWSER=1                       # most tests drive pages through the optional built-in browser
export QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu"
for t in test_scanall test_scan_toolbar test_toolbar_layout test_skip test_skip_toolbar test_background test_next test_toolbar_next test_crash test_layout test_sites test_why test_icons test_remember test_save test_sync test_suite test_rf test_refs test_ref_fill test_builtin_alts test_flabels test_desc test_bar2_n test_bar3_n test_block; do
  echo "=== $t"; timeout 150 "$PY" "$t.py" 2>&1 | grep -v -E "^(QRhi|Failed to create RHI|This plugin|GPUInfo|Release of profile|qt\.|\[[0-9:/.]*ERROR|js:)"
done

