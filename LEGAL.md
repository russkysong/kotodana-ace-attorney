# Notices

Kotodana Ace Attorney is an unofficial fan project. Capcom has not made it, approved it or endorsed it.

## Whose work this is

Ace Attorney, 逆転裁判 (Gyakuten Saiban), Phoenix Wright, and the characters, stories, music and Japanese scripts in them belong to Capcom.

## What this project is

A reader for the Japanese script of games you own. It keeps no script of its own: when you build, the reader reads the script out of your installed copy of the game, and the pages it writes stay in `output/` on your computer.

## What is not here

No game script, no game pictures, no sound, no game files. No key for the Trilogy: the two values in `local/settings.toml` are yours to add, and are not part of this project in the repository or in any release.

Some of Capcom's short text does appear, because the reader needs the games' labels to show them: the case titles (`investigations/tables/cases.json`), the names of people and things (`data/ours/character_names.json`, `investigations/tables/object_names.json`) and the terms in the notes (`data/ours/glossary_*_ko.json`). No dialogue is stored here.

## What you may do with what you build

Read it, search it, save words from it, on your own computer, for your own study. Those pages are Capcom's script put on the screen for you, so please do not publish them, sell them or put them on a web site.

## Notes in `data/ours`

`data/ours` holds notes written for this project: readings, spellings, word senses and explanations. Entries that name Capcom's characters, places, events and terms are notes about the games, made to be read alongside them; they are not claimed as original work, and the CC BY-SA 4.0 licence on the word data does not cover them. The rest of `data/ours` and the open dictionary data are licensed as the NOTICE says.

## The Trilogy's lock

The Trilogy's script files (`.mdt`) are encrypted by Capcom. The Investigations Collection's are not. To read the Trilogy you put its key in `local/settings.toml` yourself. The reader does not ship the key, look it up for you, or take it out of the game; it only uses the two values you type in.

In some countries, opening a lock is a separate act from reading the work it guards, even on a copy you bought. Korea (저작권법 제104조의2) forbids opening it without authority and has no exception for private use. Japan (著作権法 第30条第1項第2号, 第113条第7項) keeps copies made by opening a lock out of the private-use exception and treats distributing the code that opens it as an infringement. The United States (17 U.S.C. §1201) forbids it, and none of the current exemptions covers reading a script. Whether any of that reaches you is yours to judge, and is why the Trilogy step is optional: skip it, and the Investigations Collection reads with no key and no lock at all.

## Screenshots

The pictures in `docs/` show the reader. A few lines of the games' text appear in them, to show what the reader does. That text belongs to Capcom and is quoted only for that purpose.

## Trademarks

Ace Attorney, 逆転裁判 and Phoenix Wright are trademarks of Capcom, used here only to say which games the reader reads. No Capcom logo and no game title logo is used, and nothing here is presented as official.

## Capcom's Fan Content Guidelines

Capcom published [Fan Content Guidelines](https://www.capcom-games.com/en/fan-content-guidelines/) in November 2025. This is an individual, non-commercial work that says it is based on Capcom's property and uses none of Capcom's logos, which is what those guidelines ask for. They do not speak to the Trilogy's lock, and they leave out works that use Capcom's material as it is; the reader is offered as a study tool, not as a derivative work of its own.

## Removal

This project will be taken down, or the part objected to removed, if Capcom asks. One person runs it; write through the repository's issues.

## Not legal advice

This file says what the project claims and what it does not claim. It is not legal advice to you.
