# Data formats (verify every entry against its source before indexing)

`quran.json` - list of {surah, ayah, surah_name, arabic, translation, translation_source}
The 3 verses shipped are a SEED to test the pipeline. Replace with your verified dataset.

`hadith.json` (not shipped - add your own, copied from a verified edition):
[{"collection": "Sahih al-Bukhari", "number": "<number in your edition>", "book": "<book>",
  "arabic": "<optional>", "text": "<English text>", "grade": "Sahih", "source_url": "<where you copied it>"}]

`reference_docs/` - Tafsir / reference PDFs or .txt/.md you trust. Files here are indexed by
`scripts.ingest_data` as "bootstrap" content. New files uploaded later go through reviewer approval.
