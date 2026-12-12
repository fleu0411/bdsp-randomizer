"""Tiny synthetic stand-ins (no game data) so the difficulty / floor-item logic is tested on CI too."""
import struct
from bdsprand.randomizer import Randomizer, Log
from bdsprand.options import Options
from bdsprand import difficulty as D

class FakeBundle:
    def __init__(self, trees): self.trees, self.dirty = trees, set()
    def get(self, n): return self.trees[n]
    def has(self, n): return n in self.trees
    def names(self): return list(self.trees)
    def mark(self, n): self.dirty.add(n)

def make_P():
    P = [{"valid_flag": 0, "monsno": 0, "basic_hp": 1, "basic_atk": 1, "basic_def": 1, "basic_agi": 1, "basic_spatk": 1, "basic_spdef": 1,
          "tokusei1": 0, "tokusei2": 0, "tokusei3": 0}]
    for s in range(1, 494):
        b = 30 + (s * 7) % 90
        P.append({"valid_flag": 1, "monsno": s, "basic_hp": b, "basic_atk": b + (s % 30), "basic_def": b, "basic_agi": 40 + s % 70,
                  "basic_spatk": b + (s % 11), "basic_spdef": b, "tokusei1": 1 + s % 120, "tokusei2": 0, "tokusei3": 0})
    return P

def slot(**kw):
    m = dict(D.EMPTY_SLOT); m.update(kw); return m

def poke_row(team):
    row = {"ID": 0}
    for n in range(1, 7):
        m = team[n - 1] if n <= len(team) else D.EMPTY_SLOT
        for k in D.SLOT_KEYS: row[f"P{n}{k}"] = m[k]
    return row

LABELS = ["", "LEADER1_01", "RIVAL_01", "TANPAN_01", "FUTAGO_01", "BIGFOUR1_01", "CHAMPION_01", "GINGALBOSS_01", "GINGALEADER1_01"]

def make_table():
    """Trainer 0 none, 1 leader, 2-4 rival (3 starter variants of one battle), 5 normal, 6 double, 7 E4, 8 champion (6 mons), 9 Cyrus, 10 commander, 11 later rival, 12 odd AI trainer."""
    types = [{"TrainerID": i, "LabelTrType": "DP_Trainers_Type_TR_" + l if l else ""} for i, l in enumerate(LABELS)]
    teams = {0: [], 1: [slot(MonsNo=74, Level=12), slot(MonsNo=95, Level=12), slot(MonsNo=408, Level=14)],
             2: [slot(MonsNo=396, Level=7), slot(MonsNo=387, Level=9)], 3: [slot(MonsNo=396, Level=7), slot(MonsNo=390, Level=9)],
             4: [slot(MonsNo=396, Level=7), slot(MonsNo=393, Level=9)],
             5: [slot(MonsNo=16, Level=5)], 6: [slot(MonsNo=25, Level=20)],
             7: [slot(MonsNo=269 + i, Level=50 + i, Item=275 if i == 0 else 0, EffortHp=252, EffortAtk=252) for i in range(5)],
             8: [slot(MonsNo=300 + i, Level=60 + i) for i in range(6)], 9: [slot(MonsNo=198, Level=40), slot(MonsNo=42, Level=40), slot(MonsNo=215, Level=43)],
             10: [slot(MonsNo=41, Level=14), slot(MonsNo=432, Level=16)],
             11: [slot(MonsNo=396, Level=19), slot(MonsNo=418, Level=20), slot(MonsNo=77, Level=20), slot(MonsNo=388, Level=21)],
             12: [slot(MonsNo=396, Level=5)]}
    typeid = {0: -1, 1: 1, 2: 2, 3: 2, 4: 2, 5: 3, 6: 4, 7: 5, 8: 6, 9: 7, 10: 8, 11: 2, 12: 3}
    ai = {0: 8, 1: 111, 2: 9, 3: 9, 4: 9, 5: 9, 6: 9, 7: 111, 8: 111, 9: 111, 10: 111, 11: 11, 12: 25}
    data = []
    for i in range(13):
        data.append({"TypeID": typeid[i], "FightType": 1 if i == 6 else 0, "AIBit": ai[i], "UseItem1": 23 if i == 7 else 0, "UseItem2": 0,
                     "UseItem3": 0, "UseItem4": 0, "NameLabel": f"DP_Trainers_Name_TR_X{i}"})
    return {"TrainerType": types, "TrainerData": data, "TrainerPoke": [poke_row(teams[i]) for i in range(13)]}, teams

