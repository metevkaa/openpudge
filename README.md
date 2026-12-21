**English** | [Русский](README.ru.md)

# OpenPudge

OpenPudge is an unofficial modded build of **Pudge Wars 3.2** (Unreal Engine 5.3.2, Android arm64) with a launcher hub, a real Hard Mode and an on-device plugin system. Players can toggle Hard Mode, import `.opdp` plugin files and download an AI-friendly plugin guide right from the app.

## Features

- **OpenPudge Hub** - a new launcher activity (Material-style dark UI) that replaces the original game icon as the entry point. It has Play, Hard Mode toggle, plugin manager (enable/disable/delete/import `.opdp`), and "Download AI plugin guide".
- **Hard Mode: One Life** - implemented as real gameplay patches to the bots' Blueprint class defaults: bots fire more often (1.2-4 s instead of 3-10 s), hook flight speed 2200 instead of 1500, faster return (210 / 65) and faster firing animation (0.15 s). One life: if a bot hooks the player, the death path is redirected from `ReSpawn` to `OpenLevel("Game_Map")`, so the run starts over from scratch.
- **Plugin system** - a plugin is a small JSON file (`.opdp`) containing a list of byte patches (`offset` + `hex`). Before launch the hub copies the game OBB to app storage and applies all enabled plugins. `libopenpudge.so` intercepts the game's `AAsset*` calls and serves the patched OBB (`getBuffer` and `openFileDescriptor` paths both supported).
- **Plugin guide for AI** - the app saves `OpenPudge_Plugin_Guide.md` to `Download/OpenPudge/`. The guide contains the format, encoding rules, a table of known offsets for gameplay values and examples, so an AI assistant can generate a working `.opdp` plugin from a text request.
- **Fixes** - standalone APK (Play split requirements and `com.android.vending.splits` metadata removed), Yandex Ads auto-init provider, AppMetrica preload provider and billing/splits metadata removed, own launcher icon and app name.
- **Reproducible asset pipeline** - the original IoStore containers are unpacked to legacy assets with `retoc`, checked and rebuilt uncompressed with `retoc to-zen` (UE5_3), so byte offsets are stable and patches work without rebuilding the APK.

## Project structure

```
openpudge/
  hub/src/com/openpudge/hub/HubActivity.java   # launcher hub (Java, framework UI only)
  native/openpudge.c                           # libopenpudge.so: AAsset* interposer + GOT patcher
  assets/plugins/hard_mode.opdp                # built-in Hard Mode plugin
  assets/OpenPudge_Plugin_Guide.md             # AI plugin guide (generated)
  assets/openpudge_offsets.json                # generated offsets manifest
  build/                                       # build output
  keystore/openpudge.jks                       # self-signed key for release builds
scripts/
  ueparse.py          # legacy .uasset/.uexp parser
  bpclass.py          # Blueprint class ChildProperties + CDO decoder
  build_assets.py     # builds uncompressed main.obb.png and computes OBB offsets
  make_plugins.py     # generates built-in plugin + AI guide
  make_icon.py        # generates the app icon
  patch_legacy_imports.py # adds OpenLevel import + Game_Map name for the One Life bytecode patch
  prepare_apktool.py  # decodes base APK and applies Android-side patches
build.sh              # full build
work/                 # extracted game data, tools, rebuilt containers (gitignored)
xapk/                 # original XAPK (gitignored)
```

## Building

Requirements: Linux x86_64, Python 3, JDK 21, Android SDK (platform 35, build-tools 35.0.0), Android NDK 26.3, `retoc` and `repak` Linux binaries in `tools/`, `tools/apktool.jar`.

1. Put the original Pudge Wars 3.2 XAPK at `xapk/com.ikrut.pudgewars.xapk`.
2. Run `./build.sh`.
3. The signed APK is written to `openpudge/build/OpenPudge-1.1.apk`.

The OBB is rebuilt from `work/legacy` (extracted by `retoc to-legacy`). Rebuilding changes the OBB size (from ~70 MB to ~142 MB) because the rebuilt IoStore container is stored uncompressed; this is what makes runtime byte patching possible.

## Installation

- Android 8.0+ (API 26), arm64-v8a devices.
- Install `OpenPudge-1.1.apk`. If the original Pudge Wars is installed, uninstall it first (different signing key).
- On first launch the hub copies the OBB (~142 MB) to internal app storage; this takes a few seconds.
- Open the hub -> toggle Hard Mode and/or import plugins -> **PLAY**.

## Plugin example

```json
{
  "format": "openpudge-plugin",
  "format_version": 1,
  "id": "easy_mode",
  "name": "Easy Mode",
  "version": "1.0",
  "author": "AI",
  "description": "Bots shoot less often and their hooks are slower.",
  "patches": [
    { "name": "BaseBot_PW.Hook_Min", "offset": 54832413, "hex": "0000000000001440" },
    { "name": "BaseBot_PW.Hook_Max", "offset": 54832421, "hex": "0000000000002c40" }
  ]
}
```

Import it in the hub ("Import plugin (.opdp)"), enable it and press PLAY. The full guide is generated inside the app and also lives in `openpudge/assets/OpenPudge_Plugin_Guide.md`.

## License

GPL-3.0. Unofficial fan project, not affiliated with Ikrut (the original Pudge Wars developer) or Epic Games. Written with AI assistants (DeepSeek).
