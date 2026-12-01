#!/usr/bin/env python3
"""Run a 07_chain/tools script with the car rig installed (fit_car_lib: 90-parameter rig with right-side leg/arm blocks,
HEAD held tucked, car rules), so it reads poses.json params / params_delta in the right layout.
  TCA_CONFIG=... TCA_PROJECT=... python3 with_car_rig.py ../../tools/plan_chain.py [args...]"""
import os, runpy, sys
sys.dont_write_bytecode = True
import fit_car_lib as L
L.install()
script = os.path.abspath(sys.argv[1]); sys.argv = [script] + sys.argv[2:]
runpy.run_path(script, run_name="__main__")
