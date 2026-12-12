from dataclasses import dataclass, asdict, fields
import base64, json, zlib

@dataclass
class Options:
    seed: int = 0
    # Wild
    wild_true_random: bool = True          # Universal True-Random Wilds (ExeFS code patch)
    wild_exclude_legendaries: bool = False
    wild_max_gen: int = 4
    wild_tables: bool = True               # also randomize FieldEncountTable / ugdata if those bundles are present
    # Starters / statics
    starters: bool = True
    starter_mode: str = "random"           # random | custom
    starter_custom: str = ""               # e.g. "25,133,4"
    starter_legendaries: bool = False
    starter_basic_only: bool = True
    rival_follows_starter: bool = True
    statics: bool = False                  # _SP_WILD_BTL_SET / _WILD_BTL_SET in ev_script
    statics_story_legendaries: bool = False
    gift_eggs: bool = False                # _ADD_TAMAGO (Happiny / Riolu eggs)
    # Trainers & difficulty
    trainers: bool = True
    trainer_mode: str = "similar"          # random | similar
    trainer_legendaries: bool = False
    trainer_max_gen: int = 4
    trainer_full_evo_level: int = 0        # 0 = off; evolve trainer Pokemon at/above this level
    trainer_level_pct: int = 0             # -50..100
    boss_level_pct: int = 0                # extra % for Gym Leaders / Elite Four / Cynthia / Galactic bosses
    trainer_remove_items: bool = False
    tower_trainers: bool = False
    # Pokemon / stats / types
    random_abilities: bool = False
    ability_ban_bad: bool = True
    random_types: bool = False
    stats_mode: str = "off"                # off | shuffle | randomize
    stats_pct: int = 25
    catch_mult: int = 1
    catch_min: int = 0                     # Route 201 mercy floor (0 = off)
    exp_mult: int = 1                      # PersonalTable.give_exp scaling
    # Evolutions
    trade_evos: bool = True
    random_evos: bool = False
    # Moves & TMs
    moves_levelup: bool = False
    moves_stab_pct: int = 40
    moves_4_start: bool = False
    tm_compat: str = "off"                 # off | random | full
    # Shops & items
    shops: bool = False
    shop_keep_essentials: bool = True
    zero_grind_mart: bool = False          # cheap Rare Candy + Ultra Ball in every mart
    pickup: bool = False
    # QoL (ExeFS)
    fps60: bool = False
    shiny: str = "vanilla"                 # vanilla | 1/1024 | 1/512 | 1/256 | 1/100
    no_affection: bool = False
    game_speed: str = "1x"                 # 1x | 1.5x | 2x | 3x (music stays normal)
    spoiler_log: bool = True

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        names = {f.name for f in fields(cls)}
        o = cls()
        for k, v in d.items():
            if k in names:
                setattr(o, k, type(getattr(o, k))(v))
        return o

    def code(self):
        raw = zlib.compress(json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":")).encode(), 9)
        body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return f"BDSR1-{zlib.crc32(raw) & 0xFFFF:04X}-{body}"

    @classmethod
    def from_code(cls, code):
        code = code.strip()
        if not code.startswith("BDSR1-"):
            raise ValueError("not a BDSR1 settings code")
        _, crc, body = code.split("-", 2)
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if f"{zlib.crc32(raw) & 0xFFFF:04X}" != crc:
            raise ValueError("settings code checksum mismatch")
        return cls.from_dict(json.loads(zlib.decompress(raw)))

PRESETS = {
    "Standard": dict(),
    "Chaos": dict(random_abilities=True, random_types=True, stats_mode="shuffle", random_evos=True,
                  moves_levelup=True, tm_compat="random", shops=True, pickup=True, statics=True,
                  statics_story_legendaries=True, gift_eggs=True, trainer_mode="random",
                  trainer_legendaries=True, tower_trainers=True, shiny="1/256"),
    "Soul Link": dict(wild_exclude_legendaries=True, trainer_level_pct=10, boss_level_pct=10,
                      catch_min=45, trainer_full_evo_level=40, fps60=True, no_affection=True),
}

def preset(name, seed=0):
    o = Options.from_dict(PRESETS[name]); o.seed = seed
    return o
