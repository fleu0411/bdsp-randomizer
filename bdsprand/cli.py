"""Command-line interface:  BDSPRandomizer --cli -i <romfs/exefs folder> [-o out | --ryujinx [path]] ..."""
import argparse, json, random, sys
from . import VERSION
from .detect import detect
from .options import Options, PRESETS, preset
from .difficulty import MODES, MODE_VALUES
from .randomizer import randomize, ryujinx_mods_dir
from .exefs import SHINY_CHOICES

def parse_value(cur, raw):
    if isinstance(cur, bool): return raw.lower() in ("1", "true", "yes", "on")
    if isinstance(cur, int): return int(raw)
    return raw

def build_options(a):
    seed = a.seed if a.seed is not None else random.randrange(1, 10**9)
    if a.code: o = Options.from_code(a.code)
    elif a.preset_file:
        with open(a.preset_file) as f: o = Options.from_dict(json.load(f))
    else: o = preset(a.preset, seed)
    if a.seed is not None or not a.code: o.seed = seed
    d = o.to_dict()
    sets = [kv.partition("=") for kv in (a.set or [])]
    if a.difficulty: sets.insert(0, ("difficulty", "=", a.difficulty))
    if a.boss_rush: sets.append(("boss_rush", "=", "true"))
    if a.rival_scaling: sets.append(("rival_scaling", "=", "true"))
    if a.floor_items: sets += [("floor_items", "=", "true"), ("floor_item_mode", "=", a.floor_items)]
    sets.sort(key=lambda s: s[0] != "difficulty")      # a mode loads its defaults first, then single --set values override them
    for k, _, v in sets:
        if k not in d: raise SystemExit(f"unknown option {k!r}; known: {', '.join(d)}")
        if k == "difficulty":
            if v.lower() not in MODES + ("custom",): raise SystemExit(f"difficulty must be one of {', '.join(MODES)}, custom")
            if v.lower() in MODE_VALUES: d.update(MODE_VALUES[v.lower()])
            d[k] = v.lower()
        else:
            d[k] = parse_value(d[k], v)
    try:
        return Options.from_dict(d)
    except ValueError as e:
        raise SystemExit(str(e))

def main(argv=None):
    p = argparse.ArgumentParser(prog="BDSPRandomizer --cli", description=f"BDSP Randomizer {VERSION} (Brilliant Diamond 1.0.0)")
    p.add_argument("-i", "--input", action="append", required=False, help="folder(s) holding your extracted RomFS and/or ExeFS (searched recursively)")
    p.add_argument("-o", "--output", help="output folder (the mod folder BDSP_Randomizer/ is created inside)")
    p.add_argument("--ryujinx", nargs="?", const="", default=None, metavar="RYUJINX_DIR", help="install straight into Ryujinx mods (optional custom Ryujinx data folder)")
    p.add_argument("--seed", type=int)
    p.add_argument("--preset", default="Standard", choices=list(PRESETS))
    p.add_argument("--preset-file")
    p.add_argument("--code", help="settings code (BDSR1-...)")
    p.add_argument("--set", action="append", metavar="KEY=VALUE", help="override one option (repeatable)")
    p.add_argument("--info", action="store_true", help="only show which files were detected")
    p.add_argument("--difficulty", choices=list(MODES), help="difficulty mode: loads its settings (then --set can still change single ones)")
    p.add_argument("--boss-rush", action="store_true", help="bosses at Brutal, every other trainer at Easy")
    p.add_argument("--rival-scaling", action="store_true", help="the rival fields 3, 4, 5, then 6 Pokemon in successive battles")
    p.add_argument("--floor-items", nargs="?", const="shuffle", choices=["shuffle", "random"], help="randomize overworld Poke Ball items and hidden items (default mode: shuffle)")
    p.add_argument("--print-code", action="store_true", help="print the settings code and exit")
    p.add_argument("--exefs-only", action="store_true", help="write ONLY a standalone ExeFS patch mod (BDSP_ExeFS_Patch/exefs/<build id>.ips) from exefs/main; RomFS is not needed or touched")
    p.add_argument("--main", help="path to exefs/main for --exefs-only (otherwise found under -i)")
    p.add_argument("--shiny-patch-only", choices=list(SHINY_CHOICES), metavar="ODDS",
                   help="swap ONLY the shiny patch inside an existing mod's ExeFS .ips (keeps your save, RomFS and every other patch): " + ", ".join(SHINY_CHOICES))
    p.add_argument("--mod", help="mod folder / Ryujinx mods folder / .ips file for --shiny-patch-only (default: your Ryujinx BDSP_Randomizer mod)")
    a = p.parse_args(argv)
    o = build_options(a)
    if a.print_code:
        print(o.code()); return 0
    if a.shiny_patch_only:
        from .exefs_tools import update_shiny_only
        target = a.mod or a.output or ryujinx_mods_dir(a.ryujinx or None)
        res = update_shiny_only(target, a.shiny_patch_only)
        print(f"Shiny odds now {res['choice']} (real shinies) in {res['ips']}")
        print(f"  replaced {res['removed']} old shiny record(s), kept {res['kept']} other record(s); RomFS and save untouched")
        print("  Close and reopen the game in Ryujinx (same save) to use it.")
        return 0
    if a.exefs_only:
        from .exefs_tools import build_exefs_only
        main_path = a.main or (detect(a.input, scan_encount=False).get("main") if a.input else None)
        if not main_path: p.error("--exefs-only needs exefs/main: give --main PATH or -i FOLDER")
        if a.ryujinx is None and not a.output: p.error("give -o OUTPUT or --ryujinx")
        out = ryujinx_mods_dir(a.ryujinx or None) if a.ryujinx is not None else a.output
        ips, notes = build_exefs_only(main_path, o, out)
        print("ExeFS-only patch written to", ips)
        for n in notes: print("  ", n)
        return 0
    if not a.input: p.error("-i/--input is required")
    if a.info:
        for k, v in detect(a.input).items(): print(f"{k:22s} {v}")
        return 0
    if a.ryujinx is None and not a.output: p.error("give -o OUTPUT or --ryujinx")
    mod, written = randomize(a.input, o, out_root=a.output, ryujinx=a.ryujinx is not None,
                             ryujinx_path=a.ryujinx or None, progress=lambda s: print("..", s))
    print(f"Seed {o.seed}  settings code {o.code()}")
    print("Mod written to", mod)
    for w in written: print("  ", w)
    return 0

if __name__ == "__main__":
    sys.exit(main())
