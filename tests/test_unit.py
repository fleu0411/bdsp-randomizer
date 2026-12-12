"""Tests that need no game files."""
import struct
from bdsprand.options import Options, PRESETS, preset
from bdsprand.exefs import build_wild_cave, LCG_MUL, CAVE
from bdsprand.species import SPECIES, LEGENDARY, gen_of
from bdsprand import constants as C

def test_species_table():
    assert len(SPECIES) == 494 and SPECIES[387][0] == "Turtwig" and SPECIES[493][0] == "Arceus"
    assert {150, 483, 484, 487, 493} <= LEGENDARY and 25 not in LEGENDARY
    assert gen_of(1) == 1 and gen_of(152) == 2 and gen_of(252) == 3 and gen_of(387) == 4

def test_settings_code_roundtrip():
    for name in PRESETS:
        o = preset(name, 123)
        assert Options.from_code(o.code()).to_dict() == o.to_dict()

def test_settings_code_rejects_garbage():
    import pytest
    with pytest.raises(Exception):
        Options.from_code("BDSR1-0000-AAAA")

def test_ips_name():
    assert C.IPS_NAME == "F87FC6075104EC4D9642A4AA6BB22216" + "0" * 32 + ".ips"
    # Ryujinx: name.Split('.')[0].TrimEnd('0') == BuildId hex .TrimEnd('0')
    assert C.IPS_NAME.split(".")[0].rstrip("0") == C.BUILD_ID.upper().rstrip("0")

def _simulate_pick(cave, allowed, seed):
    """Python model of the cave's picker (same constant / mask bytes the cave embeds)."""
    pick = 40
    k = struct.unpack_from("<Q", cave, pick + 96)[0]
    mask = cave[pick + 104: pick + 104 + 64]
    n = max(allowed)
    x = (seed ^ (seed >> 17)) & (2**64 - 1)
    for _ in range(64):
        x = (x * k + 1) & (2**64 - 1)
        r = ((x >> 32) % n) + 1
        if (mask[r >> 3] >> (r & 7)) & 1:
            return r
    return None

def test_cave_picker_model():
    allowed = {i for i in range(1, 494) if i not in LEGENDARY and gen_of(i) <= 4}
    cave = build_wild_cave(allowed)[CAVE]
    assert struct.unpack_from("<Q", cave, 40 + 96)[0] == LCG_MUL
    seen = set()
    for s in range(1, 3000):
        r = _simulate_pick(cave, allowed, s * 0x9E3779B97F4A7C15 & (2**64 - 1))
        assert r is None or r in allowed
        if r: seen.add(r)
    assert len(seen) > 350                        # wide spread over the pool
    small = {1, 4, 7}
    cave2 = build_wild_cave(small)[CAVE]
    for s in range(1, 500):
        assert _simulate_pick(cave2, small, s * 7919) in (small | {None})
