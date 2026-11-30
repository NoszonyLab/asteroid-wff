#!/bin/sh
# Compile the shaders of the faces. Needs qsb of Qt 6.
# The versions are those of the vertex shader that Qt has for a ShaderEffect: on OpenGL ES each of the two
# is taken in the newest version it has, and both have to be of the same one. A test compares them.
set -eu
cd "$(dirname "$0")/../src/wff2asteroid/qml"
qsb=${QSB:-$(command -v qsb || echo /usr/lib64/qt6/bin/qsb)}
versions="100 es,120,150"
"$qsb" --glsl "$versions" -o arc.frag.qsb arc.frag
"$qsb" --glsl "$versions" -DGRADIENT=1 -o arc-gradient.frag.qsb arc.frag
"$qsb" --glsl "$versions" -o tint.frag.qsb tint.frag
