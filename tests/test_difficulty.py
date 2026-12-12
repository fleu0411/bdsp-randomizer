"""Difficulty modes: options, presets, CLI and the trainer engine on a synthetic TrainerTable (no game files needed)."""
import copy, json, os, pytest
from synth import make_randomizer, make_table, team_of, slot
from bdsprand import difficulty as D
from bdsprand.options import Options, PRESETS, preset
from bdsprand.cli import build_options, main as cli_main
import argparse

def test_every_mode_is_a_complete_valid_knob_set():
    assert D.MODES == ("easy", "normal", "hard", "brutal")
    for m in D.MODES:
        vals = D.MODE_VALUES[m]
        assert set(vals) == set(D.KNOBS), m
        o = Options.from_dict({"difficulty": m})
        assert o.difficulty == m
        for k, v in vals.items(): assert getattr(o, k) == v, (m, k)
        assert o.normalized().to_dict() == o.to_dict()           # nothing out of range
        assert D.matching_mode(o.to_dict()) == m
        assert D.DESCRIPTIONS[m]
    assert D.DESCRIPTIONS["custom"]
    assert D.MODE_VALUES["normal"] == D.NEUTRAL and not D.is_active(Options())

def test_modes_scale_up_monotonically():
    e, n, h, b = (D.MODE_VALUES[m] for m in D.MODES)
    assert e["trainer_level_pct"] < n["trainer_level_pct"] < h["trainer_level_pct"] < b["trainer_level_pct"]
    assert h["boss_team_add"] < b["boss_team_add"] and b["trainer_team_add"] > h["trainer_team_add"] == 0
    assert 0 <= e["boss_iv"] < h["boss_iv"] <= b["boss_iv"] == 31
    assert h["boss_ev"] * 6 <= 510 and b["boss_ev"] * 6 <= 510 and b["trainer_ev"] * 6 <= 510
    assert e["trainer_remove_items"] and not h["trainer_remove_items"]

def test_field_names_exist_in_real_trainer_schema():
    # names taken from the real BDSP TrainerTable (see tests/test_difficulty_reference.py for the live check)
    assert set(D.IV_KEYS) == {"Talent" + s for s in ("Hp", "Atk", "Def", "SpAtk", "SpDef", "Agi")}
    assert set(D.EV_KEYS) == {"Effort" + s for s in ("Hp", "Atk", "Def", "SpAtk", "SpDef", "Agi")}
    assert len(D.SLOT_KEYS) == 26 and D.EMPTY_SLOT["Ball"] == 28 and D.EMPTY_SLOT["Seal"] == -1 and D.EMPTY_SLOT["Sex"] == 3

def test_preset_and_partial_dict_defaults():
    assert preset("Hard", 1).difficulty == "hard" and preset("Hard", 1).boss_team_add == 1
    assert preset("Boss Rush", 1).boss_rush and preset("Boss Rush", 1).difficulty == "custom"
    o = Options.from_dict({"difficulty": "brutal", "boss_ev": 10})        # explicit key wins over the mode default
    assert o.boss_ev == 10 and o.trainer_iv == 31
    for name in PRESETS:
        o = preset(name, 7)
        assert Options.from_code(o.code()).to_dict() == o.to_dict()
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name, d in PRESETS.items():     # presets/*.json shipped in the exe match the built-in presets
        with open(os.path.join(here, "presets", name.replace(" ", "_") + ".json")) as f:
            assert json.load(f) == d

def test_old_settings_codes_still_load():
    old = Options().to_dict()
    for k in ("difficulty", "boss_rush", "rival_scaling", "trainer_iv", "boss_iv", "trainer_ev", "boss_ev", "trainer_team_add", "boss_team_add",
              "boss_held", "trainer_battle_items", "boss_heal_items", "trainer_ai", "boss_natures", "floor_items", "floor_item_mode"):
        old.pop(k)
    o = Options.from_dict(old)
    assert o.difficulty == "normal" and o.trainer_iv == -1 and not o.floor_items and o.floor_item_mode == "shuffle"

def test_bad_values_rejected_and_clamped():
    with pytest.raises(ValueError): Options.from_dict({"difficulty": "nightmare"})
    with pytest.raises(ValueError): Options.from_dict({"boss_held": "legendary"})
    with pytest.raises(ValueError): Options.from_dict({"floor_item_mode": "chaos"})
    o = Options.from_dict({"boss_ev": 999, "trainer_iv": 99, "trainer_team_add": 40, "trainer_level_pct": -900})
    assert (o.boss_ev, o.trainer_iv, o.trainer_team_add, o.trainer_level_pct) == (85, 31, 5, -50)

