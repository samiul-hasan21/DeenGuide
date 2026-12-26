import json,zipfile,re
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[1]
z=zipfile.ZipFile(sys.argv[1])
prefix=z.namelist()[0].split('/')[0]
assert z.comment==b'b2fd1a6706d475a5aefb1e93a9eae7310333dc90'
data=json.loads(z.read(prefix+'/lib/src/data/full_quran_data.dart').decode().split(' = ',1)[1].rsplit(';',1)[0])
q=json.load(open(root/'data/reader/quran_full.json',encoding='utf-8'))['surahs']
x={f"{s['number']}:{v['numberInSurah']}":v['pronunciation_bn'].strip() for s in data for v in s['ayahs']}
assert len(x)==6236 and [k for k in x if not x[k]]==['26:1','26:227']
names={k:v for k,v in x.items()}
x['40:27'],x['40:28']=x['40:28'],x['40:27']
x['3:112']=x['3:112'].replace('যালিকা বিমা যা-লিকা বিমা','যা-লিকা বিমা').replace('ওয়াকতুলূনাল','ওয়া ইয়াকতুলূনাল')
x['6:162']=x['6:162'].split('।')[0]+'।'
x['6:33']=x['6:33'].replace('ইউকায যি ','ইউকাযযিবূনাকা ')
x['7:1']='আলিফ লাম মীম সাদ।'
x['7:116']='কা-লা আলকূ। ফালাম্মা আলকাও সাহারূ আ‘ইউনান না-সি ওয়াসতারহাবূহুম ওয়া জা-ঊ বিসিহরিন ‘আযীম।'
x['9:87']='রাদূ বিআইঁ ইয়াকূনূ মা‘আল খাওয়া-লিফি ওয়া তুবি‘আ ‘আলা কুলূবিহিম ফাহুম লা ইয়াফকাহূন।'
x['10:63']='আল্লাযীনা আ-মানূ ওয়া কা-নূ ইয়াত্তাকূন।'
x['19:1']='কা-ফ হা- ইয়া- ‘আইন সাদ।'
x['20:47']='ফা’তিয়া-হু ফাকূলা ইন্না রাছূলা রাব্বিকা ফাআরছিল মা‘আনা বানী ইসরা-ঈলা ওয়ালা তু‘আযযিবহুম। কাদ জি’না-কা বিআ-য়াতিম মির রাব্বিকা। ওয়াসসালা-মু ‘আলা মানিত্তাবা‘আল হুদা।'
x['26:1']='ত্বা- সীন মীম।'
assert q[25]['verses'][161][1]==q[25]['verses'][124][1]
x['26:162']=x['26:125']
x['26:227']='ইল্লাল্লাযীনা আ-মানূ ওয়া ‘আমিলুস সা-লিহা-তি ওয়া যাকারুল্লা-হা কাছীরাওঁ ওয়ানতাসারূ মিম বা‘দি মা যুলিমূ। ওয়াসাইয়া‘লামুল্লাযীনা যালামূ আইয়া মুনকালাবিইঁ ইয়ানকালিবূন।'
x['28:85']+='লিম মুবীন।'
x['33:36']=x['33:36'].split('।')[0]+'।'
x['35:8']=x['35:8'].replace('ইয়াশাউ ফালা','ইয়াশা-উ ওয়া ইয়াহদী মাইঁ ইয়াশা-উ ফালা')
x['38:51']='মুত্তাকিঈনা ফীহা ইয়াদ‘ঊনা ফীহা বিফা-কিহাতিন কাছীরাতিওঁ ওয়া শারা-ব।'
x['40:27']=x['40:27'].replace("মূছাইন্নী ‘উযতু","মূসা ইন্নী ‘উযতু")
x['40:29']=x['40:29'].replace('লাকুমুল ইয়াওমা','লাকুমুল মুলকুল ইয়াওমা')
x['42:2']='‘আইন সীন কা-ফ।'
x['43:12']=x['43:12'].replace('মিনাল আন‘আমি','মিনাল ফুলকি ওয়াল আন‘আ-মি')
x['45:26']=x['45:26'].replace('কুল্লিলা-হু ইউহঈকুম ছু ম্মা','কুলিল্লা-হু ইউহয়ীকুম ছুম্মা ইউমীতুকুম ছুম্মা')
x['59:7']=x['59:7'].replace('ওয়াত্তাকুল্লা-হা শাদীদুল','ওয়াত্তাকুল্লা-হা ইন্নাল্লা-হা শাদীদুল')
x['97:5']='সালা-মুন হিয়া হাত্তা মাতলা‘ইল ফাজর।'
for k,t in x.items():
 t=re.sub(r'\(ছিজদাহ-[০-৯]+\)','',t)
 t=re.sub(r'\s+([া-ৌ্।])',r'\1',t)
 x[k]=t.replace('ছু ম্মা','ছুম্মা').strip()
 assert t and re.search('[ক-হ]',t) and not re.search('[A-Za-z\u0600-\u06ff]',t),k
expected=[f"{c['n']}:{r[0]}" for c in q for r in c['verses']]
assert list(x)==expected
print('Updated entries',len([k for k in names if names[k]!=x[k]]))
print('Length cues',[(k,len(t)) for k,t in x.items() if len(t)<5][:32])
(root/'data/reader/bn_pronunciation.json').write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
(root/'android/mobile/legal/al_quran-MIT.txt').write_bytes(z.read(prefix+'/LICENSE'))
