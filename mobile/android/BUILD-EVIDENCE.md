# Android demo APK build evidence

Date: 2026-01-02 (Codespace, Linux x86_64)

## Toolchain
- JDK 17 (`openjdk-17-jdk-headless`)
- Gradle 8.7
- Android SDK command-line tools 11076708
- `platforms;android-34`, `build-tools;34.0.0`, `platform-tools`

## Command
```bash
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export ANDROID_SDK_ROOT=$HOME/android-sdk ANDROID_HOME=$ANDROID_SDK_ROOT
cd mobile/android
gradle --no-daemon assembleDebug
```
Result: `BUILD SUCCESSFUL` (33 tasks).

## Artifact
- `mobile/android/dist/nova-demo-debug.apk` (5.4 MB)
- SHA-256: `5a0b078bfa3d40db4b9fa684259337710391f2525fa1366688a1dbb1ba344d71`
- `aapt dump badging`: package `com.nova.demo`, versionName `0.1.0`, sdkVersion `24`, targetSdkVersion `34`, application-label `NOVA Demo`
- `apksigner verify --print-certs`: signer `CN=Android Debug` (debug-signed)

## Not yet evidenced
- Android emulator boot/install smoke test on GitHub Actions (requires maintainer to add `.github/workflows/android-emulator.yml`; template is `mobile/android/ci-android-emulator.yml`).