def _args(argv):
    p = argparse.Namespace(code=None, preset_file=None, preset="Standard", seed=1, set=None, difficulty=None, boss_rush=False, rival_scaling=False, floor_items=None)
    for k, v in argv.items(): setattr(p, k, v)
    return p

def test_cli_difficulty_flags():
    o = build_options(_args({"difficulty": "hard", "set": ["boss_ev=40"], "floor_items": "random"}))
    assert o.difficulty == "hard" and o.boss_ev == 40 and o.boss_team_add == 1 and o.floor_items and o.floor_item_mode == "random"
    o = build_options(_args({"set": ["difficulty=brutal", "trainer_iv=10"]}))       # --set difficulty loads defaults first, other --set wins
    assert o.difficulty == "brutal" and o.trainer_iv == 10 and o.boss_team_add == 2
    assert build_options(_args({"boss_rush": True})).boss_rush
    with pytest.raises(SystemExit): build_options(_args({"set": ["difficulty=bogus"]}))
    assert cli_main(["--print-code", "--difficulty", "brutal", "--seed", "3"]) == 0

def test_nature_choice():
    assert D.nature_for((50, 120, 60, 100, 40, 60)) == D.NATURE_JOLLY
    assert D.nature_for((50, 120, 60, 60, 40, 60)) == D.NATURE_ADAMANT
    assert D.nature_for((50, 40, 60, 100, 120, 60)) == D.NATURE_TIMID
    assert D.nature_for((50, 40, 60, 50, 120, 60)) == D.NATURE_MODEST
    assert D.nature_for((70, 70, 70, 90, 70, 70)) in (D.NATURE_HASTY, D.NATURE_NAIVE)

# ---------------- engine on the synthetic table ----------------
def run(**kw):
    tab, vanilla = make_table()
    o = Options(seed=11, trainers=False, starters=False, **kw)
    if "difficulty" in kw: o.apply_difficulty(kw["difficulty"])
    R = make_randomizer(o, tab)
    R.do_trainers()
    return R, tab, vanilla

def check_sane(tab, R):
    P = R.P
    for i, (d, p) in enumerate(zip(tab["TrainerData"], tab["TrainerPoke"])):
        team = team_of(p)
        assert len(team) <= 6
        n = len(team)
        for k in range(1, 7):                    # dense: filled slots first, the rest exactly the empty template
            slot_k = {kk: p[f"P{k}{kk}"] for kk in D.SLOT_KEYS}
            if k > n: assert slot_k == D.EMPTY_SLOT
        for m in team:
            assert 1 <= m["MonsNo"] <= 493 and P[m["MonsNo"]]["valid_flag"]
            assert 1 <= m["Level"] <= 100
            assert all(0 <= m[k] <= 31 for k in D.IV_KEYS) and all(0 <= m[k] <= 252 for k in D.EV_KEYS)
            assert m["Waza1"] > 0 or m["Waza2"] == 0
        assert d["AIBit"] in (8, 9, 11, 25, 107, 111)

def test_normal_changes_nothing():
    R, tab, vanilla = run()
    assert tab == make_table()[0]

