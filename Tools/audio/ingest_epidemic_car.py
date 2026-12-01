#!/usr/bin/env python3
"""Lambo sound (lambo_sound): JC's Epidemic Sound downloads -> SourceArt/car/sound/epidemic/<name>.flac (mono, 48 kHz, 24-bit,
lossless) + epidemic/index.json (Epidemic id, title, source format, measurements). The FLACs are the committed sources of every
car sound built by Tools/audio/build_audio_car.py (as SourceArt/audio/generated/*.flac for the jet); the WAV downloads are not
kept. Re-download: the Epidemic connector's DownloadSoundEffect with the id below (JC's subscription), then

  /opt/homebrew/bin/python3 -P Tools/audio/ingest_epidemic_car.py <download dir>   (<download dir>/<key>/a.wav per sound)

Mono = (L + R) / 2 (the engine takes are dual mono: L = R exactly). 96 / 192 kHz -> 48 kHz by ffmpeg swr (64-tap, cutoff 0.97).
"""
import json, os, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_probe_car as P

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "car", "sound", "epidemic")
SR = 48000
# key -> (file name, Epidemic id, title, role)
MANIFEST = {
    "des07": ("eng_rx8_designed_0k_idle_f08b31", "f08b3171-e152-406d-81a0-53ac54d0c35e", "Vehicles, Car, 8 231HP RENESIS, Take 07, Onboard, Designed, 0k RPM Idle, , Loop", "engine"),
    "des08": ("eng_rx8_designed_1k_2b5791", "2b5791a6-22d2-42cf-88f9-05a3a2639b27", "Vehicles, Car, 8 231HP RENESIS, Take 08, Onboard, Designed, 1k RPM, Loop", "engine"),
    "des09": ("eng_rx8_designed_2k_82f150", "82f1504f-e8d4-4936-884c-fc067cc8779f", "Vehicles, Car, 8 231HP RENESIS, Take 09, Onboard, Designed, 2k RPM, Loop", "engine"),
    "des10": ("eng_rx8_designed_3k_2c5575", "2c55755b-4351-420b-8ce1-085cdfd0d419", "Vehicles, Car, 8 231HP RENESIS, Take 10, Onboard, Designed, 3k RPM, Loop", "engine"),
    "des11": ("eng_rx8_designed_4k_359b4d", "359b4d8e-0c3c-4ee3-a9e5-3eb284b99689", "Vehicles, Car, 8 231HP RENESIS, Take 11, Onboard, Designed, 4k RPM, Loop", "engine"),
    "des12": ("eng_rx8_designed_5k_243d2c", "243d2cde-8975-4af4-9020-c3a9c99b389c", "Vehicles, Car, 8 231HP RENESIS, Take 12, Onboard, Designed, 5k RPM, Loop", "engine"),
    "des13": ("eng_rx8_designed_6k_0e41a2", "0e41a2ec-d76e-4d89-a05a-5bf651b02be7", "Vehicles, Car, 8 231HP RENESIS, Take 13, Onboard, Designed, 6k RPM, Loop", "engine"),
    "des14": ("eng_rx8_designed_7k_814a28", "814a2856-fc8b-4619-bb38-8299a989378b", "Vehicles, Car, 8 231HP RENESIS, Take 14, Onboard, Designed, 7k RPM, Loop", "engine"),
    "des15": ("eng_rx8_designed_8k_028715", "028715a7-9ad3-4bad-aba1-91ec5b075aa1", "Vehicles, Car, 8 231HP RENESIS, Take 15, Onboard, Designed, 8k RPM, Loop", "engine"),
    "skid01": ("tyre_squeal_brake_skid01_4b2086", "4b208695-6295-4bf5-b833-ee86a349eaa0", "Vehicles, Brake, Car, Tire Squeal, Brake Skid 01", "tyre"),
    "skid04": ("tyre_squeal_brake_skid04_950508", "950508b5-37fb-49b7-b9e8-11ee8083d1d2", "Vehicles, Brake, Car, Tire Squeal, Brake Skid 04", "tyre"),
    "skid05": ("tyre_squeal_brake_skid05_e225c0", "e225c005-4c18-4e8b-8347-d7ac0b162729", "Vehicles, Brake, Car, Tire Squeal, Brake Skid 05", "tyre"),
    "skid06": ("tyre_squeal_brake_skid06_171a6a", "171a6aed-6d88-45f4-b40b-2ca8792a7a82", "Vehicles, Brake, Car, Tire Squeal, Brake Skid 06", "tyre"),
    "p911shift": ("shift_porsche911_ext_multiple_ef55e3", "ef55e3ed-499b-4bb8-9ba1-14d470272da5", "Vehicles, Mechanism, Porsche, 911, 1970, Ext, Gear, Shift, Multiple", "shift"),
    "crash02": ("crash_car_heavy02_5390d6", "5390d6cc-687f-4aa0-8e0d-eae095ac2d4b", "Destruction, Crash & Debris, Car Crash, Heavy 02", "crash"),
    "crash04": ("crash_car_heavy04_9bb307", "9bb3077b-215d-491a-b575-94ce11e0d6e6", "Destruction, Crash & Debris, Car Crash, Heavy 04", "crash"),
    "wreckdoor": ("body_car_wreck_slam_door_0243da", "0243da19-2e42-4737-8e72-7065283d590f", "Vehicles, Door, Car Wreck, Slam Door, Debris, MKH 50", "body"),
    "hatch": ("body_car_hatchback_close_8b33e1", "8b33e1ff-2b69-416b-82b6-e5464dd0d9de", "Vehicles, Door, Car, Exterior, Hatchback Close 01 (JC's SFX Library copy)", "body"),
    "susprattle": ("susp_car_heavy_rattle_f468ed", "f468ed0a-81f8-4693-ad91-b2bbfa9a45d2", "Vehicles, Suspension, Car, Interior, Heavy Rattle", "suspension"),
}


def main(dl):
    os.makedirs(OUT, exist_ok=True)
    idx_path = os.path.join(OUT, "index.json")
    idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {"about": __doc__.strip().splitlines()[0], "sounds": {}}
    for key, (name, sid, title, role) in MANIFEST.items():
        src = os.path.join(dl, key, "a.wav")
        if not os.path.exists(src):
            continue
        info = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels,bits_per_sample", "-of", "csv=p=0", src],
                              capture_output=True, text=True, check=True).stdout.strip().split(",")
        dst = os.path.join(OUT, name + ".flac")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-ac", "1", "-af", f"aresample={SR}:filter_size=64:phase_shift=10:cutoff=0.97",
                        "-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24", dst], check=True)
        pr = P.probe(dst)
        x = P.decode(dst)
        idx["sounds"][name] = {"epidemic_id": sid, "title": title, "role": role, "source": {"sample_rate": int(info[0]), "channels": int(info[1]),
                               "bits": info[2] if len(info) > 2 else None}, "file": name + ".flac", "seconds": round(len(x) / SR, 4),
                               "peak_dbfs": round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 2), "rms_dbfs": pr["rms_dbfs"],
                               "bands": pr["bands"], "shs_f0_hz": pr["shs_f0_hz"]}
        print(name, idx["sounds"][name]["seconds"], "s", pr["rms_dbfs"], "dBFS")
    json.dump(idx, open(idx_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1])
