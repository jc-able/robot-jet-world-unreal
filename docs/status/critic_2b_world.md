# critic_2b_world · critic 2 (Opus): collisions, ramps, crashes on the C7 proxy car (2B1 + 2B2)

Sat Nov 28 2026, ~19:50-20:30 EST. Read-only review: no engine run, nothing changed except this file. Scope: `-rjchar=carproxy`
(DA_CarProxy), builds l2b1_b9 / l2b2_b9. Fold sections 2.10 / 2.11 / 3.6 / 3.7 not judged.

## Verdict: PARTIAL

The launch laws, ramp arcs and wall-table numbers match their formulas, and the tested scenes show no tunnelling. JC would
still see these problems:
- After a 10 or 30 deg wall hit, the car does not bounce off. It grinds along the wall with its nose pointed into it.
- The car drives through lamp posts.
- Every crash ends the same way. The car lowers itself gently onto its roof, then stands on its nose and puts itself back
  on its wheels. Both motions run against gravity.
- Roof drops at 15-25 m/s were never tested, and the builder knows the nose can go under the ground in that range.

Several render checks that spec 4.4 asks for were never made.

## What was looked at
- Status files: `docs/status/lambo_phase2b1.md`, `lambo_phase2b2.md`.
- Spec v2.4: 0.2 (J7, J17), 3.2, 3.9, 4.4, 4.5. Lead decisions 1-16. Devlog Chapter 6: the v11 "every fall looks the same"
  defect and D29 "no extra sideways brake".
- MP4s and strips:
  - `Saved/RJTest/l2b1/render/`: car_ramp_jump, car_kerbs, car_props.
  - `Saved/RJTest/l2b2/render/`: car_wall_graze, car_crash_60.
  - My own ffmpeg tiles of crash_60 (touchdown, settle and recover), the graze ride, and the sedan hit plus lamp pass.
    These are in the session scratchpad and are not kept.
- Per-frame CSVs:
  - `Saved/RJTest/l2b1g1r_car_{kerbs,props,ramp_jump}.csv` and `l2b2g2r_car_{wall_graze,crash_60}.csv`. Each MP4 frame n is
    CSV row 2n.
  - The gate CSVs `l2b2g2c_car_{wall_30,crash_30,crash_60,crash_97,crash_angle_60,crash_drop,props,ram_15,ram_40,ram_60,water}_*.csv`.
- Code read: `RJMovement.cpp` 546-640 (CarProbe / CarProbeMove), `RJCarCharacter.cpp` 150-157 (the body-box size),
  792-806 (CrashLiftFor) and 940-969 (the crash pose and penetration log).

## What holds (checked, no action)
- Ramp at 40 / 60 m/s:
  - Take-off vz equals v tan 10.
  - Flight time matches ballistic within 1 frame.
  - The front wheels touch first and the rear comes down in 2-3 frames (row 387-391: pitch -11.9 to -1.1 deg).
  - The car lands on four wheels with no bounce.
  - Speed is 151 to 125 km/h on screen. The CSV's 40.04 to 34.93 m/s is 144 to 126 km/h; the on-screen 151 is the 3D
    speed, which includes vz.
- City kerb at 45 deg and 4 m/s: no air rows, and the body never jumps a whole step. 35 cm is refused.
- Crash flight: gravity plus the jet's air drag only (40c worst at 0.054 of its limit). No sideways brake, so D29 holds.
- The fall grows with speed: apex 1.04 / 4.04 / 10.09 m and landing distance 1.8 / 6.0 / 13.1 m. No pop at the crash start.
- Sedan at 15 m/s: a deflect, and the next step starts at -e vn.
- Bus pass: the camera never goes inside an RJ_PropSolid.

## Problems (most severe first)

