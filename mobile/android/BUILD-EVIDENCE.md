# Android demo APK build evidence

Date: 2027-01-02 (Codespace, Linux x86_64); APK built 05:57 UTC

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

## Local emulator smoke test (Codespace)
- Installed `emulator` + `system-images;android-29;google_apis;x86_64`, created AVD `nova29` (pixel_2), booted headless with KVM (`-no-window -no-audio -no-boot-anim -gpu swiftshader_indirect -no-snapshot`).
- Emulator boot completed in ~92s (`sys.boot_completed=1`).
- `adb install -r mobile/android/dist/nova-demo-debug.apk` -> `Success`.
- `adb shell am start -W -n com.nova.demo/.MainActivity` -> `Status: ok`, `LaunchState: COLD`.
- `dumpsys activity activities` showed `ResumedActivity: ActivityRecord{... com.nova.demo/.MainActivity ...}` and `pidof com.nova.demo` returned a running pid.

## CI evidence
- `.github/workflows/ci-android-emulator.yml` is on main (merged #742, 0d77718) with fixed PR path and pinned action SHAs. Green run 53334604568 (pull_request, head 8185844): built debug APK, installed/launch-verified on emulator (`pidof` + resumed activity).

## Not yet evidenced
- Real physical phone install acceptance (user-run; debug-signed APK).
