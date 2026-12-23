# DeenGuide for Android (works fully inside the phone)

Today, Read & Listen, Stories, Quiz, Journal and Chat source search work offline. Gemini explanations, streamed recitation and remote fonts need internet access.

## Android Chat

Search all 6,236 Quran verses and 88 hadith using English keywords. For a direct lookup, type a reference like `13:28` or `১৩:২৮`. The app reads citations and text from its local collection. A missing reference returns a no-match message.

The app recognizes common feelings in English and Bangla and shows related passages while an explanation loads. Offline Bangla matching covers selected topics and phrases. It does not translate arbitrary questions. Read & Listen has a separate Bangla translation.

On temporary service errors Chat retries up to three times per message, normally waiting 2, 4 and 8 seconds. It can use another stable Flash model available to the same Gemini key. Network loss, missing credentials, timeouts or unverifiable explanations leave the user with local sources when available. The app does not generate an offline explanation or give a religious ruling.

Run `node --test tests/android_chat.test.cjs` from the repository root with Node 20 or later. The tests use the bundled datasets and simulate Gemini responses.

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
