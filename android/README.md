# DeenGuide for Android (works fully inside the phone)

Today, Read & Listen, Stories, Quiz and Journal run offline inside the app. Chat calls Gemini directly with the key
that is baked in at build time. Audio, fonts and chat need internet.

## Build on your PC (Android Studio)
1. `python android/sync_assets.py`   (copies the web app + data + your key from `.env` into the project)
2. Android Studio -> Open -> the `android` folder -> wait for the Gradle sync -> Run, or Build -> Build APK(s).
Run step 1 again after every change to `frontend/index.html`, `android/offline/engine.js` or `data/`.

## Publish from GitHub (friends download the APK)
1. Repo -> Settings -> Secrets and variables -> Actions -> New secret: `GOOGLE_API_KEY` = your Gemini key.
2. Release a version:  `git tag v1.0` then `git push --tags`  (or Actions -> Build APK -> Run workflow).
3. After a few minutes the APK is under Releases (and under the run's Artifacts).
4. Friends open the file on their phone and allow "install unknown apps" when asked.

## Keep the same signature (so updates install over the old version and keep the journal)
Without this, every build is signed with a throw-away debug key and an update needs an uninstall first.
```
keytool -genkeypair -v -keystore deenguide.jks -alias deenguide -keyalg RSA -keysize 2048 -validity 10000
```
PowerShell: `[Convert]::ToBase64String([IO.File]::ReadAllBytes("deenguide.jks"))` and add four secrets:
`KEYSTORE_B64` (that text), `KEYSTORE_PASSWORD`, `KEY_ALIAS` (deenguide), `KEY_PASSWORD`.
Keep `deenguide.jks` somewhere safe and never commit it.

## Safety of the key
The key sits inside the APK, so anyone who gets the file can extract it. Set a spending cap on the key in Google Cloud /
AI Studio, and share the APK only with people you trust. To change it later, update the secret and release a new tag.
