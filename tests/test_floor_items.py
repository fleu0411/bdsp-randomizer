"""Floor item randomization: synthetic structure tests (always run) + real ev_script / ItemTable round trips (when a dump is present)."""
import copy, os, random, re, struct, pytest
from synth import make_ev, make_item_table, ball_script, hide_script, f2i, arg, FakeBundle
from bdsprand import floor_items as F
from bdsprand.itemnames import ITEM_NAMES, item_name
from bdsprand.options import Options

BALLS = [4, 17, 50, 328, 421, 463, 3, 149, 86, 23]            # Poke Ball, Potion, Rare Candy, TM01, HM02 Fly, Storage Key, ...
HIDES = [3, 55, 111, 440, 2, 17, 94, 329, 4, 50, 451, 23]       # ... Odd Keystone, Galactic Key, Suite Key
def lots(base, n=30): return [base[i % len(base)] for i in range(n)]

def fixture(extra_scripted=True):
    scripted = [{"Label": "ev_fld_item_161", "Commands": [{"Arg": [arg(0, 41), arg(3, 115)]}, {"Arg": [arg(0, 187), arg(1, f2i(427)), arg(1, f2i(1))]}, {"Arg": [arg(0, 3)]}]}] if extra_scripted else []
    return make_ev(lots(BALLS), lots(HIDES), scripted), make_item_table()

def test_float_bits_roundtrip_for_every_item_id():
    for n in range(0, 2000): assert int(F.i2f(F.f2i(n))) == n and F.f2i(n) == f2i(n)

def test_pool_is_safe():
    pool = F.build_pool(**{"items": make_item_table()["Item"], "machines": make_item_table()["WazaMachine"]})
    allowed = {i for v in pool.values() for i in v}
    assert {1, 5, 16, 111, 112, 137, 216, 440, 451, 453, 463, 700, 1130} .isdisjoint(allowed)       # Master/Safari/Cherish Ball, Odd Keystone, Griseous Orb, mail, Exp Share, key items, Gen 8
    assert not allowed & set(range(420, 428)) and allowed >= {2, 3, 4, 17, 23, 50, 86, 55, 149, 328, 419}
    assert set(pool) == {"Poke Balls", "Medicine", "Battle items", "Berries", "Held / evolution / vitamins", "Treasure", "TMs"}
    assert len(pool["TMs"]) == 92 and max(pool["TMs"]) == 419

def test_find_slots_and_protection():
    ev, it = fixture()
    slots, skipped = F.find_slots(ev.get("fld_item"), ev.get("hide_item"))
    assert sum(s.kind == "ball" for s in slots) == 30 and sum(s.kind == "hidden" for s in slots) == 30
    assert [s[1] for s in skipped] == ["ev_fld_item_161"]               # scripted slot is never touched
    assert all(s.label != "ev_fld_item_161" for s in slots)

@pytest.mark.parametrize("mode", ["shuffle", "random"])
def test_randomize_only_touches_safe_slots_and_items(mode):
    ev, it = fixture()
    before = copy.deepcopy(ev.trees)
    logs = []
    n = F.randomize(ev, it, mode, random.Random(5), logs.append)
    assert n > 0 and ev.dirty == {"fld_item", "hide_item"}
    slots0, _ = F.find_slots(before["fld_item"], before["hide_item"])
    slots1, _ = F.find_slots(ev.trees["fld_item"], ev.trees["hide_item"])
    pool = F.build_pool(it["Item"], it["WazaMachine"]); allowed = {i for v in pool.values() for i in v}
    for a, b in zip(slots0, slots1):
        assert a.label == b.label
        if a.item not in allowed:
            assert b.item == a.item                       # key items / HM / Odd Keystone stay exactly where they were
        else:
            assert b.item in allowed and b.item not in set(range(420, 428)) and b.item not in {1, 16, 111}
    if mode == "shuffle":
        assert sorted(s.item for s in slots0) == sorted(s.item for s in slots1)
    # nothing except the item float bits changed: counts, flag loads, jumps, the scripted slot, other scripts
    def strip(tree):
        t = copy.deepcopy(tree)
        for s in t["Scripts"]:
            for c in s["Commands"]:
                if c["Arg"][0]["data"] == 187 and len(c["Arg"]) == 3: c["Arg"][1]["data"] = 0
                if c["Arg"][0]["data"] == 60 and c["Arg"][1]["data"] == 234: c["Arg"][2]["data"] = 0
        return t
    for name in ("fld_item", "hide_item"): assert strip(before[name]) == strip(ev.trees[name])
    assert any("ev_fld_item_161" in l for l in logs) and any("kept" in l for l in logs)

