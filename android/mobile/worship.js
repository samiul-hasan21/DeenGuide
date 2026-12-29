'use strict';

(() => {
  const number = value => bangla() ? digits(value) : String(value);
  const juzName = n => ui('Juz') + ' ' + number(n);
  const tick = (action, checked, label, partial = false) =>
    `<button class="wCheck" data-act="${action}" aria-label="${esc(label)}"
        role="checkbox" aria-checked="${partial ? 'mixed' : checked}">
      <span class="tick ${checked || partial ? 'on' : ''}">${partial ? ic('minus') : checked ? ic('check') : ''}</span>
    </button>`;

  // Keep the original flat playlist order. Only the presentation groups by surah.
  function grouped(refs) {
    const result = new Map();
    for (const ref of refs) {
      const [surah] = split(ref);
      if (!result.has(surah)) result.set(surah, []);
      result.get(surah).push(ref);
    }
    return result;
  }
  function rangeLabel(refs) {
    const [surah] = split(refs[0]);
    const verses = refs.map(ref => split(ref)[1]);
    const parts = [];
    for (let i = 0; i < verses.length; i++) {
      const first = verses[i];
      while (verses[i + 1] === verses[i] + 1) i++;
      parts.push(first === verses[i] ? first : first + '–' + verses[i]);
    }
    return number(surah + ':' + parts.join(', '));
  }

  const expanded = new Set();
  for (const [key, [title, refs]] of Object.entries(routines)) {
    const groups = grouped(refs);
    views[key] = () => {
      const marked = new Set(marks(key));
      const rows = [...groups].map(([surah, selection]) => {
        const id = key + '-' + surah;
        const open = expanded.has(id);
        const name = surahName(surah);
        const single = selection.length === 1;
        const done = selection.filter(ref => marked.has(ref)).length;
        const summary = rangeLabel(selection);
        const action = single ? 'read ' + selection[0] : 'expandPassage ' + surah;
        const playButton = icon('playPassage ' + surah, 'circle-play', ui('Listen to this selection') + ' · ' + name);
        const label = ui(done === selection.length ? 'Clear marks' : 'Mark all') + ' · ' + name;
        const verses = !single && open ? selection.map(ref => {
          const text = ref === '2:255' ? ui('Ayatul Kursi') : ui('Verse') + ' ' + number(split(ref)[1]);
          return `<div class="passageVerse">
            ${tick('tick ' + ref, marked.has(ref), ui('Mark') + ' ' + number(ref))}
            ${b('read ' + ref, text + ic('arrow-right'), 'grow')}
            ${icon('play ' + ref, 'play', ui('Listen') + ' ' + number(ref))}
          </div>`;
        }).join('') : '';
        return `<section class="passageGroup">
          <div class="passageHead">
            ${tick('tickPassage ' + surah, done === selection.length, label, done > 0 && done < selection.length)}
            <button class="grow" data-act="${action}" ${single ? '' : 'aria-expanded="' + open + '"'}>
              <b>${name} ${ic(single ? 'arrow-right' : 'chevron-right')}</b>
              <small>${summary}</small>
            </button>
            ${playButton}
          </div>
          ${verses}
        </section>`;
      }).join('');
      return `<header class="arttop">
          ${icon('back','arrow-left','Back')}
          <div><h1>${title}</h1><span class="passageCount">${marked.size} of ${refs.length} completed</span>
          <span class="track"><i style="width:${100 * marked.size / refs.length}%"></i></span></div>
        </header>
        <div class="passages">${rows}</div>
        <div class="stack">
          ${key === 'sleep' ? row('timer','timer','Sleep timer',timerText()) : ''}
          ${btn('playlist ' + key,'Play all','play')}
          ${key === 'adhkar' ? btn('go evening','Evening adhkar','moon','ghost') : ''}
        </div>
        <p class="notice">Selected verses only. Tap a surah to see its verses.</p>`;
    };
  }
  const selected = surah => grouped(routines[screen][1]).get(+surah);
  act.expandPassage = surah => {
    const id = screen + '-' + surah;
    if (expanded.has(id)) expanded.delete(id);
    else expanded.add(id);
    refresh();
  };
  act.playPassage = surah => play(selected(surah));
  function toggleMarks(refs) {
    const done = new Set(marks(screen));
    const clear = refs.every(ref => done.has(ref));
    for (const ref of refs) clear ? done.delete(ref) : done.add(ref);
    setDay('mark' + screen, [...done]);
    refresh();
  }
  act.tick = ref => toggleMarks([ref]);
  act.tickPassage = surah => toggleMarks(selected(surah));

  // Use the Juz assignments from the installed Quran, not estimated verse counts.
  let portions;
  function buildPortions() {
    if (portions) return portions;
    portions = [];
    for (const surah of Q) {
      for (const [v, , , juz] of surah.verses) {
        const ref = surah.n + ':' + v;
        if (!portions[juz - 1]) portions[juz - 1] = {juz, first:ref};
        portions[juz - 1].last = ref;
      }
    }
    return portions;
  }
  const dayNumber = date => Date.UTC(date.getFullYear(),date.getMonth(),date.getDate()) / 86400000;
  const dayText = days => bangla() ? digits(days) + ' দিন' : days + ' days';
  const paceText = pace => bangla() ? 'প্রতিদিন ' + digits(pace) + ' পারা' : pace + ' Juz per day';
  const paces = [30, 15, 10];
  let duration = 30;
  const planKey = 'khatamPlan';
  const hero = content => '<section class="banner khatamHero">' + content + '</section>';
  const summary = (done,total) => bangla()
    ? digits(total) + ' পারার মধ্যে ' + digits(done) + ' সম্পন্ন'
    : done + ' of ' + total + ' Juz complete';
  function setup() {
    return hero('<div class="cap">Khatam</div><h2>Read the whole Quran</h2>') +
      '<h2>Choose your pace</h2><div class="list">' +
      paces.map(days => `<button data-act="pace ${days}" class="row" aria-pressed="${days === duration}">
        ${ic(days === duration ? 'circle-check' : 'calendar-days')}
        <b class="grow">${dayText(days)}</b><span class="sub">${paceText(30 / days)}</span>
      </button>`).join('') + '</div><p class="sub">Your plan stays on this device. Missed portions carry forward.</p>' +
      btn('startKhatam','Start today','arrow-right');
  }
  views.khatam = () => {
    const plan = get(planKey, null);
    const header = titlebar('Khatam planner');
    if (!plan) return header + setup();
    const items = buildPortions();
    const checked = new Set(plan.done);
    const next = items.find(item => !checked.has(item.juz));
    const dayIndex = Math.max(1,dayNumber(prayerDay()) - plan.start + 1);
    const dueThrough = Math.min(items.length,dayIndex * items.length / plan.days);
    const due = items.filter(item => item.juz <= dueThrough && !checked.has(item.juz));
    const target = due.length ? due.map(item => item.juz).join(', ') : '';
    const status = !next ? ui('All 30 Juz complete') : due.length
      ? ui('Juz') + ' ' + number(target)
      : ui('Today’s goal reached');
    const reading = next ? btn('resumeJuz ' + next.juz,ui(due.length ? 'Continue today' : 'Read next') +
      ' · ' + juzName(next.juz),'book-open') : '';
    const schedule = items.map(({juz, first, last}) => {
      const label = juzName(juz);
      return `<div class="row ${next?.juz === juz ? 'nextJuz' : ''}">
        ${tick('finishJuz ' + juz,checked.has(juz),label)}
        ${b('readJuz ' + juz, '<b>' + label + '</b><small>' + number(first + ' – ' + last) + '</small>', 'grow')}
        ${ic('chevron-right')}
      </div>`;
    }).join('');
    return header + hero(`<div class="cap">${dayText(plan.days)} · ${paceText(30 / plan.days)}</div>
      <h2>${summary(checked.size,items.length)}</h2>
      <span class="track"><i style="width:${100 * checked.size / items.length}%"></i></span>`) +
      `<div class="between"><h2>Daily target</h2>${b('resetPlan',ui('Reset plan'),'link')}</div>
      <p class="khatamTarget">${status}</p>${reading}
      <h2>Reading checklist</h2><p class="sub">Tap a Juz to read it. Tick the circle when you finish.</p>
      <div class="list juzChecklist">${schedule}</div>`;
  };
  act.pace = days => {
    if (paces.includes(+days)) duration = +days;
    refresh();
  };
  act.startKhatam = () => {
    put(planKey,{start:dayNumber(prayerDay()),days:duration,done:[]});
    refresh();
  };
  act.readJuz = n => read(buildPortions()[+n - 1].first);
  act.resumeJuz = n => {
    if (Q[lr.s - 1]?.verses[lr.a - 1]?.[3] === +n) read(lr.s + ':' + lr.a);
    else act.readJuz(n);
  };
  act.finishJuz = n => {
    const plan = get(planKey,null);
    const done = new Set(plan.done);
    if (done.has(+n)) done.delete(+n);
    else done.add(+n);
    put(planKey,{...plan,done:[...done]});
    refresh();
  };
  act.resetPlan = () => modal('Reset this plan?',
    '<p>Only the Khatam checklist will be cleared. Your reading history and bookmarks will stay.</p>' +
    '<div class="stack">' + btn('clearPlan','Reset plan') + btn('close','Cancel',null,'ghost') + '</div>');
  act.clearPlan = () => {
    put(planKey,null);
    change('khatam');
  };
})();
