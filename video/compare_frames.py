"""Compare freshly rendered frames with the ones the video was made from, to show that a change
to the scene left a shot as it was:

    python video/compare_frames.py <folder of new frames> [<folder of the video's frames>]

For every image in the first folder that the second also has, prints the mean difference
(of 255) and the share of pixels that differ by more than 12. Path tracing is noisy, so two
renders of the same frame differ a little: a few tenths on average and under a quarter of a
percent of the pixels by more than 12 (less still if the scene's lights are unchanged). A real
change shows as several percent. Render the test frames in order and close together: after a
jump in time the clouds of beads lag, which reads as a difference that is not there.
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
new = sys.argv[1]
old = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "frames")
worst = 0.0
for name in sorted(os.listdir(new)):
    if not name.endswith(".png") or not os.path.exists(os.path.join(old, name)):
        continue
    a = np.asarray(Image.open(os.path.join(new, name)).convert("RGB"), np.int16)
    b = np.asarray(Image.open(os.path.join(old, name)).convert("RGB"), np.int16)
    d = np.abs(a - b)
    share = 100.0 * (d.max(2) > 12).mean()
    worst = max(worst, share)
    print("%-22s mean difference %.3f of 255, %.3f%% of pixels differ by more than 12" % (name, d.mean(), share))
print("the same pictures" if worst < 0.5 else "DIFFERENT: look at the frames above")
