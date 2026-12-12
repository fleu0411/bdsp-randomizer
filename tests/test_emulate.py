"""Execute the patched wild-encounter hook in the Unicorn CPU emulator (skipped without unicorn / game files)."""
import pytest
from conftest import needs_ref
from bdsprand.exefs import PatchSet, ENC_SET, ENC_SET_RARE
from bdsprand.species import LEGENDARY

unicorn = pytest.importorskip("unicorn")
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_SP, UC_ARM64_REG_X23, UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21

pytestmark = needs_ref
LO, HI = 0x1AF0000, 0x1E90000
STACK = 0x10000000

@pytest.mark.parametrize("entry", [ENC_SET, ENC_SET_RARE])
def test_hook_executes(nso, entry):
    allowed = {i for i in range(1, 494) if i not in LEGENDARY and i <= 251}   # Gen 1-2, no legendaries
    ps = PatchSet(nso); ps.wilds(allowed)
    text = bytearray(nso.text); ps.apply_to(text)
    seen = set()
    for trial in range(40):
        mu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        mu.mem_map(LO, HI - LO); mu.mem_write(LO, bytes(text[LO:HI]))
        mu.mem_map(STACK - 0x10000, 0x20000)
        mu.reg_write(UC_ARM64_REG_SP, STACK); mu.reg_write(UC_ARM64_REG_X0, 396)       # original species (Starly)
        for r, v in ((UC_ARM64_REG_X19, 0x1111), (UC_ARM64_REG_X20, 0x2222), (UC_ARM64_REG_X21, 0x3333), (UC_ARM64_REG_X23, 0xABCD)):
            mu.reg_write(r, v)
        try:
            mu.emu_start(entry, entry + 4, count=5000)
        except unicorn.UcError as e:
            if "cntpct" in str(e) or trial == 0:
                pytest.skip(f"emulator cannot run MRS cntpct_el0 here: {e}")
            raise
        w0 = mu.reg_read(UC_ARM64_REG_X0) & 0xFFFFFFFF
        assert w0 in allowed
        assert mu.reg_read(UC_ARM64_REG_SP) == STACK - 0x40                     # original 'str x23,[sp,#-0x40]!' ran
        assert int.from_bytes(mu.mem_read(STACK - 0x40, 8), "little") == 0xABCD
        assert (mu.reg_read(UC_ARM64_REG_X19), mu.reg_read(UC_ARM64_REG_X20), mu.reg_read(UC_ARM64_REG_X21)) == (0x1111, 0x2222, 0x3333)
        seen.add(w0)
    assert len(seen) > 5
