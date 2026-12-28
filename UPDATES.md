# DeenGuide Plus updates from GitHub

## For someone using the app

Install the signed Plus 3.1 APK over Plus 3.0 once. Keep the previous app installed and choose **Update** in Android. If Android reports a conflict, keep the installed app and ask the sender to check the package and signing certificate. This updater is for `com.samiul.deenguide.plus`. The old original, Free and preview editions have different app IDs.

Open the new app, enable update notifications and allow Android notifications. For later versions, tap the update notification or open **Profile → Settings → Check for updates**. You can review the release notes and size, postpone for 24 hours, or choose **Update now**. Keep the app open during the download. If prompted, allow DeenGuide to install from this source, return to the app and confirm **Update** in Android. You can revoke that permission afterward.

The app checks when it opens and requests an hourly check with internet access when update notifications are enabled. Android may delay background jobs. Battery restrictions, force-stop, a disconnected phone and GitHub rate limits can delay alerts. Manual checks bypass the reminder delay. Turn off **Update notifications** to stop background checks without changing prayer reminders.

## One-time setup for the release owner

The repository must be public for this workflow. Existing GitHub Actions signing secrets and both chat provider secrets stay in place. Keep the existing signing key. Already using the signed v3.1 workflow? Skip setup and keep your current secrets. You can [switch to public releases](#switch-to-public-releases) without an intermediate APK.

Run the following once in the patched repository using PowerShell and an authenticated GitHub CLI account with access to repository secrets.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Setup-Updates.ps1
```

The script checks for the six existing repository secrets, generates a separate 32-byte secret in `$HOME\.deenguide-signing\update-channel.bin` and sets `DG_UPDATE_KEY` if absent. Keep an encrypted backup with your signing backup. Rerunning leaves an existing GitHub secret alone. Never commit either file. Changing this secret will prevent previously installed configured apps from reading future updates. To restore a deleted secret, restore the original file before running setup.

## Releasing

After reviewing and committing the updater, push the code and a new stable tag. Run each command only if the previous one succeeds.

```powershell
git push origin main
git tag v3.1
git push origin v3.1
```

Watch **Actions → Build APK**. For a configured build, the workflow creates two entries under **Releases**.

- **DeenGuide v3.1 · installer (keep draft)** contains `DeenGuide-v3.1.apk`. Download it while signed in. Share that APK with trusted recipients for the first installation. Keep this entry in draft.
- **DeenGuide v3.1** is the public latest release with plain-text notes and an encrypted `.apk.enc` file. The app downloads this file. It cannot be opened directly as an APK.

For the next version, commit your changes and optionally put plain-text notes in `android/releases/v3.2.txt`. Repeat the commands with `v3.2`. Use increasing numeric tags such as `v3.2.1` and keep the same workflow and signing identity. Version codes use 100 plus the workflow run number. Avoid reusing or moving old tags, publishing old drafts or marking an unrelated release as latest. Manual runs and ordinary pushes to main do not announce a release. Do not create a separate release by hand for the tag.

The app reads the latest public stable release for `samiul-hasan21/DeenGuide` without a GitHub login. It checks the asset name, file size, SHA-256 digest when supplied, and authentication tag for encrypted builds. Before handing the file to Android, it checks the package, Android compatibility, version, increased build number and APK signing certificate. GitHub receives network requests for release information and downloads. These requests contain no journal entries, questions, chat keys or location data.

Anyone with a configured APK can recover the update secret and both bundled chat keys. Encryption limits casual downloads from the public repository. It cannot prevent redistribution or revoke access for an individual. Keep usage caps in place. A manual run with embedding disabled and no signing secrets produces a separate preview.

## Switch to public releases

**Now:** Commit this workflow to main. Leave `DEENGUIDE_EMBED_KEYS` unchanged until launch. There is no new installation or secret to distribute. Keep the old installer drafts unpublished. A signed Plus v3.1 user can skip straight to any later public release made with this workflow. Plus v3.0 has no updater and still needs one manual install.

**At launch:** Confirm your repository is public and your latest code is on main. Keep the same application ID, signing key and original `DG_UPDATE_KEY`. Set this repository **variable** once, then push a new, higher version tag. Replace `v4.0` with the release you want.

```powershell
gh variable set DEENGUIDE_EMBED_KEYS --body false --repo samiul-hasan21/DeenGuide
gh variable get DEENGUIDE_EMBED_KEYS --repo samiul-hasan21/DeenGuide
# Continue only if the result is false.
git tag v4.0
git push origin v4.0
```

Every public tag publishes two files for the same signed build in one stable GitHub release.

| File ending | Who uses it |
| --- | --- |
| `-public.apk` | New users downloading from GitHub and phones already running a public build |
| `.apk.enc` | The existing v3.1 updater and other configured Plus installations, even after missing several versions |

The encrypted file contains the exact same public APK. Neither the chat keys nor the update secret are bundled into it. On Android, users tap **Update now** and confirm **Update**. Android replaces the old package in place. The next launch reads the new APK without the old key, so the updater picks `-public.apk` from then on. Automatic online chat with your embedded credentials ends at migration. Offline features and optional session keys remain. Previously distributed APKs still contain the old credentials.

Keep the variable set to `false`, keep both files on each future release, and use increasing tags. Reverting to configured-only releases leaves public installations without a matching file. Removing or replacing the update secret prevents older configured installs from migrating. In a public release the workflow uses this secret only after signing, to create the encrypted copy.

## Verification before wider distribution

1. Check an existing Plus phone for a bookmark, then install the signed v3.1 draft APK over v3.0. Confirm the bookmark and journal remain.
2. Open **Profile → Settings**, enable notifications and check for updates. With v3.1 as latest, it should show that the app is up to date.
3. On the next higher tag, check the notification and release notes. Test **Remind me later**, a manual check, cancelling the download and retrying. Confirm the Android installer offers **Update** and verify the bookmark again after installation.
4. For a public tag, confirm both files appear. Check that a configured v3.1 phone can update straight to the latest release, then confirm it selects the public APK on the next higher version.
5. The automated UI test is `python tests/updates.py` after syncing assets and installing Playwright. For JVM checks compile `UpdateFormat.java`, `UpdateSource.java` and `tests/UpdateChecks.java` with JDK 17 and the org.json library on the classpath, then run `com.samiul.deenguide.UpdateChecks` with assertions enabled (`-ea`).
