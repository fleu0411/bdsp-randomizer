"""ExeFS-only tools: a standalone ExeFS patch mod, and swapping just the shiny patch in an existing mod.

Neither tool reads or writes RomFS or save data. Ryujinx applies ExeFS .ips patches when the game boots,
so close the game and start it again (same save) after using them.
"""
import os
from . import constants as C
from .exefs import Nso, PatchSet, update_ips_shiny, parse_ips32, shiny_note, SHINY_CHOICES, GAME_SPEEDS
from .species import gen_of, LEGENDARY

EXEFS_MOD_NAME = "BDSP_ExeFS_Patch"

def _is_ips_name(fn):
    low = fn.lower()
    return low.endswith(".ips") and low.startswith(C.BUILD_ID.lower())

def find_mod_ips(path):
    """Find the Brilliant Diamond <build id>.ips to update under 'path' (a .ips file, a mod folder, or a Ryujinx
    mods folder). Prefers this tool's own mod folders. Returns a path; it may not exist yet when the mod
    folder has no exefs patch (it is then created there)."""
    if os.path.isfile(path):
        if not _is_ips_name(os.path.basename(path)):
            raise ValueError(f"{path} is not a Brilliant Diamond 1.0.0 ExeFS patch ({C.BUILD_ID}...ips)")
        return path
    if not os.path.isdir(path):
        raise FileNotFoundError(f"folder not found: {path}")
    found = []
    for root, dirs, files in os.walk(path):
        for fn in files:
            if _is_ips_name(fn) and os.path.basename(root).lower() == "exefs":
                found.append(os.path.join(root, fn))
    ours = [p for p in found if os.path.basename(os.path.dirname(os.path.dirname(p))) == C.MOD_NAME]
    if len(ours) == 1: return ours[0]
    if len(found) == 1: return found[0]
    if len(found) > 1:
        raise ValueError("more than one Brilliant Diamond ExeFS patch found - pick the exact mod folder:\n" + "\n".join(found))
    # a randomizer mod folder that has no exefs patch yet (e.g. made without exefs/main)
    for cand in (path, os.path.join(path, C.MOD_NAME)):
        if os.path.basename(cand) == C.MOD_NAME and os.path.isdir(cand):
            return os.path.join(cand, "exefs", C.IPS_NAME)
    raise FileNotFoundError(f"no {C.MOD_NAME} mod / Brilliant Diamond ExeFS patch found under {path}")

def update_shiny_only(path, choice):
    """Swap ONLY the shiny records in an existing ExeFS patch. Keeps wilds/starters/FPS/speed/affection records,
    never touches RomFS or the save. Returns a dict with what changed."""
    if choice not in SHINY_CHOICES:
        raise ValueError(f"shiny odds must be one of {', '.join(SHINY_CHOICES)}")
    ips = find_mod_ips(path)
    old = None
    if os.path.exists(ips):
        with open(ips, "rb") as f: old = f.read()
    new, removed, added = update_ips_shiny(old, choice)
    os.makedirs(os.path.dirname(ips), exist_ok=True)
    tmp = ips + ".tmp"
    with open(tmp, "wb") as f: f.write(new)
    os.replace(tmp, ips)
    kept = len(parse_ips32(new)) - added
    log = os.path.join(os.path.dirname(os.path.dirname(ips)), "spoiler_log.txt")
    if os.path.exists(log):
        from . import VERSION
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"\n[Shiny patch updated by BDSP Randomizer {VERSION}] "
                    + (shiny_note(choice) if choice != "vanilla" else "Shiny odds vanilla (1/4096)") + "\n")
    return {"ips": ips, "choice": choice, "removed": removed, "added": added, "kept": kept}

def build_exefs_only(main_path, opts, out_root, mod_name=EXEFS_MOD_NAME):
    """Write ONLY <out_root>/<mod_name>/exefs/<build id>.ips from exefs/main and the ExeFS options
    (true-random wilds, 60 FPS, shiny odds, affection, Game Speed). Starters are left out on purpose: they
    must match the rival teams in a randomized RomFS. Returns (ips path, notes)."""
    nso = Nso.load(main_path)
    ps = PatchSet(nso)
    o = opts
    if o.wild_true_random:
        allowed = [s for s in range(1, C.MAX_SPECIES + 1)
                   if gen_of(s) <= o.wild_max_gen and (not o.wild_exclude_legendaries or s not in LEGENDARY)]
        ps.wilds(allowed)
    if o.fps60: ps.fps60()
    if o.shiny != "vanilla": ps.shiny(o.shiny)
    if o.no_affection: ps.no_affection()
    if o.game_speed != "1x":
        if o.game_speed not in GAME_SPEEDS:
            raise ValueError(f"game_speed must be one of {', '.join(GAME_SPEEDS)}")
        ps.game_speed(o.game_speed)
    if not ps.patches:
        raise ValueError("no ExeFS option is turned on (true-random wilds, 60 FPS, shiny odds, affection or Game Speed)")
    ips = os.path.join(out_root, mod_name, "exefs", C.IPS_NAME)
    os.makedirs(os.path.dirname(ips), exist_ok=True)
    data = ps.ips32()
    with open(ips, "wb") as f: f.write(data)
    notes = list(ps.notes)
    other = os.path.join(out_root, C.MOD_NAME, "exefs", C.IPS_NAME)
    if mod_name != C.MOD_NAME and os.path.exists(other):
        with open(other, "rb") as f:
            theirs = parse_ips32(f.read())
        mine = parse_ips32(data)
        clash = [o2 for o2, d in mine.items() for t, td in theirs.items() if o2 < t + len(td) and t < o2 + len(d)]
        if clash:
            notes.append(f"WARNING: your {C.MOD_NAME} mod already patches some of the same code - "
                         f"turn off one of the two mods in Ryujinx (or use 'Update Shiny Patch Only' on it instead)")
    return ips, notes