def make_randomizer(opts=None, table=None):
    R = Randomizer.__new__(Randomizer)
    R.o = opts or Options(seed=11, trainers=False, starters=False)
    R.log = Log(); R.say = lambda s: None
    R.P = make_P()
    R.E = [{"ar": []} for _ in range(494)]
    R.L = [{"id": s, "ar": [1, 33, 5, 45, 10, 52, 20, 55, 30, 57]} for s in range(494)]
    R.W = []
    R.starters = [387, 390, 393]
    tab = table or make_table()[0]
    R.md = FakeBundle({"TrainerTable": tab}); R.pm = FakeBundle({}); R.ev = FakeBundle({})
    return R

def team_of(tp, n_slots=6):
    return [{k: tp[f"P{n}{k}"] for k in D.SLOT_KEYS} for n in range(1, n_slots + 1) if tp[f"P{n}MonsNo"] > 0]

# ---- ev_script style trees for floor items
def f2i(v): return struct.unpack("<i", struct.pack("<f", float(v)))[0]
def arg(t, d): return {"argType": t, "data": d}
def ball_script(n, item, count=1):
    return {"Label": f"ev_fld_item_{n}", "Commands": [{"Arg": [arg(0, 187), arg(1, f2i(item)), arg(1, f2i(count))]}, {"Arg": [arg(0, 3)]}]}
def hide_script(n, item, count=1):
    return {"Label": f"ev_hide_item_{n}", "Commands": [{"Arg": [arg(0, 60), arg(2, 234), arg(1, f2i(item))]}, {"Arg": [arg(0, 60), arg(2, 235), arg(1, f2i(count))]},
                                                       {"Arg": [arg(0, 60), arg(2, 236), arg(1, f2i(1000 + n))]}, {"Arg": [arg(0, 24), arg(5, 0)]}]}
def empty_hide(n):
    return {"Label": f"ev_hide_item_{n}", "Commands": [{"Arg": [arg(0, 24), arg(5, 0)]}, {"Arg": [arg(0, 24), arg(5, 0)]}]}

def make_item_table():
    items = []
    def add(no, pocket, price=100): items.append({"no": no, "fld_pocket": pocket, "price": price})
    add(0, 0, 0); add(1, 1, 0)                       # None, Master Ball
    for n in (2, 3, 4): add(n, 1, 200)               # balls
    add(5, 1, 0); add(16, 1, 200)                    # Safari (price 0), Cherish Ball
    add(17, 0, 300); add(23, 0, 3000)                # medicine
    add(50, 4, 4800); add(111, 4, 2100); add(112, 4, 0)    # Rare Candy, Odd Keystone, Griseous Orb (price 0)
    add(137, 9, 50)                                  # mail
    add(149, 3, 20); add(86, 6, 500); add(55, 2, 700)
    add(216, 9, 3000)                                # Exp Share (dummy pocket)
    for n in range(328, 328 + 100): add(n, 5, 3000)  # TM01-TM100 pocket (420-427 are the HMs)
    add(440, 8, 0); add(451, 8, 0); add(453, 8, 0); add(463, 8, 0)    # key items
    add(700, 4, 100); add(1130, 5, 3000)             # Gen 8 stuff outside the pool
    machines = [{"itemNo": 328 + k, "machineNo": k + 1, "wazaNo": 100 + k} for k in range(100)] + [{"itemNo": 1130, "machineNo": 101, "wazaNo": 14}]
    return {"Item": items, "WazaMachine": machines}

def make_ev(balls, hides, scripted=()):
    fld = {"Scripts": [ball_script(i, it) for i, it in enumerate(balls)] + list(scripted) + [{"Label": "ev_itemget_flditem_true", "Commands": []}], "StrList": []}
    hide = {"Scripts": [hide_script(i, it) for i, it in enumerate(hides)] + [empty_hide(len(hides) + k) for k in range(3)], "StrList": []}
    return FakeBundle({"fld_item": fld, "hide_item": hide})