@pytest.mark.parametrize("mode", D.MODES)
def test_modes_sane_and_scaled(mode):
    R, tab, vanilla = run(difficulty=mode)
    check_sane(tab, R)
    td, tp = tab["TrainerData"], tab["TrainerPoke"]
    prof = D.MODE_VALUES[mode]
    for i in range(1, 13):
        team, van = team_of(tp[i]), vanilla[i]
        boss = i in (1, 7, 8, 9, 10, 2, 3, 4, 11)       # leader, E4, champion, Cyrus, commander, rival
        if i == 6:                                        # double battle: size never changes
            assert len(team) == len(van)
        else:
            add = prof["boss_team_add"] if boss else prof["trainer_team_add"]
            want = min(6, len(van) + add)
            if boss and prof["rival_scaling"] and i in (2, 3, 4, 11): want = max(want, min(6, 3 + (0 if i < 5 else 1)))
            assert len(team) == want, (mode, i)
        # original Pokemon are still there (extras are added in front)
        assert [m["MonsNo"] for m in team][-len(van):] == [m["MonsNo"] for m in van]
        for m in team:
            iv = prof["boss_iv"] if boss and prof["boss_iv"] >= 0 else prof["trainer_iv"]
            if iv >= 0: assert all(m[k] == iv for k in D.IV_KEYS)
    # AI: bosses get the game's own max AI, the odd (25) trainer is never touched
    assert td[12]["AIBit"] == 25 and td[6]["AIBit"] == 9
    if prof["trainer_ai"] in ("bosses", "all"): assert td[2]["AIBit"] == 111 and td[11]["AIBit"] == 111
    if prof["trainer_ai"] == "all": assert td[5]["AIBit"] == 111
    if prof["trainer_ai"] != "all": assert td[5]["AIBit"] == 9
    if mode == "easy":
        assert all(td[i][f"UseItem{k}"] == 0 for i in range(13) for k in range(1, 5))
        assert all(m["Item"] == 0 for p in tp for m in team_of(p))
    if mode == "brutal":
        assert [td[1][f"UseItem{k}"] for k in range(1, 5)] == [23, 23, 0, 0]
        assert td[6]["UseItem1"] == 0                     # double battles get no extra items
        for i in (1, 8, 9):
            for m in team_of(tp[i]):
                assert m["Item"] in D.HELD_BEST and m["Seikaku"] in (13, 3, 10, 15, 11, 14)
        assert sum(m[k] for m in team_of(tp[1]) for k in D.EV_KEYS) == 6 * 85 * len(team_of(tp[1]))
    if mode == "hard":
        assert [td[1][f"UseItem{k}"] for k in range(1, 5)] == [0, 0, 0, 0]
        for m in team_of(tp[1]): assert m["Item"] in D.HELD_GOOD and sum(m[k] for k in D.EV_KEYS) == 6 * 84
        e4 = team_of(tp[7])
        assert [m["EffortHp"] for m in e4[1:]] == [252] * 5 and e4[0]["EffortHp"] == 84        # a stronger vanilla spread is never lowered; the added Pokemon gets the flat spread
    # levels
    for i in (1, 5, 8):
        lv = [m["Level"] for m in team_of(tp[i])][-len(vanilla[i]):]
        for a, b in zip(lv, [m["Level"] for m in vanilla[i]]):
            assert (a < b) if mode == "easy" else (a == b) if mode == "normal" else (a > b)

def test_rival_scaling_consistent_across_starter_variants():
    R, tab, vanilla = run(rival_scaling=True)
    tp = tab["TrainerPoke"]
    assert len(team_of(tp[2])) == len(team_of(tp[3])) == len(team_of(tp[4])) == 3       # first battle: 2 -> 3
    assert len(team_of(tp[11])) == 4                                                    # second: already 4
    assert len(team_of(tp[5])) == 1 and len(team_of(tp[1])) == 3                        # nobody else touched

def test_boss_rush_splits_bosses_from_everyone_else():
    R, tab, vanilla = run(boss_rush=True)
    check_sane(tab, R)
    tp, td = tab["TrainerPoke"], tab["TrainerData"]
    assert len(team_of(tp[1])) == 5 and len(team_of(tp[8])) == 6 and len(team_of(tp[5])) == 1
    assert all(m["TalentHp"] == 31 for m in team_of(tp[1])) and all(m["TalentHp"] == 0 for m in team_of(tp[5]))
    assert team_of(tp[5])[0]["Level"] < vanilla[5][0]["Level"] < team_of(tp[1])[-1]["Level"] + 100
    assert team_of(tp[1])[-1]["Level"] > vanilla[1][-1]["Level"] and td[5]["AIBit"] == 9

def test_difficulty_works_with_random_trainers_and_stays_deterministic():
    def go(seed):
        tab = make_table()[0]
        o = Options(seed=seed, trainers=True, starters=False, trainer_mode="random").apply_difficulty("brutal")
        R = make_randomizer(o, tab); R.do_trainers(); check_sane(tab, R)
        return json.dumps(tab, sort_keys=True)
    assert go(5) == go(5) and go(5) != go(6)

def test_legendary_ban_respected_by_added_pokemon():
    from bdsprand.species import LEGENDARY
    R, tab, vanilla = run(difficulty="brutal", trainer_legendaries=False, trainer_max_gen=2)
    from bdsprand.species import gen_of
    for i in (1, 7, 8):
        van = {m["MonsNo"] for m in vanilla[i]}
        for m in team_of(tab["TrainerPoke"][i]):
            if m["MonsNo"] not in van: assert m["MonsNo"] not in LEGENDARY and gen_of(m["MonsNo"]) <= 2
