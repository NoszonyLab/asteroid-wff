#!/bin/sh
# All tests. Needs Python 3 with fontTools and Pillow, Qt 6 with its tools and headers, CMake, Xvfb, Mesa, ar.
set -eu
cd "$(dirname "$0")"
export PYTHONPATH="../src:." PYTHONDONTWRITEBYTECODE=1
if [ -z "${WFF_GLES:-}" ]; then
    build=$(mktemp -d)
    cmake -S gles -B "$build" -DCMAKE_BUILD_TYPE=Release > "$build/log"
    cmake --build "$build" >> "$build/log"
    export WFF_GLES="$build/gles"
fi
python3 -m unittest "$@"
for test in tst_*.qml; do
    QT_QPA_PLATFORM=offscreen TZ=Europe/Warsaw "${QMLTESTRUNNER:-/usr/lib64/qt6/bin/qmltestrunner}" -import stubs -input "$test"
done
