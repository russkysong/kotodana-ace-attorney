# Kotodana Ace Attorney

Read the original Japanese scripts of the Ace Attorney games in your browser, with furigana, Korean word meanings and a word notebook. You build the reader on your own computer from your own copy of the game.

An unofficial fan project: Capcom has not made it or approved it. [LEGAL.md](LEGAL.md) says what it claims and what it does not.

It covers five games in two Steam collections:

| Steam collection | Games | Extra step |
| --- | --- | --- |
| [Ace Attorney Investigations Collection](https://store.steampowered.com/app/2401970/) | 1 and 2 | None |
| [Phoenix Wright: Ace Attorney Trilogy](https://store.steampowered.com/app/787480/) | 1, 2 and 3 | Needs you to unlock its files first ([see below](#ace-attorney-trilogy)) |

**Word meanings are in Korean.** Menus and buttons are in Japanese and Korean.

![A scene with furigana, and a word card with the reading and the Korean meaning](docs/word-card.png)

![A line of testimony with its press button](docs/testimony.png)

<img src="docs/phone.png" width="320" alt="The reader on a phone">

Lines in these pictures are from Capcom's videos: [Investigations promotion video](https://www.youtube.com/watch?v=CHp0DSVqk-w) (1:28), [Investigations launch trailer](https://www.youtube.com/watch?v=dGgbYI98p28) (0:17), [series introduction video](https://www.youtube.com/watch?v=J0HHlCcfjuw) (6:08) and [Trilogy update trailer](https://www.youtube.com/watch?v=jXMpyJwJ0dk) (1:40). They are quoted only to show what the reader does; the text belongs to Capcom.

## What you can do

- Tap a word to see its reading and meaning, or open it in the Naver dictionary.
- Show furigana all the time, or only on the word you touch.
- Save words to a notebook, and export it as a file. It is stored in your browser.
- Search the script of a case.
- Read testimony with each press and its answer in place.
- Hear a word with your computer's Japanese voice.

## What you need

- One or both Steam collections above, installed on your computer.
- [Python 3.13](https://www.python.org/downloads/). Version 3.14 does not work yet.
- About 600 MB of free space besides the game.
- An internet connection for the first setup.

Only the Steam versions work. Switch, PlayStation, Xbox and phone versions do not.

| Computer | Status |
| --- | --- |
| Mac with Apple silicon | Tested. Not tried yet on a Mac without Python |
| Windows 10 or 11 | Not tested yet |
| Linux | Not tested yet |

## Build it

1. Install the game in Steam. On a Mac, follow [Getting the game files on a Mac](#getting-the-game-files-on-a-mac) instead.
2. On this page, choose **Code**, then **Download ZIP**, and unzip it.
3. Open the start file: `start-windows.bat` on Windows, `start-mac.command` on a Mac. The Windows file has not been tested yet.
4. If it does not find a game, paste the folder yourself, or press Enter to skip that collection.
5. Wait for the build. The list of games then opens in your browser.

The first setup installs about 300 MB of packages. After that, each game takes up to a minute and a half on an Apple M4 Mac.

To read again later, open the start file. It does not rebuild games that are already done.

The contents pages list every chapter, so later chapter names can spoil the story.

### Where Steam puts the games

On Windows, unless you chose another library folder:

```text
C:\Program Files (x86)\Steam\steamapps\common\Ace Attorney Investigations Collection
C:\Program Files (x86)\Steam\steamapps\common\Phoenix Wright Ace Attorney Trilogy
```

To check, right-click the game in Steam and choose **Manage**, then **Browse local files**.

### Getting the game files on a Mac

Steam does not install these games on a Mac, but it can download the Windows files of games you own.

1. Open `steam://open/console` in your browser. Steam opens a **Console** tab.
2. Enter the line for your collection:

   ```text
   download_depot 2401970 2401971
   download_depot 787480 787481
   ```

   The first is Investigations (7.2 GB), the second is the Trilogy (2.7 GB).
3. Wait until the console says the download is complete. It shows no progress bar.

The files go here:

```text
~/Library/Application Support/Steam/Steam.AppBundle/Steam/Contents/MacOS/steamapps/content/
```

## Ace Attorney Trilogy

The Trilogy is optional. Its script files are locked by Capcom, and this project does not unlock them and contains nothing that does. Without unlocked files the Trilogy is skipped, and Investigations, whose scripts are not locked, still builds.

If you want the Trilogy, unlock its files yourself, with your own copy of the game and software this project does not supply, and put them here:

```text
local/decrypted/GS1/   the unlocked files from the game's GS1/scenario folder
local/decrypted/GS2/   the same for GS2
local/decrypted/GS3/   the same for GS3
```

That is `sc*_text.mdt`, `sys_mes.mdt`, `gs1_ba.bin` and `gs1_sel.bin` (GS2, GS3 likewise), taken from `PWAAT_Data/StreamingAssets/GS1/scenario` in the game's files. Opening a lock on a copy you own counts as a separate act from reading the work in Korea, Japan and the United States, so it is left for you to decide ([LEGAL.md](LEGAL.md) sets out the rules).

For reference, the container: a PBKDF2-HMAC-SHA1 key from the password and salt (1000 rounds, 32 bytes) gives an AES-128 key (first 16 bytes) and IV (last 16 bytes); the files are AES-128-CBC with PKCS#7 padding.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| Not found in Steam's usual folders | Paste the folder that contains `GK12.exe` (Investigations) or `PWAAT.exe` (Trilogy). |
| This game version is not supported | The game was updated. Check here for a newer release of this project. |
| Trilogy was not built: its script files are locked | Expected unless you unlocked them yourself (see [Ace Attorney Trilogy](#ace-attorney-trilogy)). Investigations is not affected. |
| macOS will not open the start file | Open **System Settings**, then **Privacy & Security**, and choose **Open Anyway**. |
| Python 3.13 not found | Install it from the link above, then open the start file again. |

## What is in this project

It has the code that builds the reader, our own word notes and open dictionary data. It has no game script, pictures, sound, key or game file. The pages you build contain your game's script. They stay in `output/`, which git ignores. They are for your own reading, so please do not publish them.

## Dictionary data

| Data | Source | Licence |
| --- | --- | --- |
| Common word meanings | [JMdict](https://www.edrdg.org/jmdict/j_jmdict.html) by EDRDG; Korean written for [Kotodana](https://github.com/russkysong/kotodana) | CC BY-SA 4.0 |
| Other word meanings | JMdict; translated from English to Korean by machine | CC BY-SA 4.0 |
| Korean readings of kanji | [KANJIDIC2](https://www.edrdg.org/wiki/index.php/KANJIDIC_Project) by EDRDG, with Korean readings by Charles Muller; [Unihan](https://www.unicode.org/charts/unihan.html) | CC BY-SA 4.0; Unicode License v3 |
| Names, notes and corrections | This project | CC BY-SA 4.0 for our own notes; entries naming Capcom's characters and terms are not ours to license ([LEGAL.md](LEGAL.md)) |

`NOTICE` and `data/SOURCES.json` list every file and what was changed.

## Licence

Code: Apache License 2.0. Word data: CC BY-SA 4.0.

## Unofficial fan project

This project is not made, approved or endorsed by Capcom. Ace Attorney, 逆転裁判 and Phoenix Wright are trademarks of Capcom; the games and their scripts belong to Capcom. It is an individual, non-commercial work, and follows [Capcom's Fan Content Guidelines](https://www.capcom-games.com/en/fan-content-guidelines/) where they apply. No Capcom logo and no game title logo is used.

Nothing of the game is distributed here: no script, pictures, sound, files or key. What you build from your own copy stays in `output/`; please do not publish it.

This project will be taken down, or the part objected to removed, if Capcom asks. [LEGAL.md](LEGAL.md) sets out what is claimed and what is not.
