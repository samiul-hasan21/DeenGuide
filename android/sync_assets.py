"""Build the free Android bundle. Never load .env or network credentials."""
from pathlib import Path
from shutil import copytree, copyfile, rmtree
root = Path(__file__).resolve().parents[1]
app = root / 'android'
out = app / 'app/src/main/assets/www'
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
print('Plus Android bundle ready',out)
