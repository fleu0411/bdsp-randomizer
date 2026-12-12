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
4. Choose a preset (Standard / Chaos / Soul Link) or set options per tab, then click **Randomize!**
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
BDSPRandomizer.exe --cli -i D:\dumps\BD --info                     # show detected files
```
From source: `pip install -r requirements.txt`, then `python BDSPRandomizer.py` (add `--cli …` for the command line).

## What it changes
| Tab | Options |
|---|---|
| Wild | Universal True-Random Wilds (ExeFS code cave); exclude legendaries; generation limit; optional FieldEncountTable / ugdata tables |
| Starters/Statics | random or custom starters (ExeFS, 12 verified sites); basic-only; rival and partner teams follow the starters; static legendaries; gift eggs |
| Trainers & Difficulty | random or similar-BST trainer teams; legendary ban; fully evolved above a level; level %; extra % for bosses; Battle Tower |
| Pokemon/Stats/Types | abilities (ban list: Wonder Guard, Truant, Slow Start, Defeatist); types; base stats (shuffle or ±%); catch rate × and Route 201 mercy minimum; EXP × |
| Moves & TMs | learnsets with a STAB bias; 4 moves at level 1; TM compatibility (random or full); trade-evolution fixes; random evolutions |
| Shops & Items | random marts and fixed shops (essentials kept); zero-grind cheap Rare Candy and Ultra Ball; Pickup |
| QoL | 60 FPS; shiny odds (vanilla, 1/1024, 1/512, 1/256, 1/100); affection battle effects off; spoiler log |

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
