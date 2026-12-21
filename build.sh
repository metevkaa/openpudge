#!/usr/bin/env bash
# OpenPudge full build script (Linux, needs: python3, JDK 17+, Android SDK build-tools 35, Android NDK 26)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
JDK="${JDK:-$HOME/.local/jdk21}"
SDK="${ANDROID_HOME:-$HOME/Android/Sdk}"
NDK="${ANDROID_NDK:-$SDK/ndk/26.3.11579264}"
BT="$SDK/build-tools/35.0.0"
DOTNET="${DOTNET:-$HOME/.dotnet/dotnet}"

# 0. Extract game data (only needed once, after downloading the XAPK into xapk/)
if [ ! -d work/legacy ]; then
  mkdir -p work/base work/arm64 work/obb work/legacy
  (cd work/base && unzip -q -o ../../xapk/com.ikrut.pudgewars.xapk)
  (cd work/arm64 && unzip -q -o ../base/config.arm64_v8a.apk)
  (cd work/obb && unzip -q -o ../base/com.Ikrut.PudgeWars.apk assets/main.obb.png && unzip -q -o assets/main.obb.png)
  tools/retoc_cli-x86_64-unknown-linux-gnu/retoc to-legacy work/obb/PudgeWars/Content/Paks work/legacy
fi
# Add the unused OpenLevel import + Game_Map/OpenLevel names used by the One Life plugin
python3 scripts/patch_legacy_imports.py
if [ ! -f work/rebuilt/PudgeWars-Android_ETC2.ucas ] || [ ! -f work/.rebuilt_patched_v1 ]; then
  mkdir -p work/rebuilt
  rm -f work/rebuilt/PudgeWars-Android_ETC2.utoc work/rebuilt/PudgeWars-Android_ETC2.ucas
  tools/retoc_cli-x86_64-unknown-linux-gnu/retoc to-zen --version UE5_3 work/legacy work/rebuilt/PudgeWars-Android_ETC2.utoc
  cp work/obb/PudgeWars/Content/Paks/global.* work/rebuilt/
  touch work/.rebuilt_patched_v1
fi

# 1. OBB + patch offsets
python3 scripts/build_assets.py
# 2. built-in plugins + AI guide
python3 scripts/make_plugins.py
# 3. app icon
python3 scripts/make_icon.py
# 4. native library
mkdir -p openpudge/build/lib/arm64-v8a
"$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android24-clang" \
  -shared -fPIC -O2 -fvisibility=hidden -Wl,-soname,libopenpudge.so \
  -o openpudge/build/lib/arm64-v8a/libopenpudge.so openpudge/native/openpudge.c -ldl -llog
# 5. hub Java -> dex (classes3.dex)
rm -rf openpudge/build/hub_classes openpudge/build/dex
mkdir -p openpudge/build/hub_classes openpudge/build/dex
"$JDK/bin/javac" -source 8 -target 8 -Xlint:-options -classpath "$SDK/platforms/android-35/android.jar" \
  -d openpudge/build/hub_classes openpudge/hub/src/com/openpudge/hub/HubActivity.java
"$BT/d8" --min-api 26 --output openpudge/build/dex openpudge/build/hub_classes/com/openpudge/hub/*.class
# 6. apktool project
python3 scripts/prepare_apktool.py
java -jar tools/apktool.jar b work/apktool_base -o openpudge/build/openpudge-unsigned.apk
# 7. inject classes3.dex
python3 - <<'PY'
import zipfile, os
src='openpudge/build/openpudge-unsigned.apk'; dst='openpudge/build/openpudge-unsigned-dex.apk'
with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst,'w',allowZip64=True) as zout:
    for zi in zin.infolist():
        zout.writestr(zi, zin.read(zi.filename), compress_type=zi.compress_type)
    zout.write('openpudge/build/dex/classes.dex','classes3.dex',compress_type=zipfile.ZIP_DEFLATED)
PY
# 8. align + sign
KS=openpudge/keystore/openpudge.jks
[ -f "$KS" ] || "$JDK/bin/keytool" -genkeypair -keystore "$KS" -alias openpudge -keyalg RSA -keysize 2048 -validity 10000 \
  -storepass openpudge -keypass openpudge -dname "CN=OpenPudge, OU=Mod, O=OpenPudge, C=RU" >/dev/null 2>&1
"$BT/zipalign" -f -p 4 openpudge/build/openpudge-unsigned-dex.apk openpudge/build/openpudge-aligned.apk
"$BT/apksigner" sign --ks "$KS" --ks-pass pass:openpudge --key-pass pass:openpudge --ks-key-alias openpudge \
  --out openpudge/build/OpenPudge-1.1.apk openpudge/build/openpudge-aligned.apk
echo "Built: openpudge/build/OpenPudge-1.1.apk"