### 1. MAJOR: a wall deflect does not turn the car; it grinds along the wall nose-in (J7 "bounce off the wall")
**What happens**
- The deflect's yaw kick is capped at the model's grip yaw cap.
- Slide contacts (kind 0) carry no torque.
- So the car keeps its nose pointed into the wall and crabs along it with 7-24 deg of slip. Sparks run for seconds, until
  the bot brakes.
- The restitution's outward velocity (e·vn) is cancelled by the tyre model within a few frames.

**Graze, 10 deg at 40 m/s** (`l2b2g2r_car_wall_graze.csv`)
- Row 106: the deflect. vn 6.94, car_yawkick 18.9 deg/s.
- The yaw stops at 2.12 deg while vel_yaw stays at 10.00 (the wall's direction). That leaves the nose 7.9 deg into the wall,
  with a slip of 7.2 deg.
- Rows 120-308: 96 contacts, all kind 0. MP4 frames 60-155 show continuous sparks on the left.
- Speed falls from 36.2 to 30.3 m/s before the bot's brake starts at row 219.

**30 deg at 40 m/s** (`l2b2g2c_car_wall_30_T.csv`)
- Row 113: vn 20.07, kick 24.7 deg/s.
- vel_yaw comes back to 30.0 by row 195.
- The final yaw is 6.17, so the nose stays 23.8 deg into the wall while the car slides along it until row 291.

**What physics gives instead.** A rigid-body impulse at the front corner gives about 130 deg/s (graze) and 370 deg/s (30 deg):
- Δω = d·J / k^2
- J = (1 + e) vn / (1 + d^2 / k^2)
- d = the lever arm, about 2.6 m
- k^2 = (L^2 + W^2) / 12 = 2.38 m^2

That is 7-15x the logged kick. The nose would swing to parallel, the tail would slap, and the car would leave the wall.

**Fix**
- Compute the deflect as a corner impulse with the effective mass above: CoM Δv and Δω from the same J, with the yaw uncapped.
  Let the model's tyre forces damp it afterwards.
- Give slide contacts the normal force's torque about the CoM each frame, so a car pressed nose-first aligns with the wall.
- Write the deflected velocity into the model state (VL, VT) together with the new yaw, so the outward e·vn survives.
- Re-run car_wall_graze and car_wall_30. Add a rule: within 0.5 s of a deflect, |yaw - wall direction| < 3 deg, or the car
  has left the wall.

### 2. MAJOR: the car drives through lamp posts, traffic lights and sign posts
**What happens**
- These stay RJ_Prop, because their single collision box is the size of the whole mesh: arm included, from the ground up.
- The car scrapes straight through the pole. Each lamp costs only 0.056 m/s.

**Evidence** (`l2b1g1r_car_props.csv`)
- Scrape runs at rows 440-460, 597-617, 754-774, 911-931 and 1068-1088, each 20 rows at 15.3 m/s.
- MP4 frames 225-229: the pole rises out of the middle of the car's roof, with sparks.
- Spec 3.2 lists streetlight, trafficlight and sign posts as RJ_PropSolid. 2B1 Done item 2 records the deviation.

**Fix**
- Give the streetlight / trafficlight / sign protos collision sized to the pole: a capsule or box about 30 cm wide for the
  post only, the arm left out. Then assign them RJ_PropSolid with `assign_prop_solid.py`.
- Better for a city car game: knockable posts. Above about 8 m/s the post tips over with a cue, and the car takes the
  deflect's speed loss.
- Re-render car_props and check that no frame shows a pole inside the body.

### 3. MAJOR: every crash ends the same way, and the end moves against gravity (Chapter 6, "every fall looked the same")
**Every crash shares one ending**
- A 1 Hz critically damped settle to the nearest flat rest.
- A 0.5 s lie.
- A 1.02 s recover that stands the car on its nose and flips it end over end onto its wheels.

**6 of the 7 crashes come to rest on the roof** and play exactly the same recover: phase 4 is 61 rows, max body_cz 248.1 cm and
max lift 182.7 cm in each. Rest angles:
- crash_30: 180
- crash_60: 540
- crash_97: 1260
- crash_drop: 180
- props at 40 m/s: 180
- ram_60: 540

Only crash_angle_60 (360) lands on its wheels.

**The motion runs against gravity**
- Settle, crash_30 rows 210-276 (`l2b2g2c_car_crash_30_T.csv`):
  - The car falls from 127 deg (37 deg past standing on its end) to its roof while w drops from 142 to 0 deg/s.
  - body_cz goes from 230 to 65 cm, with no impact at the roof.
  - A toppling body speeds up instead. The car gently lowers itself onto its roof about 1.1 s after `crash_land` played.
- Recover, crash_60 render rows 280-338:
  - The angle step per 10 rows is 20 / 37 / 44 / 41 / 28 / 7 deg. The fastest step is around vertical, and it slows down
    onto the wheels: a smoothstep.
  - MP4 frames 148-158: the car stands on its nose in front of the camera, then is set down.
- Reversal, props crash rows 304-316 (`l2b2g2c_car_props_W.csv`):
  - The car touches down at 222 deg with w +177 deg/s. Within 8 rows w is -99 deg/s, and the car rocks back onto its roof
    against its own spin.
  - With that energy it would go over its corner (the balance point is 180 + 75.7 deg) and onto its wheels.
- crash_97: the car lands still spinning at 358 deg/s and stops turning within 0.72 s.

**Fix (proxy; the robot's crash replaces this in phase 4 / 6, but the same ground law will drive the robot's slide)**
- Replace the settle with a rigid-body topple about the contact corner under gravity:
  - θ'' = m g r_h(θ) / I_pivot, where I_pivot = m (k^2 + r^2).
  - An impact when a face lands: restitution about 0.2, so the car rocks once, with dust and `crash_land` at that frame.
  - The rest face is chosen by energy (does the CoM pass over the corner?), never by "angle + w/wn rounded".
- Replace the self-righting flip with a gravity-shaped roll about the long axis, pivoting on the roof edge. The heading turns
  180 deg; allow the camera that turn as a crash exemption. A GTA-style hop with an impulse is the other option.
- Add a rule: the crashes 30 / 60 / 97 / drop / angle must not all end on the same rest face with the same recover.

### 4. MAJOR: the 15-25 m/s landing band (any 11-32 m roof or overpass drop) has never run, and the builder knows the nose can sink
**Coverage**
- The whole l2b2g2c suite has exactly 2 landing rows, both kind 1 "hard", both in car_ramp_jump: vz 12.38 and 14.61 m/s.
- The bottom-out branch (15-25 m/s: rebound 0.15 vz, x0.7) and the soft branch never ran.

**The builder's own open item.** `lambo_phase2b2.md`, Open: in a steep nose-down fall at 15-25 m/s the nose can go under the
ground for a frame or two, because the bump-stop push looks at the tyres only. The crash range (above 25 m/s) has
`TickDropContact`; this band has no such check.

**Why it matters.** The air pitch eases toward the path angle. Off a 20 m roof at 20 m/s the path is about 40 deg nose-down
at touchdown; on the 40 m drop it was 49 deg.

**Fix**
- Add car_drop_roof [T]: platforms 12, 20 and 29 m high, left at 20 and 40 m/s, plus one [W] drop off a real roof or ledge.
- Extend the landing contact to the body box's lowest corner, the same test as TickDropContact, across the whole landing
  range.
- Add a rule: the body box's lowest corner is >= -2 cm on every landing row.
- Render the drops from the side.

### 5. MEDIUM: the crash touchdown follows the capsule, not the body (late dust and sound; no visible air at 30 m/s)
**What happens.** `crash_land`, the dust and the ground phase start when the capsule lands. The visible body is lifted
(car_cr_lift > 0, car_cr_low = 0) so that its lowest corner rides on the ground.

**Evidence** (gate CSVs)
- crash_60 rows 174-188: the corner is on the ground for 14 rows (0.23 s) before `crash_land`. It met the ground at vz -6.8 m/s
  with no reaction: w unchanged, no dust.
- crash_97: the same for 8 rows, at -12.6 m/s.
- crash_drop: 20 rows (0.33 s).
- crash_30 rows 154-210: car_cr_low is 0.000 on every flight row. The car pivots over its nose on the ground and never leaves
  it, yet the rules log "air 0.933 s, apex 1.04 m" (A17 promises 0.9 s of air at 30 m/s).

**Fix**
- Make the touchdown the body's first descending corner contact: Low <= 0 with that corner's vertical velocity below 0, the
  TickDropContact test.
- Fire `crash_land` and the dust there, and start the ground law of item 3 at that frame.
- Judge 40d's air time on the body, not the capsule.

### 6. MEDIUM: the tumbling body is never pushed out of geometry, and its lift uses one ground point (city crashes are untested)
**What the code does** (`RJCarCharacter.cpp`)
- 792-806, `CrashLiftFor`: takes ONE trace under the capsule centre (`GroundDistance`) and a symmetric box extent.
- 951-969: the rotated body box's overlap with RJ_World / RJ_Trunk / RJ_PropSolid is only logged (CrashPenLog, rule 40h).
  Nothing moves the body out.

**Why it matters**
- Every crash scene except one is flat L_Test with a single 120 m wall.
- The one exception is the sedan, and its 40 m/s crash LAUNCH (a 2B2 feature) was never rendered: the only car_props render is
  from the 2B1 build.
- In the city the 4.8 m car flips onto its end (2.5 m tall) next to buildings, parked cars, kerbs and slopes. A corner can go
  under a sidewalk, or the body can cut into a facade, and 40h only reports it.

**Fix**
- Each crash frame, sweep the rotated body box from the last pose. On a blocking hit, end the free flight with the item 3
  impact at that point, or push the pivot out along the penetration.
- Take the lift from a trace per lowest corner, 4-8 traces.
- Add W crashes: into a building corner, beside a parked car, and with the car landing across a kerb. Render them.

### 7. MEDIUM: a ram costs speed by total speed, not by how hard the hit is; a square ram copies the wall crash (spec A4 / 3.2 item for the lead)
**Glancing rams, alpha 11.5 deg**
- `l2b2g2c_car_ram_40_T.csv` row 101: vn 8.0. Speed goes 40.16 to 16.05 m/s in ONE frame; the wall table alone would take
  3.55 m/s.
- `l2b2g2c_car_ram_60_T.csv` row 68: 60.0 to 24.0 m/s; the table alone would take 5.30.

An 8 cm brush of a robot's capsule nearly stops the car, which is a deceleration of about 150-220 g.

**Square ram at 60 m/s** (row 442 onward): the robot gets knocked down, but the car's crash is a clone of the concrete-wall
crash. Rows 442-702 equal crash_60 rows 78-338:
- v' (-3.37, 9.00) m/s
- w 264.9 deg/s
- touchdown at 489.8 deg
- the same recover

**Fix (lead decision; spec 4.5 expects 60 % at 40 glancing)**
- Apply RamSpeedLoss to the normal component only (Δv = loss(vn)·vn along n, tangential kept), so a glancing ram deflects.
- For square rams, use a two-body impulse with the enemy's mass, so the car carries on through or past the falling robot. It
  should not rebound as if from a building.

### 8. MEDIUM: at 40 m/s the water push-back lets the car sink fully, and it stays submerged; car_water was never rendered
**Evidence** (`l2b2g2c_car_water_W.csv`)
- At 40 m/s: in at row 584 (40.25 m/s), over the deep line at row 597 (0.63 m).
- The car is only stopped at depth 1.80 m (row 639). The car is 1.27 m tall, so its roof is about 0.5 m under the surface.
- The reverse then runs about 4 s at <= 2.6 m/s and ends at depth 1.15 m, where the car sits until the quit (rows 960-2040).
- At 15 m/s it stops at 0.78 m.

**Fix**
- Until phase 4's auto-unfold exists, make depth beyond 0.6 m a spring as well as the constant push-back, so the car never
  passes about 0.9 m: a = 40 + v^2 / (2 x 0.3 m) while VL > 0.
- Render car_water from the chase camera and from the side: the splash, the wake, and no submerged roof.

### 9. MEDIUM: the render checks spec 4.4 asks for are missing (J14: rendered runs are the verdict)
**Missing**
- "walls and kerbs": side crops on car_wall_graze / car_wall_30 / car_kerbs / the Forest drive. No side crop exists anywhere,
  and car_wall_30 was never rendered.
- "crash strip": car_crash_30 / _60 / _97 side by side. Only crash_60 was rendered.
- Never rendered at all: car_crash_angle_60, car_crash_drop, car_ram_*, car_steps, car_water.
- The 2B2 car_props, which has the sedan crash launch in the city.

All of these were judged from CSV rules alone.

Every MP4 is the chase camera from behind. That view cannot show the 5 cm wall limit, a sunk tyre on a kerb, or a nose in
the ground.

**Fix.** Add a fixed side camera, the jet's crash-take style, and render:
- car_wall_graze and car_wall_30
- car_crash_30 / _60 / _97 as one strip, plus angle_60, drop and the ram_60 square
- car_steps, car_kerbs and car_water
- car_props on build l2b2_b9 or later

Then check each against its 4.4 row before calling 2B done.

### 10. MINOR: kerbs cost no speed and were tested only at walking pace; the body probe is blind below 29.5 cm
**No speed loss** (`l2b1g1r_car_kerbs.csv` rows 80-128)
- Throttle is constant at 0.105 while the root climbs 15 cm (2.15 to 16.99).
- Speed stays at exactly 429.49 cm/s, before, during and after.
- car_steps 15 cm at 8 m/s: the slowest speed was 8.29 m/s.

**Not tested**
- Kerbs only at 4-8 m/s. Nothing at 20-40 m/s, the everyday city case.
- The rear axle never climbs in car_kerbs.
- Stairs with treads shorter than the wheelbase.

**Blind below 29.5 cm** (`RJCarCharacter.cpp` 150-156)
- The body box starts at MaxStepHeight - 0.5 = 29.5 cm.
- So a nose or tail overhang below that is never collided. That is fine for the proxy's high chassis, but the real Lambo's
  splitter and sills (about 10-15 cm) will slide into a 15-25 cm kerb face for the overhang's length.

**Fix**
- Per tyre step, take the potential energy (ΔVL = -g Δh / v) and an edge-impact loss (for example VL x (1 - 0.3 (h / r)^2)
  per axle) into the model.
- Add car_steps rows at 20 and 40 m/s, with a rule on the body step and air rows.
- Before the Tripo car, add a low overhang probe from the measured body bottom to 29.5 cm. A hit gives a scrape (sparks and
  KerbKick); it never passes through.

## Summary
The numbers match their laws: the ramp arcs, the crash launch, the flight with air drag only (no sideways brake, D29 kept),
and no tunnelling or pop in the tested scenes.

JC would still see these problems:
- **Walls (item 1):** wall hits do not turn the car away. It grinds along the wall nose-in for 2-3 s, so J7's bounce is
  missing.
- **Lamp posts (item 2):** the car passes through them.
- **Crash endings (item 3):** every crash ends with the same gentle settle onto the roof and the same nose-stand self-flip.
  This is the v11 "every fall looks the same" defect again, now in how the crash ends.
- **Roof drops (item 4):** 15-25 m/s drops are untested and the nose can sink.
- **Next:** fix items 1-4 and the touchdown timing (item 5), then produce the 4.4 side and strip renders (item 9).
