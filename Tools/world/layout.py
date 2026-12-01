"""Robot Jet World: the shared world layout (single source for make_terrain.py and export_city.py).

ALL values in FINAL UE world metres (X forward/east, Y right/south, Z up), unless a name says _bl (Blender metres).
Blender (x, y, z) -> UE (x, -y + CITY_OFFSET_Y, z). The film's robot runs toward Blender -Y = UE +Y.
"""
import math

# ---------------------------------------------------------------------------------------------- grid / heightmap
SIZE = 4065                      # vertices per side
QUAD = 4.0                       # metres per quad
ORIGIN = -8128.0                 # column i -> X = ORIGIN + QUAD * i ; row j -> Y = ORIGIN + QUAD * j
Z_STEP = 0.025                   # metres per 16-bit code (exact: UE landscape scale Z = 320 cm-units)
Z_MIN = -60.05                   # code 0
Z_MAX = Z_MIN + 65535 * Z_STEP   # code 65535 = 1578.325 m
CITY_GROUND_Z = -0.05            # landscape under the city: 5 cm below the street meshes (exact code 2400)
FLAT_MARGIN = 8.0                # flat zones reach this far beyond the ground meshes (no edge ramps under them)

# ---------------------------------------------------------------------------------------------- city mapping
CITY_OFFSET_Y = -950.0           # informational in terrain.json; ALREADY applied to every exported file


def bl_to_ue(x, y, z=0.0):
    return (x, -y + CITY_OFFSET_Y, z)


def ue_to_bl(X, Y, Z=0.0):
    return (X, -(Y - CITY_OFFSET_Y), Z)


# ---------------------------------------------------------------------------------------------- water
WATER_Z = -1.5                   # sea + river surface (the film's water top)
RIVER_BED_Z = -4.0               # reachable water 2.5 m deep (beds <= -3 m)
RIVER_X = (790.0, 1380.0)        # |X| of the film's river channels (island embankment 762..790)
EMBANK_ISLAND = (762.0, 790.0)   # film's embankment (kept, deepened to the bed)
EMBANK_SHORE = (1380.0, 1408.0)  # added far-shore embankment (mirror of the island one)
EMBANK_Z = (-4.5, 0.15)

# ---------------------------------------------------------------------------------------------- city extents (UE)
ISLAND_X = 762.0                 # |X| of the island ground (to the embankment)
ISLAND_Y = (-3560.0, 5700.0)     # the walls' north end (north far city ends at Blender y 2500 = UE -3450) .. the quay
FAR_SHORE_X = (1408.0, 2070.0)   # far shores kept to |X| ~2 km (flat to 2070: boxes reach 2060)
FAR_SHORE_Y = (-3560.0, 5700.0)  # as far north as the walls (far boxes end at UE -2889) .. the quay
QUAY_Y = 5700.0                  # the city's sea wall (south waterfront)
QUAY_W = 20.0                    # quay wall thickness (Y 5700..5720)
QUAY_X = 2070.0                  # the quay runs |X| <= this
CITY_CLIP_Y = 5690.0             # far-south boxes must end before this (UE Y max of a box)
FAR_KEEP_ABS_X = 2000.0          # far-city boxes kept only with |X| <= this (landmarks always kept)

# the film's 9 landmark supertalls: Blender (x, y, half footprint) from build_city.py LANDMARK_FOOT
LANDMARK_FOOT_BL = [(-420, -3900, 32), (260, -4650, 36), (-150, -5700, 30), (520, -6500, 34), (1950, -3650, 30),
                    (-2150, -4250, 34), (2450, -5450, 32), (-1850, -6150, 30), (60, 2050, 30)]
LANDMARK_PAD_M = 70.0            # flat pad radius beyond the footprint for landmarks outside the flat zones


def landmarks_ue():
    out = []
    for (x, y, r) in LANDMARK_FOOT_BL:
        X, Y, _ = bl_to_ue(x, y)
        out.append((X, Y, r))
    return out


# ---------------------------------------------------------------------------------------------- coast (UE)
def coast_y(X):
    """Coastline: sea where Y > coast_y(X). The city waterfront is the straight quay (Y 5720) for |X| <= QUAY_X;
    east of it beaches curve north; west the mountains meet the sea in cliffs."""
    ax = abs(X)
    if ax <= QUAY_X:
        return QUAY_Y + QUAY_W - 2.0       # 2 m inside the quay wall face (Y 5720): the face vertex is already sea bed
    # smooth bend from the quay line to the open coast
    t = min(1.0, (ax - QUAY_X) / 2600.0)
    s = t * t * (3 - 2 * t)
    if X > 0:   # east: beaches, gentle bays
        base = (QUAY_Y + QUAY_W) * (1 - s) + 4300.0 * s
        return base + 140.0 * math.sin(X / 610.0) * s + 70.0 * math.sin(X / 233.0 + 1.3) * s
    else:       # west: headlands under the mountains
        base = (QUAY_Y + QUAY_W) * (1 - s) + 4000.0 * s
        return base + 220.0 * math.sin(X / 480.0 + 0.4) * s + 90.0 * math.sin(X / 170.0) * s


# ---------------------------------------------------------------------------------------------- rivers (UE)
RIVER_STRAIGHT_Y0 = -3550.0      # the walled, straight film channel runs from here south to the quay
RIVER_NATURAL_Y = -4300.0        # north of this the channel is fully natural (meanders, narrower)


def river_centre_width(Y, side):
    """(centre X, width) of the river on `side` (+1 east, -1 west) at UE Y."""
    c0 = side * 0.5 * (RIVER_X[0] + RIVER_X[1])          # 1085
    w0 = RIVER_X[1] - RIVER_X[0]                         # 590
    if Y >= RIVER_STRAIGHT_Y0:
        return c0, w0
    t = min(1.0, (RIVER_STRAIGHT_Y0 - Y) / (RIVER_STRAIGHT_Y0 - RIVER_NATURAL_Y))
    s = t * t * (3 - 2 * t)
    d = RIVER_STRAIGHT_Y0 - Y
    mean = side * (260.0 * math.sin(d / 900.0 + (0.0 if side > 0 else 2.1)) + 120.0 * math.sin(d / 377.0 + side))
    w = w0 * (1 - s) + (260.0 + 60.0 * math.sin(d / 700.0 + side)) * s
    return c0 + mean * s, w


# ---------------------------------------------------------------------------------------------- spawn
# film: the roof run starts ~46 m from the parapet line (build_ultra.py y_root0), runs toward Blender -Y (the edge at y -12)
SPAWN_BL = (0.0, 50.0, 240.0)
SPAWN_YAW_UE = 90.0              # facing UE +Y (= Blender -Y), toward the roof edge at UE Y -938
TOWER_ROOF_Z = 240.0
