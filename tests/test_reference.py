"""Integration tests against a real Brilliant Diamond 1.0.0 dump (skipped when absent)."""
import hashlib, os, subprocess, sys
import pytest
from conftest import needs_ref, ROOT
from bdsprand import constants as C
from bdsprand.exefs import PatchSet, parse_ips32, CAVE, ENC_SET, ENC_SET_RARE, FPS_SITE, VSYNC_INIT_SITE, VSYNC_APPLY_SITE, VSYNC_GET_SITE, SHINY_SITE, AFFECTION_SITE, STARTER_SITES, FIXSPEC_RARE_SITES, EGG_RARE_SITE, SHINY_CAVE
from bdsprand.verify import disassemble_patches, check_wild_cave

pytestmark = needs_ref

def test_detect(ref):
    from bdsprand.detect import detect
    d = detect(ref)
    for k in ("main", "masterdatas", "personal_masterdatas", "ev_script"):
        assert k in d

def test_nso_identity(nso):
    assert nso.build_id.startswith(C.BUILD_ID.upper())

@pytest.mark.parametrize("fname,table", [("masterdatas", "TrainerTable"), ("personal_masterdatas", "PersonalTable"), ("ev_script", None)])
def test_bundle_roundtrip(ref, tmp_path, fname, table):
    from bdsprand.bundles import Bundle
    b = Bundle(os.path.join(ref, fname))
    name = table or sorted(b.names())[0]
    before = b.get(name)
    b.mark(name)
    out = tmp_path / fname
    b.save(str(out))
    b2 = Bundle(str(out))
    assert b2.get(name) == before
    assert set(b2.names()) == set(b.names())

def _ips_for(nso, **kw):
    ps = PatchSet(nso)
    ps.fps60(); ps.shiny("1/100"); ps.no_affection(); ps.starters([25, 133, 4])
    ps.wilds({i for i in range(1, 494)})
    return ps.ips32()

def test_ips32_format_and_offsets(nso):
    ips = _ips_for(nso)
    assert ips[:5] == b"IPS32" and ips[-4:] == b"EEOF"
    recs = parse_ips32(ips)
    rvas = {o - C.NSO_HEADER for o in recs}
    assert {FPS_SITE, VSYNC_INIT_SITE, VSYNC_APPLY_SITE, VSYNC_GET_SITE, AFFECTION_SITE, CAVE, ENC_SET, ENC_SET_RARE, SHINY_CAVE, EGG_RARE_SITE, *FIXSPEC_RARE_SITES} <= rvas
    assert SHINY_SITE not in rvas   # IsRareColor stays vanilla (real shinies since v0.1.4)
    for sites in STARTER_SITES.values():
        assert set(sites) <= rvas

def test_patches_disassemble(nso):
    patched, listing = disassemble_patches(nso.text, _ips_for(nso))
    asm = lambda rva: [f"{m} {o}".strip() for _, m, o in listing[rva]]
    assert asm(FPS_SITE) == ["mov w0, #0x3c"]
    assert asm(VSYNC_INIT_SITE) == ["mov w8, #1"]
    assert asm(VSYNC_APPLY_SITE) == ["mov w9, #1"]
    assert asm(VSYNC_GET_SITE) == ["mov w0, #1"]
    for s in FIXSPEC_RARE_SITES:
        assert asm(s) == [f"bl #{SHINY_CAVE + 8:#x}"]
    assert asm(EGG_RARE_SITE) == [f"bl #{SHINY_CAVE:#x}"]
    assert ["cmp w9, #0x28f"] == [x for x in asm(SHINY_CAVE) if x.startswith("cmp w9, #0x28f")]
    assert asm(AFFECTION_SITE) == ["mov w0, #0", "ret"]
    new = {387: 25, 390: 133, 393: 4}
    for old, sites in STARTER_SITES.items():
        for s in sites:
            m = asm(s)[0]
            assert m.startswith("mov w") and int(m.split("#")[1], 0) == new[old], (hex(s), m)
    assert check_wild_cave(listing)
    # bytes outside the patches are untouched
    changed = sum(1 for a, b in zip(patched, nso.text) if a != b)
    assert changed <= sum(len(d) for d in parse_ips32(_ips_for(nso)).values())

