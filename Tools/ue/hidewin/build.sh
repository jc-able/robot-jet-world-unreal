#!/bin/bash
# Build libRJHideWin.dylib (universal) next to this script. Called by Tools/ue/ue_hidden.sh when the dylib is missing or older.
cd "$(dirname "$0")" && /usr/bin/clang -dynamiclib -arch arm64 -arch x86_64 -O2 -fobjc-arc -framework AppKit \
  -o libRJHideWin.dylib rjhidewin.m
