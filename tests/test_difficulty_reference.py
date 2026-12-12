"""Difficulty modes against the real BDSP TrainerTable (skipped when no dump is present)."""
import collections, copy, os
import pytest
from conftest import needs_ref, REF
from bdsprand import difficulty as D
from bdsprand.options import Options
from bdsprand.randomizer import Randomizer, randomize
from bdsprand.detect import detect
from bdsprand.bundles import Bundle

pytestmark = needs_ref

@pytest.fixture(scope="module")
def files(): return detect(REF)

@pytest.fixture(scope="module")
def vanilla():
    return Bundle(os.path.join(REF, "masterdatas")).get("TrainerTable")

def build(files, mode=None, **kw):
    o = Options(seed=21, trainers=False, starters=False, wild_true_random=False, wild_tables=False, **kw)
    if mode: o.apply_difficulty(mode)
    R = Randomizer(files, o, lambda s: None); R.do_trainers()
    return R, R.md.get("TrainerTable")

def team(tp): return [{k: tp[f"P{n}{k}"] for k in D.SLOT_KEYS} for n in range(1, 7) if tp[f"P{n}MonsNo"] > 0]
def labels(tab): return {t["TrainerID"]: t["LabelTrType"].replace("DP_Trainers_Type_TR_", "") for t in tab["TrainerType"]}
def kind(lab):
    if lab is None: return "none"
    if lab.startswith("RIVAL"): return "rival"
    return "boss" if any(k in lab for k in ("LEADER", "BIGFOUR", "CHAMPION", "GINGALBOSS")) else "normal"

def test_schema_matches_slot_template(vanilla):
    row = vanilla["TrainerPoke"][1]
    expect = {"ID"} | {f"P{n}{k}" for n in range(1, 7) for k in D.SLOT_KEYS}
    assert set(row) == expect
    for d in vanilla["TrainerData"][:3]:
        assert {"TypeID", "FightType", "AIBit", "UseItem1", "UseItem2", "UseItem3", "UseItem4"} <= set(d)
    empties = [{k: p[f"P{n}{k}"] for k in D.SLOT_KEYS} for p in vanilla["TrainerPoke"] for n in range(1, 7) if p[f"P{n}MonsNo"] == 0]
    assert empties and all(e == D.EMPTY_SLOT for e in empties)            # our empty-slot template == the game's own
    assert {d["AIBit"] for d in vanilla["TrainerData"]} <= {8, 9, 11, 25, 107, 111}
    assert set(D.AI_UPGRADABLE) <= {d["AIBit"] for d in vanilla["TrainerData"]} and D.AI_FULL in {d["AIBit"] for d in vanilla["TrainerData"]}

def test_boss_detection_covers_all_the_story_bosses(vanilla):
    lab = labels(vanilla); c = collections.Counter(lab.get(d["TypeID"], "").split("_")[0] for d in vanilla["TrainerData"])
    for l in ("LEADER1", "LEADER2", "LEADER3", "LEADER4", "LEADER5", "LEADER6", "LEADER7", "LEADER8", "BIGFOUR1", "BIGFOUR2", "BIGFOUR3", "BIGFOUR4", "CHAMPION",
              "GINGALBOSS", "GINGALEADER1", "GINGALEADER2", "GINGALEADER3", "RIVAL"):
        assert c[l] >= 2, l
    assert sum(1 for d in vanilla["TrainerData"] if kind(lab.get(d["TypeID"])) in ("boss", "rival")) == 64   # 40 boss rows + 24 rival rows

def test_normal_is_vanilla(files, vanilla):
    R, tab = build(files)
    assert tab["TrainerData"] == vanilla["TrainerData"] and tab["TrainerPoke"] == vanilla["TrainerPoke"]

