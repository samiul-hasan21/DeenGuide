# DeenGuide third-party notices

DeenGuide’s original software is licensed under the [GNU General Public License, version 3](LICENSE). Third-party works retain their own terms. This document identifies the sources used in this repository and where to find their notices. It does not grant additional rights to translations, recordings or other materials.

## Quran text and translations

### Arabic text

The [Tanzil Project](https://tanzil.net/) supplies the simple-script Arabic text. DeenGuide retrieves the `ara-quransimple` edition through [fawazahmed0/quran-api](https://github.com/fawazahmed0/quran-api) for the [reader](data/reader/quran_full.json) and [curated verses](data/quran.json).

**Tanzil Quran Text © 2007–2021 Tanzil Project.** Tanzil identifies [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) and specifies verbatim distribution, attribution, a link to Tanzil and inclusion of its [full copyright notice and terms](https://tanzil.net/docs/Text_License). Preserve that notice with copies and files containing substantial portions of the text.

The [reader builder](scripts/build_reader_data.py) stores the opening basmala separately for display where the source prefixes it to the first verse. The [dataset builder](scripts/build_dataset.py) also separates that prefix when selecting verses. Check this handling against the source edition and Tanzil’s verbatim-copy requirement before redistributing the data.

### English translation

The repository credits **Saheeh International** for the English translation, retrieved as `eng-ummmuhammad` through [quran-api](https://github.com/fawazahmed0/quran-api). [Tanzil’s translation terms](https://tanzil.net/trans/) limit the translations it supplies to non-commercial use unless the relevant translator or publisher grants permission. Check the rights for this edition before redistribution or commercial use.

### Bangla translation and footnotes

**Dr. Abu Bakr Muhammad Zakaria** translated the [Bengali edition published by QuranEnc](https://quranenc.com/en/browse/bengali_zakaria), version **1.1.1**. The [bundled JSON](frontend/bengali_zakaria.json) matches the file recorded in the [upstream source manifest](https://github.com/risan/quran-json/blob/03f7d40312566ea328e31a10ed44b47ab4a0ba04/data/meta/sources.json) for [risan/quran-json](https://github.com/risan/quran-json/tree/03f7d40312566ea328e31a10ed44b47ab4a0ba04). The reader displays the footnotes as plain text.

The dataset is distributed under [CC BY-SA 4.0](frontend/QuranJSON-LICENSE.txt). The underlying translation also carries [QuranEnc’s publication terms](https://quranenc.com/en/home/api/). Keep the translation intact, retain its attribution, edition and transcript information, report issues to QuranEnc, use the latest published version and avoid inappropriate advertising alongside it.

## Hadith

[DeenGuide’s curated collection](data/hadith.json) contains 88 records from [fawazahmed0/hadith-api](https://github.com/fawazahmed0/hadith-api). The [selection list](data/curation/hadith_refs.json) identifies the records used.

| Collection | Arabic and English editions | English translation credited in the data |
| --- | --- | --- |
| Sahih al-Bukhari, 54 records | `ara-bukhari`, `eng-bukhari` | Muhsin Khan |
| Sahih Muslim, 34 records | `ara-muslim`, `eng-muslim` | Abdul Hamid Siddiqui |

The build script pairs Arabic and English records and converts Muslim sub-numbering to letter suffixes. The links to [Sunnah.com](https://sunnah.com/) are for checking individual references.

Both upstream API repositories list the Unlicense. Check rights in the underlying editions and translations separately. The repository licence alone does not establish permission to reuse every contributed text.

## Prayer times and locations

| Component | Use and attribution | Terms |
| --- | --- | --- |
| [Adhan JS 3.0.0](https://github.com/batoulapps/adhan-js/tree/3.0.0) | [Prayer time calculations](frontend/Adhan.js). Copyright © 2016 Batoul Apps. | [MIT licence and copyright notice](frontend/Adhan-LICENSE.txt). Retain both with copies or substantial portions. |
| [Bangladesh Administrative Divisions Dataset](https://github.com/open-admin-data/bangladesh-administrative-divisions) | Open Admin Data. DeenGuide selected the English and Bangla names and coordinates of 64 districts from `data/all-district.json` and reformatted them as [JavaScript presets](frontend/prayers.js). | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve attribution, the licence link and a description of changes. |

The [frontend source record](frontend/SOURCES.txt) lists the translation snapshot, prayer library and district data.

## Audio and fonts

- **Recitation** streams from [EveryAyah](https://everyayah.com/). The app offers Mishary Rashid Alafasy, Mahmoud Khalil Al-Husary, Abdul Basit (Murattal), Mohamed Siddiq Al-Minshawy (Murattal), Abdurrahman As-Sudais, Saood Ash-Shuraym, Abu Bakr Ash-Shaatree, Maher Al-Muaiqly, Hani Ar-Rifai, Muhammad Ayyoub and Yasser Ad-Dussary. The APK does not bundle these recordings. Check permission before copying, repackaging or hosting audio.
- **Typography** in the [mobile frontend](frontend/index.html) uses Google Fonts. [Amiri](https://github.com/aliftype/amiri) and [Figtree](https://github.com/google/fonts/blob/main/ofl/figtree/OFL.txt) are distributed under the SIL Open Font License 1.1. Keep the applicable notices if distributing font files.

## Software, models and services

- **Android** uses Kotlin and AndroidX Core KTX, AppCompat and WebKit. See the [Android build file](android/app/build.gradle.kts) for direct dependencies. Retain the applicable licence and notice files for the versions shipped, including transitive dependencies.
- **Python** uses LangChain, LangGraph, ChromaDB, Sentence Transformers, Gradio, FastAPI and other packages listed in [requirements.txt](requirements.txt) and [requirements-server.txt](requirements-server.txt). Review the licences of the installed versions for each distribution.
- **PDF ingestion** uses [PyMuPDF](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright). Artifex offers PyMuPDF and MuPDF under the GNU AGPL or a commercial licence. Check the applicable terms when distributing or hosting the Python application with this feature.
- **Semantic search** uses [sentence-transformers/all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) by default. Its model card lists Apache 2.0. A replacement model may have different terms.
- **Online services** include [Google Gemini](https://ai.google.dev/gemini-api/terms), [OpenRouter](https://openrouter.ai/terms), [OpenAI](https://openai.com/policies/) and optional [LangSmith](https://www.langchain.com/terms-of-service), depending on configuration. Their service terms and data policies apply to requests. DeenGuide does not ship these providers’ hosted model weights.

## Distribution checklist

1. Keep the [GPLv3 text](LICENSE) with the covered code. When offering a downloadable APK, provide access to its matching source and build scripts alongside the download.
2. Preserve the applicable third-party notices in the distributed files. The [Android asset builder](android/sync_assets.py) copies the Adhan and Quran JSON licence files and the frontend source record. It does not automatically include this Markdown file, the root GPL text or Tanzil’s full notice.
3. Verify the permissions for the exact editions, recordings and dependency versions you distribute. Include any required notices in the release and in the app or data files where the source terms require them.

## Bangla transliteration for the Android reader

Adapted from [Khalid Hassan’s al_quran](https://github.com/Khalidhassan3011/al_quran/tree/b2fd1a6706d475a5aefb1e93a9eae7310333dc90), field `pronunciation_bn` in `lib/src/data/full_quran_data.dart`. Copyright (c) 2022 Khalid Hassan. MIT license included in `android/mobile/legal/al_quran-MIT.txt`.

The mobile adaptation indexes entries by surah and ayah, normalizes spacing, fills missing entries for 26:1 and 26:227, realigns 40:27–28 and amends selected missing, repeated or misplaced words and lines. The preparation script records the edits. Coverage checks compare verse IDs against the Arabic reader. They do not verify pronunciation. Bangla script cannot capture all Arabic sounds or tajwid, and the changes have not received independent scholarly review.
