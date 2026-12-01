#!/usr/bin/env python3
"""Compare a headless jet-suite run against the golden set (Lambo phase 0, SPEC_LAMBO 4.3 rule J / 4.6 item 2).

Usage:
  golden_diff.py <prefix> [--golden DIR] [--suite FILE] [--only S1,S2] [--tol] [--full] [--run-dir DIR] [--json OUT] [--max-lines N]
  golden_diff.py --make-golden <prefix> [--golden DIR] [--run-dir DIR] [--suite FILE] [--backup DIR] [--note TEXT]
    <prefix>   the run_scenarios.sh prefix of the run to check: Saved/RJTest/<prefix>_<scenario>_<T|W>.csv and its cue log
               <prefix>_<scenario>_<T|W>_cues.csv (an item without an explicit map has no _<T|W> in the run's names, as in
               run_scenarios.sh; the golden name always carries the map)
    --golden   golden folder (default Saved/RJTest/golden_jet; files <scenario>_<T|W>.csv, <scenario>_<T|W>_cues.csv, MANIFEST.txt)
    --run-dir  where the run's files are (default Saved/RJTest)
    --suite    scenario list (default Tools/test/suite_jet.txt, the 58 jet scenarios)
    --only     check only these scenario names
    --tol      tolerance mode = the spec 4.6 fallback (positions <= 0.1 cm, speeds <= 0.1 %, angles <= 0.01 deg wrapped at
               360, the rest see TOL / CUE_TOL below; events stay exact); only to SIZE a difference: the gate is the default exact mode
    --full     also compare the frames after a CUTOFF entry (the table is empty since lambo_phase0b)
    --json     write the per-scenario result as JSON
    --make-golden  copy that run's CSVs, cue logs and rules report into --golden, write MANIFEST.txt (sha256 of every file)
               and, with --backup DIR, the same set into DIR as well (the previous backup moves into DIR/prev_<date>);
               refuses (exit 2, nothing written) when a target is the run folder, or not empty without a MANIFEST.txt
               written by this script, or when --backup is the --golden folder
Exit 0 = every scenario identical (or within tolerance), 1 = a difference, 2 = a file is missing or the golden set fails
its MANIFEST.txt checksums (checked before every compare).

What is compared (rows matched by position; the row counts must match):
  * the per-frame CSV: every golden column; ignored: wall-clock columns (IGNORE: real_ms) and any column the run has but the
    golden set does not (e.g. the car columns appended in phase 1); a golden column missing from the run is a failure
  * the cue log (*_cues.csv: t, owner, player, src, key, vol_db, pitch, x, y, z, dist_m; one row per cue, in firing order):
    every golden column, row by row; a cue log on one side only is a failure
  * exact mode (default) is strictly exact: equal text, or numbers of equal value (1.50 == 1.5); events / cues tokens
    compare IN ORDER, token by token; angles are NOT wrapped (0 vs 360 is a difference)
  * ids normalised in both modes: `target_id` and every token that starts with `hit:` map to their first-seen order in that
    file (IdOf = GetUniqueID() % 100000 shifts when any UObject is added; -1 stays -1); `melee_hit:N` is the combo step
  * --tol: numbers within the TOL / CUE_TOL tolerances; events / cues tokens stay exact and in order (spec 4.6 'events
    identical')
  * CUTOFF: frames (and cue rows from that frame's t) on are not compared, for known run-to-run randomness in the game.
    Empty since lambo_phase0b seeded the enemy respawn / FX yaw for bot runs (two runs + a no-op rebuild run: 58/58
    identical); see docs/status/lambo_phase0.md and docs/status/lambo_phase0b.md
"""
import os as _rj_os  # public copy: RJ_ROOT = the repo root, found from this file's own location
def _rj_root(d=_rj_os.path.dirname(_rj_os.path.abspath(__file__))):
    while not _rj_os.path.isfile(_rj_os.path.join(d, "RobotJetWorld.uproject")):
        if _rj_os.path.dirname(d) == d:
            raise RuntimeError("Robot Jet World root (RobotJetWorld.uproject) not found above " + __file__)
        d = _rj_os.path.dirname(d)
    return d
