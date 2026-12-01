#!/bin/bash
# After package_mac.sh: copy the playable app to Build/RobotJetWorld.app, name/version/Retina keys, ad-hoc re-sign, verify.
# Usage: [RJ_PKG_PROJ=<snapshot dir>] [RJ_VERSION=x.y.z] Tools/package/finish_app.sh [--clean]   (--clean deletes Saved/Cooked, Saved/StagedBuilds and the archive afterwards)
RJ_ROOT="$(CDPATH= cd -- "$(dirname -- "$0")" && while [ ! -f RobotJetWorld.uproject ]; do [ "$PWD" = / ] && exit 1; cd ..; done; pwd)" || { echo "Robot Jet World root not found above $0" >&2; exit 1; }  # public copy: the repo root, from this script's location
set -e
R="$RJ_ROOT"; P="${RJ_PKG_PROJ:-$R}"; VER="${RJ_VERSION:-0.2.0}"; OUT="$R/Build/RobotJetWorld.app"; ENT="$R/Tools/package/entitlements.plist"
SRC=""
for c in "$P/Saved/PackageArchive/Mac/RobotJetWorld-Mac-Shipping.app" "$P/Saved/StagedBuilds/Mac/RobotJetWorld-Mac-Shipping.app" \
         "$P/Saved/PackageArchive/Mac/RobotJetWorld.app" "$P/Saved/StagedBuilds/Mac/RobotJetWorld.app"; do
  if [ -d "$c" ] && ls "$c"/Contents/UE/RobotJetWorld/Content/Paks/*.pak >/dev/null 2>&1; then SRC="$c"; break; fi
done
[ -n "$SRC" ] || { echo "no complete packaged app (with Paks) found"; exit 1; }
echo "source: $SRC"
# keep the entitlements UE signed it with (merged with disable-library-validation)
codesign -d --entitlements :- "$SRC" > "$R/Saved/PackageLogs/staged_entitlements.plist" 2>/dev/null || true
rm -rf "$OUT"; mkdir -p "$R/Build" "$R/Saved/PackageLogs"
ditto "$SRC" "$OUT"
PL="$OUT/Contents/Info.plist"
plutil -replace CFBundleName -string "Robot Jet World" "$PL"
plutil -replace CFBundleDisplayName -string "Robot Jet World" "$PL"
plutil -replace CFBundleShortVersionString -string "$VER" "$PL"
plutil -replace CFBundleVersion -string "$VER" "$PL"
plutil -replace NSHighResolutionCapable -bool YES "$PL"
# strip the debug map and the local symbols (strip -S -x): they hold the build machine's paths (its user name) and ~110 MB the
# game never uses; the signature below is made after this
EXE="$OUT/Contents/MacOS/RobotJetWorld-Mac-Shipping"; [ -f "$EXE" ] && strip -S -x "$EXE" 2>/dev/null
if [ -s "$R/Saved/PackageLogs/staged_entitlements.plist" ] && plutil -lint "$R/Saved/PackageLogs/staged_entitlements.plist" >/dev/null 2>&1; then
  cp "$R/Saved/PackageLogs/staged_entitlements.plist" "$R/Saved/PackageLogs/sign_entitlements.plist"
  plutil -replace com\\.apple\\.security\\.cs\\.disable-library-validation -bool YES "$R/Saved/PackageLogs/sign_entitlements.plist" 2>/dev/null \
    || plutil -insert com\\.apple\\.security\\.cs\\.disable-library-validation -bool YES "$R/Saved/PackageLogs/sign_entitlements.plist"
  ENT="$R/Saved/PackageLogs/sign_entitlements.plist"
fi
codesign --force --deep --sign - --entitlements "$ENT" "$OUT"
codesign --verify --deep --strict --verbose=2 "$OUT"
echo "APP OK $OUT $(du -sh "$OUT" | cut -f1)"
if [ "$1" = "--clean" ]; then
  rm -rf "$P/Saved/Cooked" "$P/Saved/StagedBuilds" "$P/Saved/PackageArchive"
  echo "cleaned Saved/Cooked, Saved/StagedBuilds, Saved/PackageArchive"
fi
