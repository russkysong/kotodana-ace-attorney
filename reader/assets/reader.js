(() => {
  const byId = (id) => document.getElementById(id);
  const root = document.documentElement;
  const page = document.body.dataset;
  const header = document.querySelector('.reader-header');
  const readingArea = byId('reading-area');
  const element = (tag, className, text = '') => {
    const made = document.createElement(tag);
    made.className = className;
    made.textContent = text;
    return made;
  };

  /* Storage. Without it, words last as long as the page is open. */
  const KEYS = {
    theme: 'ace-attorney.theme',
    scale: 'ace-attorney.scale',
    furigana: 'ace-attorney.furigana',
    known: 'ace-attorney.known-words',
    notebook: `ace-attorney.notebook.${page.game}`,
    position: `ace-attorney.position.${page.file}`
  };
  const unsaved = {};
  const load = (key, fallback) => {
    try {
      return JSON.parse(localStorage.getItem(key)) ?? fallback;
    } catch (error) {
      return unsaved[key] ?? fallback;
    }
  };
  const save = (key, value) => {
    unsaved[key] = value;
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {
      byId('storage-warning').hidden = false;
    }
  };

  /* The contents list around this page */
  const inLibrary = window.parent !== window;
  if (inLibrary) window.parent.postMessage({ scene: page.file }, '*');
  document.querySelector('.toc-link').addEventListener('click', (event) => {
    if (!inLibrary) return;
    event.preventDefault();
    window.parent.postMessage({ contents: true }, '*');
  });

  /* Words */
  const WORD_TYPES = {
    N: ['Noun', '명사', '수사'],
    Pron: ['Pronoun', '대명사'],
    Name: ['Name', '고유명사', '인명'],
    V: ['Verb', '동사', '보조동사', 'サ변동사'],
    Adj: ['Adjective', '형용사'],
    'Na-adj': ['Na-adjective', '형용동사'],
    Adv: ['Adverb', '부사'],
    Adn: ['Adnominal', '연체사', '관형사'],
    Conj: ['Conjunction', '접속사'],
    Interj: ['Interjection', '감탄사'],
    Part: ['Particle', '조사'],
    Pref: ['Prefix', '접두사', '接頭辞'],
    Suf: ['Suffix', '접미사', '接尾辞'],
    Counter: ['Counter', '조수사'],
    Phrase: ['Phrase', '표현', '문형']
  };
  const WORDS = '.study-word, .reference-word';
  const card = byId('glossary-card');
  let activeWord = null;
  let lastPointerType = 'mouse';
  document.addEventListener('pointerdown', (event) => { lastPointerType = event.pointerType || 'mouse'; }, true);

  const showWordTypes = (word) => {
    const parts = word.dataset.category === 'name' ? ['고유명사'] : word.dataset.pos.split(/[·,\s]+/);
    const labels = Object.keys(WORD_TYPES).filter((label) => WORD_TYPES[label].slice(1).some((name) => parts.includes(name)));
    byId('glossary-pos').textContent = labels.join(', ');
    byId('glossary-pos').title = labels.map((label) => WORD_TYPES[label][0]).join(', ');
  };
  const showNote = (id, text) => {
    byId(id).textContent = text;
    byId(id).hidden = !text;
  };
  const placeCard = (word) => {
    const at = word.getBoundingClientRect();
    const size = card.getBoundingClientRect();
    const left = Math.min(window.innerWidth - size.width - 16, Math.max(16, at.left + at.width / 2 - size.width / 2));
    const below = at.bottom + 12;
    const top = below + size.height < window.innerHeight ? below : Math.max(16, at.top - size.height - 12);
    card.style.left = `${left}px`;
    card.style.top = `${top}px`;
    if (window.matchMedia('(max-width: 700px)').matches) {
      const covered = below - card.getBoundingClientRect().top;
      if (covered > 0) window.scrollBy({ top: covered, behavior: 'smooth' });
    }
  };
  const showReading = (word) => {
    if (!word.classList.contains('is-known')) word.classList.add('is-reading-visible');
  };
  const hideReading = (word) => {
    const hovered = lastPointerType === 'mouse' && word.matches(':hover');
    if (word !== activeWord && !hovered && document.activeElement !== word) word.classList.remove('is-reading-visible');
  };
  const openCard = (word) => {
    if (word.classList.contains('is-known')) return;
    if (activeWord && activeWord !== word) activeWord.classList.remove('is-reading-visible');
    activeWord = word;
    showReading(word);
    const { lemma, reading, hanjaKo, aboutKo, kanaFor } = word.dataset;
    const canStudy = word.matches('.study-word');
    byId('glossary-word').textContent = word.dataset.word;
    byId('glossary-reading').textContent = reading || '';
    byId('glossary-speak').hidden = !('speechSynthesis' in window);
    byId('glossary-lemma').textContent = hanjaKo ? `${lemma} · ${hanjaKo}` : lemma;
    const meanings = JSON.parse(word.dataset.meaningsKo);
    byId('glossary-meaning').replaceChildren(
      ...(meanings.length ? meanings : ['한국어 뜻이 없습니다. 사전에서 확인하세요.']).map((meaning) => element('li', '', meaning))
    );
    showWordTypes(word);
    showNote('glossary-about', aboutKo || '');
    showNote('glossary-kana-note', kanaFor ? `원래 표기 ${kanaFor} · 가타카나로 써서 강조하거나 말투를 살린 것` : '');
    byId('dictionary-link').href = `https://ja.dict.naver.com/#/search?query=${encodeURIComponent(lemma)}`;
    for (const id of ['save-word', 'mark-known', 'dictionary-link']) byId(id).hidden = !canStudy;
    syncCardButtons();
    card.hidden = false;
    requestAnimationFrame(() => placeCard(word));
  };
  const closeCard = () => {
    const word = activeWord;
    card.hidden = true;
    activeWord = null;
    if (word) hideReading(word);
  };

  // The kana reading is spoken, not the written form, so the voice can't misread kanji.
  // data-say replaces it for words the voice still says wrong.
  const japaneseVoice = () => {
    const voices = speechSynthesis.getVoices().filter((voice) => voice.lang.toLowerCase().startsWith('ja'));
    return voices.find((voice) => /日本語|Kyoko|Otoya|Google/.test(voice.name)) || voices[0] || null;
  };
  byId('glossary-speak').addEventListener('click', () => {
    const { say, reading, word } = activeWord.dataset;
    const speech = new SpeechSynthesisUtterance(say || reading || word);
    speech.lang = 'ja-JP';
    speech.rate = .9;
    speech.voice = japaneseVoice();
    speechSynthesis.cancel();
    speechSynthesis.speak(speech);
  });

  /* Read aloud from a speech line: Satori Reader-style replay of the scene's rows,
     following the furigana readings written into data-read at build time. */
  const SPEAKER = '<svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 8v4h3l4 3.5v-11L6.5 8z M13.5 7.5a3.5 3.5 0 0 1 0 5M15.5 5a7 7 0 0 1 0 10"/></svg>';
  const REDUCED_MOTION = matchMedia('(prefers-reduced-motion: reduce)');
  const replayButton = () => {
    const made = element('button', 'line-replay');
    made.type = 'button';
    made.setAttribute('aria-label', 'ここから読み上げ');
    made.innerHTML = SPEAKER;
    return made;
  };
  let readingLine = null;
  const stopReading = () => {
    speechSynthesis.cancel();
    if (readingLine) readingLine.classList.remove('is-reading-current');
    readingLine = null;
  };
  const followReading = (line) => {
    if (readingLine) readingLine.classList.remove('is-reading-current');
    readingLine = line;
    line.classList.add('is-reading-current');
    // Keep the row in view without fighting the reader's own scrolling.
    const at = line.getBoundingClientRect();
    const top = at.top - Math.max(48, header.offsetHeight);
    if (top < 0 || at.bottom > window.innerHeight - 16) {
      line.scrollIntoView({ block: 'center', behavior: REDUCED_MOTION.matches ? 'auto' : 'smooth' });
    }
  };
  const playFrom = (button) => {
    if (button.classList.contains('is-playing')) { stopReading(); return; }
    const line = button.closest('.vn-line');
    const rows = JSON.parse(line.dataset.read || '[]').filter((row) => row.trim());
    if (!rows.length) return;
    speechSynthesis.cancel();
    let index = 0;
    let playing = true;
    const settle = () => { playing = false; button.classList.remove('is-playing'); };
    const speakNext = () => {
      if (!playing || index >= rows.length) { settle(); return; }
      followReading(line);
      const speech = new SpeechSynthesisUtterance(rows[index++]);
      speech.lang = 'ja-JP';
      speech.rate = .9;
      speech.voice = japaneseVoice();
      speech.onend = speakNext;
      speech.onerror = settle;
      speechSynthesis.speak(speech);
    };
    button.classList.add('is-playing');
    speakNext();
  };
  readingArea.querySelectorAll('.vn-line[data-read]').forEach((line) => {
    const caption = line.querySelector('figcaption');
    if (!caption) return;
    const button = replayButton();
    button.addEventListener('click', () => playFrom(button));
    caption.append(button);
  });
  window.addEventListener('pagehide', () => { speechSynthesis.cancel(); });

  const onWord = (type, action) => readingArea.addEventListener(type, (event) => {
    const word = event.target.closest(WORDS);
    if (word) action(word, event);
  });
  onWord('pointerover', (word, event) => { if (event.pointerType === 'mouse') showReading(word); });
  onWord('pointerout', (word, event) => {
    if (event.pointerType === 'mouse' && !word.contains(event.relatedTarget)) hideReading(word);
  });
  onWord('focusin', showReading);
  onWord('focusout', hideReading);
  onWord('click', openCard);
  onWord('keydown', (word, event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    openCard(word);
  });
  byId('close-glossary').addEventListener('click', closeCard);
  document.addEventListener('click', (event) => {
    if (!card.hidden && !card.contains(event.target) && !event.target.closest(WORDS)) closeCard();
  });
  window.addEventListener('resize', () => { if (activeWord) placeCard(activeWord); });

  /* Notebook */
  const notebook = byId('notebook');
  const lineOf = (word) => {
    const line = word.closest('p').cloneNode(true);
    line.querySelectorAll('rt').forEach((reading) => reading.remove());
    return line.textContent;
  };
  const wordRow = (className, entry, action, actionLabel, onAction) => {
    const row = element('li', className);
    const title = element('div', '');
    title.append(element('strong', '', entry.lemma), element('span', 'reading', entry.reading));
    const button = element('button', '', action);
    button.type = 'button';
    button.setAttribute('aria-label', `${entry.lemma} ${actionLabel}`);
    button.addEventListener('click', onAction);
    row.append(title, button);
    return row;
  };
  const showNotebook = () => {
    const words = Object.values(load(KEYS.notebook, {})).sort((a, b) => b.savedAt.localeCompare(a.savedAt));
    byId('word-count').textContent = words.length;
    byId('notebook-list').replaceChildren(...words.map((entry) => {
      const row = wordRow('notebook-entry', entry, '삭제', '삭제', () => forget(KEYS.notebook, entry.key));
      row.firstChild.append(element('div', '', entry.meaningsKo.join(' · ') || '한국어 뜻 없음'), element('div', 'meta', entry.pos));
      row.append(element('p', 'sentence', entry.sentence));
      return row;
    }));
    if (!words.length) byId('notebook-list').append(element('li', 'empty-state', '아직 저장한 단어가 없습니다.'));
  };
  const showKnownWords = () => {
    const known = load(KEYS.known, {});
    const words = Object.values(known).sort((a, b) => a.lemma.localeCompare(b.lemma, 'ja'));
    byId('known-count').textContent = words.length;
    byId('known-list').replaceChildren(...words.map((entry) => (
      wordRow('known-word', entry, '다시 표시', '학습 도움말 다시 표시', () => forget(KEYS.known, entry.key))
    )));
    readingArea.querySelectorAll('.study-word').forEach((word) => {
      const isKnown = word.dataset.key in known;
      word.classList.toggle('is-known', isKnown);
      if (isKnown) word.classList.remove('is-reading-visible');
      word.tabIndex = isKnown ? -1 : 0;
    });
  };
  const syncCardButtons = () => {
    if (!activeWord) return;
    for (const [id, key, idle, done] of [
      ['save-word', KEYS.notebook, '＋ 단어장에 추가', '추가됨'],
      ['mark-known', KEYS.known, '✓ 이미 알아요', '숨김']
    ]) {
      const isDone = activeWord.dataset.key in load(key, {});
      byId(id).textContent = isDone ? done : idle;
      byId(id).disabled = isDone;
    }
  };
  const showWords = () => {
    showNotebook();
    showKnownWords();
    syncCardButtons();
  };
  const remember = (storageKey, entry) => {
    save(storageKey, { ...load(storageKey, {}), [entry.key]: entry });
    showWords();
  };
  const forget = (storageKey, key) => {
    const { [key]: removed, ...rest } = load(storageKey, {});
    save(storageKey, rest);
    showWords();
  };
  byId('save-word').addEventListener('click', () => {
    const { key, word, lemma, reading = '', pos, meaningsKo } = activeWord.dataset;
    remember(KEYS.notebook, {
      key, word, lemma, reading, pos, meaningsKo: JSON.parse(meaningsKo), sentence: lineOf(activeWord), savedAt: new Date().toISOString()
    });
  });
  byId('mark-known').addEventListener('click', () => {
    const { key, lemma, reading = '' } = activeWord.dataset;
    remember(KEYS.known, { key, lemma, reading });
  });
  byId('open-notebook').addEventListener('click', () => notebook.showModal());
  byId('export-notebook').addEventListener('click', () => {
    const words = JSON.stringify(Object.values(load(KEYS.notebook, {})), null, 2);
    const link = element('a', '');
    link.href = URL.createObjectURL(new Blob([words], { type: 'application/json' }));
    link.download = `${page.game}-words.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  });
  document.querySelectorAll('dialog [data-close]').forEach((button) => (
    button.addEventListener('click', () => button.closest('dialog').close())
  ));

  /* Lists of the whole case, written at build time. A page opened from disk may load a script but not fetch a file. */
  const caseData = (folder, name) => {
    let loading;
    return () => {
      loading ??= new Promise((resolve) => {
        const script = document.createElement('script');
        script.src = `${folder}/${page.case}.js`;
        script.onload = () => resolve(window[name]);
        script.onerror = () => resolve(null);
        document.head.append(script);
      });
      return loading;
    };
  };

  /* Terms and people */
  const HAN = /\p{Script=Han}/u;
  const loadTerms = caseData('terms', 'caseTerms');
  const readingOf = (entry) => element('span', 'reading', HAN.test(entry.lemma) ? entry.reading : '');
  const writtenIn = (char = '') => /\p{Script=Han}|々/u.test(char) ? 'kanji' : /[ァ-ヺー]/.test(char) ? 'katakana' : char ? 'other' : '';
  // A short name ends where the script changes or, in kanji, at either end, so it is not found inside a longer word.
  const isPartOf = (short, full) => {
    if (short === full || full.split(/[・＝]/).includes(short)) return true;
    const runsOn = (a, b) => writtenIn(a) === writtenIn(b) && writtenIn(a) !== 'kanji';
    return (full.startsWith(short) && !runsOn(short.at(-1), full[short.length]))
      || (full.endsWith(short) && !runsOn(short[0], full[full.length - short.length - 1]));
  };
  const wordsIn = (category) => {
    const found = new Map();
    readingArea.querySelectorAll(`[data-category="${category}"]`).forEach(({ dataset }) => {
      const { key, lemma, reading = '', meaningsKo, aboutKo } = dataset;
      found.set(key, { key, lemma, reading, meaningsKo: JSON.parse(meaningsKo), aboutKo });
    });
    return found;
  };
  const termRow = (entry) => {
    const row = element('li', 'reference-term');
    row.append(element('strong', '', entry.lemma), readingOf(entry), element('span', 'korean', entry.meaningsKo.join('; ')));
    if (entry.aboutKo) row.append(element('p', '', entry.aboutKo));
    return row;
  };
  byId('open-references').addEventListener('click', async () => {
    closeCard();
    const chapterTerms = (await loadTerms())?.[readingArea.querySelector('.eyebrow').textContent] || [];
    const here = wordsIn('term');
    const elsewhere = chapterTerms.filter((entry) => !here.has(entry.key));
    const listed = [...wordsIn('person').values()];
    const people = listed.filter(({ lemma }, index) => !listed.some((other, at) => (
      at !== index && isPartOf(lemma, other.lemma) && (other.lemma !== lemma || at < index)
    )));
    const heading = (text, entries) => entries.length ? [element('li', 'reference-heading', `${text} ${entries.length}`)] : [];
    const rows = [
      ...heading('이 장면의 용어', [...here.keys()]), ...[...here.values()].map(termRow),
      ...heading('이 장의 다른 용어', elsewhere), ...elsewhere.map(termRow),
      ...heading('이 장면의 인물', people)
    ];
    if (people.length) {
      const row = element('li', 'reference-people');
      row.append(...people.map((entry) => {
        const person = element('span', '', entry.lemma);
        person.append(readingOf(entry));
        return person;
      }));
      rows.push(row);
    }
    byId('reference-list').replaceChildren(...(rows.length ? rows : [element('li', 'empty-state', '이 장에는 작품 용어가 없습니다.')]));
    byId('references').showModal();
    byId('reference-list').scrollTop = 0;
  });

  /* Settings */
  const settingsPanel = byId('settings-panel');
  const setSettingsOpen = (open) => {
    settingsPanel.hidden = !open;
    byId('open-settings').setAttribute('aria-expanded', open);
    if (open) header.classList.remove('is-hidden');
  };
  byId('open-settings').addEventListener('click', () => setSettingsOpen(settingsPanel.hidden));
  document.addEventListener('click', (event) => { if (!event.target.closest('.reader-settings')) setSettingsOpen(false); });

  const setScale = (value) => {
    const scale = Math.min(1.3, Math.max(.85, Math.round(value * 20) / 20));
    root.style.setProperty('--reading-scale', scale);
    byId('font-scale').textContent = `${Math.round(scale * 100)}%`;
    save(KEYS.scale, scale);
  };
  setScale(load(KEYS.scale, 1));
  byId('font-smaller').addEventListener('click', () => setScale(load(KEYS.scale, 1) - .05));
  byId('font-larger').addEventListener('click', () => setScale(load(KEYS.scale, 1) + .05));

  const furiganaButtons = document.querySelectorAll('button[data-furigana]');
  const setFurigana = (choice) => {
    root.dataset.furigana = choice;
    furiganaButtons.forEach((button) => button.setAttribute('aria-pressed', button.dataset.furigana === choice));
    save(KEYS.furigana, choice);
  };
  setFurigana(load(KEYS.furigana, 'always'));
  furiganaButtons.forEach((button) => button.addEventListener('click', () => setFurigana(button.dataset.furigana)));

  // Kept as plain text, because the line in <head> that sets the theme before the page shows reads it too.
  const systemDark = matchMedia('(prefers-color-scheme: dark)');
  const isDark = () => (root.dataset.theme || (systemDark.matches ? 'dark' : 'light')) === 'dark';
  const labelTheme = () => byId('theme-toggle').setAttribute('aria-label', isDark() ? '明るい画面にする' : '暗い画面にする');
  const applySavedTheme = () => {
    try {
      const saved = localStorage.getItem(KEYS.theme);
      if (saved) root.dataset.theme = saved;
    } catch (error) {}
    labelTheme();
  };
  byId('theme-toggle').addEventListener('click', () => {
    root.dataset.theme = isDark() ? 'light' : 'dark';
    try { localStorage.setItem(KEYS.theme, root.dataset.theme); } catch (error) {}
    labelTheme();
    if (inLibrary) window.parent.postMessage({ theme: root.dataset.theme }, '*');
  });
  window.addEventListener('storage', (event) => { if (event.key === KEYS.theme) applySavedTheme(); });
  window.addEventListener('pageshow', (event) => { if (event.persisted) applySavedTheme(); });
  systemDark.addEventListener('change', labelTheme);
  labelTheme();

  /* Search: as written, by reading, in romaji or by Korean meaning. searchKey matches search_key() in search.py. */
  const LONG_VOWEL_OF = {};
  for (const [row, long] of [
    ['あかさたなはまやらわがざだばぱぁゃゎ', 'あ'], ['いきしちにひみりぎじぢびぴぃ', 'い'], ['うくすつぬふむゆるぐずづぶぷぅゅゔ', 'う'],
    ['えけせてねへめれげぜでべぺぇ', 'い'], ['おこそとのほもよろをごぞどぼぽぉょ', 'う']
  ]) for (const char of row) LONG_VOWEL_OF[char] = long;
  const searchKey = (text) => text.normalize('NFKC')
    .replace(/[\s\p{P}\p{S}]/gu, '')
    .replace(/[\u30a1-\u30f6]/g, (char) => String.fromCharCode(char.charCodeAt(0) - 0x60))
    .replace(/(?<=([\u3041-\u3096]))[ーおえ]/g, (char, before) => {
      const long = LONG_VOWEL_OF[before];
      return (char === 'ー' && long) || (char === 'お' && long === 'う') || (char === 'え' && long === 'い') ? long : char;
    });
  const ROMAJI = (() => {
    const table = {
      a: 'あ', i: 'い', u: 'う', e: 'え', o: 'お',
      shi: 'し', chi: 'ち', tsu: 'つ', fu: 'ふ', ji: 'じ', wo: 'を', n: 'ん', nn: 'ん', "n'": 'ん',
      sha: 'しゃ', shu: 'しゅ', sho: 'しょ', she: 'しぇ', cha: 'ちゃ', chu: 'ちゅ', cho: 'ちょ', che: 'ちぇ',
      ja: 'じゃ', ju: 'じゅ', jo: 'じょ', je: 'じぇ', jya: 'じゃ', jyu: 'じゅ', jyo: 'じょ',
      tsa: 'つぁ', fa: 'ふぁ', fi: 'ふぃ', fe: 'ふぇ', fo: 'ふぉ', thi: 'てぃ', dhi: 'でぃ',
      xtsu: 'っ', ltu: 'っ', xa: 'ぁ', xi: 'ぃ', xu: 'ぅ', xe: 'ぇ', xo: 'ぉ', xya: 'ゃ', xyu: 'ゅ', xyo: 'ょ',
      ya: 'や', yu: 'ゆ', yo: 'よ', wa: 'わ', va: 'ゔぁ', vi: 'ゔぃ', vu: 'ゔ', ve: 'ゔぇ', vo: 'ゔぉ', '-': 'ー'
    };
    const rows = {
      k: 'かきくけこ', s: 'さしすせそ', t: 'たちつてと', n: 'なにぬねの', h: 'はひふへほ', m: 'まみむめも', r: 'らりるれろ',
      l: 'らりるれろ', g: 'がぎぐげご', z: 'ざじずぜぞ', d: 'だぢづでど', b: 'ばびぶべぼ', p: 'ぱぴぷぺぽ'
    };
    for (const [consonant, kana] of Object.entries(rows)) {
      [...'aiueo'].forEach((vowel, index) => { table[consonant + vowel] = kana[index]; });
    }
    const beforeY = { k: 'き', g: 'ぎ', n: 'に', h: 'ひ', b: 'び', p: 'ぴ', m: 'み', r: 'り', s: 'し', t: 'ち', z: 'じ', d: 'ぢ' };
    for (const [consonant, kana] of Object.entries(beforeY)) {
      for (const [vowel, small] of [['a', 'ゃ'], ['u', 'ゅ'], ['o', 'ょ']]) table[`${consonant}y${vowel}`] = kana + small;
    }
    return table;
  })();
  const romajiToKana = (text) => {
    let kana = '';
    let rest = text.toLowerCase();
    while (rest) {
      const doubled = /^([bcdfghjklmpqrstvwxz])\1/.test(rest);
      const lone = !doubled && /^n[^aiueoyn']/.test(rest);
      const size = doubled || lone ? 1 : [4, 3, 2, 1].find((length) => ROMAJI[rest.slice(0, length)]) || 1;
      kana += doubled ? 'っ' : lone ? 'ん' : ROMAJI[rest.slice(0, size)] || rest[0];
      rest = rest.slice(size);
    }
    return kana;
  };
  const matcherFor = (typed) => {
    const text = typed.trim();
    if (/[\uac00-\ud7a3]/.test(text)) {
      const meaning = text.replace(/\s+/g, ' ');
      return ([, , , , , meanings]) => meanings.includes(meaning);
    }
    const key = searchKey(/^[a-z' -]+$/i.test(text) ? romajiToKana(text) : text);
    return key && (([, written, spoken]) => written.includes(key) || spoken.includes(key));
  };

  const ELSEWHERE_LIMIT = 40;
  const loadCase = caseData('search', 'caseSearch');
  const searchPanel = byId('search-panel');
  const searchInput = byId('search-input');
  let hits = [];
  let currentHit = 0;
  const openFoldsAround = (line) => {
    for (let fold = line.closest('details'); fold; fold = fold.parentElement.closest('details')) fold.open = true;
  };
  const showHit = (position) => {
    if (!hits.length) return;
    hits[currentHit].classList.remove('is-search-current');
    currentHit = (position + hits.length) % hits.length;
    openFoldsAround(hits[currentHit]);
    hits[currentHit].classList.add('is-search-current');
    hits[currentHit].scrollIntoView({ block: 'center' });
    byId('search-count').textContent = `${currentHit + 1}/${hits.length}`;
  };
  const elsewhereRow = ({ file, title }, [id, , , shown, speaker]) => {
    const link = element('a', '');
    link.href = `${file}#${id}`;
    link.append(element('span', 'hit-scene', title));
    if (speaker) link.append(element('span', 'hit-speaker', `${speaker} `));
    link.append(shown);
    const row = element('li', '');
    row.append(link);
    return row;
  };
  const runSearch = async () => {
    const typed = searchInput.value;
    const matches = matcherFor(typed);
    const pages = await loadCase() || [];
    if (typed !== searchInput.value) return;
    hits.forEach((line) => line.classList.remove('is-search-hit', 'is-search-current'));
    const found = matches ? pages.map((scene) => ({ scene, lines: scene.lines.filter(matches) })) : [];
    hits = found.filter(({ scene }) => scene.file === page.file).flatMap(({ lines }) => lines.map(([id]) => byId(id)));
    hits.forEach((line) => line.classList.add('is-search-hit'));
    currentHit = 0;
    byId('search-count').textContent = matches ? '0' : '';
    showHit(0);
    const others = found.filter(({ scene }) => scene.file !== page.file).flatMap(({ scene, lines }) => lines.map((line) => [scene, line]));
    const elsewhere = byId('search-elsewhere');
    elsewhere.hidden = !others.length;
    elsewhere.querySelector('p').textContent = `他の場面 ${others.length}件${others.length > ELSEWHERE_LIMIT ? `（最初の${ELSEWHERE_LIMIT}件）` : ''}`;
    elsewhere.querySelector('ol').replaceChildren(...others.slice(0, ELSEWHERE_LIMIT).map((found) => elsewhereRow(...found)));
  };
  const setSearchOpen = (open) => {
    searchPanel.hidden = !open;
    byId('open-search').setAttribute('aria-expanded', open);
    if (open) searchInput.select();
  };
  byId('open-search').addEventListener('click', () => setSearchOpen(searchPanel.hidden));
  byId('search-next').addEventListener('click', () => showHit(currentHit + 1));
  byId('search-previous').addEventListener('click', () => showHit(currentHit - 1));
  searchInput.addEventListener('input', runSearch);
  searchInput.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      showHit(currentHit + (event.shiftKey ? -1 : 1));
    }
    if (event.key === 'Escape') {
      setSearchOpen(false);
      byId('open-search').focus();
    }
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === '/' && !event.target.closest('input')) {
      event.preventDefault();
      setSearchOpen(true);
    }
    if (event.key !== 'Escape') return;
    if (!settingsPanel.hidden) {
      setSettingsOpen(false);
    } else if (activeWord) {
      const word = activeWord;
      word.blur();
      closeCard();
      word.classList.remove('is-reading-visible');
    }
  });

  /* Cross-examinations and lists: one row open at a time */
  const barHeight = () => header.classList.contains('is-hidden') ? 0 : header.offsetHeight;
  const pinRows = () => root.style.setProperty('--pin', `${barHeight()}px`);
  new MutationObserver(pinRows).observe(header, { attributes: true, attributeFilter: ['class'] });
  window.addEventListener('resize', pinRows);
  pinRows();
  document.querySelectorAll('.scene-panel').forEach((panel) => {
    const folds = [...panel.querySelectorAll('.scene-rows > details, .statement > .press')];
    const openAll = panel.querySelector('.open-all');
    const allOpen = () => folds.every((fold) => fold.open);
    folds.forEach((fold) => {
      const press = fold.parentElement.querySelector(':scope > .statement-pin > .press-button');
      const pressLabel = press?.textContent;
      const flip = (event) => {
        event.preventDefault();
        const row = press ? fold.parentElement : fold;
        const opening = !fold.open;
        const before = row.getBoundingClientRect().top;
        if (opening) folds.forEach((other) => { other.open = false; });
        fold.open = opening;
        // Keep the tapped row under the finger while the one above it closes.
        const shift = row.getBoundingClientRect().top - Math.max(before, barHeight() + 8);
        if (Math.abs(shift) > 1) window.scrollBy({ top: shift, behavior: 'instant' });
      };
      fold.querySelector('summary').addEventListener('click', flip);
      press?.addEventListener('click', flip);
      fold.addEventListener('toggle', () => {
        if (fold.open) fold.classList.add('is-seen');
        if (openAll) openAll.textContent = allOpen() ? 'すべて閉じる' : 'すべて開く';
        if (press) {
          press.textContent = fold.open ? '閉じる' : pressLabel;
          press.setAttribute('aria-expanded', fold.open);
        }
      });
    });
    openAll?.addEventListener('click', () => {
      const open = !allOpen();
      folds.forEach((fold) => { fold.open = open; });
    });
  });

  /* The bar hides while reading on and comes back on the way up. */
  let lastScrollY = window.scrollY;
  window.addEventListener('scroll', () => {
    const moved = window.scrollY - lastScrollY;
    const stays = !settingsPanel.hidden || window.scrollY < 48 || matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (stays || moved < -6) header.classList.remove('is-hidden');
    else if (moved > 6) header.classList.add('is-hidden');
    lastScrollY = window.scrollY;
  }, { passive: true });

  /* Each page opens where reading stopped, unless a link names a line. */
  const LINES = '#script [id^="L"]';
  const SAVE_AFTER_MS = 400;
  const startOf = (line) => {
    const copy = line.cloneNode(true);
    copy.querySelectorAll('rt, .speaker-name').forEach((node) => node.remove());
    return copy.textContent.replace(/\s+/g, '').slice(0, 40);
  };
  // Ids shift when a page is rebuilt, so the text decides; the nearest id settles repeated lines.
  const findSavedLine = ({ id, text }) => {
    const distance = (line) => Math.abs(line.id.slice(1) - id.slice(1));
    const lines = [...document.querySelectorAll(LINES)].filter((line) => startOf(line) === text);
    return lines.sort((a, b) => distance(a) - distance(b))[0];
  };
  const readingTop = () => header.offsetHeight + 8;
  const lineAtTop = () => {
    const { left, width } = readingArea.getBoundingClientRect();
    for (let y = readingTop() + 1; y < window.innerHeight; y += 8) {
      for (const found of document.elementsFromPoint(left + width / 2, y)) {
        const line = found.closest(LINES);
        if (line) return line;
      }
    }
    return null;
  };
  let settledY = window.scrollY;
  let saveTimer = 0;
  const savePosition = () => {
    clearTimeout(saveTimer);
    saveTimer = 0;
    const line = Math.abs(window.scrollY - settledY) < 4 ? null : lineAtTop();
    if (!line) return;
    settledY = window.scrollY;
    save(KEYS.position, window.scrollY < 48 ? null : { id: line.id, text: startOf(line) });
    // Once reading moves on, a reload should follow the reader, not the link that opened the page.
    if (location.hash) history.replaceState(history.state, '', location.pathname + location.search);
  };
  const linked = /^#L\d+$/.test(location.hash) && byId(location.hash.slice(1));
  const saved = !linked && load(KEYS.position, null);
  const savedLine = saved && findSavedLine(saved);
  if (linked) {
    openFoldsAround(linked);
    linked.classList.add('is-search-current');
    requestAnimationFrame(() => linked.scrollIntoView({ block: 'center' }));
  } else if (savedLine) {
    history.scrollRestoration = 'manual';
    openFoldsAround(savedLine);
    window.scrollTo({ top: window.scrollY + savedLine.getBoundingClientRect().top - readingTop(), behavior: 'instant' });
    settledY = window.scrollY;
  }
  // The browser still moves the page to the linked line around load; that is not reading.
  let arriving = Boolean(linked);
  window.addEventListener('load', () => setTimeout(() => {
    if (arriving) settledY = window.scrollY;
    arriving = false;
    history.scrollRestoration = 'auto';
  }, 300));
  window.addEventListener('scroll', () => {
    if (!arriving) saveTimer ||= setTimeout(savePosition, SAVE_AFTER_MS);
  }, { passive: true });
  const saveNow = () => { if (saveTimer) savePosition(); };
  window.addEventListener('pagehide', saveNow);
  document.addEventListener('visibilitychange', () => { if (document.hidden) saveNow(); });

  showWords();
})();
