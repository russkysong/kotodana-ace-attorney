# Worker checklist — Kotodana Ace Attorney IP tidy-up

Apply in this order. Everything here is doc/notice work; no behaviour changes.

## 1. Land the patch (5 minutes)

```sh
git clone https://github.com/russkysong/kotodana-ace-attorney
cd kotodana-ace-attorney
git apply --whitespace=nowarn kotodana-legal.patch
git status            # expect: new LEGAL.md, modified README.md, reader/assets/page.html, reader/assets/library.html
git add -A && git commit -m "Add legal notice; tighten README claims; attribution in generated pages"
git push
```

If `git apply` fails (file changed since the review), drop in `LEGAL.md` as-is and make the README/page edits by hand from section 6 of `REPORT.md`.

## 2. Do now, without touching code

- [ ] Display title changed to "Kotodana: an Ace Attorney script reader (unofficial)".
- [ ] Do **not** add any script that extracts the key from `PWAAT.exe`; do not add game automation.
- [ ] Do **not** accept donations, ads, sponsorships or paid builds.
- [ ] Keep `local/`, `output/`, `*.toml` gitignored forever. No built pages hosted, no "script download" releases.
- [ ] Never paste the key values into the repo, Issues, pinned comments or releases.
- [ ] No Capcom art, portraits, fonts or logos; do not write "©CAPCOM" (Capcom's own guidelines ask you not to).
- [ ] Test fixtures stay invented.

## 3. Optional but recommended (needs the owner's go-ahead)

- [ ] **P1 restructure**: remove the decryptor from the repo (delete `ScriptKey`, read pre-decrypted files from `local/decrypted/`, document the container in the README: PBKDF2-HMAC-SHA1 password+salt 1000 rounds 32 B → AES-128-CBC key‖iv, PKCS#7). After this the repository contains nothing that decrypts anything. ~1–2 h. Do it as its own commit so it can be reverted.
- [ ] One-paragraph licensing inquiry to Capcom (licensing window, not support).

## 4. Decisions the worker cannot make

1. Do the P1 restructure, or keep one-tap Trilogy?
2. Rename the displayed product, or keep "Kotodana Ace Attorney"?
3. Contact Capcom, or rely on the takedown promise?