def test_patch_refuses_wrong_bytes(nso):
    import copy
    bad = copy.copy(nso); t = bytearray(nso.text); t[FPS_SITE] ^= 0xFF; bad.text = t
    with pytest.raises(Exception):
        PatchSet(bad).fps60()

def test_full_run_outputs(chaos_run):
    o, mod, written = chaos_run
    for k in ("masterdatas", "personal_masterdatas", "ev_script"):
        p = os.path.join(mod, *C.ROMFS_PATHS[k].split("/"))
        assert os.path.isfile(p)
        assert open(p, "rb").read(7) == b"UnityFS"
    ips = os.path.join(mod, "exefs", C.IPS_NAME)
    assert os.path.isfile(ips)
    log = open(os.path.join(mod, "spoiler_log.txt"), encoding="utf-8").read()
    for sec in ("Seed: 4242", "== Starters ==", "== Trainers ==", "== ExeFS patches ==", "Universal true-random wilds", "60 FPS"):
        assert sec in log
    assert o.code() in log

def _tree_hash(d):
    h = hashlib.sha256()
    for root, _, files in sorted(os.walk(d)):
        for f in sorted(files):
            p = os.path.join(root, f); h.update(os.path.relpath(p, d).encode()); h.update(open(p, "rb").read())
    return h.hexdigest()

def test_determinism(ref, tmp_path):
    from bdsprand.randomizer import randomize
    from bdsprand.options import preset
    hs = []
    for i in range(2):
        mod, _ = randomize(ref, preset("Standard", 777), out_root=str(tmp_path / f"r{i}"), progress=lambda s: None)
        hs.append(_tree_hash(mod))
    assert hs[0] == hs[1]
    mod, _ = randomize(ref, preset("Standard", 778), out_root=str(tmp_path / "r2"), progress=lambda s: None)
    assert _tree_hash(mod) != hs[0]

def test_cli(ref, tmp_path):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "BDSPRandomizer.py"), "--cli", "-i", ref, "-o", str(tmp_path),
                        "--preset", "Soul Link", "--seed", "9", "--set", "fps60=true", "--set", "shiny=1/512"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr
    assert "Mod written to" in r.stdout
    assert os.path.isfile(tmp_path / C.MOD_NAME / "exefs" / C.IPS_NAME)

def test_vsync_original_bytes(nso):
    from bdsprand.exefs import VSYNC_INIT_ORIG, VSYNC_APPLY_ORIG, VSYNC_GET_ORIG
    assert nso.read(VSYNC_INIT_SITE, 4) == VSYNC_INIT_ORIG == bytes.fromhex("086940b9")
    assert nso.read(VSYNC_APPLY_SITE, 4) == VSYNC_APPLY_ORIG == bytes.fromhex("096940b9")
    assert nso.read(VSYNC_GET_SITE, 4) == VSYNC_GET_ORIG == bytes.fromhex("006940b9")
    import copy, pytest as pt
    bad = copy.copy(nso); t = bytearray(nso.text); t[VSYNC_APPLY_SITE] ^= 0xFF; bad.text = t
    with pt.raises(Exception):
        PatchSet(bad).fps60()

def test_starter_sites_cover_received_and_briefcase(nso):
    import struct
    sites = sorted(s for v in STARTER_SITES.values() for s in v)
    assert sites == sorted([0x1BBBC78, 0x1BBC088, 0x1BBC23C, 0x1FF51D4, 0x1BBBD04, 0x1BBBFF8, 0x1BBC1F8, 0x1FF51F4,
                            0x1BBBD08, 0x1BBC084, 0x1BBC238, 0x1FF5228])
    for old, ss in STARTER_SITES.items():
        for s in ss:
            ins = struct.unpack("<I", nso.read(s, 4))[0]
            assert (ins >> 5) & 0xFFFF == old