def test_deterministic_and_seed_sensitive():
    def go(seed, mode):
        ev, it = fixture(); F.randomize(ev, it, mode, random.Random(seed), lambda s: None)
        return [s.item for s in F.find_slots(ev.trees["fld_item"], ev.trees["hide_item"])[0]]
    for mode in ("shuffle", "random"):
        assert go(1, mode) == go(1, mode) and go(1, mode) != go(2, mode)

def test_random_mode_spreads_over_categories():
    ev, it = make_ev([4] * 300, [4] * 300), make_item_table()
    F.randomize(ev, it, "random", random.Random(1), lambda s: None)
    got = [s.item for s in F.find_slots(ev.trees["fld_item"], ev.trees["hide_item"])[0]]
    tms = sum(1 for i in got if 328 <= i <= 419)
    assert 0.05 < tms / len(got) < 0.30                  # category first, so TMs are one category of seven, not 25% of an item-id lottery
    assert len(set(got)) > 40

def test_unexpected_layouts_are_left_alone():
    it = make_item_table()
    logs = []
    ev = make_ev([4, 17, 50], [4, 17, 50])                  # too few matching scripts: wrong file version -> do nothing
    snap = copy.deepcopy(ev.trees)
    assert F.randomize(ev, it, "shuffle", random.Random(1), logs.append) == 0 and ev.trees == snap and not ev.dirty
    assert "NOT randomized" in logs[-1]
    ev = FakeBundle({"c01": {"Scripts": []}})              # bundle without the item scripts
    logs.clear()
    assert F.randomize(ev, it, "shuffle", random.Random(1), logs.append) == 0 and not ev.dirty and "no fld_item / hide_item" in logs[0]
    ev, _ = fixture(); logs.clear()
    assert F.randomize(ev, {"Item": [], "WazaMachine": []}, "shuffle", random.Random(1), logs.append) == 0 and "empty safe item pool" in logs[-1]

def test_count_not_one_is_never_touched():
    ev = make_ev(lots([4, 17]), lots([4, 17]))
    ev.trees["fld_item"]["Scripts"][0] = ball_script(0, 4, count=5)
    ev.trees["hide_item"]["Scripts"][0] = hide_script(0, 4, count=2)
    F.randomize(ev, make_item_table(), "random", random.Random(3), lambda s: None)
    assert F.i2f(ev.trees["fld_item"]["Scripts"][0]["Commands"][0]["Arg"][1]["data"]) == 4
    assert F.i2f(ev.trees["hide_item"]["Scripts"][0]["Commands"][0]["Arg"][2]["data"]) == 4

def test_item_names_table():
    assert item_name(1) == "Master Ball" and item_name(4) == "Poké Ball" and item_name(421) == "HM02 Fly" and item_name(328) == "TM01" and item_name(419) == "TM92"
    assert item_name(99999) == "item #99999"

def test_options_floor_defaults():
    o = Options()
    assert o.floor_items is False and o.floor_item_mode == "shuffle"

# ---------------- real game data ----------------
from conftest import REF
REAL = all(os.path.exists(os.path.join(REF, n)) for n in ("ev_script", "personal_masterdatas"))
needs_real = pytest.mark.skipif(not REAL, reason="game files not present (set BDSP_REF to your own dump)")

@pytest.fixture(scope="module")
def real():
    from bdsprand.bundles import Bundle
    ev = Bundle(os.path.join(REF, "ev_script")); pm = Bundle(os.path.join(REF, "personal_masterdatas"))
    return ev, pm, pm.get("ItemTable")

