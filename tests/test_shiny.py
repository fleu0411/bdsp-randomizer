"""Real-shiny patch (v0.1.4), shiny-only IPS updater and ExeFS-only output."""
import os, random, struct, subprocess, sys
import pytest
from conftest import needs_ref, ROOT, REF
from bdsprand import constants as C
from bdsprand.exefs import (build_shiny_patches, update_ips_shiny, parse_ips32, write_ips32, SHINY_CAVE, SHINY_CAVE_SIZE,
                            SHINY_SITE, FIXSPEC_RARE_SITES, EGG_RARE_SITE, ISRARECOLOR, CAVE, SPEED_CAVE, SPEED_STUB_SIZE,
                            TIMESCALE_SITES, FPS_SITE, SHINY_CHOICES, w, cmp_w_imm, bl, build_wild_cave, PatchSet)
from bdsprand.exefs_tools import update_shiny_only, find_mod_ips, build_exefs_only, EXEFS_MOD_NAME

H = C.NSO_HEADER

def dis(blob, addr):
    capstone = pytest.importorskip("capstone")
    md = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM)
    return [f"{i.mnemonic} {i.op_str}".strip() for i in md.disasm(blob, addr)]

def shiny_value(i, r):
    return ((i & 0xFFF0) ^ (i >> 16) ^ (r >> 16) ^ (r & 0xFFF0)) & 0xFFFFFFFF

def test_stub_disassembles_exactly():
    p = build_shiny_patches("1/100")
    assert dis(p[SHINY_CAVE], SHINY_CAVE) == [
        "ldr x10, [x20, #0x10]", f"b #{SHINY_CAVE + 12:#x}", "mov x10, x19",
        "and w9, w0, #0xfff0", "eor w9, w9, w0, lsr #16", "eor w9, w9, w1, lsr #16", "and w11, w1, #0xfff0",
        "eor w9, w9, w11", "cmp w9, #0x28f", f"b.hs #{SHINY_CAVE + 12 + 60:#x}", "cmp w9, #0x10",
        f"b.lo #{SHINY_CAVE + 12 + 52:#x}", "eor w9, w0, w0, lsr #16", "eor w9, w9, w1", "bfi w1, w9, #0x10, #0x10",
        "str x1, [x10, #0x28]", "mov w0, #1", "ret", "mov w0, #0", "ret"]
    for s in FIXSPEC_RARE_SITES:
        assert dis(p[s], s) == [f"bl #{SHINY_CAVE + 8:#x}"]
    assert dis(p[EGG_RARE_SITE], EGG_RARE_SITE) == [f"bl #{SHINY_CAVE:#x}"]
    assert SHINY_SITE not in p                       # IsRareColor stays vanilla
    assert build_shiny_patches("vanilla") == {}
    # original instructions really were 'bl CalcTool.IsRareColor'
    for s in FIXSPEC_RARE_SITES + [EGG_RARE_SITE]:
        assert dis(w(bl(s, ISRARECOLOR)), s) == [f"bl #{ISRARECOLOR:#x}"]

def test_shiny_cave_never_overlaps_other_caves():
    wild = build_wild_cave(set(range(1, 494)))
    wild_end = CAVE + len(wild[CAVE])
    speed_end = SPEED_CAVE + len(TIMESCALE_SITES) * SPEED_STUB_SIZE
    assert wild_end <= SPEED_CAVE and speed_end <= SHINY_CAVE and SHINY_CAVE + SHINY_CAVE_SIZE <= CAVE + 1360

