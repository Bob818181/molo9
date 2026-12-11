#!/bin/sh
# Compila la ROM: out/rom.bin
. /opt/sgdk-env.sh
cd "$(dirname "$0")" && make -f "$GDK/makefile.gen" -j4 release "$@"
