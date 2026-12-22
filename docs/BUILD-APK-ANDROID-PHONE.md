# Build the Android APK from a phone

This repository can be built without installing Android Studio on the phone. The workflow
`.github/workflows/android-apk.yml` runs the Android SDK, NDK, CMake and native dependency
build on a GitHub-hosted Linux runner. You control it from the GitHub mobile app or a mobile
browser.

## Build steps

1. Open the repository on GitHub and switch to
   `contrib/adreno710-launcher-arabic-only`. Do not switch to or push to `main`.
2. Open **Actions**.
3. Select **Build Android APK (phone-friendly)**.
4. Tap **Run workflow**, make sure the branch selector is
   `contrib/adreno710-launcher-arabic-only`, then tap the green **Run workflow** button.
5. Open the new run and wait for every build step to finish with a green check.
6. In the run's **Artifacts** section, download
   `BOTWRecompAndroid-Adreno710-standard-debug`.
7. Extract the downloaded ZIP using the phone's Files app. The APK is inside it.
8. Tap the APK and allow installation from this source if Android asks. Install it.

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

## If the workflow fails

Open the failed step and copy the first actual compiler or Gradle error (not only the final
"process completed with exit code 1" line). A failed build does not produce a usable APK.