RJ_ROOT = _rj_root()
import csv, hashlib, json, math, os, re, shutil, sys, time

R = f'{RJ_ROOT}'
IGNORE = {'real_ms'}
TOKEN_COLS = ('events', 'cues')
ID_COLS = ('target_id',)
NUM = re.compile(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
# <scenario>_<map>: (first frame NOT compared, why). Phase 0 had enemy_jet_duel_T from 1381 (the unseeded enemy respawn);
# lambo_phase0b seeded it for bot runs (RJEnemyDirector::UseSpawnRng), so the table is empty. Add an entry only with the
# lead's / JC's OK and record it in docs/status.
CUTOFF = {}

# --tol mode: (absolute, relative) per column; a value passes if |a-b| <= max(abs, rel * max(|a|, |b|)).
POS = ('cx', 'cy', 'cz', 'agl', 'ax', 'ay', 'az', 'mz')                    # cm
SPEED = ('c_speed_h', 'vz', 'speed_h', 'speed', 'roll_speed')              # cm/s
ANGLE = ('pitch', 'roll', 'yaw', 'torso_yaw', 'torso_roll', 'cam_yaw', 'cam_pitch', 'vel_yaw', 'lean_vis', 'bank', 'fov',
         'chest_up')                                                        # deg
TOL = {c: (0.1, 0.0) for c in POS}
TOL.update({c: (0.01, 0.001) for c in SPEED})       # 0.1 % (0.01 cm/s floor so a 0 vs 1e-6 is not a fail)
TOL.update({c: (0.01, 0.0) for c in ANGLE})         # 0.01 deg
TOL.update({'clip_t': (1e-4, 0.0), 'cue_db': (0.01, 0.0), 'heat': (1e-3, 0.0), 'throttle': (1e-3, 0.0),
            'in_mx': (1e-3, 0.0), 'in_my': (1e-3, 0.0)})
# cue log columns in --tol mode (x, y, z are cm; dist_m is metres: 0.1 cm = 0.001 m)
CUE_TOL = {'t': (1e-4, 0.0), 'vol_db': (0.01, 0.0), 'pitch': (1e-4, 0.0), 'x': (0.1, 0.0), 'y': (0.1, 0.0), 'z': (0.1, 0.0),
           'dist_m': (0.001, 0.0)}
EXACT = (0.0, 0.0)
MANIFEST = 'MANIFEST.txt'
SHA_LINE = re.compile(r'^([0-9a-f]{64})  (\S+)$')


def num(s):
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def delta(c, x, y, wrap=False):
    d = abs(x - y)
    return min(d, abs(d - 360.0)) if wrap and c in ANGLE else d     # --tol only: -179.99 vs 180.0 is 0.01 deg


def close(a, b, tol, c='', wrap=False):
    """exact mode: tol = EXACT, wrap False -> equal text or numbers of equal value"""
    if a == b:
        return True
    x, y = num(a), num(b)
    if x is None or y is None:
        return False
    ab, rel = tol
    return delta(c, x, y, wrap) <= max(ab, rel * max(abs(x), abs(y)))


def load(path):
    with open(path, newline='') as f:
        rd = csv.DictReader(f)
        return rd.fieldnames, list(rd)


def normalise_ids(rows):
    """map target_id values and hit:N tokens to their first-seen order (one mapping per file)"""
    seen = {}

    def m(v):
        if v in ('-1', ''):
            return v
        if v not in seen:
            seen[v] = 'id%d' % (len(seen) + 1)
        return seen[v]
    for r in rows:
        for c in ID_COLS:
            if c in r:
                r[c] = m(r[c])
        for c in TOKEN_COLS:
            if r.get(c) and 'hit:' in r[c]:
                r[c] = ' '.join(('hit:' + m(t[4:])) if t.startswith('hit:') else t for t in r[c].split())
    return len(seen)


def tok_key(t):
    """token shape with its numbers blanked: tokens of the same shape are compared number by number"""
    return NUM.sub('#', t)


def tokens_equal(a, b, tol):
    """events / cues cells: the same tokens IN THE SAME ORDER (both modes); numbers inside a token within tol"""
    if a == b:
        return True
    ta, tb = a.split(), b.split()
    if len(ta) != len(tb):
        return False
    for x, y in zip(ta, tb):
        if x == y:
            continue
        if tok_key(x) != tok_key(y):
            return False
        nx, ny = NUM.findall(x), NUM.findall(y)
        if not all(close(p, q, tol) for p, q in zip(nx, ny)):
            return False
    return True


def compare(gpath, rpath, tol_mode, max_lines, cutoff=None):
    """-> dict(status, frames, diffs{col: [count, max_abs, first_frame]}, lines[], notes[])"""
    gf, g = load(gpath)
    rf, r = load(rpath)
    out = {'status': 'SAME', 'frames': (len(g), len(r)), 'diffs': {}, 'lines': [], 'notes': []}
    if cutoff is not None:
        out['notes'].append(f'frames >= {cutoff[0]} not compared ({len(g) - cutoff[0]} frames; known run-to-run randomness)')
    missing = [c for c in gf if c not in rf]
    extra = [c for c in rf if c not in gf]
    if missing:
        out['status'] = 'DIFF'; out['notes'].append('columns missing in the run: ' + ' '.join(missing))
    if extra:
        out['notes'].append('extra run columns ignored: ' + ' '.join(extra))
    ng, nr = normalise_ids(g), normalise_ids(r)
    if ng != nr:
        out['notes'].append(f'distinct ids golden {ng} vs run {nr}')
    if len(g) != len(r):
        out['status'] = 'DIFF'; out['notes'].append(f'frame count golden {len(g)} vs run {len(r)}')
    cols = [c for c in gf if c in rf and c not in IGNORE]
    for i, (a, b) in enumerate(zip(g, r)):
        if cutoff is not None and int(a.get('frame', i)) >= cutoff[0]:
            break
        for c in cols:
            x, y = a[c], b[c]
            if x == y:
                continue
            if c in TOKEN_COLS:
                ok = tokens_equal(x, y, EXACT)            # spec 4.6: events identical, also in --tol
                d = 0.0
            else:
                ok = close(x, y, TOL.get(c, EXACT) if tol_mode else EXACT, c, wrap=tol_mode)
                p, q = num(x), num(y)
                d = delta(c, p, q, tol_mode) if p is not None and q is not None else float('inf')
            if ok:
                continue
            out['status'] = 'DIFF'
            s = out['diffs'].setdefault(c, [0, 0.0, f"frame {a.get('frame', i)}"])
            s[0] += 1; s[1] = max(s[1], d)
            if len(out['lines']) < max_lines:
                out['lines'].append(f"frame {a.get('frame', i)} t={a.get('t')} {c}: golden {x[:120]!r} run {y[:120]!r}")
    return out


def compare_cues(gpath, rpath, tol_mode, max_lines, cut_t=None):
    """cue log (*_cues.csv), row by row in firing order -> the same dict shape as compare(); 'row' = 1-based data row"""
    out = {'status': 'SAME', 'frames': (0, 0), 'diffs': {}, 'lines': [], 'notes': []}
    ge, re_ = os.path.exists(gpath), os.path.exists(rpath)
    if not ge and not re_:
        out['notes'].append('no cue log on either side')
        return out
    if ge != re_:
        out['status'] = 'DIFF'; out['notes'].append(('run' if re_ else 'golden') + ' has a cue log, the other side none')
        return out
    gf, g = load(gpath)
    rf, r = load(rpath)
    if cut_t is not None:
        g = [x for x in g if num(x.get('t', '')) is None or num(x['t']) < cut_t]
        r = [x for x in r if num(x.get('t', '')) is None or num(x['t']) < cut_t]
        out['notes'].append(f'cue rows from t >= {cut_t} not compared (CUTOFF)')
    out['frames'] = (len(g), len(r))
    missing = [c for c in gf if c not in rf]
    if missing:
        out['status'] = 'DIFF'; out['notes'].append('cue columns missing in the run: ' + ' '.join(missing))
    extra = [c for c in rf if c not in gf]
    if extra:
        out['notes'].append('extra run cue columns ignored: ' + ' '.join(extra))
    if len(g) != len(r):
        out['status'] = 'DIFF'; out['notes'].append(f'cue rows golden {len(g)} vs run {len(r)}')
    cols = [c for c in gf if c in rf and c not in IGNORE]
    for i, (a, b) in enumerate(zip(g, r)):
        for c in cols:
            x, y = a[c], b[c]
            if x == y:
                continue
            if close(x, y, CUE_TOL.get(c, EXACT) if tol_mode else EXACT, c):
                continue
            p, q = num(x), num(y)
            out['status'] = 'DIFF'
            s = out['diffs'].setdefault(c, [0, 0.0, f'row {i + 1}'])
            s[0] += 1; s[1] = max(s[1], abs(p - q) if p is not None and q is not None else float('inf'))
            if len(out['lines']) < max_lines:
                out['lines'].append(f"cue row {i + 1} t={a.get('t')} {c}: golden {x[:120]!r} run {y[:120]!r}")
    return out


def suite(path):
    """scenario:quit[:map] items -> [(scenario, map letter, run name)] with run_scenarios.sh's rules: an item without a map
    gets the default map (W for the four W scenarios, else T) but its run files carry no _<map> suffix"""
    items = []
    for it in open(path).read().split():
        p = it.split(':')
        s = p[0]
        explicit = len(p) > 2 and p[2] != ''
        mp = p[2] if explicit else ('W' if s in ('forest_run', 'mountain_pass', 'slopes', 'afterburner_unfold') else 'T')
        items.append((s, mp, f'{s}_{mp}' if explicit else s))
    return items


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 20), b''):
            h.update(blk)
    return h.hexdigest()


