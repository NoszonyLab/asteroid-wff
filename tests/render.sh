#!/bin/sh
# render.sh <face.qml> <states.json> <directory>: one picture per state, in software. Absolute paths.
# With WFF_GLES, the program of tests/gles, in OpenGL ES of the version WFF_GLES_VERSION (default "3 2"), as on a watch.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$3"
export QT_FORCE_STDERR_LOGGING=1 QML_XHR_ALLOW_FILE_READ=1 LIBGL_ALWAYS_SOFTWARE=1 QSG_RHI_BACKEND=opengl QT_QPA_PLATFORM=xcb
export TZ="${TZ:-Europe/Warsaw}" LANG="${LANG:-en_US.UTF-8}"
if [ -n "${WFF_GLES:-}" ]; then
    export QT_XCB_GL_INTEGRATION=xcb_egl
    version=${WFF_GLES_VERSION:-3 2}
    # Mesa gives a newer one than asked for
    [ "$version" = "2 0" ] && export MESA_GLES_VERSION_OVERRIDE=2.0
    # shellcheck disable=SC2086
    set -- "$WFF_GLES" $version "$here/stubs" "$here/Host.qml" -- "$@"
else
    set -- "${QML:-/usr/lib64/qt6/bin/qml}" -I "$here/stubs" "$here/Host.qml" -- "$@"
fi
exec timeout 1800 xvfb-run -a -s "-screen 0 800x800x24" "$@"
