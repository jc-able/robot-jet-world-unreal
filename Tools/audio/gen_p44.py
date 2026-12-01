#!/usr/bin/env python3
"""P44 sound-effect generations (ElevenLabs sound-effects API, the same call as P40: POST /v1/sound-generation, model
eleven_text_to_sound_v2, output pcm_48000) for the combat / crash cues where JC's original videos have nothing fitting
(SPEC_V3_P44 11.3 "Generated" column). Spends JC's ElevenLabs credits (JC allowed generation in P40); every call is logged
with its credit cost (response header `character-cost`) in SourceArt/audio/generated/SOURCES.json under "p44".

An ElevenLabs API key is needed (a paid API: every call spends credits): set ELEVENLABS_API_KEY in the environment; it is
never printed and no key is stored in this repo:

  ELEVENLABS_API_KEY=... python3 Tools/audio/gen_p44.py <outdir> [name ...]

Writes <outdir>/el_p44_<name>.flac (as received: 48 kHz 16-bit, stereo or mono) and <outdir>/gen_p44_log.json. Names
already present in <outdir> are skipped (no double charge). Choosing the used takes and copying them into
SourceArt/audio/generated/ is a separate, manual step (build_audio.py reads them from there).
"""
import json, os, subprocess, sys, time, urllib.request, urllib.error

GENS = {
    # crash (J9)
    "crash_glass_a": ("A giant metal robot jet slams into the glass facade of an office tower: a violent crunch of shattering "
                      "window glass and cracking concrete, metal panels buckling, then glass shards raining down. No music.", 3.0, False, 0.6),
    "crash_glass_b": ("Huge heavy impact into a skyscraper's glass curtain wall: explosive smash of breaking glass panes, a deep "
                      "concrete crack and tearing steel, falling glass debris tinkling down", 3.0, False, 0.6),
    "crash_scrape_a": ("An enormous metal robot crashes onto its back on asphalt and slides a short way: a heavy body slam, a harsh "
                       "grinding metal-on-concrete scrape with skittering debris, then it stops", 2.5, False, 0.6),
    # punches (J5)
    "punch_whoosh_a": ("A fast heavy robotic arm throwing a punch: a short servo motor whir rising into a sharp air whoosh, no "
                       "impact", 1.0, False, 0.65),
    "punch_hit_a": ("A massive metal robot fist punching the armored chest of another metal robot: a heavy deep metallic clang and "
                    "crunch of armor plates, short and powerful", 1.5, False, 0.6),
    "punch_hit_b": ("Heavy steel fist impact on thick metal armor: a punchy low thud with a bright metallic crack and a short "
                    "ringing rattle of plates", 1.5, False, 0.6),
    # blaster (J5)
    "blaster_fire_a": ("Four separate sci-fi plasma blaster shots from a robot's arm cannon, each a punchy energetic zap with a "
                       "bright electric crack and a short low thump, evenly spaced with silence between the shots", 4.0, False, 0.6),
    "blaster_impact_a": ("Four separate plasma energy bolts hitting a concrete wall, evenly spaced: each a sizzling electric burst "
                         "with crackle and a small crumble of debris, silence between", 4.0, False, 0.6),
    "blaster_overheat_a": ("An overheated robotic arm cannon venting: a loud pressurized steam hiss burst that fades out, then a few "
                           "metallic ticks as it cools down", 2.0, False, 0.6),
    # jet guns (J6)
    "jet_guns_loop_a": ("A fighter jet's rotary cannon firing continuously: the rapid fierce buzzing brrrt of a 20 mm gatling gun, "
                        "constant rate and level, steady, no start and no stop", 6.0, True, 0.65),
    "jet_guns_tail_a": ("The end of a fighter jet gatling cannon burst: the last rounds, then the spinning barrels winding down "
                        "with a mechanical whine while the gunfire echo fades away", 2.5, False, 0.6),
    "gun_impact_a": ("Four separate short bursts of cannon rounds striking concrete and metal, evenly spaced: sharp ricochets, "
                     "pings, cracks and debris, silence between", 4.0, False, 0.6),
    # missiles (J6 phase 2)
    "missile_launch_a": ("An air-to-air missile launching from a fighter jet: a sharp ignition pop and a fierce rocket motor whoosh "
                         "rushing away into the distance", 2.5, False, 0.6),
    # enemies (J7)
    "explosion_big_a": ("A huge mid-air explosion of a giant metal robot jet: a deep thunderous blast and fireball roar, metal "
                        "debris scattering and raining down, rolling echo over a city", 5.0, False, 0.6),
    "explosion_big_b": ("A massive fiery explosion destroying a large armored machine: a powerful deep boom, crackling fireball, "
                        "shrapnel and burning debris falling for seconds, long rumbling tail", 5.0, False, 0.6),
    # second pass (P44): single short takes, so every rotating variant is one clean shot / hit
    "blaster_shot_1": ("A single short punchy sci-fi plasma blaster shot: a bright electric zap with a sharp crack and a low thump, "
                       "very short tail, then silence", 0.6, False, 0.7),
    "blaster_shot_2": ("One energetic laser cannon shot from a robot's arm: a quick descending electric pew with a punchy low kick, "
                       "short, then silence", 0.6, False, 0.7),
    "blaster_shot_3": ("A single heavy plasma rifle blast: a crackling electric burst with a deep punch, short and tight, then "
                       "silence", 0.6, False, 0.7),
    "blaster_hit_1": ("A single plasma energy bolt hitting a concrete wall: a short sizzling electric burst and a small crumble "
                      "of debris, then silence", 0.8, False, 0.7),
    "blaster_hit_2": ("One laser bolt striking a metal panel: a sharp electric zap-crack with sparks fizzing out, short, then "
                      "silence", 0.8, False, 0.7),
    "gun_hit_1": ("A single burst of three cannon rounds hitting concrete: quick sharp cracks and chips of debris, short, then "
                  "silence", 0.6, False, 0.7),
    "gun_hit_2": ("A short burst of cannon rounds striking a steel plate: sharp metallic pings and a ricochet whine, then "
                  "silence", 0.6, False, 0.7),
    "jet_guns_tail_b": ("A gatling gun's barrels spinning down after the firing stops: a whirring electric motor winding down "
                        "from fast to slow to silence, with a fading gunfire echo", 2.0, False, 0.7),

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
    logp = os.path.join(out, "gen_p44_log.json")
    log = json.load(open(logp)) if os.path.exists(logp) else {}
    key = api_key()
    for n in names:
        flac = os.path.join(out, f"el_p44_{n}.flac")
        if os.path.exists(flac):
            print(f"{n}: exists, skipped"); continue
        prompt, dur, loop, infl = GENS[n]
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