@needs_real
def test_real_slots_found(real):
    ev, pm, itab = real
    slots, skipped = F.find_slots(ev.get("fld_item"), ev.get("hide_item"))
    kinds = {k: sum(s.kind == k for s in slots) for k in ("ball", "hidden")}
    assert kinds["ball"] >= 250 and kinds["hidden"] >= 200 and len(slots) == 522      # 288 ball scripts + 234 hidden scripts in the 1.3.0 dump
    assert {s[1] for s in skipped} == {"ev_fld_item_238", "ev_fld_item_236", "ev_fld_item_161", "ev_fld_item_237", "ev_fld_item_256"}
    assert all(0 < s.item < len(itab["Item"]) for s in slots)

@needs_real
def test_real_pool_has_no_key_hm_or_gen8_items(real):
    ev, pm, itab = real
    items = {x["no"]: x for x in itab["Item"]}
    pool = F.build_pool(itab["Item"], itab["WazaMachine"])
    allowed = {i for v in pool.values() for i in v}
    assert {k: len(v) for k, v in pool.items()} == {"Poke Balls": 13, "Medicine": 29, "Battle items": 13, "Berries": 64,
                                                    "Held / evolution / vitamins": 149, "Treasure": 15, "TMs": 92}
    waza = {m["itemNo"]: m for m in itab["WazaMachine"]}
    hm_moves = {15, 19, 57, 70, 127, 249, 431, 432}      # Cut Fly Surf Strength Waterfall Rock Smash Rock Climb Defog
    for i in allowed:
        x = items[i]
        assert x["price"] > 0 and x["fld_pocket"] in (0, 1, 2, 3, 4, 5, 6)          # never pocket 7 / 8 (key items) / 9 (dummy)
        assert i <= 327 or 328 <= i <= 419
        assert i not in (1, 16, 111, 216) and not (137 <= i <= 148)
        if i >= 328: assert waza[i]["machineNo"] == i - 327 and waza[i]["wazaNo"] not in hm_moves
    for hm in range(420, 428): assert hm not in allowed and waza[hm]["wazaNo"] in hm_moves        # BDSP stores the HMs as items 420-427
    assert not any(items[i]["fld_pocket"] in (8, 9) for i in allowed)

@needs_real
def test_item_names_match_the_game(real):
    english = os.path.join(REF, "english")
    if not os.path.exists(english): pytest.skip("english bundle not present")
    from bdsprand.bundles import Bundle
    b = Bundle(english)
    names = {l["labelName"]: "".join(w["str"] for w in l["wordDataArray"]) for l in b.get("english_ss_itemname")["labelDataArray"]}
    for n, nm in ITEM_NAMES.items():
        if not 420 <= n <= 427: assert names["ITEMNAME_%03d" % n] == nm, n
    for n in range(420, 428): assert names["ITEMNAME_%03d" % n] == "TM%d" % (n - 327)     # the game labels the HMs TM93-TM100 in the item table; ours are the HM names
    for n, want in {158: "Sitrus Berry", 157: "Lum Berry", 275: "Focus Sash", 234: "Leftovers", 270: "Life Orb", 268: "Expert Belt", 23: "Full Restore"}.items():
        assert names["ITEMNAME_%03d" % n] == want                                   # the ids the difficulty modes hand out
    from bdsprand import difficulty as D
    assert set(D.HELD_GOOD) <= set(ITEM_NAMES) and set(D.HELD_BEST) <= set(ITEM_NAMES)

def _full_run(tmp_path, mode, seed):
    from bdsprand.randomizer import randomize
    o = Options(seed=seed, floor_items=True, floor_item_mode=mode, trainers=False, starters=False, wild_true_random=False, wild_tables=False)
    mod, written = randomize(REF, o, out_root=str(tmp_path / f"{mode}{seed}"), progress=lambda s: None)
    return mod, written, o

