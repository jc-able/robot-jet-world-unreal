#!/usr/bin/env python3
"""P46 camera + AI rules for check_rules.py (p46_cam_ai; brief docs/briefs/p46.md, v8 findings 3 + 4):
  25 aim reticle off the robot: on every aiming frame with the aim view fully in (events token p46ret:<c>, written by
     ARJCharacter::TickCamera in bot runs with -rjlog), the screen centre (the reticle) lies OUTSIDE the robot's projected
     bone box; c = signed clearance in half screen heights (+ = clear). FAIL when any c <= 0 or when the aim is held >= 0.6 s
     without a probe.
  26 melee target visible: on the frames the melee two-shot is fully on (token p46mv:<vis>:<a>, a >= 0.99), the target's
     projected box is on screen and not covered by the player's box (vis = visible share). The boxes are bone AABBs, so this is
     conservative (a box overlap is not always a silhouette overlap). FAIL when > 15 % of those frames have vis < 0.5 or the
     two-shot holds < 1.5 s after the combo's 3rd hit (the knockdown must be seen); reported otherwise.
check(rows) -> (results {rule: str}, fails {rule: [str]}).

Stand-alone: rules_p46_cam.py --log <game.log> [...]  = the enemy jet gun passes from the RJTEST log lines (bursts per enemy jet
while the player is within 2 km: >= 1 burst per ~10 s; no enemy crashes)."""
import re
import sys

RULES = (25, 26)


def toks(r, key):
    out = []
    for t in r.get('ev', ()):
        if t.startswith(key):
            out.append(t[len(key):])
    return out


def check(rows):
    res = {k: 'N/A' for k in RULES}
    fails = {k: [] for k in RULES}
    if not rows:
        return res, fails
    # ------------------------------------------------------------------ 25 reticle off the robot while aiming
    vals = []
    aim_t0 = None
    noprobe = 0.0
    for r in rows:
        v = toks(r, 'p46ret:')
        if v:
            c = float(v[0]); vals.append((r['t'], c))
            if c <= 0.0:
                fails[25].append(f"t={r['t']:.3f} reticle on the robot (clearance {c:.3f} half heights)")
        aim = str(r.get('aim', '0')).strip() == '1'
        if aim:
            aim_t0 = r['t'] if aim_t0 is None else aim_t0
            if not v and r['t'] - aim_t0 >= 0.6:
                noprobe += r['dt']
        else:
            aim_t0 = None
    if noprobe > 0.1:
        fails[25].append(f"aim held >= 0.6 s for {noprobe:.2f} s without a p46ret probe (aim view not in?)")
    if vals:
        cs = sorted(c for _, c in vals)
        res[25] = ('PASS' if not fails[25] else 'FAIL') + f" ({len(vals)} aiming frames; clearance min {cs[0]:.3f} / median {cs[len(cs) // 2]:.3f} half heights)"
    elif fails[25]:
        res[25] = 'FAIL (no probe)'
    else:
        res[25] = 'N/A (no aiming)'
    # ------------------------------------------------------------------ 26 melee target visible
    full = []
    hit3 = [r['t'] for r in rows if 'melee_hit:3' in r['ev']]
    for r in rows:
        v = toks(r, 'p46mv:')
        if v:
            vis, a = (float(x) for x in v[0].split(':')[:2])
            if a >= 0.99:
                full.append((r['t'], vis))
    if full:
        low = [t for t, vis in full if vis < 0.5]
        share = len(low) / len(full)
        if share > 0.15:
            fails[26].append(f"{share * 100:.0f} % of the two-shot frames show < 50 % of the target (first t={low[0]:.2f})")
        holds = []
        for th in hit3:
            after = [t for t, _ in full if t >= th]
            # contiguous run of fully-on frames after the hit
            run = 0.0; prev = th
            for t in after:
                if t - prev > 0.05:
                    break
                run = t - th; prev = t
            holds.append(run)
            if run < 1.5:
                fails[26].append(f"t={th:.2f} the two-shot holds only {run:.2f} s after the 3rd hit (the knockdown must be seen)")
        vs = sorted(vis for _, vis in full)
        res[26] = ('PASS' if not fails[26] else 'FAIL') + f" ({len(full)} two-shot frames; target visible min {vs[0]:.2f} / median {vs[len(vs) // 2]:.2f}; " \
            + (f"held {', '.join(f'{h:.2f}' for h in holds)} s after the 3rd hit" if holds else 'no 3rd hit') + ")"
    else:
        res[26] = 'N/A (no melee two-shot)'
    return res, fails