@pytest.mark.parametrize("mode", D.MODES)
def test_real_table_invariants_per_mode(files, vanilla, mode):
    R, tab = build(files, mode)
    lab, prof = labels(tab), D.MODE_VALUES[mode]
    van_moves = {p0[f"P{n}Waza{j}"] for p0 in vanilla["TrainerPoke"] for n in range(1, 7) for j in range(1, 5)}
    waza_ok = {w["wazaNo"] for w in R.W if w["isValid"]} | {0} | van_moves          # added Pokemon only get valid level-up moves; vanilla sets are left as the game has them
    sizes = collections.Counter()
    assert len(tab["TrainerData"]) == len(vanilla["TrainerData"]) == 707
    for i, (d, p, d0, p0) in enumerate(zip(tab["TrainerData"], tab["TrainerPoke"], vanilla["TrainerData"], vanilla["TrainerPoke"])):
        t, t0 = team(p), team(p0)
        k = kind(lab.get(d["TypeID"]))
        assert d["FightType"] == d0["FightType"] and d["TypeID"] == d0["TypeID"] and d["NameLabel"] == d0["NameLabel"]
        assert 0 <= len(t) <= 6 and (len(t0) > 0) == (len(t) > 0)
        assert d["AIBit"] in (8, 9, 11, 25, 107, 111) and all(d[f"UseItem{j}"] in (0, 23) or d[f"UseItem{j}"] == d0[f"UseItem{j}"] for j in range(1, 5))
        if d["FightType"] != 0 or d["TypeID"] < 0:
            assert len(t) == len(t0)                                    # doubles / dummy rows keep their size
        else:
            add = prof["boss_team_add"] if k in ("boss", "rival") else prof["trainer_team_add"]
            floor_ = min(6, len(t0) + add)
            assert len(t) >= floor_ and (len(t) == floor_ or k == "rival"), (i, k, len(t0), len(t))
            if k == "normal": assert len(t) == floor_
        sizes[(k, len(t) - len(t0))] += 1
        for n in range(len(t) + 1, 7): assert {kk: p[f"P{n}{kk}"] for kk in D.SLOT_KEYS} == D.EMPTY_SLOT
        for m in t:
            assert 1 <= m["MonsNo"] <= 493 and R.P[m["MonsNo"]]["valid_flag"] and 1 <= m["Level"] <= 100
            assert all(0 <= m[x] <= 31 for x in D.IV_KEYS) and all(0 <= m[x] <= 252 for x in D.EV_KEYS)
            assert m["Waza1"] in waza_ok and m["Waza2"] in waza_ok and m["Waza3"] in waza_ok and m["Waza4"] in waza_ok and 0 <= m["Seikaku"] < 25
            assert m["Item"] == 0 or R.pm.get("ItemTable")["Item"][m["Item"]]["no"] == m["Item"]
            if k in ("boss", "rival") and prof["boss_iv"] >= 0: assert all(m[x] == prof["boss_iv"] for x in D.IV_KEYS)
            if k == "normal" and prof["trainer_iv"] >= 0: assert all(m[x] == prof["trainer_iv"] for x in D.IV_KEYS)
        if mode == "hard" and k in ("boss", "rival"):
            assert all(m["Item"] in D.HELD_GOOD or m["Item"] in {x["Item"] for x in t0} for m in t)
            assert d["AIBit"] == 111
        if mode == "brutal":
            if k in ("boss", "rival"): assert d["AIBit"] == 111 and all(m["Item"] in D.HELD_BEST or m["Item"] in {x["Item"] for x in t0} for m in t)
            if d["FightType"] == 0 and d0["AIBit"] in D.AI_UPGRADABLE: assert d["AIBit"] == 111
            if k in ("boss", "rival") and d["FightType"] == 0: assert sum(1 for j in range(1, 5) if d[f"UseItem{j}"] == 23) >= min(2 + sum(1 for j in range(1, 5) if d0[f"UseItem{j}"] == 23), 4) or all(d[f"UseItem{j}"] for j in range(1, 5))
        if mode == "easy": assert all(d[f"UseItem{j}"] == 0 for j in range(1, 5)) and all(m["Item"] == 0 for m in t)
        if mode == "normal": assert (d, p) == (d0, p0)
    if mode in ("hard", "brutal"):
        assert sum(v for (kk, dz), v in sizes.items() if kk == "boss" and dz >= 1) >= 20      # most bosses really got bigger teams (the rest were already at 6)
        assert sizes[("boss", 1 if mode == "hard" else 2)] >= 10
    if mode == "brutal": assert sizes[("normal", 1)] > 300

def test_hard_and_brutal_are_stronger_than_vanilla_and_easy_weaker(files, vanilla):
    def power(tab):
        tot = 0
        for p in tab["TrainerPoke"]:
            for m in team(p): tot += m["Level"] + sum(m[k] for k in D.IV_KEYS) / 6 + sum(m[k] for k in D.EV_KEYS) / 60
        return tot
    res = {m: power(build(files, m)[1]) for m in D.MODES}
    assert res["easy"] < res["normal"] < res["hard"] < res["brutal"]

def test_rival_ladder_and_boss_rush(files, vanilla):
    R, tab = build(files, "hard")
    lab = labels(tab)
    rivals = sorted(((max(m["Level"] for m in team(p0)), i) for i, (d, p0) in enumerate(zip(vanilla["TrainerData"], vanilla["TrainerPoke"])) if lab.get(d["TypeID"], "").startswith("RIVAL")))
    assert len(rivals) == 24
    first = team(tab["TrainerPoke"][176])
    assert len(first) >= 3 and all(len(team(tab["TrainerPoke"][i])) == len(first) for i in (177, 178))      # all three starter variants identical in size
    R, tab = build(files, boss_rush=True)
    for i, (d, p) in enumerate(zip(tab["TrainerData"], tab["TrainerPoke"])):
        k = kind(lab.get(d["TypeID"]))
        t = team(p)
        if k in ("boss", "rival") and d["FightType"] == 0: assert all(m["TalentAtk"] == 31 for m in t) and len(t) >= min(6, len(team(vanilla["TrainerPoke"][i])) + 2)
        if k == "normal": assert all(m["TalentAtk"] == 0 for m in t) and d["AIBit"] == vanilla["TrainerData"][i]["AIBit"] and not any(d[f"UseItem{j}"] for j in range(1, 5))

@pytest.mark.parametrize("mode", ["hard", "brutal"])
def test_difficulty_with_randomized_trainers_and_file_roundtrip(files, vanilla, tmp_path, mode):
    o = Options(seed=77, trainers=True, trainer_mode="similar", wild_tables=False, wild_true_random=False).apply_difficulty(mode)
    mod, written = randomize(REF, o, out_root=str(tmp_path), progress=lambda s: None)
    path = os.path.join(mod, "romfs", "Data", "StreamingAssets", "AssetAssistant", "Dpr", "masterdatas")
    tab = Bundle(path).get("TrainerTable")                                  # re-read the packed bundle
    R = Randomizer(files, Options(), lambda s: None)
    lab = labels(tab)
    bad = []
    for i, (d, p, p0) in enumerate(zip(tab["TrainerData"], tab["TrainerPoke"], vanilla["TrainerPoke"])):
        for m in team(p):
            if not (1 <= m["MonsNo"] <= 493 and 1 <= m["Level"] <= 100 and R.P[m["MonsNo"]]["valid_flag"] and m["Tokusei"] > 0): bad.append(i)
        assert len(team(p)) >= len(team(p0))
    assert not bad
    log = open(os.path.join(mod, "spoiler_log.txt"), encoding="utf-8").read()
    assert "== Difficulty ==" in log and f"Mode: {mode}" in log and "[boss]" in log and "[rival]" in log
