#!/usr/bin/env python3
"""P48 gun sound generations (ElevenLabs sound-effects API, the same call as gen_p44.py: POST /v1/sound-generation, model
eleven_text_to_sound_v2, output pcm_48000) for JC's P48 request: high-caliber gunshots, a heavy 30 mm-style jet cannon,
bullets hitting robot / jet armour (metal tang, ricochets) and bullet impacts on concrete. Spends JC's ElevenLabs credits
(standing permission P41); every call is logged with its credit cost (response header `character-cost`) in
<outdir>/gen_p48_log.json, and the used / rejected takes go into SourceArt/audio/generated/SOURCES.json under "p48".
Brief cap: 2,500 credits (the script refuses to start a call once the log's total reaches CAP).

An ElevenLabs API key is needed (a paid API: every call spends credits): set ELEVENLABS_API_KEY in the environment; it is
never printed and no key is stored in this repo:

  ELEVENLABS_API_KEY=... python3 Tools/audio/gen_p48.py <outdir> [name ...]

Writes <outdir>/el_p48_<name>.flac (as received: 48 kHz 16-bit) and <outdir>/gen_p48_log.json. Names already present are
skipped (no double charge). Picking the used takes and copying them into SourceArt/audio/generated/ is a separate step
(build_audio.py reads them from there; Tools/audio/p48_guns.py builds the gun layers from them).
"""
import json, os, subprocess, sys, time, urllib.request, urllib.error

CAP = 2500

GENS = {
    # ---- 1. the arm gun: a high-caliber single shot (blaster_fire)
    "shot_50cal_a": ("A single .50 caliber anti-materiel rifle shot fired outdoors: an extremely loud sharp supersonic crack "
                     "with a deep powerful boom you feel in your chest, then a short echo off distant buildings. One shot only.",
                     1.2, False, 0.7),
    "shot_50cal_b": ("One heavy .50 BMG sniper rifle gunshot, close up, outdoors: violent muzzle blast, sharp crack, deep low "
                     "thump, a short slap-back echo, then silence", 1.2, False, 0.7),
    "shot_cannon_c": ("A single shot from a heavy 25 mm autocannon outdoors: a hard punchy bang with a deep low boom and a "
                      "metallic mechanical clack of the action, short echo, then silence", 1.2, False, 0.7),
    "shot_rifle_d": ("A single high caliber rifle shot: a loud cracking report with a heavy bass punch and the metallic "
                     "clack of the bolt, short outdoor reverb, then silence", 1.0, False, 0.7),
    "shot_hmg_e": ("One single round from a .50 cal heavy machine gun: a sharp loud bang with a deep chest-thumping low end, "
                   "very short tail, then silence", 0.8, False, 0.7),
    "shot_street_f": ("A single powerful gunshot from a large caliber rifle fired in a city street: a sharp crack and a deep "
                      "boom echoing briefly off the buildings, then silence", 1.5, False, 0.7),
    "action_a": ("The heavy mechanical action of a large caliber gun cycling after a shot: a quick hard metallic clack-clack "
                 "of steel parts sliding and locking, no gunshot", 0.6, False, 0.7),
    # ---- 2. the jet nose cannon (rounds placed on the 0.05 s grid by p48_guns.py) + its tail
    "cannon_round_a": ("A single round fired from a 30 mm aircraft autocannon, one shot only: a hard heavy explosive bang "
                       "with a deep thump, very short, then silence", 0.6, False, 0.75),
    "cannon_round_b": ("One single 30 mm cannon shot from a fighter jet, heard close: a punchy deep boom with a sharp crack, "
                       "tight and short, then silence", 0.6, False, 0.75),
    "cannon_round_c": ("One heavy autocannon round fired: a short violent boom with a bright crack and a deep low punch, "
                       "no echo, then silence", 0.5, False, 0.75),
    "cannon_burst_d": ("A heavy 30 mm autocannon firing a steady burst at twenty rounds per second: every shot a distinct "
                       "deep heavy bang, rapid thudding, constant rate and level, no start and no stop", 3.0, True, 0.7),
    "gun_spin_e": ("The electric motor and rotating barrels of a gatling cannon spinning fast: a steady mechanical whir and "
                   "rattle of the rotating mechanism, constant pitch, no gunshots", 3.0, True, 0.7),
    "cannon_tail_f": ("A 30 mm gatling cannon burst ending: the last three heavy rounds, then the barrels spinning down with "
                      "a whirring whine, and the gunfire echo rolling away across a city, then silence", 2.5, False, 0.65),
    # ---- 3. a bullet hitting a robot or a jet (bullet_hit_metal)
    "metal_hit_a": ("A single heavy bullet striking a thick steel armor plate: a sharp loud metallic tang and clank with a "
                    "short bright ringing over a low thud, then silence", 0.8, False, 0.7),
    "metal_hit_b": ("One high caliber round hitting the steel armor of a giant robot: a hard metallic clang with a short "
                    "inharmonic ring, then silence", 0.8, False, 0.7),
    "metal_hit_c": ("A bullet slamming into a thick metal plate: a hard punchy steel clank, a bright metallic ping that "
                    "rings briefly, short, then silence", 0.7, False, 0.7),
    "metal_hit_d": ("Heavy machine gun round impact on armored steel: a sharp crack-tang of metal with a dull low thump "
                    "and a quick metallic ring, then silence", 0.7, False, 0.7),
    "ricochet_a": ("A bullet hitting a steel plate and ricocheting away: a sharp metallic ping-tang followed by a fast "
                   "whizzing ricochet whine, then silence", 1.0, False, 0.7),
    "ricochet_b": ("Bullet impact on metal armor with a ricochet: a hard metallic clank and a descending whistling zing of "
                   "the round flying off, then silence", 1.0, False, 0.7),
    "ricochet_c": ("A rifle round glancing off a steel tank: a bright metallic spang and a short ricochet whine flying away, "
                   "then silence", 0.9, False, 0.7),
    # ---- 4. bullet impacts on concrete / ground (blaster_impact)
    "concrete_hit_a": ("A single high caliber bullet hitting a concrete wall: a sharp hard crack and a burst of chipped "
                       "concrete debris and dust falling, short, then silence", 0.9, False, 0.7),
    "concrete_hit_b": ("One heavy rifle round slamming into concrete: a punchy crack, chunks of concrete breaking off and "
                       "small debris skittering, then silence", 0.9, False, 0.7),
    "ground_hit_c": ("A heavy bullet impact in the ground of a city street: a punchy thud and crack of asphalt with gravel "
                     "and debris scattering, short, then silence", 0.9, False, 0.7),
    # ---- P48 review fix (crash round, p48_audio_int item 4): real ricochets for bullet_hit_metal variants 6 and 8, whose
    # owned synthetic whines (pure falling tones) shared the old sci-fi zap's signature
    "ricochet_d": ("Real field recording: a rifle bullet striking a thick steel plate and ricocheting off: a hard metallic "
                   "smack, then a short ragged whizzing ricochet as the deformed bullet tumbles away, realistic, no music, "
                   "then silence", 1.0, False, 0.7),
    "ricochet_e": ("A heavy machine gun round glancing off armored steel at close range: a sharp metal spang and a brief "
                   "noisy tearing whiz of the ricochet flying away, realistic war recording, then silence", 1.0, False, 0.7),
    "ricochet_f": ("Bullet ricochet off a steel wall, close: a bright metallic ping-crack immediately followed by a fast "
                   "fluttering whirr of the fragment flying off, realistic, then silence", 0.9, False, 0.7),
    "ricochet_g": ("A single round bouncing off a steel armor plate: a metallic clang and a short realistic ricochet zip, "
                   "a real gunfight recording, not a laser, not science fiction, then silence", 0.9, False, 0.7),
}


