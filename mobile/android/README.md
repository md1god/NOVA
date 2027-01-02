# NOVA Android demo (minimal)

This is a **minimal Android shell** APK for evidence/demo only. It does not embed the full NOVA Python runtime.

## What CI does
- Builds `app-debug.apk` (`.github/workflows/android-emulator.yml`).
- Starts an Android emulator and runs an ADB smoke check.
- Uploads the APK as workflow artifact `nova-demo-apk`.

## Try on your phone (simple steps)
1. Open the GitHub Actions run for `android-emulator` and download artifact **`nova-demo-apk`**.
2. Unzip it to get `app-debug.apk`.
3. On Android: Settings -> Security -> allow installing unknown apps for your browser/files app.
4. Open `app-debug.apk` and install.
5. Launch **NOVA Demo**.

## Local build
```bash
cd mobile/android
gradle assembleDebug
```
APK: `app/build/outputs/apk/debug/app-debug.apk`.