# ---------------------------------------------------------------------------------------------- enemy gun passes (log)
RX_T = re.compile(r'RJTEST t=([0-9.]+) ')
RX_BURST = re.compile(r'RJTEST enemy (\d+) burst (\d+) t=([0-9.]+) mode (\d+) state (\d+) dist (\d+) m')
RX_PASS = re.compile(r'RJTEST enemy (\d+) pass (\d+) t=([0-9.]+) closest (\d+) m')
RX_CRASH = re.compile(r'RJTEST enemy (\d+) CRASH t=([0-9.]+)')
RX_EN = re.compile(r'\[(\d+) st(-?\d+) m(\d+) hp([0-9.]+) d(\d+)m')


def enemy_log(path, near=2000.0, window=10.0):
    bursts, passes, crashes, track = {}, {}, [], {}
    for line in open(path, errors='replace'):
        m = RX_BURST.search(line)
        if m:
            bursts.setdefault(int(m.group(1)), []).append((float(m.group(3)), int(m.group(4)), float(m.group(6))))
            continue
        m = RX_PASS.search(line)
        if m:
            passes.setdefault(int(m.group(1)), []).append((float(m.group(3)), float(m.group(4))))
            continue
        m = RX_CRASH.search(line)
        if m:
            crashes.append((int(m.group(1)), float(m.group(2))))
            continue
        mt = RX_T.search(line)
        if mt and '[' in line and (' enemies: ' in line or 'first_minutes step' in line):
            t = float(mt.group(1))
            for e in RX_EN.finditer(line):
                track.setdefault(int(e.group(1)), []).append((t, int(e.group(3)), float(e.group(5)), float(e.group(4))))
    out = []; ok = True
    for e, tr in sorted(track.items()):
        bs = [b[0] for b in bursts.get(e, []) if b[1] == 3]
        # time spans when this enemy is a live jet within `near` m of the player (1 s samples)
        spans = []; cur = None
        for t, mode, d, hp in tr:
            on = mode == 3 and d <= near and hp > 0
            if on and cur is None: cur = [t, t]
            elif on: cur[1] = t
            elif cur is not None: spans.append(cur); cur = None
        if cur is not None: spans.append(cur)
        near_s = sum(b - a for a, b in spans)
        gaps = []
        for a, b in spans:
            if b - a < window: continue
            pts = [a] + [x for x in bs if a <= x <= b] + [b]
            gaps.append(max((pts[i + 1] - pts[i], pts[i]) for i in range(len(pts) - 1)))
        worst, worst_t = max(gaps) if gaps else (None, None)
        if not any(m == 3 for _, m, _, _ in tr):
            out.append(f"enemy {e}: never a jet (robot role); bursts {len(bursts.get(e, []))}")
            continue
        rate = (len([x for x in bs if any(a <= x <= b for a, b in spans)]) / near_s * 10.0) if near_s > 0 else 0.0
        bad = worst is not None and worst > window * 1.25
        ok = ok and not bad
        pl = passes.get(e, [])
        out.append(f"enemy {e}: jet within {near / 1000:.0f} km for {near_s:.0f} s, jet bursts {len(bs)} ({rate:.1f} per 10 s there), "
                   f"longest gap {('%.1f s from t=%.1f' % (worst, worst_t)) if worst is not None else 'n/a'}{' FAIL' if bad else ''}; passes {len(pl)}"
                   + (f", closest {min(p[1] for p in pl):.0f} m" if pl else ''))
    for e, t in crashes:
        out.append(f"enemy {e}: CRASH at t={t:.2f} FAIL"); ok = False
    return ok, out


if __name__ == '__main__':
    args = sys.argv[1:]
    if args[:1] == ['--log']:
        allok = True
        for p in args[1:]:
            ok, lines = enemy_log(p)
            print(f"== {p}: {'PASS' if ok else 'FAIL'}")
            for l in lines: print('  ' + l)
            allok = allok and ok
        sys.exit(0 if allok else 1)
    print(__doc__)
