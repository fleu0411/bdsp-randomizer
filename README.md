# BDSP Randomizer

A randomizer for **Pokémon Brilliant Diamond 1.0.0** (Switch, title ID `0100000011D90000`). It outputs a LayeredFS mod for Ryujinx or Atmosphere. Its headline feature is **Universal True-Random Wilds**: every wild battle (grass, caves, water, fishing, Sweet Scent, Poké Radar) rolls a new species at the moment the encounter starts. The interface matches [nds-randomizer](https://github.com/fleu0411/nds-randomizer).

> No game files are included or ever committed. You need your own dump of BD 1.0.0.

## Quick start (Windows)
1. Download `BDSPRandomizer.exe` from the latest Actions artifact or release.
2. Dump RomFS and ExeFS from your game. In Ryujinx: right-click the game, then **Extract Data → RomFS** and **Extract Data → ExeFS**. Put both folders anywhere under one parent folder.
3. Click **Select RomFS / ExeFS Folder…** and pick that parent folder, or drag it onto the window. The folder is searched recursively, and each file gets a badge when it is found:
   - `Dpr/masterdatas`, `Pml/personal_masterdatas` and `Dpr/ev_script`: required.
   - `exefs/main`: needed for true-random wilds, starters, 60 FPS, shiny odds and affection.
   - FieldEncountTable and `ugdata`: optional.
4. Choose a preset (Standard / Easy / Hard / Brutal / Boss Rush / Chaos / Soul Link) or set options per tab, then click **Randomize!**
5. Choose where the mod goes:
   - **Install into Ryujinx** writes to `%APPDATA%\Ryujinx\mods\contents\0100000011d90000\BDSP_Randomizer\`. For a portable Ryujinx, give a custom folder.
   - **Output folder** puts the mod folder wherever you choose.
6. Start a **new save**. `spoiler_log.txt` is written inside the mod folder.

For Atmosphere, copy `BDSP_Randomizer/romfs` to `/atmosphere/contents/0100000011D90000/romfs` and `BDSP_Randomizer/exefs/*.ips` to `/atmosphere/exefs_patches/BDSP_Randomizer/`.

## Command line
```
BDSPRandomizer.exe --cli -i D:\dumps\BD --ryujinx                 # default Ryujinx install
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --preset Chaos --seed 42
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --code BDSR1-....   # settings code from the GUI
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --set shiny=1/100 --set fps60=true
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --difficulty hard --floor-items   # Hard mode + shuffled floor items
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --difficulty brutal --set boss_ev=40  # a mode, then tweak one setting
BDSPRandomizer.exe --cli -i D:\dumps\BD -o out --boss-rush --floor-items random
BDSPRandomizer.exe --cli -i D:\dumps\BD --info                     # show detected files
```
From source: `pip install -r requirements.txt`, then `python BDSPRandomizer.py` (add `--cli …` for the command line).

## What it changes
| Tab | Options |
|---|---|
| Wild | Universal True-Random Wilds (ExeFS code cave); exclude legendaries; generation limit; optional FieldEncountTable / ugdata tables |
| Starters/Statics | random or custom starters (ExeFS, 12 verified sites); basic-only; rival and partner teams follow the starters; static legendaries; gift eggs |
| Trainers | random or similar-BST trainer teams; legendary ban; fully evolved above a level; Battle Tower |
| Difficulty | **Easy / Normal / Hard / Brutal** modes (plus Custom), Boss Rush, rival scaling, boss natures, and every single knob they set (levels, IVs, EVs, extra Pokémon, held items, battle items, AI) |
| Pokemon/Stats/Types | abilities (ban list: Wonder Guard, Truant, Slow Start, Defeatist); types; base stats (shuffle or ±%); catch rate × and Route 201 mercy minimum; EXP × |
| Moves & TMs | learnsets with a STAB bias; 4 moves at level 1; TM compatibility (random or full); trade-evolution fixes; random evolutions |
| Shops & Items | random marts and fixed shops (essentials kept); zero-grind cheap Rare Candy and Ultra Ball; Pickup; **random floor items** (overworld Poké Ball items + hidden items) |
| QoL | 60 FPS; shiny odds (vanilla, 1/1024, 1/512, 1/256, 1/100, 1/50); affection battle effects off; spoiler log |

## Difficulty modes (same four modes as the [NDS randomizer](https://github.com/fleu0411/nds-randomizer))
Picking a mode fills in the settings below it on the **Difficulty** tab; change any one and the mode label turns to *Custom*.

| Mode | What it does |
|---|---|
| Easy | trainers −10% level, 0 IVs / 0 EVs, no trainer held items or battle items |
| Normal | the game as it is |
| Hard | trainers +10% level (bosses +5% more); bosses and the rival get **+1 Pokémon** (max 6), IVs 31, 84 EVs per stat, Sitrus / Lum Berry / Focus Sash, best battle AI; the rival fields 3, 4, 5, then 6 Pokémon |
| Brutal | trainers +20% level (bosses +5% more), IVs 31 and 32 EVs per stat for everyone, best AI for everyone; normal trainers **+1 Pokémon**, bosses and the rival **+2** (max 6), 510 EVs, Leftovers / Life Orb / Focus Sash / Expert Belt / berries, 2 extra Full Restores, good natures |
| Boss Rush | (checkbox) Gym Leaders, rival, Galactic bosses, Elite Four and Champion at Brutal, everyone else at Easy |

"Bosses" = Gym Leaders (and their rematches), Elite Four, Champion (Cynthia), Cyrus and the three Galactic commanders; the rival is treated as a boss. Double battles never change size, extra Pokémon are only ever added to empty team slots (max 6), levels are capped at 100, and the battle AI is only raised to the value the game itself gives its Gym Leaders (`AIBit` 111). All field names were checked against the real `TrainerTable` (see [docs/DIFFICULTY_AND_FLOOR_ITEMS.md](docs/DIFFICULTY_AND_FLOOR_ITEMS.md)).

## Random floor items
Randomizes the Poké Ball items lying in the overworld and the Dowsing Machine hidden items (about 520 spots): **shuffle** keeps the same items but moves them around, **random** draws new items from a safe pool (Poké Balls, medicine, battle items, berries, vitamins / evolution stones / held items, treasure and TM01–TM92; one category is picked first so TMs and berries do not flood the map). Key items, HM01–HM08, the Odd Keystone, the Master Ball and the few scripted spots (Fly, Rock Climb, Galactic Key, Storage Key ...) always stay where the game put them. It patches only the `fld_item` and `hide_item` scripts inside **`Dpr/ev_script`, which the randomizer already requires** - there is no extra file to add. If that file is missing the tool tells you before it starts, and if its layout is not the expected one the floor items are skipped with a note in `spoiler_log.txt`.

## ExeFS / IPS convention
- File: `exefs/F87FC6075104EC4D9642A4AA6BB22216` + 32 zeros + `.ips`. This is the 64-hex build ID. Ryujinx compares names after `TrimEnd('0')`, and Atmosphere uses the full form.
- Format: IPS32. **Offset = RVA in the decompressed .text + 0x100** (the NSO header).
- Every patch checks the original bytes and refuses any other build. Full listing and disassembly: [docs/VERIFICATION.md](docs/VERIFICATION.md).

## Development
```
pip install -r requirements-dev.txt
BDSP_REF=/path/to/your/BD-1.3.0-files pytest -v    # folder with main, masterdatas, personal_masterdatas, ev_script
build_windows.bat                                 # -> dist\BDSPRandomizer.exe
```
Tests that need game files are skipped when no dump is present. CI (`.github/workflows/build-windows.yml`) runs the tests and then builds the one-file windowed exe with PyInstaller.

## Caveats
- Verification so far is static and emulated: Capstone disassembly plus Unicorn execution of the wild hook. It has **not** been boot-tested on Ryujinx or hardware yet, so keep a backup save.
- True-random wilds pick from species 1–493 in their base form. Encounter-only form fields (Unown, Burmy, Shellos) keep the slot's value.
- Static encounters and gift eggs change only the battle or gift species. Overworld models stay vanilla. Statics whose species comes from a variable are left alone.
- Disabling affection also removes the affection EXP bonus. Friendship evolutions are unaffected because they use CoreParam outside battle.
- The shiny threshold also changes which existing PIDs count as shiny.
- Honey Tree species live in the FieldEncountTable bundle, which is only edited when that bundle is in the selected folder.
- The spoiler log shows item numbers, not names.

## v0.1.4: real shinies, ExeFS-only patch, shiny-only updater

- **Real shinies.** Shiny odds no longer raise `CalcTool.IsRareColor` (that made fake shinies: shiny in battle only). The game's own roll loops in `Factory.FixInitSpec` (wild, static, gift, starter, trainer Pokemon) and `EggGenerator.DecideEggParam_RareRnd` (eggs) are hooked: a roll that lands at your odds gets its color_rnd rewritten exactly like the game's `CorrectColorRndForRare`, so it is a genuine shiny everywhere (summary, boxes, PKHeX). Shiny-locked Pokemon stay locked.
- **Update Shiny Patch Only (Keep Save)** button / `--cli --shiny-patch-only 1/256 [--mod FOLDER]`: swaps only the shiny records inside your existing mod's `exefs/<build id>.ips`. Every other patch, your randomized RomFS and your save are untouched. Close and reopen the game in Ryujinx.
- **ExeFS Patch Only** button / `--cli --exefs-only --main exefs/main -o OUT` (or `--ryujinx`): writes just `BDSP_ExeFS_Patch/exefs/<build id>.ips` from the ExeFS options (true-random wilds, 60 FPS, shiny odds, affection, Game Speed). No RomFS needed. Starters are left out (they must match a randomized RomFS).
