# lambo_proxy_car_fix · status

Role: fix the blocker/major/medium problems of `MiamiBlueTransformer/12_game/spec/proxy_car_review.json` on the C7 proxy car
(file owner B4, same files as `lambo_proxy_car`), rerun the Blender round trip and the UE clipcheck. Branch `lambo`.
Sat Nov 28 2026 13:47-14:10. **DONE: both mediums and minors 4-7 fixed; Blender + P5 + UE clipcheck PASS.**
Details, numbers and open items: `docs/status/lambo_proxy_car.md`, section "Fix round".

## Done
- part_hub_cm / part_axle keys; stage_hubs only per wheel.
- Non-trivial runtime fields (rest != hold, rotated groups, pivots off the hubs, part centroids off the hubs, centroid-Y clip).
- UE clipcheck maps every runtime field through the UE bone poses + runtime spin / steer formulas + negative controls.
- A_WheelSteerTest, make_config_car leader slot, foot_flat empty + loop false, k_spokes "proxy only", jet clipcheck run.

## Left (not this role)
- Spec editor: engineering-20 uncapped vs capped spin log. Lead: AIRZ 244.6 vs 244.55. Jet owner: stale jet clipcheck_ref.

## Resume / rerun
1. `zsh Tools/blender/car/proxy_car/run_all.sh` (build selftest character clips verify p5).
2. `/opt/homebrew/bin/python3 Tools/ue/content/clipcheck_prep_car.py`
3. Bind pose changed? `RJ_STEPS=fresh,mesh,mat,sockets,clips Tools/ue/run_py.sh ~/RobotJetWorld/Tools/ue/content/import_character_car.py <tag>`
   then `RJ_STEPS=clips ...` once more; else the default steps. Then `Tools/ue/run_py.sh .../clipcheck_ue_car.py <tag>`.
4. Copy `Tools/ue/content/_out/*_car.json` to `SourceArt/car/proxy/verify/ue/` and delete the `_out` copies.
