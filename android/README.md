# DeenGuide Plus 3.2 for Android

The Android interface is based on [Samiul Hasan Sami’s DeenGuide](https://github.com/samiul-hasan21/DeenGuide/tree/eaf2b51ab8bce66d97153c1add9e675f14087d6b). The project includes mobile source, data and build inputs. The Python web service is independent and is not required to run this app.

## Try the APK

Use Android 8.0 or newer with a current Android System WebView. The preview runs alongside the older apps. See the [mobile guide](../README-Mobile.md) for package IDs, signing and future updates.

- Open **Profile → Settings → Check for updates** to see the latest compatible release. The app contacts GitHub at launch and can check in the background. See [in-app updates](../UPDATES.md) for signing, network access and installation permissions.
- In Worship, tap a prayer circle to log it. Tap the clock to check the district, calculation convention and reminders. The initial settings are Dhaka, Muslim World League calculation and Standard Asr. On the first launch after updating from 3.0, a saved Karachi and Hanafi pair changes to these defaults while keeping your district and reminder choices. Other pairs stay as selected. You can change both settings again at any time. Bangladesh districts use Bangladesh local time. Custom and detected locations use the phone’s time zone. Check times against your local mosque.
- Open **Worship → Khatam** for a 10, 15 or 30 day Quran reading plan. Continue from your last saved verse within the next unfinished Juz or tap a checklist row to start that Juz from the beginning. Tick completed Juz yourself. Missed portions carry forward. Resetting clears only the plan on this device.
- Duas, Adhkar, Ramadan and Evening adhkar show each surah once per list. Expand a passage to read, play or mark individual verses. The top checkbox and play button cover the selection shown in the row.
- Below Daily routines, open Daily overview for the next prayer, current reading, mood shortcuts and daily reflection.
- Use Ask AI to search the Quran and hadith. Try “13:28”, “I feel anxious”, or “ধৈর্য”. Use Check a quote for pasted text and Scan image for screenshots. Verify the extracted text. Similar wording is a candidate to compare. No match is inconclusive.
- Library opens all 114 surahs. At the top of any surah, choose English, বাংলা, Both or None. Arabic always stays visible. Turn on বাংলা উচ্চারণ separately to show Bangla transliteration below the Arabic. The gear also offers these settings. Both preferences are saved on the device. The transliteration is an approximate reading aid. Listen to the recitation for pronunciation. Mark as read records distinct verses toward today's goal. Use the bookmark, repeat practice, player or download beside a verse. Saved audio is per verse and reciter.
- Profile starts as Guest. Tap Edit profile to set your name and daily goal. Open Learning plans to access stories and quizzes. Set a phone screen lock to open the journal.
- The night routine is a personal selection of six Quran passages. It is not a claim about a prescribed routine. Memorization records up to one minute for self-comparison and discards it after practice. It does not grade pronunciation.

## Privacy and network

The [mobile build guide](../README-Mobile.md) explains configured and keyless builds. With bundled credentials, online chat is ready on first use. On temporary Gemini failures the app can send the question and relevant sources to OpenRouter. Configured builds only use the free OpenRouter endpoint. In Chat options you can disable online chat or the fallback. With private mode off, Gemini may receive recent turns. In keyless builds the app accepts optional session keys. Provider terms and costs apply. Local search, prayer calculations, translations, Bangla transliteration, stories, quiz, journal and OCR run on the device. EveryAyah audio uses internet until downloaded. Phone dictation uses the device speech app.

Explain verse sends the selected verse reference, English translation, language preference and instructions to `openrouter/free` when you request a study note. It uses the bundled OpenRouter credential when available. In keyless builds you can enter an optional session key that expires after 15 minutes of inactivity. No journal, chat history or screenshots are included. Ask a qualified scholar about rulings.

Chat history is off by default. Journal access on Android uses device authentication. Entries are stored in app-local WebView storage with system backup disabled. There is no independent journal encryption or cloud backup. Notifications are inexact and Android may delay them. Reopen periodically to refresh the prayer schedule.

## Rebuild on Windows

Keep the supplied android, frontend and data directories together. With JDK 17, Android SDK platform 35 and Python 3 installed, open PowerShell at the extracted project root.

```powershell
py -3 android/sync_assets.py
Set-Location android
.\gradlew.bat assembleDebug
```

Or open the android folder in Android Studio after syncing the assets. Let Gradle download its build dependencies on first use. The output is app/build/outputs/apk/debug/app-debug.apk. For a durable signing identity use Android Studio’s signed APK wizard and keep the keystore private. Never commit keys. Review third-party notices before public distribution.

## Editing and testing

- Edit android/mobile for the interface and artwork, android/offline/engine.js for retrieval, and android/app/src/main/java for the Android bridge. Run the sync script after all asset or frontend changes. The app/src/main/assets directory is generated.
- The launcher image is in app/src/main/res/drawable-nodpi. Gradle uses the bundled wrapper, Android plugin 8.7.3 and SDK 35. The GitHub workflow uses the Gradle wrapper and checks the APK with apksigner.
- To inspect the UI locally after syncing, run `python -m http.server 8030 --bind 127.0.0.1 --directory android/app/src/main/assets/www` and open http://127.0.0.1:8030. Browser previews do not have Android system authentication or alarms. Use sample data only.
- Browser checks are included under tests. Run `python -m pip install playwright`, `python -m playwright install chromium`, then `python tests/smoke.py`, `python tests/reading.py` and `python tests/plus.py` and `python tests/free_route.py` from the root. The network test supplies simulated responses. No working provider key is needed.
- Browser tests cover data and UI flows. Check notifications after a reboot, permission prompts, recitation playback, downloads, voice input, device unlock and screen rotation on hardware.
