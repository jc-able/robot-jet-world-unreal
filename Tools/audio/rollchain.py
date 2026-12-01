"""P41: the game's landing roll chain as a cue schedule (RJCharacter / RJCharacterModes P40, measured in the v5 capture run
v5capC2_unfold150b: touchdown at 147.5 m/s, 8 repeats ~0.28 s apart, 147 -> 27 m/s in 2.45 s), shared by build_audio.py
(the roll-chain loudness check) and build_demo.py (the demo's roll chain).

Clip time -> world time: from the touchdown the roll clip plays at clamp(v / 20.5, 0.58, 8) up to the hand plant (clip
HP_CLIP), then at the roll rate 1.4 (RollRateMax). Friction from the hand plant: dv/dt = -(30 + 0.25 v) m/s^2. While the speed at
the clip's RollChainLoopEnd (0.69) is above RollChainSpeed (28 m/s) the clip jumps back to RollChainLoopStart (0.30): one
repeated roll. Cue layers sit on clip time: a repeat's layers play at jump + (delay - FIRST_DELAY) / 1.4 (the C++ sets
RepeatRollT0 = LoopStart - 0.245, so the cue's first layer lands on the jump; layers due earlier play at the jump)."""
import math

CARRIER = 20.5
RATE_ROLL, RATE_DIVE_MAX, RATE_MIN = 1.4, 8.0, 0.58
HP_CLIP = 0.36             # clip time of the first contact (hand plant): world 0.05 s after a 147 m/s touchdown at rate ~7.2
LOOP_START, LOOP_END = 0.30, 0.69
CHAIN_SPEED = 28.0
FIRST_DELAY = 0.245        # RJCharacterModes: RepeatRollT0 = RollChainLoopStart - 0.245
CONTACT_CLIP = 0.45        # the roll_contact event inside each roll (clip s)
GETUP_AFTER_LAST = 0.283   # last jump -> getup plant (capture: 5.600 -> 5.883)
GETUP_CLIP_NO_CHAIN = 0.93 # getup plant clip time of a single roll


def friction_speed(v0, dt):
    """speed after dt s of roll friction dv/dt = -(30 + 0.25 v)"""
    a, b = 30.0, 0.25
    return (v0 + a / b) * math.exp(-b * dt) - a / b


def schedule(v0):
    """-> dict: r1 (rate to the hand plant), t_hp, jumps [(t, v)], contacts [t], getup t, clip_to_world(c) of the first roll"""
    r1 = min(max(v0 / CARRIER, RATE_MIN), max(RATE_DIVE_MAX, RATE_ROLL))
    t_hp = HP_CLIP / r1

    def c2w(c):
        return c / r1 if c <= HP_CLIP else t_hp + (c - HP_CLIP) / RATE_ROLL

    jumps, contacts = [], [t_hp]
    t = c2w(LOOP_END)
    period = (LOOP_END - LOOP_START) / RATE_ROLL
    if v0 > CHAIN_SPEED:
        while True:
            v = friction_speed(v0, t - t_hp)
            if v <= CHAIN_SPEED or len(jumps) > 40:
                break
            jumps.append((t, v))
            contacts.append(t + (CONTACT_CLIP - LOOP_START) / RATE_ROLL)
            t += period
    getup = (jumps[-1][0] + GETUP_AFTER_LAST) if jumps else c2w(GETUP_CLIP_NO_CHAIN)
    return {"r1": r1, "t_hp": t_hp, "jumps": jumps, "contacts": contacts, "getup": getup, "c2w": c2w}


def first_roll_db(v, rules):
    """the first roll's speed term (rules.roll_chain.speed_db): 0 dB at <= 20 m/s, +1.8 dB at >= 40 m/s"""
    return 6 * math.log10(min(max(v, 20.0), 40.0) / 20.0)


def repeat_db(v, rules):
    """a repeated roll's speed term (rules.roll_chain.repeat_speed_db): 0 dB at >= 80 m/s, -3.6 dB at 20 m/s"""
    return 6 * math.log10(min(max(v, 20.0), 80.0) / 80.0)


def roll_types(n_repeats, seed=44):
    """P44 (SPEC_V3_P44 8.2): the type of each roll of a chain: the first is always R1 (1); repeats draw from a shuffle bag
    {R1, R2, R3} with no type twice in a row (chains of >= 4 rolls show all three). -> [1, t_1, ..., t_n]"""
    import random
    rng = random.Random(seed)
    out, bag = [1], []
    for _ in range(n_repeats):
        if not bag:
            bag = [1, 2, 3]
            rng.shuffle(bag)
        if bag[0] == out[-1]:                    # never twice in a row: take the next one in the bag instead
            bag.append(bag.pop(0)) if len(bag) > 1 else None
            if bag[0] == out[-1]:                # a one-item bag equal to the last type: refill
                bag = [t for t in (1, 2, 3) if t != out[-1]]
                rng.shuffle(bag)
        out.append(bag.pop(0))
    return out


REPEAT_KEY = {1: "roll_repeat", 2: "roll_repeat", 3: "roll_tuck"}     # R1 / R2 (mirror) / R3 (tuck) repeat cues


def events(v0, cues, t_td=0.0, typed=True):
    """the touchdown + roll chain, layer by layer: ([(onset s, cue key, layer dict, variant k, extra dB)], schedule).
    landing + the whole roll cue (first-roll speed term) on the touchdown, roll_repeat (or roll) per repeat, roll_contact per
    contact, getup at the end"""
    ev = cues["events"]
    rules = cues.get("rules", {})
    s = schedule(v0)
    out = []
    for lay in ev["landing"]:
        out.append((t_td + s["c2w"](max(lay["delay"], 0.0)), "landing", lay, 0, 0.0))
    for lay in ev["roll"]:
        out.append((t_td + s["c2w"](max(lay["delay"], 0.0)), "roll", lay, 0, first_roll_db(v0, rules)))
    rep_key = "roll_repeat" if "roll_repeat" in ev else "roll"
    types = roll_types(len(s["jumps"]))
    s["types"] = types
    for k, (tj, vj) in enumerate(s["jumps"]):
        key = REPEAT_KEY[types[k + 1]] if typed and REPEAT_KEY[types[k + 1]] in ev else rep_key
        for lay in ev[key]:
            out.append((t_td + tj + max(lay["delay"] - FIRST_DELAY, 0.0) / RATE_ROLL, key, lay, k + 1, repeat_db(vj, rules)))
    for k, tc in enumerate(s["contacts"]):
        for lay in ev.get("roll_contact", []):
            out.append((t_td + tc + max(lay["delay"], 0.0), "roll_contact", lay, k, 0.0))
    for lay in ev["getup"]:
        out.append((t_td + s["getup"] + lay["delay"], "getup", lay, 0, 0.0))
    return out, s
