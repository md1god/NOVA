# NOVA Android demo (minimal)

This is a **minimal Android shell** APK for evidence/demo only. It does not embed the full NOVA Python runtime.

## Try on your phone (prebuilt APK)

1. On your Android phone, download the APK directly:
   `https://github.com/md1god/NOVA/raw/main/mobile/android/dist/nova-demo-debug.apk`
   (or open `mobile/android/dist/nova-demo-debug.apk` in the repository and tap **Download**).
2. Verify the SHA-256 if desired: `5a0b078bfa3d40db4b9fa684259337710391f2525fa1366688a1dbb1ba344d71`.
3. Allow installing unknown apps for your browser/files app when prompted (Settings -> Security -> Install unknown apps).
4. Open the downloaded file and install **NOVA Demo**.
5. Launch **NOVA Demo** from the app drawer.

The APK is a debug-signed demo build (`versionName 0.1.0`, `minSdk 24`, `targetSdk 34`). Android may show a "play protect" warning for debug-signed apps; choose install anyway.

## Build evidence

Built in the Codespace with JDK 17, Gradle 8.7, Android SDK platform 34 / build-tools 34.0.0:

```bash
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export ANDROID_SDK_ROOT=$HOME/android-sdk ANDROID_HOME=$ANDROID_SDK_ROOT
cd mobile/android
gradle --no-daemon assembleDebug
```

- Output: `app/build/outputs/apk/debug/app-debug.apk` (`5.4 MB`)
- SHA-256: `5a0b078bfa3d40db4b9fa684259337710391f2525fa1366688a1dbb1ba344d71`
- Verified with `aapt dump badging` (package `com.nova.demo`, launchable label `NOVA Demo`) and `apksigner verify` (signer `CN=Android Debug`).
- Committed copy: `mobile/android/dist/nova-demo-debug.apk`.

## What CI does

The workflow template `mobile/android/ci-android-emulator.yml` (move to `.github/workflows/android-emulator.yml` to enable; workflow-file pushes need maintainer permission):

- Builds `app-debug.apk`.
- Starts an Android emulator, installs the APK (`adb install -r`), launches `com.nova.demo/.MainActivity` (`am start -W`), and verifies the app is running (`pidof com.nova.demo`) and the activity is resumed (`dumpsys activity activities`).
- Uploads the APK as workflow artifact `nova-demo-apk`.

Note: the emulator job in GitHub Actions has not been executed yet (workflow permission blocker recorded in `docs/BLOCKED.md`). The prebuilt APK above was built and signature/manifest-checked locally.

## Local build

```bash
cd mobile/android
gradle assembleDebug
```

APK: `app/build/outputs/apk/debug/app-debug.apk`.
