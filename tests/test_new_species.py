"""New Pokemon proof of concept (Zekrom by slot replacement)."""
import os
import pytest
from conftest import needs_ref, REF
from bdsprand.newspecies import apply_personal, NEW_SPECIES, HOSTS
from bdsprand.options import Options

def fake_tables():
    keys = ["valid_flag", "id", "monsno", "form_index", "form_max", "color", "basic_hp", "basic_atk", "basic_def", "basic_agi",
            "basic_spatk", "basic_spdef", "type1", "type2", "get_rate", "item1", "item2", "item3", "sex", "egg_birth",
            "initial_friendship", "egg_group1", "egg_group2", "grow", "tokusei1", "tokusei2", "tokusei3", "give_exp", "height", "weight"]
    P = [{k: (i if k in ("id", "monsno") else 1) for k in keys} for i in range(494)]
    E = [{"ar": []} for _ in range(494)]
    L = [{"ar": [1, 33]} for _ in range(494)]
    W = [{"isValid": 1} for _ in range(827)]
    W[550]["isValid"] = W[559]["isValid"] = 0
    return P, E, L, W

def test_apply_personal_zekrom():
    P, E, L, W = fake_tables()
    notes = apply_personal(P, E, L, W, "zekrom", 384)
    r = P[384]
    assert (r["basic_hp"], r["basic_atk"], r["basic_def"], r["basic_spatk"], r["basic_spdef"], r["basic_agi"]) == (100, 150, 120, 120, 100, 90)
    assert (r["type1"], r["type2"], r["tokusei1"], r["sex"], r["get_rate"]) == (15, 12, 164, 255, 3)
    moves = L[384]["ar"][1::2]
    assert 550 not in moves and 559 not in moves and 528 in moves and 344 in moves and len(moves) == 15
    assert P[383]["basic_hp"] == 1 and L[383]["ar"] == [1, 33]          # neighbours untouched
    assert any("model" in n for n in notes)

def test_bad_hosts_rejected():
    P, E, L, W = fake_tables()
    with pytest.raises(ValueError): apply_personal(P, E, L, W, "zekrom", 25)
    E[486]["ar"] = [4, 0, 487, 0, 50]
    with pytest.raises(ValueError): apply_personal(P, E, L, W, "zekrom", 486)
    with pytest.raises(ValueError): Options.from_dict({"new_species": "reshiram"})

@needs_ref
def test_zekrom_end_to_end(tmp_path):
    from bdsprand.randomizer import randomize
    from bdsprand.bundles import Bundle
    from bdsprand import species
    o = Options(seed=5); o.new_species = "zekrom"; o.starters = False; o.wild_true_random = False
    mod, written = randomize(REF, o, out_root=str(tmp_path), progress=lambda s: None)
    pm = [w for w in written if w.endswith("personal_masterdatas")]
    assert pm
    b = Bundle(os.path.join(mod, pm[0]))
    r = b.get("PersonalTable")["Personal"][384]
    assert (r["basic_atk"], r["type1"], r["type2"], r["tokusei1"]) == (150, 15, 12, 164)
    W = b.get("WazaTable")["Waza"]
    assert all(W[m]["isValid"] for m in b.get("WazaOboeTable")["WazaOboe"][384]["ar"][1::2])
    log = open(os.path.join(mod, "spoiler_log.txt"), encoding="utf-8").read()
    assert "Zekrom" in log and "Rayquaza's slot #384" in log
    assert species.name(384) == "Zekrom"

class FakeBundle:
    def __init__(self, assets): self.assets, self.dirty = assets, set()
    def names(self): return list(self.assets)
    def get(self, n): return self.assets[n]
    def mark(self, n): self.dirty.add(n)

def _names(prefix):
    return {"labelDataArray": [{"labelName": f"MONSNAME_{i:03d}", "wordDataArray": [{"str": f"{prefix}{i}", "strWidth": 10.0}]} for i in range(494)]}

def test_name_found_in_common_msbt(tmp_path):
    from bdsprand.newspecies import patch_names
    msg = tmp_path / "Message"; msg.mkdir()
    (msg / "english").write_bytes(b"UnityFS....")
    (msg / "common_msbt").write_bytes(b"UnityFS....")
    (msg / "french").write_bytes(b"UnityFS....")
    eng = FakeBundle({"english_ss_wazaname": {"labelDataArray": []}, "english_dlp_whitelist_monsname": _names("w")})
    common = FakeBundle({"english_ss_monsname": _names("n")})
    loads = {str(msg / "english"): eng, str(msg / "common_msbt"): common}
    b, others, notes = patch_names(str(msg / "english"), None, 384, "Zekrom", lambda p: loads[p])
    assert b is None and list(others) == [str(msg / "common_msbt")]
    assert common.assets["english_ss_monsname"]["labelDataArray"][384]["wordDataArray"][0]["str"] == "Zekrom"
    assert common.assets["english_ss_monsname"]["labelDataArray"][383]["wordDataArray"][0]["str"] == "n383"
    assert eng.assets["english_dlp_whitelist_monsname"]["labelDataArray"][384]["wordDataArray"][0]["str"] == "w384"
    eng2 = FakeBundle({"english_ss_monsname": _names("e")})
    b, others, notes = patch_names(str(msg / "english"), eng2, 384, "Zekrom", lambda p: loads[p])
    assert b is eng2 and not others and eng2.dirty == {"english_ss_monsname"}
