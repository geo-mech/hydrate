#!/bin/bash

# Build an extension kernel library: bash build_ext.sh [name]
# Compiles <name>.cpp next to this script into <name>.so, with the same
# compiler flags as build.sh (zml.so). The name is required.

set -e
cd "$(dirname "$0")" || exit 1

NAME="${1:?Usage: build_ext.sh <name>  (compiles <name>.cpp into <name>.so)}"
if [ ! -f "$NAME.cpp" ]; then
    echo "[ERROR] Source not found: $NAME.cpp" >&2
    exit 1
fi

CXX="${CXX:-g++}"
ARCH="${ARCH--march=x86-64-v3}"

CXXFLAGS=(
  -std=c++17
  -O3
  -flto
  -ffast-math
  -DNDEBUG
  -fPIC
  -fopenmp
)
[ -n "$ARCH" ] && CXXFLAGS+=("$ARCH")

INCLUDES=(
  -I ../../../../cpp/include
  -I ../../../../
  -I /usr/include/eigen3
)

LIBS=(
  -lboost_serialization
  -lboost_filesystem
  -lboost_nowide
  -lboost_thread
  -lboost_timer
  -lboost_chrono
)

echo "[1/2] Building $NAME.so ..."
rm -f "$NAME.so"
"$CXX" "${CXXFLAGS[@]}" "${INCLUDES[@]}" "$NAME.cpp" \
       -shared "${LIBS[@]}" \
       -o "$NAME.so"

echo "[2/2] Done"
echo "  $NAME.so [OK]"
ls -lh "$NAME.so"
