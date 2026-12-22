# Build the Android APK from a phone

This repository can be built without installing Android Studio on the phone. The workflow
`.github/workflows/android-apk.yml` runs the Android SDK, NDK, CMake and native dependency
build on a GitHub-hosted Linux runner. You control it from the GitHub mobile app or a mobile
browser.

## Build steps

1. Open the repository on GitHub from your phone.
2. The workflow is configured to start automatically when this branch receives a commit:
   `contrib/adreno710-launcher-arabic-only`. Do not switch to or push to `main`.
3. Open **Actions**, then open the run named **Build Android APK (phone-friendly)** for the latest branch commit.
4. Wait for the build job to finish. A usable APK is produced only if the job is green.
5. In the run's **Artifacts** section, download
   `BOTWRecompAndroid-Adreno710-standard-debug`.
6. Extract the downloaded ZIP using the phone's Files app. The APK is inside it.
7. Tap the APK and allow installation from this source if Android asks. Install it.

The artifact also contains:
- `build-info.txt`: package ID, build variant, branch, commit and APK size.
- `SHA256SUMS.txt`: SHA-256 checksum for the APK, useful for integrity checks.

Before upload, the workflow checks that the APK package ID is `com.botwrecomp.android` and verifies its Android signature.

Before Gradle starts, the workflow checks the native dependency outputs, including SDL3,
shaderc, Opus, Vulkan/VMA/Volk headers, the Android SDL Java glue, the bundled font,
and the Python/Zig/Capstone/Unicorn/LZ4 inputs used by on-device game-code generation.
This catches incomplete dependency preparation early; it does not replace the native compile.

The workflow also declares a manual **Run workflow** trigger. GitHub may expose that control
only when the workflow file is present on the repository's default branch; the automatic
branch-push trigger avoids needing to modify `main`.

## Build options

- Leave **include_ffmpeg** off for the first build. This makes the build shorter and omits
  FFmpeg movie playback/background-video support; it does not remove the Vulkan renderer.
- Turn it on only if you need that optional movie support and are willing to wait longer.

## Important limits

- This workflow produces a **debug-signed test APK**, not a Play Store release. It is suitable
  for installing on your own phone. A later release build should use a private signing key;
  never commit that key or its passwords to GitHub.
- The APK contains the Android app/runtime, not Nintendo game files and not a prebuilt
  `botwgame.so`. Use only game data you legally dumped from your own copy. The app's first-run
  game-code build may still need to run on the phone.
- A successful APK build proves compilation and packaging, not stable 30 FPS on Adreno 710.
  Actual FPS, frame pacing, thermals and graphics correctness must be measured on the device.
- Do not upload game dumps, extracted Nintendo files, generated game code, or game assets to
  this repository or to workflow artifacts.

## Measure Adreno 710 performance

Before comparing builds, follow [`docs/ADRENO710-ON-DEVICE-MEASUREMENT.md`](ADRENO710-ON-DEVICE-MEASUREMENT.md) for a repeatable baseline, frame-time/1% low/RAM/thermal recording, and touch-response observations. Source checks are not device benchmarks.

## If the workflow fails

Open the failed step and copy the first actual compiler or Gradle error (not only the final
"process completed with exit code 1" line). A failed build does not produce a usable APK.


## Build request record

A standard `standardDebug` APK build was requested from GitHub Actions on this branch. The workflow is configured to run on pushes to `contrib/adreno710-launcher-arabic-only`; this record intentionally triggers that branch-only build. FFmpeg remains disabled for the faster standard build.
