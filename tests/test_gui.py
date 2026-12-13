"""GUI smoke test: needs a display (skipped on headless CI; run with xvfb-run locally)."""
import pytest
from bdsprand import difficulty as D
from bdsprand.options import Options, preset

tk = pytest.importorskip("tkinter")

@pytest.fixture()
def app():
    from bdsprand.gui import App
    try:
        a = App()
    except tk.TclError:
        pytest.skip("no display available")
    a.update()
    yield a
    a.destroy()

def settle(a):
    for _ in range(3): a.update()

def test_mode_picker_fills_options_and_goes_custom_on_tweak(app):
    assert app.v["difficulty"].get() == "normal"
    for m in D.MODES:
        app.v["difficulty"].set(m); app.pick_mode(); settle(app)
        o = app.collect()
        assert o.difficulty == m and all(getattr(o, k) == v for k, v in D.MODE_VALUES[m].items())
        assert app.mode_desc.get() == D.DESCRIPTIONS[m]
    app.v["difficulty"].set("hard"); app.pick_mode(); settle(app)
    app.v["boss_ev"].set(10); settle(app)
    assert app.v["difficulty"].get() == "custom" and app.collect().boss_ev == 10 and app.collect().boss_team_add == 1
    app.v["boss_ev"].set(84); settle(app)
    assert app.v["difficulty"].get() == "hard"
    app.v["boss_rush"].set(True); settle(app)
    assert app.v["difficulty"].get() == "custom" and "Boss rush is on" in app.mode_desc.get()

def test_presets_codes_and_floor_items_roundtrip_through_the_gui(app):
    app.apply(preset("Brutal", 4)); settle(app)
    assert app.v["difficulty"].get() == "brutal" and app.collect().boss_team_add == 2
    app.v["floor_items"].set(True); app.v["floor_item_mode"].set("random"); settle(app)
    o = app.collect()
    assert o.floor_items and o.floor_item_mode == "random"
    app.apply(Options()); settle(app)
    assert app.v["difficulty"].get() == "normal" and not app.collect().floor_items
    app.apply(Options.from_code(o.code())); settle(app)
    assert app.collect().to_dict() == o.to_dict()

def test_exefs_and_shiny_buttons(app, tmp_path, monkeypatch):
    from bdsprand import constants as C
    from bdsprand.exefs import parse_ips32, SHINY_CAVE
    texts = []
    def walk(w):
        for c in w.winfo_children():
            try: texts.append(c.cget("text"))
            except Exception: pass
            walk(c)
    walk(app)
    assert "ExeFS Patch Only..." in texts and "Update Shiny Patch Only (Keep Save)..." in texts
    mod = tmp_path / C.MOD_NAME / "exefs"; mod.mkdir(parents=True)
    from tkinter import messagebox
    monkeypatch.setattr(messagebox, "showinfo", lambda *a, **k: None)
    app.dest.set("folder"); app.out.set(str(tmp_path)); app.v["shiny"].set("1/512")
    app.shiny_only()
    assert SHINY_CAVE + C.NSO_HEADER in parse_ips32((mod / C.IPS_NAME).read_bytes())
