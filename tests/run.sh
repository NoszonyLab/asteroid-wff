#!/bin/sh
# All tests. Needs Python 3 with fontTools and Pillow, Qt 6 with qml and qmltestrunner, Xvfb, ar.
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="../src:." PYTHONDONTWRITEBYTECODE=1
python3 -m unittest "$@"
for test in tst_*.qml; do
    QT_QPA_PLATFORM=offscreen TZ=Europe/Warsaw "${QMLTESTRUNNER:-/usr/lib64/qt6/bin/qmltestrunner}" -import stubs -input "$test"
done