def verify_manifest(gdir):
    """-> list of problems (empty = every file listed in MANIFEST.txt is present with its sha256)"""
    mp = os.path.join(gdir, MANIFEST)
    if not os.path.exists(mp):
        return [f'{mp} missing']
    bad, n = [], 0
    for ln in open(mp):
        m = SHA_LINE.match(ln.rstrip('\n'))
        if not m:
            continue
        n += 1
        fp = os.path.join(gdir, m.group(2))
        if not os.path.exists(fp):
            bad.append(f'{m.group(2)} missing')
        elif sha256(fp) != m.group(1):
            bad.append(f'{m.group(2)} sha256 mismatch')
    if n == 0:
        bad.append(f'{mp} lists no sha256 lines')
    return bad


MANIFEST_HEAD = 'Golden set for the jet (SPEC_LAMBO 4.3 rule J / 4.6 item 2)'


def golden_target_problem(d, run_real):
    """why d may not be (re)written as a golden folder, or '' (new, empty, or a folder with a MANIFEST.txt by this script)"""
    if os.path.realpath(d) == run_real:
        return 'it is the run folder (--run-dir)'
    if not os.path.exists(d):
        return ''
    if not os.path.isdir(d):
        return 'not a folder'
    names = [fn for fn in os.listdir(d) if not fn.startswith('.')]
    if not names:
        return ''
    mp = os.path.join(d, MANIFEST)
    if not os.path.isfile(mp):
        return f'not empty and no {MANIFEST} (not a golden folder)'
    with open(mp) as f:
        head = f.readline()
    if not head.startswith(MANIFEST_HEAD):
        return f'its {MANIFEST} was not written by golden_diff.py'
    return ''


