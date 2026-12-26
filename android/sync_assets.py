"""Generate Android assets. Only opt-in builds read provider keys from the environment."""
import base64, os
from pathlib import Path
from shutil import copytree, copyfile, rmtree
root = Path(__file__).resolve().parents[1]
app = root / 'android'
out = app / 'app/src/main/assets/www'
distribution_key = out.parent / 'dg-update.key'
distribution_key.unlink(missing_ok=True)
if out.exists(): rmtree(out)
copytree(app/'mobile',out)
copyfile(app/'offline/engine.js',out/'engine.js')
(out/'data').mkdir()
# Refuse to publish a bundle with missing, empty or extra pronunciation rows.
import json, re
reader = root / 'data/reader'
book = json.loads((reader/'quran_full.json').read_text(encoding='utf8'))
pronunciation = json.loads((reader/'bn_pronunciation.json').read_text(encoding='utf8'))
expected = {f"{s['n']}:{v[0]}" for s in book['surahs'] for v in s['verses']}
if len(expected) != 6236 or expected != pronunciation.keys():
    raise ValueError('Bangla pronunciations must cover every verse exactly once')
for ref, line in pronunciation.items():
    if not re.search('[ক-হ]', line) or re.search('[A-Za-z\u0600-\u06ff]', line):
        raise ValueError(f'Check Bangla pronunciation for {ref}')
for filename in ('reader/quran_full','reader/bn_pronunciation','quran','hadith','stories/stories','quiz/basics','quiz/vocabulary'):
    copyfile(root/f'data/{filename}.json',out/'data'/f'{Path(filename).name}.json')
for name in ('Adhan.js','Adhan-LICENSE.txt','SOURCES.txt','QuranJSON-LICENSE.txt','bengali_zakaria.json'):
    copyfile(root/'frontend'/name,out/name)
for name in ('engine.js','app.js','online.js','index.html'):
    source=(out/name).read_text(encoding='utf8')
    if any(token in source for token in ['sk-or-v1-','AIza','DG_CFG']):
        raise ValueError(f'Provider configuration in {name}')
# Always overwrite the generated configuration, including on keyless rebuilds.
# This folder is ignored by Git. Every APK recipient can recover bundled keys.
config = {}
if os.getenv("DG_EMBED_KEYS") == "1":
    encoded = os.getenv("DG_UPDATE_KEY", "").strip()
    if encoded:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) != 32:
            raise SystemExit("DG_UPDATE_KEY must be 32 random bytes encoded in base64.")
        distribution_key.write_bytes(raw)
    elif os.getenv("DG_REQUIRE_UPDATES") == "1":
        raise SystemExit("Missing DG_UPDATE_KEY. Run Setup-Updates.ps1 before building.")
    for field, env_name in (("gemini", "GOOGLE_API_KEY"), ("openrouter", "OPENROUTER_API_KEY")):
        value = os.environ.get(env_name, "").strip()
        if not value or any(c.isspace() for c in value):
            raise SystemExit(f"Missing or invalid {env_name}. Check the repository Actions secrets.")
        config[field] = value
(out / "config.js").write_text("window.DG_BUILD_KEYS=" + json.dumps(config) + ";\n", encoding="utf8")
print("Plus Android bundle ready", "with bundled providers" if config else "without provider keys")
