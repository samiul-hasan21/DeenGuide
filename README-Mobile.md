# DeenGuide Plus 3.1

For a long-term installation, use your own signing key from the first build. Android requires the same application ID and signing certificate for updates.

## What changed

- [In-app updates](UPDATES.md) include release notifications, download progress, signature checks and a 24-hour reminder. Open **Profile → Settings → Check for updates**.
- Library and each surah show **Reciters**. Tap the current name to switch between 11 voices. The picker stays visible while you scroll. Selection applies to playback and future downloads.
- The separate বাংলা উচ্চারণ switch covers all 6,236 verses and works with English, বাংলা, Both and None. Use the gear for Arabic size, translation size and spacing. Transliteration is approximate. Check pronunciation against the audio.
- Quiz has its own tab with four topics, 5, 10 or 15 questions, explanations, review and score history.
- Library includes 125 stories, a Life stories filter with 25 entries, additional chapters and verse links. Memorization supports hiding, revealing, repeating and tracking verses. Profile offers a private journal and reminders.
- Ask AI searches local sources first. Configured builds use Gemini and the free OpenRouter fallback automatically. Chat options lets you switch to offline search or disable OpenRouter. Explain verse uses the free router only.

## Updates and local data

| Build | Application ID | Which installation it can update |
| --- | --- | --- |
| Preview build | `com.samiul.deenguide.plus.preview` | Only a previous preview with this same signing certificate |
| Windows script or signed Actions build | `com.samiul.deenguide.plus` | Your previous personally signed Plus build using the same key |
| Optional original build | `com.samiul.deenguide` | A GitHub build signed with exactly the same key |

The preview is separate from GitHub v2.1 and Free v3.1. Each installation has its own journal, preferences, downloads, bookmarks and quiz history. Keep your installed apps. There is no cross-app import. Disable duplicate reminders in whichever app you stop using.

The v2.1 GitHub Actions release did not have a configured release keystore. Its build fell back to a temporary debug key. The APK contains a public certificate, which cannot replace the original private signing key. A new tag, a new key or a larger version code alone cannot make an update compatible.

## Build on GitHub

Follow [the one-time update setup](UPDATES.md) before tagging a release. Add `GOOGLE_API_KEY` and `OPENROUTER_API_KEY` as Actions repository secrets. Choose **Actions → Build APK → Run workflow** with **Include Gemini and OpenRouter keys** checked, or push a version tag such as `v3.1`. Configured builds also require the existing signing secrets and `DG_UPDATE_KEY`. No release runs on a normal push to main.

Download the configured APK while signed in from **Releases → Draft**. Do not publish the draft. Anyone with the APK can extract both keys. The workflow skips the public Actions artifact for these builds. Use dedicated keys with usage limits. The paid OpenRouter fallback is disabled for bundled credentials. Confirm your Gemini project’s billing tier before use.

For a keyless Actions artifact, uncheck the box on a manual run. To switch to public distribution, follow [the migration steps](UPDATES.md#switch-to-public-releases). Keep the same signing key and `DG_UPDATE_KEY`. Each public tag also includes an encrypted copy of the keyless APK for earlier Plus users. A keyless APK works offline and accepts optional session keys.

For a repeatable signing identity, set four repository secrets before the first release. Use `KEYSTORE_B64` for the base64-encoded keystore, `KEYSTORE_PASSWORD` for its password, `KEY_ALIAS` for the entry alias and `KEY_PASSWORD` for the entry password. Keep the original keystore backed up. Without signing secrets only a keyless manual run can build a preview using a temporary key. Keep the existing installation if the signatures differ.

The Actions version code is 100 plus the workflow run number. If switching between Windows builds and Actions, make sure the new version code exceeds the installed one. Local builds default to no bundled keys. The local asset generator reads provider environment variables only when `DG_EMBED_KEYS=1`. GitHub Secrets are available to the workflow, not a local clone. No build loads a .env file.

## Windows build for future updates

Install JDK 17 with keytool on PATH, Python 3 with the Windows launcher and Android SDK platform 35. Set ANDROID_HOME to the SDK directory. Extract the full source ZIP. Use PowerShell in its root. The first build downloads Gradle dependencies.

```powershell
.\Build-Plus.ps1 -CreateKey
```

Set a strong keystore password when prompted, then enter it again when the build asks. Keep an encrypted backup of `$HOME\.deenguide-signing\plus.p12` and keep the password in a password manager. Neither belongs in Git. Install `android\app\build\outputs\apk\release\app-release.apk`. This first personal build is a separate app from the preview.

For future updates, keep that key in place and increase the version code every time. For example, with your next source revision run

```powershell
.\Build-Plus.ps1 -VersionCode 101 -VersionName 3.2
```

If you have the matching original GitHub keystore, use the manual Gradle build instead. Set DEENGUIDE_ORIGINAL to 1, KEYSTORE_PATH to the absolute keystore path, KEYSTORE_PASSWORD, KEY_ALIAS, KEY_PASSWORD and a VERSION_CODE higher than your installed build. Run `py -3 android/sync_assets.py`, then `Set-Location android` and `.\gradlew.bat --no-daemon :app:assembleRelease`. Compare the SHA-256 certificate digests of the original and new APKs with `apksigner verify --print-certs` before installing. If certificates differ, keep the old app installed. No signing key is included in this archive.

See [Android notes](android/README.md) for testing, privacy, permissions and offline features. Browser tests use simulated provider responses. Test notifications, playback and device permissions on a phone before distributing an APK.

## Data

The Bangla transliteration file is included. To reproduce it, download the [pinned upstream ZIP](https://codeload.github.com/Khalidhassan3011/al_quran/zip/b2fd1a6706d475a5aefb1e93a9eae7310333dc90), run `python tools/prepare_bn.py path/to/archive.zip`, then rerun the asset sync. See [Third-party notices](THIRD_PARTY_NOTICES.md) for attribution and edits.
