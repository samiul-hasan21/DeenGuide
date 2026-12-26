/* DeenGuide offline engine: does inside the app what api.py does on the PC (Today, Read, Stories, Quiz, Chat). */
(() => {
  const J = {};
  const load = async (n) => J[n] || (J[n] = await (await fetch('data/' + n + '.json')).json());
  const sha = async (s) =>
    [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))]
      .map((b) => b.toString(16).padStart(2, '0'))
      .join('');
  const gcd = (a, b) => (b ? gcd(b, a % b) : a),
    slug = (s) =>
      [...s]
        .map((c) => (/[a-z0-9]/i.test(c) ? c.toLowerCase() : '-'))
        .join('')
        .replace(/^-+|-+$/g, '');
  const R = (a) => a[Math.floor(Math.random() * a.length)],
    shuf = (a) => {
      a = [...a];
      for (let i = a.length - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        [a[i], a[j]] = [a[j], a[i]];
      }
      return a;
    },
    samp = (a, k) => shuf(a).slice(0, k);
  const REC = {
    shaatree: 'Abu_Bakr_Ash-Shaatree_128kbps',
    maher: 'MaherAlMuaiqly128kbps',
    rifai: 'Hani_Rifai_192kbps',
    ayyoub: 'Muhammad_Ayyoub_128kbps',
    yasser: 'Yasser_Ad-Dussary_128kbps',

    alafasy: 'Alafasy_128kbps',
    husary: 'Husary_128kbps',
    abdulbasit: 'Abdul_Basit_Murattal_192kbps',
    minshawy: 'Minshawy_Murattal_128kbps',
    sudais: 'Abdurrahmaan_As-Sudais_192kbps',
    shuraym: 'Saood_ash-Shuraym_128kbps',
  };
  const p3 = (n) => String(n).padStart(3, '0'),
    audio = (r, s, a) => `https://everyayah.com/data/${REC[r] || REC.alafasy}/${p3(s)}${p3(a)}.mp3`;
  const quran = () => load('quran_full'),
    surah = async (n) => (await quran()).surahs[n - 1];
  const hadith = async () => {
    const r = await load('hadith');
    r.forEach((h) => (h.id = `hadith:${slug(h.collection)}:${h.number}`));
    return r;
  };
  async function resolve(ref) {
    const p = ref.split(':');
    if (p[0] == 'quran') {
      const s = await surah(+p[1]),
        v = s.verses[p[2] - 1];
      return {
        title: `Quran ${p[1]}:${p[2]} (Surah ${s.name})`,
        arabic: v[1],
        en: v[2],
        audio: audio('alafasy', +p[1], +p[2]),
        url: '',
        extra: '',
      };
    }
    const h = (await hadith()).find((x) => x.id == ref);
    return (
      h && {
        title: `${h.collection} ${h.number}`,
        arabic: h.arabic || '',
        en: h.text,
        audio: '',
        url: h.source_url || '',
        extra: h.grade || '',
      }
    );
  }
  // ---------------------------------------------------------------- Today (same pick as the server: same date = same ayah/hadith)
  const PROMPTS = [
    'What is one small way you can act on this today?',
    'Which part of this speaks to what you are going through right now?',
    'What are you grateful for after reading this?',
    'Is there someone you could share this reminder with today?',
    'What would change if you remembered this every day this week?',
    'What does this ask of you, and what does it comfort you with?',
    "Is there a worry you can place in Allah's hands after reading this?",
    'How could this guide the way you treat the people around you?',
    'Which word or phrase stays with you most, and why?',
    'What is one habit this encourages you to start or restart?',
    'Think of a moment when this was true in your own life. What happened?',
    'What dua would you make after reflecting on this?',
  ];
  const DN = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'],
    MN = [
      'January',
      'February',
      'March',
      'April',
      'May',
      'June',
      'July',
      'August',
      'September',
      'October',
      'November',
      'December',
    ];
  const stride = (n) => {
    let a = Math.max(1, Math.floor(n * 0.6180339887));
    while (gcd(a, n) != 1) a++;
    return a;
  };
  const pick = async (o, n, kind) => (o * stride(n) + (parseInt((await sha(kind)).slice(0, 8), 16) % n)) % n;
  async function daily(q) {
    const t = new Date(),
      m = /(\d{4})-(\d\d)-(\d\d)/.exec(q.get('day') || '') || [
        0,
        t.getFullYear(),
        t.getMonth() + 1,
        t.getDate(),
      ];
    const y = +m[1],
      mo = +m[2],
      d = +m[3],
      o = Date.UTC(y, mo - 1, d) / 864e5 + 719163,
      iso = `${y}-${String(mo).padStart(2, '0')}-${String(d).padStart(2, '0')}`;
    const Q = await load('quran'),
      H = (await hadith()).filter((h) => h.text.length <= 1200),
      a = Q[await pick(o, Q.length, 'ayah')],
      h = H[await pick(o, H.length, 'hadith')];
    return {
      label: `Today · ${DN[new Date(Date.UTC(y, mo - 1, d)).getUTCDay()]}, ${d} ${MN[mo - 1]} ${y}`,
      prompt: PROMPTS[Number(BigInt('0x' + (await sha('prompt:' + iso))) % 12n)],
      ayah: await resolve(`quran:${a.surah}:${a.ayah}`),
      hadith: await resolve(h.id),
    };
  }
  // ---------------------------------------------------------------- Stories
  async function story(id, r) {
    const st = (await load('stories')).find((x) => x.id == id);
    if (!st) throw new Error('No such story.');
    const passages = [];
    for (const p of st.passages) {
      const m = /^(\d+):(\d+)(?:-(\d+))?$/.exec(p.quran),
        s = +m[1],
        a = +m[2],
        b = +(m[3] || a);
      passages.push({
        title: p.title,
        quran: p.quran,
        verses: (await surah(s)).verses
          .slice(a - 1, b)
          .map((v) => ({ a: v[0], ar: v[1], en: v[2], audio: audio(r, s, v[0]) })),
      });
    }
    return {
      id: st.id,
      group: st.group,
      title: st.title,
      summary: st.summary,
      themes: st.themes || [],
      passages,
      hadith: (await Promise.all(st.hadith.map(resolve))).filter(Boolean),
    };
  }
  // ---------------------------------------------------------------- Quiz (generated from the verified data, as on the server)
  const short = (t, l = 320) => {
    t = t.split(/\s+/).join(' ');
    return t.length <= l ? t : t.slice(0, l).replace(/\s+\S*$/, '') + '…';
  };
  const mk = (cat, kind, prompt, correct, wrong, expl, body = '', arabic = '') => {
    wrong = [...new Set(wrong)].filter((w) => w != correct);
    if (wrong.length < 3 || !correct) return null;
    const ch = shuf([...samp(wrong, 3), correct]);
    return {
      kind,
      category: cat,
      prompt,
      body,
      arabic,
      choices: ch,
      answer: ch.indexOf(correct),
      explanation: expl,
    };
  };
  const rng = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
  async function quiz(category, n) {
    const S = (await quran()).surahs,
      Q = await load('quran'),
      H = await hadith(),
      B = await load('basics'),
      V = await load('vocabulary'),
      BU = H.filter((h) => h.collection == 'Sahih al-Bukhari');
    const NAR = /^Narrated\s+([^:]{2,60}):\s*([\s\S]*)$/,
      DIR = /^(The Prophet|Allah.s (Messenger|Apostle)|I (heard|saw)\b)/,
      PRE = /^Narrated\s+[^:]{2,60}:\s*/,
      OTHER = ['Sunan Abi Dawud', 'Jami` at-Tirmidhi', "Sunan an-Nasa'i", 'Sunan Ibn Majah', 'Muwatta Malik'];
    const nar = BU.map((h) => {
      const m = NAR.exec(h.text);
      return m && DIR.test(m[2].trim())
        ? { h, who: m[1].replace(/`/g, '').replace(/’/g, "'").split(/\s+/).join(' '), body: m[2].trim() }
        : null;
    }).filter(Boolean);
    const books = BU.filter((h) => h.book && !h.book.startsWith('('));
    const G = {
      quran: [
        [
          () => {
            const v = R(Q),
              s = S[v.surah - 1];
            return mk(
              'quran',
              'surah_of_verse',
              'Which surah is this verse from?',
              s.name,
              samp(
                S.filter((x) => x.name != s.name).map((x) => x.name),
                8,
              ),
              `This is Quran ${v.surah}:${v.ayah}, from Surah ${s.name} (${s.meaning}).`,
              short(v.translation),
              v.arabic,
            );
          },
          4,
        ],
        [
          () => {
            const s = R(S);
            return mk(
              'quran',
              'surah_meaning',
              `What does the name of Surah ${s.name} mean?`,
              s.meaning,
              samp(
                S.filter((x) => x.meaning.toLowerCase() != s.meaning.toLowerCase()).map((x) => x.meaning),
                8,
              ),
              `Surah ${s.name} is Surah ${s.n}, and its name means “${s.meaning}”.`,
            );
          },
          2,
        ],
        [
          () => {
            const s = R(S),
              n = s.verses.length;
            return mk(
              'quran',
              'verse_count',
              `How many verses does Surah ${s.name} have?`,
              String(n),
              rng(Math.max(1, n - 4), n + 6)
                .filter((x) => x != n)
                .map(String),
              `Surah ${s.name} has ${n} verses.`,
            );
          },
          2,
        ],
        [
          () => {
            const s = R(S);
            if (Math.random() < 0.5)
              return mk(
                'quran',
                'surah_number',
                `Which surah is number ${s.n} in the Quran?`,
                s.name,
                samp(
                  S.filter((x) => x.n != s.n).map((x) => x.name),
                  8,
                ),
                `Surah ${s.n} is ${s.name} (${s.meaning}).`,
              );
            return mk(
              'quran',
              'surah_number',
              `What is the number of Surah ${s.name} in the Quran?`,
              String(s.n),
              rng(Math.max(1, s.n - 6), Math.min(114, s.n + 6) + 1)
                .filter((x) => x != s.n)
                .map(String),
              `Surah ${s.name} is number ${s.n}.`,
            );
          },
          2,
        ],
      ],
      hadith: [
        [
          () => {
            if (new Set(nar.map((x) => x.who)).size < 4) return null;
            const p = R(nar);
            return mk(
              'hadith',
              'narrator',
              'Who narrated this hadith (as reported in Sahih al-Bukhari)?',
              p.who,
              nar.filter((x) => x.who != p.who).map((x) => x.who),
              `Sahih al-Bukhari ${p.h.number}: narrated by ${p.who}.`,
              short(p.body),
            );
          },
          3,
        ],
        [
          () => {
            const h = R(H);
            return mk(
              'hadith',
              'source',
              'Which collection contains this hadith?',
              h.collection,
              [h.collection == 'Sahih al-Bukhari' ? 'Sahih Muslim' : 'Sahih al-Bukhari', ...samp(OTHER, 3)],
              `This is ${h.collection}, hadith ${h.number}.`,
              short(h.text.replace(PRE, '')),
            );
          },
          3,
        ],
        [
          () => {
            if (new Set(books.map((h) => h.book)).size < 4) return null;
            const h = R(books);
            return mk(
              'hadith',
              'book',
              'In which book of Sahih al-Bukhari does this hadith appear?',
              h.book,
              books.filter((x) => x.book != h.book).map((x) => x.book),
              `Sahih al-Bukhari ${h.number} appears in the book “${h.book}”.`,
              short(h.text.replace(PRE, '')),
            );
          },
          1,
        ],
      ],
      basics: [
        [
          () => {
            const b = R(B);
            return mk('basics', 'basic', b.q, b.correct, b.wrong, b.explain);
          },
          4,
        ],
        [
          () => {
            const v = R(V),
              o = V.filter((x) => x.term != v.term);
            return Math.random() < 0.5
              ? mk(
                  'basics',
                  'vocab',
                  `What does “${v.term}” mean?`,
                  v.meaning,
                  samp(o, 8).map((x) => x.meaning),
                  `${v.term}: ${v.meaning}.`,
                )
              : mk(
                  'basics',
                  'vocab',
                  `Which term means “${v.meaning}”?`,
                  v.term,
                  samp(o, 8).map((x) => x.term),
                  `${v.term}: ${v.meaning}.`,
                );
          },
          3,
        ],
      ],
    };
    const cats = G[category] ? [category] : shuf(Object.keys(G)),
      out = [],
      seen = new Set();
    for (let t = 0; out.length < n && t < n * 40; t++) {
      const l = G[cats[out.length % cats.length]],
        w = l.reduce((a, x) => a + x[1], 0);
      let r = Math.random() * w,
        f = l[0][0];
      for (const x of l) {
        if ((r -= x[1]) < 0) {
          f = x[0];
          break;
        }
      }
      const q = f();
      if (!q) continue;
      const k = JSON.stringify([q.prompt, q.body, q.choices[q.answer]]);
      if (seen.has(k)) continue;
      seen.add(k);
      out.push(q);
    }
    return out;
  }
  // ---------------------------------------------------------------- Chat: search the verified data, display original evidence only
  const CRISIS =
    "I'm really sorry you're in this much pain. You deserve immediate, real-person support: please contact your local emergency number or a crisis line right now, or reach out to someone you trust and ask them to stay with you. If you'd like, I can also share verses and hadith about hope and mercy once you're safe, but your safety comes first.";
  const NOEV =
    "I couldn't find reliable supporting evidence for this in my verified collection, so I won't guess or invent a reference. You could rephrase the question, or ask a qualified scholar.";
  const ABOUT =
    "I'm DeenGuide, a study assistant for the Quran and Sunnah. I can find verses and hadith from my verified collection on a topic, help when you describe how you're feeling, and show the original passages. Try: “What does the Quran say about patience?” I don't give fatwas, so for rulings please ask a qualified scholar.";
  const CRISIS_BN =
    'আপনি এত কষ্টে আছেন জেনে আমি সত্যিই দুঃখিত। এখনই সরাসরি কারও সাহায্য পাওয়া আপনার প্রয়োজন: অনুগ্রহ করে আপনার দেশের জরুরি নম্বরে বা কোনো হেল্পলাইনে এখনই যোগাযোগ করুন, অথবা বিশ্বস্ত কাউকে বলুন যেন তিনি আপনার পাশে থাকেন। আপনার নিরাপত্তাই সবার আগে।';
  const NOEV_BN =
    'আমার যাচাইকৃত সংগ্রহে এ বিষয়ে নির্ভরযোগ্য প্রমাণ খুঁজে পাইনি, তাই আন্দাজে কিছু বলব না বা কোনো সূত্র বানাব না। প্রশ্নটি অন্যভাবে করে দেখতে পারেন, অথবা একজন যোগ্য আলেমকে জিজ্ঞাসা করতে পারেন।';
  const ABOUT_BN =
    'আমি DeenGuide, কুরআন ও সুন্নাহ অধ্যয়নের একটি সহায়ক। আমি আমার যাচাইকৃত সংগ্রহ থেকে বিষয়ভিত্তিক আয়াত ও হাদীস খুঁজে দিই এবং মূল সূত্র দেখাই। আমি ফতোয়া দিই না; মাসআলার জন্য যোগ্য আলেমকে জিজ্ঞাসা করুন।';
  const SCHOLAR_BN =
    'এটি কোনো ফতোয়া বা শরয়ী রায় নয়। আপনার নির্দিষ্ট পরিস্থিতির সিদ্ধান্তের জন্য অনুগ্রহ করে একজন যোগ্য আলেমের পরামর্শ নিন।';
  const SCHOLAR =
    'This is not a fatwa or religious ruling. For a ruling on your specific situation, please consult a qualified scholar.';
  const SMALL = [
    [
      /^(আস\u09CD?সালামু|সালাম)/,
      'ওয়ালাইকুমুস সালাম ওয়া রাহমাতুল্লাহ! 😊 আমি আপনাকে কীভাবে সাহায্য করতে পারি? কুরআন বা সুন্নাহর কোনো বিষয়ে জিজ্ঞাসা করুন, অথবা আপনার মনের কথা বলুন।',
    ],
    [
      /^(assalam|as-salam|salam)/i,
      "Wa alaikum assalam wa rahmatullah! 😊 How can I help you today? You can ask about a topic in the Quran or Sunnah, or tell me how you're feeling.",
    ],
    [
      /^(hi|hello|hey)\b/i,
      "Hello! 😊 I'm DeenGuide. Ask me about a topic in the Quran or Sunnah, or tell me what's on your mind, and I'll look for relevant verses and hadith.",
    ],
    [/^(thanks|thank you|jazak)/i, "You're most welcome! 😊 Feel free to ask another question anytime."],
  ];
  const RULING = [
      /হালাল/,
      /হারাম/,
      /ফতোয়া|ফতওয়া/,
      /জায়েজ|জায়েয/,
      /\bfatwa\b/,
      /\bhalal\b/,
      /\bharam\b/,
      /\bpermissible\b/,
      /\bis it (allowed|a sin)\b/,
      /\bruling\b/,
      /\bjaiz\b/,
    ],
    CRISIS_RE = [
      /আত্মহত্যা/,
      /মরে যেতে চাই/,
      /বাঁচতে চাই না/,
      /নিজেকে শেষ করে/,
      /\bsuicid/,
      /\bkill myself\b/,
      /\bend my life\b/,
      /\bwant to die\b/,
      /\bself[- ]harm\b/,
    ];
  // IDs point into the bundled texts. Never generate a quotation or citation.
  const SUPPORT = [
    [
      /\b(anxi\w*|worr\w*|panic\w*|overthink\w*|nervous|uneasy)\b|উদ্বিগ্ন|উদ্বেগ|দুশ্চিন্তা|অস্থির|চিন্তা হচ্ছে|টেনশন/,
      ['13:28', 'hadith:sahih-al-bukhari:6369', '2:186'],
    ],
    [
      /\b(overwhelm\w*|stress\w*|burn[ -]?out|burnt out|exhaust\w*|too much|under pressure)\b|মানসিক চাপ|চাপে আছি|ক্লান্ত|সামলাতে পারছি না/,
      ['94:5', '94:6', '2:286'],
    ],
    [
      /\b(grie\w*|mourning|bereav\w*|passed away|lost a loved one)\b|শোক|মারা গেছ/,
      ['2:156', '12:86', 'hadith:sahih-muslim:918b'],
    ],
    [
      /\b(sad\w*|heartbr\w*|depress\w*|unhappy|crying|upset|sorrow\w*)\b|মন খারাপ|দুঃখ|বিষণ্ণ|কষ্ট পাচ্ছি/,
      ['12:86', 'hadith:sahih-al-bukhari:5641', '94:5'],
    ],
    [/\b(lonely|loneliness|alone|isolated|abandoned)\b|একাকী|একাকিত্ব|একা লাগ|নিঃসঙ্গ/, ['2:186', '2:152']],
    [/\b(guilt\w*|ashamed|regret\w*|sinned|repent\w*)\b|অপরাধবোধ|অনুতপ্ত|তওবা/, ['39:53', '3:135']],
    [/\b(hopeless\w*|despair\w*|lost hope|giving up|no hope)\b|হতাশ|নিরাশ/, ['12:87', '39:53']],
    [/\b(angry|anger|furious|rage)\b|রাগ|ক্রোধ/, ['3:134', 'hadith:sahih-al-bukhari:6116']],
    [/\b(fear\w*|scared|afraid|frightened)\b|ভয়|ভয়|আতঙ্ক/, ['20:46', '3:173']],
    [/\b(grateful|gratitude|thankful)\b|কৃতজ্ঞ|শুকরিয়া/, ['14:7', '2:152']],
    [/\b(sick|illness|disease|unwell)\b|অসুস্থ|রোগে/, ['26:80', '21:83']],
    [/\b(betrayed|wronged|hurt me)\b|বিশ্বাসঘাতক|অবিচার/, ['42:43', '3:134']],
  ];
  const TOPICS = [
    [/ধৈর্য|\bsabr\b/, 'patience'],
    [/নামাজ|নামায|সালাত|\bsalah\b/, 'prayer'],
    [/ক্ষমা/, 'forgiveness'],
    [/রিজিক|রিযিক/, 'provision'],
    [/দোয়া|দোয়া|\bdua\b/, 'supplication'],
    [/রোজা|সিয়াম/, 'fasting'],
    [/মা-বাবা|বাবা-মা|পিতা-মাতা/, 'parents'],
    [/দান|যাকাত/, 'charity'],
    [/তাওয়াক্কুল|ভরসা/, 'rely trust'],
    [/দয়া|রহমত/, 'mercy'],
    [/হেদায়েত/, 'guidance'],
  ];
  const STOP = new Set(
    'the and for are was were with that this what does how you your about say tell quran hadith islam allah from have not but can his her him they them their there which when who why would could should into than then also any all some give show find please feeling feel today need want know verse verses surah ayah ayat says said prophet really very something hadiths explain meaning'.split(
      ' ',
    ),
  );
  function tokens(text) {
    return (text.toLowerCase().match(/[a-z]+/g) || [])
      .filter((w) => w.length > 2 && !STOP.has(w))
      .map((w) =>
        w
          .replace(/^patient(s)?$/, 'patience')
          .replace(/^prayers$/, 'prayer')
          .slice(0, 7),
      );
  }
  let cachedIndex;
  async function buildIndex() {
    const [book, reports] = await Promise.all([quran(), hadith()]);
    const docs = [],
      byId = new Map(),
      postings = new Map();
    let total = 0;
    function add(doc, keywords) {
      const words = tokens(keywords);
      doc.length = words.length;
      total += words.length;
      docs.push(doc);
      byId.set(doc.id, doc);
      for (const word of words) {
        if (!postings.has(word)) postings.set(word, new Map());
        const list = postings.get(word);
        list.set(doc, (list.get(doc) || 0) + 1);
      }
    }
    for (const chapter of book.surahs) {
      for (const [a, arabic, text] of chapter.verses) {
        const ref = chapter.n + ':' + a;
        add(
          {
            id: 'quran:' + ref,
            citation: 'Quran ' + ref + ' (' + chapter.name + ')',
            arabic,
            text,
            extra: 'Translation: ' + book.credits.translation,
          },
          text + ' ' + chapter.name,
        );
      }
    }
    for (const h of reports) {
      add(
        {
          id: h.id,
          citation: h.collection + ' ' + h.number,
          arabic: h.arabic || '',
          text: h.text,
          extra: h.grade ? 'Grade: ' + h.grade : '',
        },
        h.text + ' ' + (h.book || ''),
      );
    }
    return { byId, postings, N: docs.length, avg: total / docs.length };
  }
  async function index() {
    if (!cachedIndex)
      cachedIndex = buildIndex().catch((e) => {
        cachedIndex = null;
        throw e;
      });
    return cachedIndex;
  }
  function directRefs(q) {
    const digits = q
      .replace(/[০-৯]/g, (c) => String(c.charCodeAt(0) - 0x9e6))
      .replace(/[٠-٩]/g, (c) => String(c.charCodeAt(0) - 0x660));
    return Array.from(
      digits.matchAll(/\b(\d{1,3})\s*:\s*(\d{1,3})\b/g),
      (m) => Number(m[1]) + ':' + Number(m[2]),
    );
  }
  async function search(queries, pins, kind, limit = 6) {
    const { byId, postings, N, avg } = await index();
    const results = new Set();
    const allowed = (d) =>
      kind === 'hadith' ? d.id.startsWith('hadith:') : kind === 'quran' ? d.id.startsWith('quran:') : true;
    for (const id of pins) {
      const doc = byId.get(id.includes('hadith:') ? id : 'quran:' + id);
      if (doc && allowed(doc)) results.add(doc);
    }
    const scores = new Map(),
      seen = new Set();
    for (const [i, query] of queries.entries()) {
      for (const word of tokens(query)) {
        const list = postings.get(word);
        if (!list || seen.has(word)) continue;
        seen.add(word);
        const weight = (i === 0 ? 2 : 1) * Math.log(1 + (N - list.size + 0.5) / (list.size + 0.5));
        for (const [doc, tf] of list) {
          if (allowed(doc))
            scores.set(
              doc,
              (scores.get(doc) || 0) + (weight * tf * 2.5) / (tf + 1.5 * (0.25 + (0.75 * doc.length) / avg)),
            );
        }
      }
    }
    for (const [doc] of [...scores].sort((a, b) => b[1] - a[1])) {
      if (results.size >= limit) break;
      results.add(doc);
    }
    return [...results].slice(0, limit);
  }

  function evidenceText(docs) {
    return docs
      .map((d) =>
        ['**' + d.citation + '**', d.arabic && '> ' + d.arabic, '> ' + d.text, d.extra && '*' + d.extra + '*']
          .filter(Boolean)
          .join('\n'),
      )
      .join('\n\n');
  }
  const TH = Object.create(null);
  async function chat(b, onProgress = () => {}) {
    const q = String(b.question || '').trim(),
      low = q.toLowerCase().normalize('NFC');
    const bn = b.lang === 'bn' || /[\u0980-\u09FF]/.test(q);
    const hist = b.private ? [] : TH[b.thread_id] || (TH[b.thread_id] = []);
    function done(text) {
      if (!b.private) {
        hist.push({ q, a: text.slice(0, 300) });
        if (hist.length > 3) hist.shift();
      }
      return { text, suggestions: [], confidence: null };
    }
    if (
      CRISIS_RE.some((r) => r.test(low)) ||
      /\b(hurt myself|take my own life|don't want to live)\b|নিজেকে আঘাত|বেঁচে থাকতে চাই না/.test(low)
    )
      return done(bn ? CRISIS_BN + '\n\n' + CRISIS : CRISIS);
    let ruling = RULING.some((r) => r.test(low));
    const scholar = () => (ruling ? '\n\n' + (bn ? SCHOLAR_BN : SCHOLAR) : '');
    const refs = directRefs(q);
    const emotions = SUPPORT.filter(([pattern]) => pattern.test(low)).slice(0, 2);
    const topics = TOPICS.filter(([pattern]) => pattern.test(low)).map(([, words]) => words);
    const asksHadith = /\bhadiths?\b|হাদিস|হাদীস/.test(low);
    const asksQuran = /\b(qur['’]?an|ayah|verse|surah)\b|কুরআন|আয়াত/.test(low);
    const kind = refs.length ? 'quran' : asksHadith !== asksQuran ? (asksHadith ? 'hadith' : 'quran') : 'all';
    const pins = refs.length ? refs : emotions.flatMap(([, ids]) => ids);
    if (!ruling && !pins.length && !topics.length && q.length < 40) {
      const small = SMALL.find(([r]) => r.test(q));
      if (small && q.split(/\s+/).length <= 2) return done(small[1]);
    }
    const noEvidence = () => done((bn ? NOEV_BN : NOEV) + scholar());
    let queries = [q, ...topics],
      evidence = [];
    const heading = bn ? 'প্রাসঙ্গিক সূত্র' : 'Related sources';
    const intro =
      emotions.length && !ruling && !refs.length
        ? (bn
            ? 'মনের কথা জানানোর জন্য ধন্যবাদ। এই সূত্রগুলো পড়ে দেখতে পারেন।'
            : 'Thank you for sharing how you feel. These passages may help.') + '\n\n'
        : '';
    function localAnswer(note) {
      const shown = evidence.slice(0, 3);
      const trace = b.transparency
        ? '\n\n' +
          (bn ? 'অ্যাপের ভেতরে অনুসন্ধান করা হয়েছে।' : 'Searched the Quran and hadith stored on this device.')
        : '';
      return intro + note + '\n\n### ' + heading + '\n' + evidenceText(shown) + scholar() + trace;
    }
    const offline = () =>
      evidence.length
        ? done(localAnswer(bn ? 'সংরক্ষিত সূত্রগুলো দেখুন।' : 'From your offline collection'))
        : done(
            (bn
              ? 'এখন ব্যাখ্যা পাওয়া যাচ্ছে না এবং সংরক্ষিত সূত্রে মিল পাইনি। ইংরেজি শব্দ বা সূরা ও আয়াত নম্বর (যেমন ১৩:২৮) লিখে দেখুন।'
              : 'I couldn’t get an explanation or find a local match. Try a keyword or a reference such as 13:28.') +
              scholar(),
          );
    try {
      evidence = await search(refs.length ? [] : queries, pins, kind);
      if (refs.length) {
        if (evidence.length !== new Set(refs).size) return noEvidence();
        if (!ruling && !/\b(explain|why|meaning|reflect|interpret|context)\b|ব্যাখ্যা|অর্থ/.test(low))
          return done(evidenceText(evidence));
      }
      return offline();
    } catch {
      if (evidence.length) return offline();
      return done(
        (bn
          ? 'সূত্রগুলো লোড করা যাচ্ছে না। অ্যাপটি আবার খুলে চেষ্টা করুন।'
          : 'I couldn’t open the saved sources. Reopen DeenGuide and try again.') + scholar(),
      );
    }
  }
  // ---------------------------------------------------------------- router (same URLs as api.py)
  window.Library = { load, audio, quran, hadith, resolve, index, directRefs };
  window.DG_LOCAL = async (url, o) => {
    const u = new URL(url, 'http://x'),
      p = u.pathname,
      q = u.searchParams,
      rc = q.get('reciter') || 'alafasy';
    let m;
    if (p == '/api/daily') return daily(q);
    if (p == '/api/surahs')
      return (await quran()).surahs.map((s) => ({ n: s.n, name: s.name, meaning: s.meaning }));
    if ((m = p.match(/^\/api\/surah\/(\d+)$/))) {
      const n = +m[1];
      if (n < 1 || n > 114) throw new Error('No such surah.');
      const s = await surah(n);
      return {
        n,
        basmala: n == 1 || n == 9 ? '' : (await quran()).basmala,
        verses: s.verses.map((v) => ({ a: v[0], ar: v[1], en: v[2], audio: audio(rc, n, v[0]) })),
      };
    }
    if (p == '/api/stories')
      return (await load('stories')).map(({ id, group, title, summary, themes }) => ({
        id,
        group,
        title,
        summary,
        themes: themes || [],
      }));
    if ((m = p.match(/^\/api\/story\/(.+)$/))) return story(decodeURIComponent(m[1]), rc);
    if (p == '/api/quiz')
      return quiz(q.get('category') || 'mixed', Math.min(Math.max(+q.get('n') || 10, 1), 15));
    if (p == '/api/chat') return chat(JSON.parse(o.body), o.onProgress);
    if (p == '/api/forget') {
      for (const k in TH) delete TH[k];
      return { ok: true };
    }
    throw new Error('Not found');
  };
})();
