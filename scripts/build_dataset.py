"""Build data/quran.json and data/hadith.json from curated reference lists.

Text is NEVER typed by hand: it is copied from open datasets
(fawazahmed0/quran-api, fawazahmed0/hadith-api on GitHub). You curate WHICH items;
this script fetches the text and records provenance.

    python -m scripts.build_dataset            # build from data/curation/*.json
    python -m scripts.build_dataset --search "patience" --collection bukhari   # find candidates
"""
import argparse
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW, CUR = ROOT / "data" / "raw", ROOT / "data" / "curation"
Q = "https://raw.githubusercontent.com/fawazahmed0/quran-api/1/editions/{}.json"
H = "https://raw.githubusercontent.com/fawazahmed0/hadith-api/1/editions/{}.json"

QURAN_EN = "eng-ummmuhammad"       # Saheeh International (Umm Muhammad et al.), via tanzil.net
QURAN_AR = ["ara-quransimple"]   # Tanzil simple script (standard Arabic letters; renders everywhere)
TRANSLATION = {
    "bukhari": "Muhsin Khan (eng-bukhari)",
    "muslim": "Abdul Hamid Siddiqui (eng-muslim)",
}
NAMES = {"bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim"}


def fetch(url: str, name: str) -> dict:
    RAW.mkdir(parents=True, exist_ok=True)
    f = RAW / f"{name}.json"
    if not f.exists():
        print("downloading", url)
        f.write_bytes(urllib.request.urlopen(url, timeout=120).read())
    return json.loads(f.read_text(encoding="utf-8"))


def quran_map(name):
    return {(v["chapter"], v["verse"]): v["text"] for v in fetch(Q.format(name), name)["quran"]}


def _base(w: str) -> str:
    import unicodedata
    return "".join(c for c in w if not unicodedata.category(c).startswith("M"))


def strip_basmala(text: str, surah: int, ayah: int) -> str:
    """This edition prepends the basmala to ayah 1 of most surahs; drop it (4 words)."""
    words = text.split()
    if ayah == 1 and surah not in (1, 9) and words and _base(words[0]) == "بسم":
        return " ".join(words[4:])
    return text


def build_quran():
    refs = json.loads((CUR / "quran_refs.json").read_text())
    en = quran_map(QURAN_EN)
    ar, ar_name = None, None
    for cand in QURAN_AR:
        try:
            ar, ar_name = quran_map(cand), cand
            break
        except Exception as e:
            print("Arabic edition unavailable:", cand, e)
    info = json.loads(urllib.request.urlopen(
        "https://raw.githubusercontent.com/fawazahmed0/quran-api/1/info.json", timeout=60).read())
    names = {c["chapter"]: c["name"] for c in info["chapters"]}
    out = []
    for r in refs:
        s, a = map(int, r.split(":"))
        arabic = ar[(s, a)]
        arabic = strip_basmala(arabic, s, a)
        out.append({
            "surah": s, "ayah": a, "surah_name": names[s], "arabic": arabic,
            "translation": en[(s, a)].strip(),
            "translation_source": f"Saheeh International via {QURAN_EN} (tanzil.net); Arabic: {ar_name}",
        })
    (ROOT / "data" / "quran.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"quran.json: {len(out)} verses")


def std_number(n) -> str:
    """Dataset uses 2609.01 / 2609.02 for sub-hadith; sunnah.com cites them as 2609a / 2609b."""
    s = str(n)
    if "." in s:
        whole, frac = s.split(".")
        return whole + chr(ord("a") + int(frac) - 1)
    return s


def build_hadith():
    refs = json.loads((CUR / "hadith_refs.json").read_text())
    out = []
    for col in ("bukhari", "muslim"):
        en, ar = fetch(H.format(f"eng-{col}"), f"h_eng-{col}"), fetch(H.format(f"ara-{col}"), f"h_ara-{col}")
        sections = en["metadata"]["sections"]
        en_by = {h["hadithnumber"]: h for h in en["hadiths"]}
        ar_by = {h["hadithnumber"]: h for h in ar["hadiths"]}
        for n in refs[col]:
            h = en_by[n]
            number = std_number(h["arabicnumber"]) if col == "muslim" else str(h["hadithnumber"])
            book = sections.get(str(h["reference"]["book"]), "")
            out.append({
                "collection": NAMES[col], "number": number, "book": book or "(section name unavailable in source)",
                "arabic": ar_by.get(n, {}).get("text", ""), "text": h["text"].strip(),
                "grade": f"Sahih (included in {NAMES[col]})",
                "source_url": f"https://sunnah.com/{col}:{number}",
                "translation_source": f"{TRANSLATION[col]}; book {h['reference']['book']}, "
                                      f"in-book hadith {h['reference']['hadith']}",
            })
    (ROOT / "data" / "hadith.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"hadith.json: {len(out)} hadith")


def search(term, collection, limit=15):
    d = fetch(H.format(f"eng-{collection}"), f"h_eng-{collection}")
    sec = d["metadata"]["sections"]
    shown = 0
    for h in d["hadiths"]:
        if re.search(term, h["text"], re.I) and len(h["text"]) < 900:
            print(f"{h['hadithnumber']:>5} [{sec.get(str(h['reference']['book']), '')[:25]}] {h['text'][:120]!r}")
            shown += 1
            if shown >= limit:
                break


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--search")
    ap.add_argument("--collection", default="bukhari", choices=["bukhari", "muslim"])
    a = ap.parse_args()
    if a.search:
        search(a.search, a.collection)
    else:
        build_quran()
        build_hadith()
