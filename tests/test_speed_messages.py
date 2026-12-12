"""Game Speed (TimeManager timeScale reads) and briefcase starter prompt text."""
import os, struct
import pytest
from conftest import needs_ref, ROOT, REF
from bdsprand import constants as C
from bdsprand.exefs import (PatchSet, parse_ips32, TIMESCALE_SITES, SPEED_CAVE, SPEED_STUB_SIZE, GAME_SPEEDS,
                            CAVE, ldr_s_fc, w)

REF_ENGLISH = os.path.join(REF, "english")
needs_english = pytest.mark.skipif(not os.path.exists(REF_ENGLISH), reason="english message bundle not present")

def test_speed_constants():
    assert GAME_SPEEDS == {"1x": 1.0, "1.5x": 1.5, "2x": 2.0, "3x": 3.0}
    assert SPEED_CAVE >= CAVE + 208 and SPEED_CAVE + 5 * SPEED_STUB_SIZE <= CAVE + 1360
    from bdsprand.options import Options
    assert Options().game_speed == "1x"
    from bdsprand import VERSION
    assert VERSION == "0.1.2"

@needs_ref
@pytest.mark.parametrize("choice,bits", [("1.5x", 0x3FC00000), ("2x", 0x40000000), ("3x", 0x40400000)])
def test_speed_patch_disassembly(nso, choice, bits):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for site, orig, sd, xn in TIMESCALE_SITES:
        assert nso.read(site, 4) == orig == w(ldr_s_fc(sd, xn))
    ps = PatchSet(nso); ps.wilds(set(range(1, 494))); ps.fps60(); ps.game_speed(choice)
    recs = parse_ips32(ps.ips32())
    text = bytearray(nso.text); ps.apply_to(text)
    for k, (site, orig, sd, xn) in enumerate(TIMESCALE_SITES):
        stub = SPEED_CAVE + k * SPEED_STUB_SIZE
        assert (site + C.NSO_HEADER) in recs and (stub + C.NSO_HEADER) in recs
        hook = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(bytes(text[site:site + 4]), site)]
        assert hook == [f"b #{stub:#x}"]
        body = [f"{i.mnemonic} {i.op_str}" for i in md.disasm(bytes(text[stub:stub + SPEED_STUB_SIZE]), stub)]
        rn = "x19" if xn == 19 else "x0"
        assert body == [f"ldr s{sd}, [{rn}, #0xfc]", "mov w16, #0", f"movk w16, #{bits >> 16:#x}, lsl #16",
                        "fmov s16, w16", f"fmul s{sd}, s{sd}, s16", f"b #{site + 4:#x}"], body

@needs_ref
def test_speed_1x_emits_nothing(nso):
    ps = PatchSet(nso); ps.game_speed("1x")
    assert ps.patches == {}

@needs_ref
@pytest.mark.parametrize("choice,mult", [("1.5x", 1.5), ("2x", 2.0), ("3x", 3.0)])
def test_speed_stubs_emulate(nso, choice, mult):
    unicorn = pytest.importorskip("unicorn")
    from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
    from unicorn.arm64_const import (UC_ARM64_REG_X0, UC_ARM64_REG_X16, UC_ARM64_REG_X19, UC_ARM64_REG_S2,
                                     UC_ARM64_REG_S3, UC_ARM64_REG_S4, UC_ARM64_REG_S16)
    ps = PatchSet(nso); ps.game_speed(choice)
    text = bytearray(nso.text); ps.apply_to(text)
    TM = 0x20000000
    SREG = {2: UC_ARM64_REG_S2, 3: UC_ARM64_REG_S3, 4: UC_ARM64_REG_S4}
    for site, orig, sd, xn in TIMESCALE_SITES:
        for scale in (1.0, 0.0, 0.5):
            mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
            mu.mem_map(0x5E3000, 0x2000); mu.mem_write(0x5E3000, bytes(text[0x5E3000:0x5E5000]))
            mu.mem_map(CAVE & ~0xFFF, 0x2000); mu.mem_write(CAVE & ~0xFFF, bytes(text[CAVE & ~0xFFF:(CAVE & ~0xFFF) + 0x2000]))
            mu.mem_map(TM, 0x1000)
            mu.mem_write(TM + 0xFC, struct.pack("<f", scale))
            mu.reg_write(UC_ARM64_REG_X19, TM); mu.reg_write(UC_ARM64_REG_X0, TM)
            mu.reg_write(UC_ARM64_REG_X16, 0x1234)
            mu.emu_start(site, site + 4, count=20)
            got = struct.unpack("<f", struct.pack("<I", mu.reg_read(SREG[sd]) & 0xFFFFFFFF))[0]
            assert got == pytest.approx(scale * mult), (hex(site), scale, got)
            assert mu.reg_read(UC_ARM64_REG_X19) == TM

