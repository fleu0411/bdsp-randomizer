"""Command-line interface:  BDSPRandomizer --cli -i <romfs/exefs folder> [-o out | --ryujinx [path]] ..."""
import argparse, json, random, sys
from . import VERSION
from .detect import detect
from .options import Options, PRESETS, preset
from .randomizer import randomize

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
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k not in d: raise SystemExit(f"unknown option {k!r}; known: {', '.join(d)}")
        d[k] = parse_value(d[k], v)
    return Options.from_dict(d)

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
    p.add_argument("--print-code", action="store_true", help="print the settings code and exit")
    a = p.parse_args(argv)
    o = build_options(a)
    if a.print_code:
        print(o.code()); return 0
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
