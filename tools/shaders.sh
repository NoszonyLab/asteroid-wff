#!/bin/sh
# Compile the shaders of the faces. Needs qsb of Qt 6.
set -eu
cd "$(dirname "$0")/../src/wff2asteroid/qml"
qsb=${QSB:-$(command -v qsb || echo /usr/lib64/qt6/bin/qsb)}
for shader in *.frag; do
    "$qsb" --glsl "100 es,120,150,300 es" -o "$shader.qsb" "$shader"
done
