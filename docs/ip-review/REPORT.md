# IP risk review: Kotodana Ace Attorney

Repository: https://github.com/russkysong/kotodana-ace-attorney
Reviewed: main branch, commits `e172366` and `c06cb0f` (2 commits, 2026-12-26).
Question: is this project legal, could the owner be sued, and what does a version that is defensible look like?

Status (29 Dec 2026): the owner answered the open decisions. The P1 restructure is done on main (`907d99b`): `ScriptKey` and the AES code are gone, and the Trilogy reads unlocked files from `local/decrypted/`. The project relies on the takedown promise and is not contacting Capcom.

---

## 1. Verdict

- **Reading the script is fine.** The project publishes no dialogue, the pages it builds stay on the user's machine, and private study copies are covered by private-use exceptions (KR/JP) and fair use (US).
- **The lock is the only real exposure.** The Trilogy's `.mdt` script files are AES-encrypted. Under Korean, Japanese and US anti-circumvention law the *act* of opening that lock is a separate wrong from reading the work — even on a copy you bought, for your own private reading. Korea bans it outright with no private-use exception; Japan puts copies made by circumvention outside the private-use exception *and* makes distributing the decrypting code a deemed infringement; the US §1201 has no personal-use exemption that covers this.
- **"The key is not included" does not cure it.** The key is a value; the thing the statutes call a circumvention device is the code that uses it (`trilogy/scripts.py`, `ScriptKey`). Shipping the decryptor while withholding the two values reduces visibility, not liability.
- **"Grey area" is the wrong label.** The text of the statutes is not ambiguous; what is untested is whether anyone cares. No case has been brought against a fan script reader, and a free one is almost certainly not worth suing over. The realistic downside is a GitHub DMCA takedown, not litigation.
- **Rating of the current repo:** good practice (no game assets, no key, invented test lines, clean git history, explicit disclaimer) with one structural weakness (the repo itself is the circumvention device for the Trilogy) and a few claim-level mismatches (the README says less is shipped than is; CC BY-SA is asserted over notes that name Capcom's characters).

---

## 2. What is actually in the tree

| Path | Contents | Whose | Amount / note |
|---|---|---|---|
| `trilogy/scripts.py` | AES-128-CBC decryptor for `.mdt`; PBKDF2-HMAC-SHA1 (1000 rounds, 32 bytes) → key‖iv; section parser | author's code; format is Capcom's | the circumvention device |
| `trilogy/build.py` | also opens `sys_mes.mdt`, `gs{1,2,3}_ba.bin`, `gs{1,2,3}_sel.bin` with the same key (`Labels`) | " | five more locked files per game |
| `investigations/files.py` | reads Unity AssetBundle `TextAsset`s via UnityPy — **plaintext**, no decryption | author's code | the unencumbered half |
| `settings.py` | reads `local/settings.toml` → `[trilogy_key] password`, `salt`; no reader for the game executable | " | key supplied by user, never shipped |
| `reader/` | pure HTML/CSS/JS. **No images, no fonts, no `@font-face`, no `url()`** (verified by grep) | author | no Capcom art or UI assets |
| `tests/` | fixtures are invented (`test_trilogy.py`: "Every line here is invented; none is from a game") | author | clean |
| `data/cc-by-sa/` | JMdict / KANJIDIC2 / Unihan derivatives (7.9 MB glossary, 992 KB words) | EDRDG + author's Korean | CC BY-SA 4.0, correct |
| `data/ours/*.json` | readings, spellings, senses, notes | author, but **about Capcom's characters, places and terms** | see below |
| `investigations/tables/object_names.json` | **1,025 Japanese object labels taken from the game** | Capcom (short text) | e.g. `客席のイス`, `散乱したビニール袋` |
| `investigations/tables/cases.json` | case titles in Japanese (`逆転の来訪者` …) | Capcom | 10 entries |
| `data/ours/character_names.json`, `name_spelling_ko.json` | character names + Korean spellings | Capcom names / author's notes | 1,307 quoted strings |
| `data/ours/glossary_worldview_ko.json` | 189 world terms, 176 with Korean `about_ko` summaries | author's summaries of Capcom's plot | check they are retellings, not translations of an in-game glossary |
| `docs/*.png` | 3 screenshots of the reader; the dialogue shown is quoted from Capcom's trailers | Capcom text quoted for illustration | §7 below |
| history | 2 commits; `output/`, `local/`, `*.toml` never committed | — | nothing to rewrite |

README says "no game script, pictures, sound or key". Accurate as to dialogue and assets. It omits the ~1,025 labels, case titles, names and glossary terms. Not a problem in itself (short phrases and facts), but the notice should say so — a lawyer who finds the omission stops trusting the rest.

---

## 3. The five layers

| # | Layer | What the project does | Risk |
|---|---|---|---|
| 1 | The work (text) | reads dialogue from the user's installed copy, renders it into `output/*.html` | low |
| 2 | The lock | decrypts `.mdt` (Trilogy) with AES-128-CBC; Investigations is plaintext | **the exposure** |
| 3 | The key | user types two values into `local/settings.toml`; repo ships none | low, keep it so |
| 4 | Trademark / dress | name "Kotodana Ace Attorney"; "待った！" press label; no logos, no art | low |
| 5 | Licence claims | `data/ours` declared CC BY-SA 4.0 in bulk | needs a footnote |

### 3.1 Layer 2 — what the statutes say (primary text checked)

**Korea — 저작권법 제104조의2** (the hardest of the three)
- (1) Anyone who, without legitimate authority, by intent *or negligence*, circumvents an access-control technological protection measure (Art. 2(28)(a)) commits a violation. Eight exceptions: encryption research; protecting minors; privacy; law enforcement; libraries deciding on purchases; **decompilation for interoperability of computer programs**; security testing; and cases published by the Minister of Culture (3-year notices). **There is no private-use exception**, and reading a game script is not program interoperability.
- (2) Trading in circumvention devices: bans making, importing, distributing, transmitting, selling, renting, offering, advertising or storing for distribution any device/product/component/service that is (i) marketed for circumvention, (ii) has only a limited commercially significant purpose other than circumvention, or (iii) is **primarily designed, produced, adapted or functions to enable or ease circumvention**. A Python module whose whole job is `AES.new(key).decrypt(mdt)` matches (iii).
- Remedy: injunctions and damages (including statutory damages) lie against a violator of §104-2.
- Practical consequence: in Korea the *user's* own decryption of their bought copy is the prohibited act, and the *repo* is arguably a prohibited device. Withholding the key changes neither.

**Japan — 著作権法** (no general ban on the act; two hooks that catch this repo)
- **§30(1)(ii)** excludes from the private-use exception any reproduction that "became possible" through circumvention of a technological protection measure, done knowing that fact. i.e. a Japanese user's private decrypt of their own copy falls outside §30(1) and is formally an infringing reproduction.
- **§113(7)** deems it infringement to distribute, or transmit to the public, **"instruction code whose function is circumvention"**. A published Python decryptor is what that clause describes. (Whether a key-requiring script satisfies "その指令のみによって" is arguable, not safe.)
- §113(6) (playback/output restriction) is the other deemed-infringement hook; the `.mdt` lock is an access TPM under Art. 2(1)(xx), so §30(1)(ii) + §113(7) are the live ones.
- Consequence: in Japan the *repo* is the wrongdoer, not the reader.

**United States — 17 U.S.C. §1201**
- (a)(1) no one may circumvent a technological measure that effectively controls access to a work; (a)(2) no one may traffic in a device/component whose primary design purpose is circumvention (or that is marketed for it). Remedies: §1203, statutory damages of **$200–$2,500 per act of circumvention / per device, product, component, offer or service**, plus injunctions.
- **No general personal-use exemption.** The 2024 triennial exemptions (in force to 28 Oct 2027) cover, among others, video games whose servers are gone (for individual play), repair of consumer devices, library preservation, assistive reading for print disabilities, TDM, security research — **none of them covers reading a script out of a game that is still on sale**.
- Arguments that help the project, not guarantees: **Chamberlain Group v. Skylink Technologies, 381 F.3d 1178 (Fed. Cir. 2004)** (§1201 requires some nexus between the circumvention and an infringement of the bundle of rights); **Lexmark v. Static Control, 855 F.3d 1332 (Fed. Cir. 2017) (en banc)** (a "reasonable relationship" between the trafficked device's circumvention and protection of the rights); the tool's primary purpose is reading, and half its supported games are not locked at all.

**EU (if published to EU users)** — InfoSoc Directive 2001/29/EC Art. 6; member states may keep some exceptions, and CJEU C-355/12 (*Nintendo v PC Box*, 2014) asks whether the measure unreasonably impedes "lawful use". Softer than KR/JP/US, not exempt.

### 3.2 Layer 4–5 — smaller items
- **Name.** "Kotodana Ace Attorney" reads like an entry in the series. Capcom's trademarks: Ace Attorney, 逆転裁判, Gyakuten Saiban, Phoenix Wright. Nominative use to say what the tool reads is fine; a title that presents as a franchise entry is weaker. Suggest displaying "Kotodana: an Ace Attorney script reader (unofficial)".
- **Press label "待った！"** is a phrase from the game; used as a button label inside the reader it is minor, but it is not the author's to brand.
- **`data/ours` licence.** CC BY-SA 4.0 is a valid claim for the author's Korean glosses and notes; it cannot cover the Capcom names, places, case titles and terms those notes mention. Split the claim; do not drop the licence.
- **Screenshots.** They show no art — only the author's own CSS layout with a few lines of dialogue quoted from Capcom trailers (README gives the sources and timecodes). Quote, not copy of a protectable part; add a "quoted for illustration, text belongs to Capcom" line.

---

## 4. Capcom's own policy (Nov 2025)

Capcom published **Fan Content Guidelines** on 4 November 2025 (EN / JA / KO):
https://www.capcom-games.com/en/fan-content-guidelines/

- What they permit: individual (not corporate) creators making *derivative works* with creative input — illustrations, manga, games, novels, 3D works, music, cosplay, photos, videos; no need to contact Capcom; must state it is fan content based on Capcom IP; must not look official; **do not write "©CAPCOM"**; **no commercial use** (hobby-scale doujin sales tolerated); Capcom logos and game title logos are **not** covered; Capcom may ask for use to stop at its discretion.
- What they exclude: **"the act of processing or using our materials as is or without any creative input does not constitute a derivative work, and is not subject to the permissions granted."** The built reader is exactly "materials used as is". So the guidelines are the yardstick the project's *manners* meet (individual, non-commercial, says it is fan work, no logos) — **not a licence for the script, and they say nothing about the lock.**

Realistic enforcement pattern: Capcom's usual move against Ace Attorney fan content is a takedown (it DMCA'd a fan-subtitled YouTube channel in 2017), not a suit. Suits come with commercial use. Keep the "will remove on request" line and it stays in the safe band.

---

## 5. Fixes, ranked by exposure removed per effort

| Pri | Move | What it buys | Effort |
|---|---|---|---|
| **P0** | Add the notice (`LEGAL.md`), fix README claims, put attribution in generated pages | honest claims; a documented good-faith position; helps with any takedown/counter-notice | done (patch) |
| **P0** | Never ship the key; never add a key-finder for `PWAAT.exe` | avoids the cleanest §1201(a)(2) exhibit; key-finders are worse than the decryptor | free |
| **P1** | Make the Trilogy **optional and user-driven**: ship no decryptor; document the container; read pre-decrypted files | removes the repo from KR §104-2(2), JP §113(7), US §1201(a)(2) completely. The remaining act is the user's own | ~1–2 h |
| **P1** | Make the **Investigations Collection** (plaintext TextAssets, no lock) the headline; Trilogy = "optional, key you supply" | the default path has no TPM question at all | text only |
| **P1** | Rename the displayed product: "Kotodana: an Ace Attorney script reader (unofficial)" | nominative, not franchise-entry | 5 min |
| **P2** | No money: no ads, no donations, no store page | commercial use is the one thing Capcom says it sues over, and it voids the guidelines | discipline |
| **P2** | Split the `data/ours` licence claim; say what Capcom text is in the repo | claims survive inspection | done (patch) |
| **P2** | Keep `output/`, `local/`, `*.toml` out of git forever; publish no built pages, no "script downloads" | the copies stay private | discipline |
| **P3** | One-paragraph licensing inquiry to Capcom (licensing window, not support) | would make it a licence instead of an argument; low odds, they say they won't answer rights questions | 30 min |

### What P1 looks like concretely (done, main `907d99b`)
1. `trilogy/scripts.py`: delete `ScriptKey`; `open()` becomes `path.read_bytes()`.
2. `build.py`: drop `script_key()`; for the Trilogy look in `local/decrypted/` for plaintext versions of `sc*_text.mdt`, `sys_mes.mdt`, `gsN_ba.bin`, `gsN_sel.bin`; if absent, print "Trilogy skipped: no unlocked files in local/decrypted".
3. README, "Ace Attorney Trilogy": the container is `PBKDF2-HMAC-SHA1(password, salt, 1000 rounds, 32 bytes) → AES-128 key = first 16 bytes, IV = last 16; AES-128-CBC, PKCS#7 padding`. Facts about a format, not code.
4. Result: the repository contains nothing that decrypts anything. The unlock, if done at all, is the owner's own act, with their own copy, with software the project does not supply.
5. Trade-off: the Trilogy stops being one-tap; say so in the README. Investigations is unaffected.

If the owner prefers one-tap Trilogy, the fallback is to keep `ScriptKey` but isolate it in one optional file (`extras/unlock.py`) and say in LEGAL.md that it is optional and why.

---

## 6. What the delivered patch does

`kotodana-legal.patch` — 4 files, +70 / −5, verified to apply to a fresh clone of `main` (`git apply --check`, clean) and the HTML templates still substitute (`string.Template` checked on every `$name`).

- **new `LEGAL.md`** — notice in the repo's own plain-English voice: whose work it is; what the project is; what is not here; the Capcom text that *is* here; what the user may do with built pages; the `data/ours` licence split; the Trilogy lock with a two-line statute summary (KR §104-2, JP §30(1)(ii) & §113(7), US §1201); screenshots; trademarks; the Nov 2025 guidelines; removal promise.
- **`README.md`**
  - under the title: "An unofficial fan project: Capcom has not made it or approved it. [LEGAL.md] says what it claims and what it does not."
  - screenshot paragraph: "They are quoted only to show what the reader does; the text belongs to Capcom."
  - Trilogy section: the key is yours to obtain; the reader does not ship it, look it up or take it out of the game; opening a lock on a copy you own counts as a separate act in Korea, Japan and the US; Investigations still builds without it.
  - "What is in this project": adds "…key or game file", and "They are for your own reading, so please do not publish them."
  - licence table row for `data/ours`: "CC BY-SA 4.0 for our own notes; entries naming Capcom's characters and terms are not ours to license".
  - closing section rewritten: not endorsed; trademarks named; individual, non-commercial; follows Capcom's Fan Content Guidelines where they apply; no logos; nothing of the game distributed; takedown promise; link to LEGAL.md.
- **`reader/assets/page.html`** — one attribution line after the existing dictionary credit: "Unofficial fan reader. Ace Attorney and its script belong to Capcom. Built from your own copy for your own study; please do not publish it."
- **`reader/assets/library.html`** — same line under the contents list.

Apply:
```sh
git clone https://github.com/russkysong/kotodana-ace-attorney
cd kotodana-ace-attorney
git apply --whitespace=nowarn kotodana-legal.patch
git add -A && git commit -m "Add legal notice; tighten README claims; attribution in generated pages"
```

---

## 7. Worker checklist

Do:
- apply the patch and commit; keep `LEGAL.md` linked from the README (it is).
- keep the key out of the repo, out of Issues, out of pinned comments, out of releases; `local/` stays gitignored.
- keep `output/`, `local/`, `*.toml` out of git; do not host built pages; do not publish "script downloads".
- display title: "Kotodana: an Ace Attorney script reader (unofficial)".
- if asked for the P1 restructure, do it in a separate commit so it can be reverted on its own.

Don't:
- add any script that pulls the key out of `PWAAT.exe`, or automate the game (a bot raises the ToS / *MDY v. Blizzard* line, which is a separate and less friendly argument).
- add Capcom art, character portraits, fonts, logos, or the `©CAPCOM` notice (the guidelines ask you **not** to use `©CAPCOM`).
- accept donations, ads, sponsorships or paid builds.
- edit the test fixtures into real game lines.
- let the README say the repo ships "no game text" — it ships labels, titles and names; LEGAL.md says so.

Open decisions for the owner:
1. Do the P1 restructure (ship no decryptor, read pre-decrypted files)? — recommended.
2. Rename the displayed product?
3. Send a licensing inquiry to Capcom, or rely on the takedown promise?

---

## 8. How this was checked

- Repo read from a zip of `main` plus a full clone (2 commits). `git log --all --name-only` shows `output/`, `local/`, `*.toml` were never committed; largest blobs are JMdict-derived data and the three screenshots.
- Inventory counts by script: `object_names.json` 1,025 entries; `glossary_worldview_ko.json` 189 entries / 176 with `about_ko`; `cases.json` 5 + 5 titles; `character_names.json` 1,307 quoted strings; `word_senses_ko.json` 25,277.
- Reader assets: `grep -rn "url(\|@font-face\|\.png\|favicon" reader/assets/*` → nothing; no images or fonts.
- Statutes read from primary text: Korean Copyright Act via KLRI English/Korean (`elaw.klri.re.kr`, Act No. 21595, in force 2026-10-29), Japanese Copyright Act via e-Gov law data API (`laws.e-gov.go.jp/api/1/lawdata/345AC0000000048`, Art. 30, 30-4, 113, 120-2), US §1201 and the 2024 triennial exemptions via copyright.gov / Federal Register summaries, Capcom Fan Content Guidelines EN + JA pages fetched 2026-12-28.
- Patch: generated from a clean clone, checked on a second clean clone; templates verified by substituting every `$name`.

## 9. Sources

- Korean Copyright Act §104-2 (기술적 보호조치의 무력화 금지): https://elaw.klri.re.kr/kor_service/lawViewMultiContent.do?hseq=68604
- Korean notice exceptions (2024-0004, in force to 2027-01-30): https://www.law.go.kr/LSW/flDownload.do?flSeq=138572991
- Japanese Copyright Act (e-Gov): https://laws.e-gov.go.jp/law/345AC0000000048 — Art. 30(1)(ii), 113(7)
- 17 U.S.C. §1201: https://www.law.cornell.edu/uscode/text/17/1201
- 2024 §1201 exemptions: https://www.copyright.gov/1201/2024/ and https://www.federalregister.gov/documents/2024/10/28/2024-24563
- Capcom Fan Content Guidelines: https://www.capcom-games.com/en/fan-content-guidelines/ · https://www.capcom-games.com/ja-jp/fan-content-guidelines
- Chamberlain v. Skylink, 381 F.3d 1178 (Fed. Cir. 2004); Lexmark v. Static Control, 855 F.3d 1332 (Fed. Cir. 2017) (en banc); Nintendo v. PC Box, C-355/12 (CJEU 2014); MDY v. Blizzard, 629 F.3d 928 (9th Cir. 2010).
- Project: https://github.com/russkysong/kotodana-ace-attorney
