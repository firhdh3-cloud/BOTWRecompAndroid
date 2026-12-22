# Transfer this branch to another GitHub account

This guide transfers the complete Git history and the Adreno 710 work branch without
building an APK in the source account.

## Recommended: GitHub's Import repository

1. Sign in to the **destination GitHub account** on your phone.
2. Open https://github.com/new/import
3. For the source repository URL, enter:
   https://github.com/ufhxnhdbdh-cell/BOTWRecompAndroid
4. Choose a new repository name, for example `BOTWRecompAndroid`.
5. Choose Public or Private as desired, then start the import.
6. When the import finishes, open the destination repository and select the branch:
   `contrib/adreno710-launcher-arabic-only`.
7. Confirm that the branch's latest commit is:
   `d514293f447ceced2e1257bf7fee235b029787f4`
8. Open **Actions** in the destination repository. If GitHub asks, enable Actions for the repository.
9. If no run appears automatically, open Actions, select the workflow, choose **Run workflow**, and select `contrib/adreno710-launcher-arabic-only`. This starts the build only in the destination account. Do not use `main` for this work.

The importer should preserve commit history and branches. Verify the branch and exact latest commit after import before building. The expected latest commit at the time this guide was updated is `d514293f447ceced2e1257bf7fee235b029787f4`.

## Build the APK in the destination account

The workflow is `.github/workflows/android-apk.yml`. It runs for pushes to
`contrib/adreno710-launcher-arabic-only` and builds the standard arm64 debug APK.
Open Actions, select **Build Android APK (phone-friendly)**, and wait for every
step to pass. Download the artifact named
`BOTWRecompAndroid-Adreno710-standard-debug` and extract it on the phone.

## Important

- Do not merge this branch into `main` unless you intentionally choose to.
- The artifact is a debug-signed test APK, not a Play Store release.
- The APK does not include Nintendo game files or a prebuilt `botwgame.so`.
  The app still needs game data from your own legally obtained copy.
- A green build verifies compilation and packaging, not stable 30 FPS or Arabic
  rendering on every device. Those require testing on the target phone.
- If Actions fails, capture the first failing compiler/build step and its full error.