@needs_real
@pytest.mark.parametrize("mode", ["shuffle", "random"])
def test_real_full_run_roundtrip(real, tmp_path, mode):
    from bdsprand.bundles import Bundle
    from bdsprand import constants as C
    ev0, pm, itab = real
    mod, written, o = _full_run(tmp_path, mode, 91)
    assert "romfs/Data/StreamingAssets/AssetAssistant/Dpr/ev_script" in written
    out = os.path.join(mod, *C.ROMFS_PATHS["ev_script"].split("/"))
    assert open(out, "rb").read(7) == b"UnityFS"
    ev1 = Bundle(out)                                                       # reload the serialized file
    assert set(ev1.names()) == set(ev0.names())
    changed = [n for n in ev0.names() if ev0.get(n) != ev1.get(n)]
    assert sorted(changed) == ["fld_item", "hide_item"]                    # every other script / camera object is byte-for-byte equivalent
    s0, k0 = F.find_slots(ev0.get("fld_item"), ev0.get("hide_item"))
    s1, k1 = F.find_slots(ev1.get("fld_item"), ev1.get("hide_item"))
    assert [s.label for s in s0] == [s.label for s in s1] and [k[1] for k in k0] == [k[1] for k in k1]
    pool = F.build_pool(itab["Item"], itab["WazaMachine"]); allowed = {i for v in pool.values() for i in v}
    moved = 0
    for a, b in zip(s0, s1):
        if a.item in allowed:
            assert b.item in allowed; moved += a.item != b.item
        else:
            assert b.item == a.item
    assert moved > 300
    if mode == "shuffle": assert sorted(s.item for s in s0) == sorted(s.item for s in s1)
    # the scripted slots (Fly, Rock Climb, Galactic / Storage Key, Silk Scarf) and every key item are untouched in the file
    t0, t1 = ev0.get("fld_item"), ev1.get("fld_item")
    for lab in ("ev_fld_item_161", "ev_fld_item_236", "ev_fld_item_237", "ev_fld_item_238", "ev_fld_item_256"):
        assert [s for s in t0["Scripts"] if s["Label"] == lab] == [s for s in t1["Scripts"] if s["Label"] == lab]
    log = open(os.path.join(mod, "spoiler_log.txt"), encoding="utf-8").read()
    assert "== Floor items ==" in log and "Lunar Feather" in log and "HM02 Fly" not in log.split("== Floor items ==")[1].split("->")[0]
    # a second round trip of the new file is stable
    out2 = tmp_path / "again"; ev1.mark("fld_item"); ev1.save(str(out2))
    assert Bundle(str(out2)).get("fld_item") == t1

@needs_real
def test_real_run_deterministic_and_off_by_default(tmp_path, real):
    import hashlib
    m1, _, _ = _full_run(tmp_path, "random", 5); m2, _, _ = _full_run(tmp_path / "b", "random", 5); m3, _, _ = _full_run(tmp_path, "random", 6)
    h = lambda m: hashlib.sha256(open(os.path.join(m, *"romfs/Data/StreamingAssets/AssetAssistant/Dpr/ev_script".split("/")), "rb").read()).hexdigest()
    assert h(m1) == h(m2) != h(m3)
    from bdsprand.randomizer import randomize
    o = Options(seed=5, trainers=False, starters=False, wild_true_random=False, wild_tables=False, random_abilities=True)
    mod, written = randomize(REF, o, out_root=str(tmp_path / "off"), progress=lambda s: None)
    assert not any(w.endswith("ev_script") for w in written)             # option off: ev_script not even rewritten

@needs_real
def test_missing_ev_script_gives_a_clear_error(tmp_path):
    import shutil
    from bdsprand.randomizer import randomize
    d = tmp_path / "partial"; d.mkdir()
    for n in ("masterdatas", "personal_masterdatas"): shutil.copy(os.path.join(REF, n), d / n)
    with pytest.raises(FileNotFoundError) as e:
        randomize(str(d), Options(seed=1, floor_items=True), out_root=str(tmp_path / "o"), progress=lambda s: None)
    assert "ev_script" in str(e.value) and "Dpr/ev_script" in str(e.value)