@pytest.mark.parametrize("choice", ["1/1024", "1/100", "1/50"])
def test_stub_emulated_gives_real_shinies(choice):
    unicorn = pytest.importorskip("unicorn")
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn import arm64_const as A
    p = build_shiny_patches(choice); thr = SHINY_CHOICES[choice]
    base = SHINY_CAVE & ~0xFFF; spec = 0x200000; holder = 0x300000; stop = 0x100000
    mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    mu.mem_map(base, 0x2000); mu.mem_write(SHINY_CAVE, p[SHINY_CAVE])
    for m in (spec, holder, stop): mu.mem_map(m, 0x1000)
    rng = random.Random(7); hits = 0; n = 3000
    for k in range(n):
        egg = k % 2 == 1
        i, r = rng.getrandbits(32), rng.getrandbits(32)
        if k % 50 == 0: r = (r & 0xFFFF) | (((i >> 16) ^ i ^ r) & 0xFFFF) << 16   # a vanilla shiny now and then
        mu.mem_write(spec + 0x28, struct.pack("<Q", 0xDEAD))
        mu.mem_write(holder + 0x10, struct.pack("<Q", spec))
        mu.reg_write(A.UC_ARM64_REG_X0, i); mu.reg_write(A.UC_ARM64_REG_X1, r)
        mu.reg_write(A.UC_ARM64_REG_X19, 0 if egg else spec); mu.reg_write(A.UC_ARM64_REG_X20, holder if egg else 0)
        mu.reg_write(A.UC_ARM64_REG_LR, stop); mu.reg_write(A.UC_ARM64_REG_SP, stop + 0x800)
        mu.emu_start(SHINY_CAVE + (0 if egg else 8), stop, count=100)
        res = mu.reg_read(A.UC_ARM64_REG_X0) & 1
        stored = struct.unpack("<Q", mu.mem_read(spec + 0x28, 8))[0]
        v = shiny_value(i, r)
        assert res == (v < thr)
        if v < 16: assert stored == 0xDEAD                 # genuine shiny already: rnd untouched
        elif v < thr:
            assert stored >> 32 == 0 and (stored & 0xFFFF) == (r & 0xFFFF)
            assert stored == (r & 0xFFFF) | ((((i >> 16) ^ i ^ r) & 0xFFFF) << 16)   # == CalcTool.CorrectColorRndForRare
            assert shiny_value(i, stored) < 16                # REAL shiny by the game's own '< 16' rule
        else: assert stored == 0xDEAD
        assert mu.reg_read(A.UC_ARM64_REG_X19) == (0 if egg else spec) and mu.reg_read(A.UC_ARM64_REG_SP) == stop + 0x800
        hits += res
    assert hits > 0

def _old_ips():
    # what v0.1.3 wrote: fps + old IsRareColor threshold + a wild cave record
    return write_ips32({FPS_SITE + H: w(0x52800780), SHINY_SITE + H: w(cmp_w_imm(8, 256)), 0x1E82840 + H: b"\x01\x02\x03\x04"})

def test_update_strips_old_threshold_keeps_others():
    new, removed, added = update_ips_shiny(_old_ips(), "1/512")
    recs = parse_ips32(new)
    assert removed == 1 and added == 4
    assert SHINY_SITE + H not in recs and FPS_SITE + H in recs and 0x1E82840 + H in recs
    assert recs[SHINY_CAVE + H] == build_shiny_patches("1/512")[SHINY_CAVE]
    again, removed2, _ = update_ips_shiny(new, "1/100")          # idempotent swap
    assert removed2 == 4 and parse_ips32(again)[SHINY_CAVE + H] == build_shiny_patches("1/100")[SHINY_CAVE]
    van, r3, a3 = update_ips_shiny(again, "vanilla")
    assert r3 == 4 and a3 == 0 and set(parse_ips32(van)) == {FPS_SITE + H, 0x1E82840 + H}
    stale, r4, _ = update_ips_shiny(write_ips32({SHINY_CAVE + H - 8: b"\0" * 12}), "1/256")   # stale/partial shiny record -> replaced
    assert r4 == 1 and SHINY_CAVE + H - 8 not in parse_ips32(stale)

def _mods(tmp_path, blob=None):
    mods = tmp_path / "mods" / "contents" / C.TITLE_ID
    ex = mods / C.MOD_NAME / "exefs"; ex.mkdir(parents=True)
    (mods / C.MOD_NAME / "romfs").mkdir()
    (mods / C.MOD_NAME / "romfs" / "x").write_bytes(b"romfs")
    (mods / C.MOD_NAME / "spoiler_log.txt").write_text("log\n")
    if blob is not None: (ex / C.IPS_NAME).write_bytes(blob)
    return mods

