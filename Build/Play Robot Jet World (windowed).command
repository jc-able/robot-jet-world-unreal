#!/bin/bash
# Backup launcher: opens Robot Jet World in a 1600x900 window (no macOS full-screen switch).
DIR="$(cd "$(dirname "$0")" && pwd)"
open -a "$DIR/RobotJetWorld.app" --args -windowed -ResX=1600 -ResY=900
