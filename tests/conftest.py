import os, sys, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
REF = os.environ.get("BDSP_REF", os.path.join(os.path.dirname(ROOT), "reference-1.3.0"))
NEEDED = ("main", "masterdatas", "personal_masterdatas", "ev_script")
HAVE_REF = all(os.path.exists(os.path.join(REF, n)) for n in NEEDED)
needs_ref = pytest.mark.skipif(not HAVE_REF, reason="game files not present (set BDSP_REF to your own dump)")

@pytest.fixture(scope="session")
def ref():
    return REF

@pytest.fixture(scope="session")
def nso():
    from bdsprand.exefs import Nso
    return Nso.load(os.path.join(REF, "main"))

@pytest.fixture(scope="session")
def chaos_run(tmp_path_factory):
    from bdsprand.randomizer import randomize
    from bdsprand.options import preset
    o = preset("Chaos", 4242); o.fps60 = True; o.no_affection = True; o.shiny = "1/256"
    out = tmp_path_factory.mktemp("chaos")
    mod, written = randomize(REF, o, out_root=str(out), progress=lambda s: None)
    return o, mod, written
