from rv import *
c = json.load(open(AU+"/cues.json"))
need = set(); bad = []
for key, layers in c["events"].items():
    for i, l in enumerate(layers):
        for f in ("wav", "delay", "gain_db"):
            if f not in l: bad.append((key, i, "missing " + f))
        for f in ("delay", "gain_db", "pitch"):
            if f in l and not isinstance(l[f], (int, float)): bad.append((key, i, f + " not number"))
        if "variants" in l and not isinstance(l["variants"], list): bad.append((key, i, "variants not list"))
        if l.get("variants") and l["wav"] not in l["variants"]: bad.append((key, i, "wav not in its variants"))
        need.add(l["wav"]); need.update(l.get("variants") or [])
for k, v in c["loops"].items():
    if "wav" not in v or not isinstance(v.get("gain_db", 0.0), (int, float)): bad.append(("loop", k))
    need.add(v["wav"])
missing = sorted(w for w in need if not os.path.exists(W + w))
print("events", len(c["events"]), "loops", len(c["loops"]), "wavs named", len(need), "missing", missing, "bad", bad)
CUE_KEYS = ["footstep_hard","footstep_soft","footstep_snow","footstep_water","pushoff_ground","pushoff_roof","jump","ack_fold","fold_ground","fold_air","lock_ground","lock_air","ignite_ground","ignite_air","ack_unfold","airbrake","unfold","unfold_lock","engine_cut","landing","landing_heavy","landing_light","splash","roll","roll_contact","skid_scrape","getup","wall_hit","flyby","afterburner_ignite","sonic_boom","roll_repeat","crash_impact","crash_unfold","crash_land","getup_back","roll_tuck","punch_whoosh","punch_hit","blaster_deploy","blaster_fire","blaster_impact","blaster_overheat","jet_guns_tail","gun_impact","missile_launch","missile_lock","missile_hit","explosion_big","enemy_down","hit_taken","hitmarker"]
LOOP_KEYS = ["jet_roar","jet_roar_bright","turbine_whine","whistle_idle","whistle_high","engine_sub","jetbed_original","wind_fall","air_rush","robot_idle_hum","walk_servo","city_street","wind_gusts_high","jet_afterburner","jet_idle","jet_guns","crash_fall"]
print("importer CUE_KEYS missing:", sorted(set(CUE_KEYS)-set(c["events"])), "extra (imported anyway):", sorted(set(c["events"])-set(CUE_KEYS)))
print("LOOP_KEYS missing:", sorted(set(LOOP_KEYS)-set(c["loops"])))
# all wav formats
fm = {}
for w in sorted(need):
    try: ch, sr, sw, nf = info(W+w); fm.setdefault((ch, sr, sw), 0); fm[(ch, sr, sw)] += 1
    except Exception as e: print("unreadable", w, e)
print("formats", fm)
# variant counts equal for paired layers
bf = c["events"]["blaster_fire"]; print("blaster_fire variant counts", [len(l["variants"]) for l in bf])
print("jet_guns_distant", c["loops"]["jet_guns_distant"])
# json strictness
json.loads(open(AU+"/cues.json").read(), parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
print("strict JSON ok")
