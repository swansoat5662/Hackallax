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

# ---- the exhaust liner ------------------------------------------------------------------------
QUIET_CUT = QUIET[0] + 120        # camera cut inside the shot: from the cutaway to the liner alone
WAVE_HZ = 2.2                     # how fast the air in the liner's holes is drawn moving (the tone is 4.3 kHz)

# ---- printing: fraction of every part's height printed at a frame --------------------------
PRINT_KEYS = [(PRINT[0] + 6, 0.0), (200, 0.35), (310, 0.62), (PRINT[1] - 18, 1.0)]
PRINT_CUTS = (200, 310)           # camera cuts inside the shot: wide, liner close-up, wide

# ---- machining: three setups ----------------------------------------------------------------
CNC_NOSE = (420, 540)             # exit end up: mill the nose
CNC_BORE = (540, 630)             # inlet end up: drill the bore
CNC_NOTCH = (630, 690)            # on its side: plunge the notch

# ---- assembly: the six steps of docs/assembly_instructions, seconds from the shot's start ----
STEPS = [
    # number, title as in the instructions, start s, end s
    (1, "Bearing A, and the rotor bore", 0.0, 2.8),
    (2, "Air fitting and nozzle", 2.8, 5.6),
    (3, "Shaft, rotor and bearing B", 5.6, 11.0),
    (4, "Cover", 11.0, 13.6),
    (5, "Liner and the four bolts", 13.6, 18.0),
    (6, "Hold it down, guard it, couple the brake", 18.0, 20.0),
]
# part: (comes from, start s, end s) within the assembly shot
MOVES = {
    "bearing_a": ("front", 0.5, 2.2),
    "nozzle": ("front", 3.2, 5.0),
    "shaft_screw": ("back", 5.9, 7.3),
    "rotor": ("front", 6.9, 8.4),
    "bearing_b": ("front", 8.0, 9.2),
    "shaft_washer": ("front", 8.7, 9.7),
    "shaft_lock_washer": ("front", 9.0, 10.0),
    "coupling_nut": ("front", 9.4, 10.7),
    "housing_cover": ("front", 11.3, 13.0),
    "exhaust_liner": ("back", 13.9, 15.4),
    "bolts": ("front", 15.0, 16.5),
    "back_washers": ("back", 15.8, 16.9),
    "nuts": ("back", 16.2, 17.6),
}

# ---- run: the 30 s test shown in RUN_SHOW seconds, then the result held ----------------------
TEST_SECONDS = 30.0
RUN_SHOW = 12.0                   # seconds of video for the 30 s test
RUN_START = RUN[0] + 15           # air on, half a second into the shot
RUN_BLUR_SUBFRAMES = 4            # sub-frames per frame, averaged into motion blur
SPIN_MAX_REV_S = 5.0              # how fast the rotor is drawn at the running speed (the real 252 rev/s would only alias)
# Frames rendered as sub-frames (first, last): wherever the rotor turns. The frame before a
# camera cut is left out: its sub-frames would fall between the two cameras.
BLUR = [(QUIET[0], QUIET_CUT - 2), (RUN[0], END - 1)]
BLUR_SETTING = "+".join("%d-%d-%d" % (a, b, RUN_BLUR_SUBFRAMES) for a, b in BLUR)      # as render_frames.py takes it
FOCAL, APERTURE = 60.0, 36.0      # the camera's lens, mm (overlay.py places labels on parts with it)


def test_time(frame):
    """Seconds into the predicted 30 s test at a video frame (clamped)."""
    return max(0.0, min(TEST_SECONDS, (frame - RUN_START) / FPS * TEST_SECONDS / RUN_SHOW))