def api_key():
    """The ElevenLabs API key (sound-effects generation is a paid API): set ELEVENLABS_API_KEY in the environment.
    No key is stored in this repo."""
    k = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not k:
        sys.exit("an ElevenLabs API key is needed: set ELEVENLABS_API_KEY (generation spends ElevenLabs credits)")
    return k


def generate(key, prompt, dur, loop, infl):
    body = {"text": prompt, "duration_seconds": dur, "prompt_influence": infl, "model_id": "eleven_text_to_sound_v2"}
    if loop:
        body["loop"] = True
    req = urllib.request.Request("https://api.elevenlabs.io/v1/sound-generation?output_format=pcm_48000",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read(), r.headers.get("character-cost")


def main():
    out = os.path.abspath(sys.argv[1])
    os.makedirs(out, exist_ok=True)
    names = sys.argv[2:] or list(GENS)
    logp = os.path.join(out, "gen_p48_log.json")
    log = json.load(open(logp)) if os.path.exists(logp) else {}
    key = api_key()
    for n in names:
        base = n.split("@")[0]                       # name@2 = a second take of the same prompt
        flac = os.path.join(out, f"el_p48_{n.replace('@', '_t')}.flac")
        if os.path.exists(flac):
            print(f"{n}: exists, skipped"); continue
        tot = sum(v["credits"] for v in log.values() if isinstance(v.get("credits"), int))
        if tot >= CAP:
            print(f"cap reached ({tot} >= {CAP}), stop"); break
        prompt, dur, loop, infl = GENS[base]
        t0 = time.time()
        try:
            pcm, cost = generate(key, prompt, dur, loop, infl)
        except urllib.error.HTTPError as e:
            print(f"{n}: HTTP {e.code} {e.read()[:300]!r}"); continue
        ch = 2 if abs(len(pcm) / (48000 * 4) - dur) < abs(len(pcm) / (48000 * 2) - dur) else 1
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", "48000", "-ac", str(ch), "-i", "-", flac],
                       input=pcm, check=True)
        log[n] = {"prompt": prompt, "duration_s": dur, "loop": loop, "prompt_influence": infl,
                  "credits": int(cost) if cost and cost.isdigit() else cost, "channels": ch,
                  "received_s": round(len(pcm) / (48000 * 2 * ch), 3), "file": os.path.basename(flac),
                  "made": time.strftime("%Y-%m-%d %H:%M"), "took_s": round(time.time() - t0, 1)}
        json.dump(log, open(logp, "w"), indent=1)
        print(f"{n}: {log[n]['received_s']} s, {ch} ch, credits {cost}")
    tot = sum(v["credits"] for v in log.values() if isinstance(v.get("credits"), int))
    print("credits total (this log):", tot)


if __name__ == "__main__":
    main()
