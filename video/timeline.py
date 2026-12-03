"""The edit: shots, what happens in each, and the wording on screen.

One place for timing, read by build_scene.py (animation), render_frames.py's caller (which
frames get motion blur) and overlay.py (captions and the performance read-out). Times are
frames at 30 per second.
"""
FPS = 30
WIDTH, HEIGHT = 1920, 1080

# shot: (first frame, last frame + 1)
INTRO = (0, 90)
PRINT = (90, 420)
CNC = (420, 690)
ASSEMBLY = (690, 1290)
QUIET = (1290, 1560)              # the exhaust liner: the motor cut open, then the liner on its own
RUN = (1560, 1980)
END = RUN[1]                      # 66 s

# ---- printing: fraction of every part's height printed at a frame --------------------------
PRINT_KEYS = [(PRINT[0] + 6, 0.0), (200, 0.35), (310, 0.62), (PRINT[1] - 18, 1.0)]
PRINT_CUTS = (200, 310)           # camera cuts inside the shot: wide, liner close-up, wide

# ---- machining: three setups ----------------------------------------------------------------
CNC_NOSE = (420, 540)             # exit end up: mill the nose
CNC_BORE = (540, 630)             # inlet end up: drill the bore
CNC_NOTCH = (630, 690)            # on its side: plunge the notch

# ---- assembly: the seven steps of docs/assembly_instructions, seconds from the shot's start ----
STEPS = [
    # number, title as in the instructions, start s, end s
    (1, "Bearing A, and the shaft's flat", 0.0, 2.2),
    (2, "Air fitting and nozzle", 2.2, 4.4),
    (3, "Shaft, rotor and bearing B", 4.4, 7.6),
    (4, "Cover", 7.6, 9.4),
    (5, "Drive pulley and nut", 9.4, 12.0),
    (6, "Liner and the four bolts", 12.0, 15.6),
    (7, "Generator pulley, belt and hold-downs", 15.6, 20.0),
]
# part: (comes from, start s, end s) within the assembly shot
MOVES = {
    "bearing_a": ("front", 0.4, 1.8),
    "nozzle": ("front", 2.5, 4.0),
    "shaft_screw": ("back", 4.6, 5.8),
    "rotor": ("front", 5.3, 6.6),
    "bearing_b": ("front", 6.2, 7.3),
    "housing_cover": ("front", 7.8, 9.1),
    "drive_pulley": ("front", 9.6, 10.6),
    "shaft_washer": ("front", 10.1, 10.9),
    "shaft_lock_washer": ("front", 10.3, 11.1),
    "shaft_nut": ("front", 10.6, 11.7),
    "exhaust_liner": ("back", 12.2, 13.5),
    "bolts": ("front", 13.1, 14.4),
    "back_washers": ("back", 13.8, 14.7),
    "nuts": ("back", 14.1, 15.3),
    "generator": ("side", 15.8, 17.1),
    "generator_pulley": ("front", 16.7, 17.7),
    "set_screw": ("top", 17.4, 18.1),
    "second_set_screw": ("side", 17.6, 18.3),   # a quarter turn round from the first: it comes in along its own axis
    "belt": ("front", 16.7, 17.7),          # with the generator pulley: both pulleys are flanged, so the belt goes on with it
    "air_tube": ("inlet", 18.7, 19.4),
}
LINER_VIEW = (12.0, 15.5)         # seconds of the assembly shot the camera spends behind the motor

# ---- the exhaust liner ------------------------------------------------------------------------
QUIET_CUT = QUIET[0] + 120        # camera cut inside the shot: from the cutaway to the liner alone
WAVE_HZ = 2.2                     # how fast the air in the liner's holes is drawn moving (the tone is about 3 kHz)

# ---- run: the 30 s test shown in RUN_SHOW seconds, then the result held ----------------------
TEST_SECONDS = 30.0
RUN_SHOW = 12.0                   # seconds of video for the 30 s test
RUN_START = RUN[0] + 15           # air on, half a second into the shot
RUN_BLUR_SUBFRAMES = 4            # sub-frames per frame, averaged into motion blur
# How fast the rotor is drawn at its top speed: a third of the spacing of its buckets a frame. A wheel of like
# buckets looks the same after one spacing, so one that moves more than half a spacing between two frames is
# taken by the eye as turning backwards, as wagon wheels do on film (the real 200 rev/s is 110 spacings a
# frame). Up to 2 December the wheel was drawn at 5 rev/s, 2.8 spacings a frame, and seemed to creep backwards.
SPIN_MAX_SPACING = 1.0 / 3.0
NUT_STEP = 20.0                   # degrees a frame a nut turns as it goes on: a third of the 60 between a hexagon's flats


def spin_max_rev_s(bucket_count):
    """Turns a second the rotor is drawn at when it is at its top predicted speed."""
    return SPIN_MAX_SPACING * FPS / bucket_count


# Frames rendered as sub-frames (first, last): wherever the rotor turns. The frame before a
# camera cut is left out: its sub-frames would fall between the two cameras.
BLUR = [(QUIET[0], QUIET_CUT - 2), (RUN[0], END - 1)]
BLUR_SETTING = "+".join("%d-%d-%d" % (a, b, RUN_BLUR_SUBFRAMES) for a, b in BLUR)      # as render_frames.py takes it
FOCAL, APERTURE = 60.0, 36.0      # the camera's lens, mm (overlay.py places labels on parts with it)


def test_time(frame):
    """Seconds into the predicted 30 s test at a video frame (clamped)."""
    return max(0.0, min(TEST_SECONDS, (frame - RUN_START) / FPS * TEST_SECONDS / RUN_SHOW))