def test_update_shiny_only_in_mod_folder(tmp_path):
    mods = _mods(tmp_path, _old_ips())
    res = update_shiny_only(str(mods), "1/256")
    assert res["ips"] == str(mods / C.MOD_NAME / "exefs" / C.IPS_NAME) and res["removed"] == 1 and res["kept"] == 2
    assert (mods / C.MOD_NAME / "romfs" / "x").read_bytes() == b"romfs"
    assert "Shiny patch updated" in (mods / C.MOD_NAME / "spoiler_log.txt").read_text()
    # mod made without exefs/main: patch file gets created
    m2 = _mods(tmp_path / "b")
    res = update_shiny_only(str(m2 / C.MOD_NAME), "1/1024")
    assert os.path.exists(res["ips"]) and res["kept"] == 0

def test_cli_shiny_patch_only(tmp_path):
    mods = _mods(tmp_path, _old_ips())
    r = subprocess.run([sys.executable, os.path.join(ROOT, "BDSPRandomizer.py"), "--cli", "--shiny-patch-only", "1/100",
                        "--mod", str(mods)], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert "real shinies" in r.stdout
    recs = parse_ips32((mods / C.MOD_NAME / "exefs" / C.IPS_NAME).read_bytes())
    assert SHINY_SITE + H not in recs and SHINY_CAVE + H in recs

@needs_ref
def test_patchset_shiny_on_real_main(nso):
    ps = PatchSet(nso); ps.shiny("1/256")
    assert set(ps.patches) == set(build_shiny_patches("1/256"))
    assert nso.read(SHINY_SITE, 4) == bytes.fromhex("1f410071")
    for s in FIXSPEC_RARE_SITES + [EGG_RARE_SITE]:
        assert dis(nso.read(s, 4), s) == [f"bl #{ISRARECOLOR:#x}"]
    # the hooked calls sit right after the game's own 'str x8,[x19|x8,#0x28]' of the rolled rnd
    for s in FIXSPEC_RARE_SITES:
        assert "str x8, [x19, #0x28]" in dis(nso.read(s - 0x30, 0x30), s - 0x30)
    assert "str x9, [x8, #0x28]" in dis(nso.read(EGG_RARE_SITE - 0x40, 0x40), EGG_RARE_SITE - 0x40)

@needs_ref
def test_exefs_only_and_cli(tmp_path, nso):
    from bdsprand.options import Options
    o = Options(seed=1); o.shiny = "1/512"; o.fps60 = True; o.wild_true_random = False
    ips, notes = build_exefs_only(os.path.join(REF, "main"), o, str(tmp_path))
    assert ips == str(tmp_path / EXEFS_MOD_NAME / "exefs" / C.IPS_NAME)
    assert sorted(os.listdir(tmp_path / EXEFS_MOD_NAME)) == ["exefs"]          # nothing but the ExeFS patch
    recs = parse_ips32(open(ips, "rb").read())
    assert SHINY_CAVE + H in recs and FPS_SITE + H in recs
    r = subprocess.run([sys.executable, os.path.join(ROOT, "BDSPRandomizer.py"), "--cli", "--exefs-only", "--main",
                        os.path.join(REF, "main"), "-o", str(tmp_path / "c"), "--set", "shiny=1/100"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert os.path.exists(tmp_path / "c" / EXEFS_MOD_NAME / "exefs" / C.IPS_NAME)

def test_shiny_1_in_50_choice():
    assert SHINY_CHOICES["1/50"] == 1311
    from bdsprand.gui import SHINY
    assert "1/50" in SHINY
    p = build_shiny_patches("1/50")
    assert "cmp w9, #0x51f" in dis(p[SHINY_CAVE], SHINY_CAVE)
    again, removed, added = update_ips_shiny(_old_ips(), "1/50")
    assert removed == 1 and added == 4
    assert parse_ips32(again)[SHINY_CAVE + H] == p[SHINY_CAVE]
    assert SHINY_SITE + H not in parse_ips32(again)
