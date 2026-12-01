#!/usr/bin/env python3
"""Summarize an -rjlog CSV: one line per mode/clip change plus events and cues. Usage: summarize.py <csv> [--every S]"""
import csv, sys
MODES = ['Robot', 'Dash', 'Fold', 'Jet', 'JetBrake', 'Unfold', 'Fall', 'Land']
path = sys.argv[1]
every = float(sys.argv[sys.argv.index('--every') + 1]) if '--every' in sys.argv else 0.0
last = None; nxt = 0.0
with open(path) as f:
    for r in csv.DictReader(f):
        t = float(r['t']); key = (r['mode'], r['clip'])
        ev = r['events'].strip(); cu = r['cues'].strip()
        tick = every and t >= nxt
        if key != last or ev or cu or tick:
            if tick: nxt = t + every
            print(f"t={t:7.3f} {MODES[int(r['mode'])]:8s} {r['clip']:14s} ct={float(r['clip_t']):5.3f} st={int(r['stages']):2d} "
                  f"vh={float(r['speed_h']):6.0f} csh={float(r['c_speed_h']):6.0f} vz={float(r['vz']):6.0f} agl={float(r['agl']):7.0f} "
                  f"p={float(r['pitch']):6.1f} r={float(r['roll']):6.1f} z={float(r['cz']):7.0f} {('ev:' + ev) if ev else ''} {('cue:' + cu) if cu else ''}")
        last = key
