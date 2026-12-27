# Kotodana Ace Attorney — IP risk review package

Hand-off for whoever does the work. Everything is plain text; nothing here is legal advice.

## What is in this zip

| File | What it is |
|---|---|
| `REPORT.md` | The full report: verdict, what is in the repo, the five-layer analysis, the Korean/Japanese/US statutes quoted from primary text, Capcom's Nov 2025 Fan Content Guidelines, ranked fixes, what the patch changes, how it was verified, sources. |
| `CHECKLIST.md` | One-page task list for the worker: apply the patch, do/don't, optional next step, open decisions. |
| `LEGAL.md` | The drop-in notice file that the patch adds to the repo (same file the patch creates). |
| `kotodana-legal.patch` | `git apply`-able patch for the repo at main (`c06cb0f`): new `LEGAL.md`, README edits, attribution line in the generated pages. |

## Quick apply

```sh
git clone https://github.com/russkysong/kotodana-ace-attorney
cd kotodana-ace-attorney
git apply --whitespace=nowarn kotodana-legal.patch
git add -A && git commit -m "Add legal notice; tighten README claims; attribution in generated pages"
```

The patch was generated from a clean clone of `main` and checked on a second clean clone (`git apply --check`: clean). The two HTML templates it touches are rendered with Python `string.Template`; substitution was verified for every `$name` placeholder.

## The one-paragraph version

Reading the script is fine; the Trilogy's encrypted `.mdt` files are the only real exposure, because Korea, Japan and the US all treat opening that lock as a separate wrong — even on a copy you bought, for your own reading. The key being absent does not help, since the code that uses it is what the statutes call a circumvention device. Recommended next step after this patch: ship no decryptor (user unlocks their own files) and let the unencrypted Investigations Collection carry the project.
