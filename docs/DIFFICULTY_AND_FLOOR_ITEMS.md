# Difficulty modes and floor items: what was verified

Checked on a real Brilliant Diamond RomFS dump (`masterdatas`, `personal_masterdatas`, `ev_script`, `english`); the dump itself is never committed.

## TrainerTable (Dpr/masterdatas)
* `TrainerData[707]`: `TypeID` (-> `TrainerType.LabelTrType`, e.g. `DP_Trainers_Type_TR_LEADER1_01`, `BIGFOUR1_01`, `CHAMPION_01`, `GINGALBOSS_01`, `GINGALEADER1_01`, `RIVAL_01`), `FightType` (0 single, 1 double: 26 rows, always exactly 1 Pokémon each), `UseItem1-4`, `AIBit` (values used by the game: 8, 9, 11, 25, 107, 111; every Gym Leader / Elite Four / Champion / Galactic boss uses 111), `HpRecoverFlag` (always 0, untouched).
* `TrainerPoke[707]` rows `P1..P6` x 26 fields: `MonsNo FormNo IsRare Level Sex Seikaku Tokusei Waza1-4 Item Ball Seal TalentHp/Atk/Def/SpAtk/SpDef/Agi EffortHp/Atk/Def/SpAtk/SpDef/Agi`. An empty slot is exactly `{MonsNo 0, Level 0, Sex 3, Ball 28, Seal -1, everything else 0}` (tested). Vanilla IVs are 0 for most trainers and 31 for most bosses; the nature numbers are the standard 0-24 order (Jolly = 13).
* 64 story-boss rows (16 Gym Leader incl. rematches, 12 Elite Four, 3 Champion, 2 Cyrus, 7 Galactic commanders) + 24 rival rows. Held item ids used: Sitrus Berry 158, Lum Berry 157, Focus Sash 275, Leftovers 234, Life Orb 270, Expert Belt 268; Full Restore 23 (names verified against the `english` item name table).

## Floor items (Dpr/ev_script)
* `EvData fld_item`: 288 clean scripts `ev_fld_item_N = [_FLD_ITEM_EVENT item count][_END]` (cmd 187, item and count as float args) + 5 scripted ones (Fly, Rock Climb, Galactic Key, Storage Key, Silk Scarf with flag checks / announcements) that are left alone. The shared script `ev_fld_item2` copies the event's item/count into work 238/239 and runs `_ADD_ITEM_CHK`.
* `EvData hide_item`: 234 scripts `ev_hide_item_N = [_LDVAL work234 item][_LDVAL work235 count][_LDVAL work236 id] ...`; `ev_hide_item_start` copies work 234/235/236 into 238/239/240 and runs `_ADD_ITEM_CHK`. Empty placeholder scripts (234+) are ignored.
* BDSP stores HM01-HM08 as items 420-427 (the `WazaMachine` rows for those items teach Cut, Fly, Surf, Strength, Defog, Rock Smash, Waterfall, Rock Climb), so the TM pool is TM01-TM92 = items 328-419 only. Key items live in `ItemTable.fld_pocket` 8, dummy / Gen 8 / mail / Exp. Share in pocket 9 or price 0; none of those are ever in the pool.
* Safe pool (375 items in the dump): Poké Balls 13 (not Master / Safari / Cherish), medicine 29, battle items 13, berries 64, held / evolution / vitamin items 149 (not Odd Keystone), treasure 15, TM01-TM92 92.
* Every other object in `ev_script` is bit-for-bit identical after the patch (tested), and the rewritten bundle reloads cleanly.
