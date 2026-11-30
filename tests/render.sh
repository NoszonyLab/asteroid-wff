#!/bin/sh
# render.sh <face.qml> <states.json> <directory>: one picture per state, in software. Absolute paths.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$3"
export QT_FORCE_STDERR_LOGGING=1 QML_XHR_ALLOW_FILE_READ=1 LIBGL_ALWAYS_SOFTWARE=1 QSG_RHI_BACKEND=opengl QT_QPA_PLATFORM=xcb
export TZ="${TZ:-Europe/Warsaw}" LANG="${LANG:-en_US.UTF-8}"
exec timeout 600 xvfb-run -a -s "-screen 0 800x800x24" "${QML:-/usr/lib64/qt6/bin/qml}" \
    -I "$here/stubs" "$here/Host.qml" -- "$1" "$2" "$3"
