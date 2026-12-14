"""New Pokemon (proof of concept): Zekrom in Brilliant Diamond 1.0.0.

Approach: SLOT REPLACEMENT. BDSP has exactly 493 species (PersonalTable rows 0-493 plus form rows); the
species count is baked into the game code, the save format checks and dozens of tables, and BDSP ships
no 3D model, icon, cry or animations for anything past #493. So instead of adding a new species ID, the
new Pokemon takes over one existing single-stage legendary's slot (default: Rayquaza #384):

  * PersonalTable row: Zekrom's base stats, Dragon/Electric typing, Teravolt, catch rate 3, growth,
    genderless, Undiscovered egg group, height 2.9 m, weight 345 kg, colour black.
  * WazaOboeTable (level-up moves): Zekrom's Sword/Shield learnset. Fusion Bolt and Bolt Strike exist in
    WazaTable but are flagged invalid in BDSP (no battle animation), so they are swapped for Wild Charge
    and Volt Tackle. Every move used is checked against WazaTable.isValid at build time.
  * Name: MONSNAME_<slot> in the English message bundle(s) that hold the species names becomes "Zekrom".
  * TM/HM compatibility is the host's (Rayquaza's list already covers Zekrom's Dragon/Electric TMs).

Everything is RomFS data built from the player's own dump; nothing from the game is shipped.
Save safety: the saved Pokemon is still species #384 with normal, valid moves - if the mod is removed it
simply shows up as Rayquaza again, so saves never break.
Known limits: it uses the HOST's 3D model, icon, cry and Pokedex entry until a Zekrom model is converted
into a BDSP asset bundle (see docs/NEW_SPECIES.md). The host species is no longer obtainable.
"""
import os
from . import species as S

# PersonalTable field values (types: Pml typing 15=Dragon 12=Electric; colour 4=black; grow 5=slow;
# egg group 15=Undiscovered; sex 255=genderless; ability 164=Teravolt (TokuseiNo.TERABORUTEEZI))
NEW_SPECIES = {
    "zekrom": {
        "name": "Zekrom", "natdex": 644, "default_host": 384,
        "personal": dict(basic_hp=100, basic_atk=150, basic_def=120, basic_spatk=120, basic_spdef=100, basic_agi=90,
                         type1=15, type2=12, get_rate=3, give_exp=306, sex=255, egg_birth=120, initial_friendship=0,
                         egg_group1=15, egg_group2=15, grow=5, tokusei1=164, tokusei2=164, tokusei3=164,
                         height=290, weight=3450, color=4, item1=0, item2=0, item3=0),
        # Sword/Shield level-up learnset (level, move); 559 Fusion Bolt / 550 Bolt Strike are invalid in BDSP
        "learnset": [(1, 225), (1, 246), (1, 422), (1, 568), (8, 163), (16, 242), (24, 428), (32, 337), (40, 85),
                     (48, 559), (56, 304), (64, 87), (72, 286), (80, 200), (88, 550)],
        "substitute": {559: 528, 550: 344},    # Fusion Bolt -> Wild Charge, Bolt Strike -> Volt Tackle
    },
}
HOSTS = {384: "Rayquaza", 486: "Regigigas", 485: "Heatran"}   # single-stage, single-form legendaries

def apply_personal(P, E, L, W, key, host):
    """Rewrite the host slot in the PersonalTable / EvolveTable / WazaOboeTable lists. Returns notes."""
    spec = NEW_SPECIES[key]
    if host not in HOSTS:
        raise ValueError(f"new species host must be one of {', '.join(f'{k} {v}' for k, v in HOSTS.items())}")
    row = P[host]
    if row["monsno"] != host or row["form_max"] != 1:
        raise ValueError(f"PersonalTable row {host} is not a single-form species")
    if host < len(E) and E[host]["ar"]:
        raise ValueError(f"{S.name(host)} evolves; pick a host that does not")
    for k, v in spec["personal"].items():
        if k not in row:
            raise ValueError(f"PersonalTable has no field {k}")
        row[k] = v
    ar, subs = [], []
    for lvl, mv in spec["learnset"]:
        if not (0 <= mv < len(W)) or not W[mv]["isValid"]:
            new = spec["substitute"].get(mv)
            if new is None or not W[new]["isValid"]:
                continue
            subs.append(f"move {mv} -> {new}")
            mv = new
        ar += [lvl, mv]
    L[host]["ar"] = ar
    notes = [f"{spec['name']} (national #{spec['natdex']}) now lives in {HOSTS[host]}'s slot #{host}: "
             f"stats {row['basic_hp']}/{row['basic_atk']}/{row['basic_def']}/{row['basic_spatk']}/{row['basic_spdef']}/{row['basic_agi']}, "
             f"Dragon/Electric, Teravolt, {len(ar) // 2} level-up moves"]
    if subs:
        notes.append(f"{spec['name']}: moves without a BDSP battle animation swapped ({', '.join(subs)})")
    notes.append(f"{spec['name']} uses {HOSTS[host]}'s 3D model, icon and cry (no {spec['name']} model exists in BDSP yet); "
                 f"{HOSTS[host]} itself is replaced")
    return notes

def _is_unityfs(p):
    try:
        with open(p, "rb") as f: return f.read(7) == b"UnityFS"
    except OSError:
        return False

def _rename_in(bundle, host, new_name):
    hits = 0
    for asset in bundle.names():
        if not asset.endswith("_monsname") or "whitelist" in asset:
            continue
        tt = bundle.get(asset)
        for lab in tt.get("labelDataArray", []):
            if lab.get("labelName") == f"MONSNAME_{host:03d}" and lab.get("wordDataArray"):
                lab["wordDataArray"][0]["str"] = new_name
                lab["wordDataArray"][0]["strWidth"] = -1.0
                for wd in lab["wordDataArray"][1:]:
                    wd["str"] = ""
                bundle.mark(asset); hits += 1
    return hits

def patch_names(english_path, english_bundle, host, new_name, load):
    """Rename MONSNAME_<host> in the English bundle, or in any other bundle in the same Message folder.
    Returns (english_bundle or None, {path: other_bundle}, notes)."""
    notes, others = [], {}
    b = english_bundle or load(english_path)
    if _rename_in(b, host, new_name):
        return b, others, [f"Species name #{host} -> {new_name} ({os.path.basename(english_path)})"]
    folder = os.path.dirname(english_path)
    for fn in sorted(os.listdir(folder)):
        p = os.path.join(folder, fn)
        if p == english_path or not os.path.isfile(p) or not _is_unityfs(p):
            continue
        low = fn.lower()
        if not ("english" in low or "common" in low or "monsname" in low):
            continue
        try:
            ob = load(p)
        except Exception:
            continue
        if _rename_in(ob, host, new_name):
            others[p] = ob
            notes.append(f"Species name #{host} -> {new_name} ({fn})")
    if not others:
        notes.append(f"Species name: no English monsname table found next to {os.path.basename(english_path)}; "
                     f"the game will still show {HOSTS.get(host, host)}'s name")
    return english_bundle, others, notes