def make_golden(prefix, gdir, rdir, sfile, backup, note):
    """copy the run <prefix> into gdir (+ backup) with a sha256 MANIFEST.txt; refuses if a scenario CSV is missing"""
    files = []                                          # (source, golden name)
    for s, mp, rn in suite(sfile):
        src = os.path.join(rdir, f'{prefix}_{rn}.csv')
        if not os.path.exists(src):
            print(f'make-golden: {src} missing; nothing written'); sys.exit(2)
        files.append((src, f'{s}_{mp}.csv'))
        cue = os.path.join(rdir, f'{prefix}_{rn}_cues.csv')
        if os.path.exists(cue):
            files.append((cue, f'{s}_{mp}_cues.csv'))
    for ext in ('txt', 'json'):
        src = os.path.join(rdir, f'{prefix}_rules.{ext}')
        if os.path.exists(src):
            files.append((src, f'{prefix}_rules.{ext}'))
    # lambo_phase1b (phase0b_review): check every target BEFORE writing anything. A target must be new, empty, or a golden
    # folder (its MANIFEST.txt written by this script); never the run folder itself
    targets = [gdir] + ([backup] if backup else [])
    run_real = os.path.realpath(rdir)
    for d in targets:
        why = golden_target_problem(d, run_real)
        if why:
            print(f'make-golden: refusing {d}: {why}; nothing written'); sys.exit(2)
    if backup and os.path.realpath(backup) == os.path.realpath(gdir):
        print('make-golden: refusing: --backup is the --golden folder; nothing written'); sys.exit(2)
    stamp = time.strftime('%Y%m%d_%H%M%S')
    for d in targets:
        os.makedirs(d, exist_ok=True)
        old = [fn for fn in os.listdir(d) if os.path.isfile(os.path.join(d, fn)) and fn.endswith(('.csv', '.json', '.txt'))]
        if d == backup and old:
            # the previous backup is kept, moved into a dated subfolder (never emptied)
            keep = os.path.join(d, f'prev_{stamp}')
            os.makedirs(keep, exist_ok=False)
            for fn in old:
                shutil.move(os.path.join(d, fn), os.path.join(keep, fn))
            print(f'make-golden: previous backup ({len(old)} files) kept in {keep}')
        else:
            for fn in old:                              # old golden files only (csv / rules / manifest)
                os.remove(os.path.join(d, fn))
        for src, name in files:
            shutil.copy2(src, os.path.join(d, name))
        sums = [(sha256(os.path.join(d, name)), name) for _, name in files]
        with open(os.path.join(d, MANIFEST), 'w') as f:
            f.write(f'{MANIFEST_HEAD} = run {prefix}, made '
                    f'{time.strftime("%a %b %d %Y %H:%M:%S %Z")} by Tools/test/golden_diff.py --make-golden.\n')
            if note:
                f.write(note.rstrip() + '\n')
            f.write(f'Files: <scenario>_<T|W>.csv (per-frame log) and <scenario>_<T|W>_cues.csv (cue log) = '
                    f'{rdir}/{prefix}_<scenario>[_<T|W>][_cues].csv; {prefix}_rules.txt/json = check_rules.py report.\n')
            f.write('Compare a run with: Tools/test/golden_diff.py <prefix> (it checks the sha256 lines below first).\n')
            f.write('Re-make: Tools/test/run_scenarios.sh <prefix> $(cat Tools/test/suite_jet.txt), then\n'
                    '  Tools/test/golden_diff.py --make-golden <prefix> --backup ~/MiamiBlueTransformer/12_game/golden_jet_backup\n')
            f.write('sha256  file\n')
            for h, name in sums:
                f.write(f'{h}  {name}\n')
        print(f'make-golden: {len(files)} files + {MANIFEST} -> {d}')
        bad = verify_manifest(d)
        if bad:
            print('make-golden: verify FAILED: ' + '; '.join(bad)); sys.exit(2)