@needs_english
def test_briefcase_text_patch(tmp_path):
    from bdsprand.messages import patch_briefcase_text, label_texts
    before = label_texts(REF_ENGLISH)
    assert "Turtwig" in before["8-EV_POKESELECT_02"] and "Chimchar" in before["8-EV_POKESELECT_03"] and "Piplup" in before["8-EV_POKESELECT_04"]
    b, notes = patch_briefcase_text(REF_ENGLISH, [154, 160, 48])
    out = tmp_path / "english"
    b.save(str(out))
    assert out.read_bytes()[:7] == b"UnityFS"
    after = label_texts(str(out))
    assert after["8-EV_POKESELECT_02"] == "Will you choose the <color=#00965AFF>Pok\u00e9mon</color>, <color=#00965AFF>Meganium</color>?"
    assert after["8-EV_POKESELECT_03"] == "Will you choose the <color=#F01E1EFF>Pok\u00e9mon</color>, <color=#F01E1EFF>Feraligatr</color>?"
    assert after["8-EV_POKESELECT_04"] == "Will you choose the <color=#0064FFFF>Pok\u00e9mon</color>, <color=#0064FFFF>Venonat</color>?"
    # everything else in the bundle is unchanged
    import UnityPy
    a, c = UnityPy.load(REF_ENGLISH), UnityPy.load(str(out))
    ca = {o.path_id: o for o in c.objects}
    for o in a.objects:
        if o.type.name == "MonoBehaviour" and o.read_typetree().get("m_Name") == "english_dp_scenario1":
            continue
        assert o.get_raw_data() == ca[o.path_id].get_raw_data(), o.path_id

@needs_ref
@needs_english
def test_full_run_writes_english_and_skips_when_missing(tmp_path):
    from bdsprand.randomizer import randomize
    from bdsprand.options import Options
    from bdsprand.messages import label_texts
    o = Options(seed=777, starter_mode="custom", starter_custom="154,160,48", game_speed="3x")
    mod, written = randomize(REF, o, out_root=str(tmp_path / "a"), progress=lambda s: None)
    assert "romfs/Data/StreamingAssets/AssetAssistant/Message/english" in written
    t = label_texts(os.path.join(mod, "romfs/Data/StreamingAssets/AssetAssistant/Message/english"))
    assert "Meganium" in t["8-EV_POKESELECT_02"] and "Feraligatr" in t["8-EV_POKESELECT_03"] and "Venonat" in t["8-EV_POKESELECT_04"]
    noeng = tmp_path / "noeng"; noeng.mkdir()
    for f in ("main", "masterdatas", "personal_masterdatas", "ev_script"):
        (noeng / f).write_bytes(open(os.path.join(REF, f), "rb").read())
    mod2, written2 = randomize(str(noeng), o, out_root=str(tmp_path / "b"), progress=lambda s: None)
    assert not any(x.endswith("english") for x in written2)
    assert "english message bundle not found" in open(os.path.join(mod2, "spoiler_log.txt"), encoding="utf-8").read()
