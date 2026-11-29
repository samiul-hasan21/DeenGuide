"""Build data/reader/quran_full.json (all 114 surahs, Arabic + English) for the Read & Listen tab.

Text is copied from open datasets (fawazahmed0/quran-api; Arabic = Tanzil simple script,
English = Saheeh International). Nothing is typed by hand.
    python -m scripts.build_reader_data
"""
import json
from pathlib import Path

from scripts.build_dataset import Q, _base, fetch, quran_map, strip_basmala

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "reader" / "quran_full.json"


def build():
    ar, en = quran_map("ara-quransimple"), quran_map("eng-ummmuhammad")
    info = fetch("https://raw.githubusercontent.com/fawazahmed0/quran-api/1/info.json", "info")
    first = ar[(2, 1)].split()
    assert _base(first[0]) == "بسم", "unexpected edition layout"
    basmala = " ".join(first[:4])                       # the basmala header, taken from the data itself
    surahs = []
    for ch in info["chapters"]:
        n = ch["chapter"]
        verses = []
        for v in ch["verses"]:
            a = v["verse"]
            verses.append([a, strip_basmala(ar[(n, a)], n, a), en[(n, a)].strip(), v["juz"]])
        surahs.append({"n": n, "name": ch["name"], "meaning": ch["englishname"],
                       "arabic_name": ch["arabicname"], "place": ch["revelation"], "verses": verses})
    total = sum(len(s["verses"]) for s in surahs)
    assert len(surahs) == 114 and total == 6236, (len(surahs), total)
    assert [len(surahs[i]["verses"]) for i in (0, 1, 113)] == [7, 286, 6]
    assert all(v[1] and v[2] for s in surahs for v in s["verses"])
    data = {
        "basmala": basmala,
        "credits": {"arabic": "Tanzil Project (tanzil.net), simple script",
                    "translation": "Saheeh International",
                    "audio": "EveryAyah.com"},
        "surahs": surahs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB): {len(surahs)} surahs, {total} verses")


if __name__ == "__main__":
    build()