def main():
    a = sys.argv[1:]
    make = a[:1] == ['--make-golden']
    if make:
        a = a[1:]
    if not a or a[0].startswith('-'):
        print(__doc__); sys.exit(2)

    def opt(k, d=None):
        if k not in a:
            return d
        k_i = a.index(k)
        if k_i + 1 >= len(a) or a[k_i + 1].startswith('--'):
            print(f'{k} needs a value'); sys.exit(2)
        return a[k_i + 1]
    prefix = a[0]
    gdir = opt('--golden', os.path.join(R, 'Saved/RJTest/golden_jet'))
    rdir = opt('--run-dir', os.path.join(R, 'Saved/RJTest'))
    sfile = opt('--suite', os.path.join(R, 'Tools/test/suite_jet.txt'))
    if make:
        make_golden(prefix, gdir, rdir, sfile, opt('--backup'), opt('--note', ''))
        sys.exit(0)
    only = set(opt('--only', '').split(',')) - {''}
    tol_mode = '--tol' in a
    max_lines = int(opt('--max-lines', '5'))
    json_out = opt('--json')
    bad = verify_manifest(gdir)
    if bad:
        print('golden set FAILS its MANIFEST.txt checksums (re-make it, see the MANIFEST): ' + '; '.join(bad[:10]))
        sys.exit(2)
    res = {}; worst = 0

    def report(label, o, unit):
        if o['status'] == 'SAME':
            print(f'{label}: SAME ({o["frames"][0]} {unit})' + (f' [{"; ".join(o["notes"])}]' if o['notes'] else ''))
            return 0
        cols = ', '.join(f'{c} x{v[0]} max {"text" if v[1] == float("inf") else f"{v[1]:.6g}"} from {v[2]}'
                         for c, v in sorted(o['diffs'].items()))
        print(f'{label}: DIFF {unit} {o["frames"][0]}/{o["frames"][1]}; {cols}' + (f' [{"; ".join(o["notes"])}]' if o['notes'] else ''))
        for ln in o['lines']:
            print('    ' + ln)
        return 1
    for s, mp, rn in suite(sfile):
        if only and s not in only:
            continue
        name = f'{s}_{mp}'
        gp, rp = os.path.join(gdir, name + '.csv'), os.path.join(rdir, f'{prefix}_{rn}.csv')
        if not os.path.exists(gp) or not os.path.exists(rp):
            res[name] = {'status': 'MISSING', 'notes': [p for p in (gp, rp) if not os.path.exists(p)]}
            print(f'{name}: MISSING {" ".join(res[name]["notes"])}'); worst = 2; continue
        cut = None if '--full' in a else CUTOFF.get(name)
        o = compare(gp, rp, tol_mode, max_lines, cut)
        cut_t = None
        if cut is not None:
            _, grows = load(gp)
            cut_t = next((num(x['t']) for x in grows if int(x.get('frame', -1)) >= cut[0]), None)
        oc = compare_cues(os.path.join(gdir, name + '_cues.csv'), os.path.join(rdir, f'{prefix}_{rn}_cues.csv'),
                          tol_mode, max_lines, cut_t)
        res[name] = o
        res[name + '_cues'] = oc
        worst = max(worst, report(name, o, 'frames'), report(name + '_cues', oc, 'cue rows'))
    n = sum(1 for k in res if not k.endswith('_cues'))
    same = sum(1 for k, v in res.items() if not k.endswith('_cues') and v['status'] == 'SAME' and res.get(k + '_cues', {}).get('status') == 'SAME')
    ncue = sum(1 for k, v in res.items() if k.endswith('_cues') and v['frames'] != (0, 0))
    print(f'\n{same}/{n} scenarios {"within tolerance" if tol_mode else "identical"} (per-frame CSV + cue log, {ncue} cue logs '
          f'compared; mode {"tol" if tol_mode else "exact"}; ignored {sorted(IGNORE)}; ids normalised; golden MANIFEST sha256 OK)')
    if json_out:
        with open(json_out, 'w') as f:
            json.dump(res, f, indent=1, default=str)
    sys.exit(worst)

if __name__ == '__main__':
    main()
