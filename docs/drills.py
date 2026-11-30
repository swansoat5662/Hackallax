"""Shop names of drill sizes, so the documents call a drill what the drill index calls it."""

NUMBER_DRILLS = {0.2280: 1, 0.2210: 2, 0.2130: 3, 0.2090: 4, 0.2055: 5, 0.2040: 6, 0.2010: 7, 0.1990: 8, 0.1960: 9, 0.1935: 10, 0.1910: 11,
                 0.1890: 12, 0.1850: 13, 0.1820: 14, 0.1800: 15, 0.1770: 16, 0.1730: 17, 0.1695: 18, 0.1660: 19, 0.1610: 20, 0.1590: 21,
                 0.1570: 22, 0.1540: 23, 0.1520: 24, 0.1495: 25, 0.1470: 26, 0.1440: 27, 0.1405: 28, 0.1360: 29, 0.1285: 30, 0.1200: 31,
                 0.1160: 32, 0.1130: 33, 0.1110: 34, 0.1100: 35, 0.1065: 36, 0.1040: 37, 0.1015: 38, 0.0995: 39, 0.0980: 40, 0.0960: 41,
                 0.0935: 42, 0.0890: 43, 0.0860: 44, 0.0820: 45, 0.0810: 46, 0.0785: 47}


def drill_name(x):
    """'#29' for a number drill, '5/32 in' for a fractional one, else the decimal size."""
    for size, number in NUMBER_DRILLS.items():
        if abs(size - x) < 2e-4:
            return "#%d" % number
    for den in (8, 16, 32, 64):
        num = round(x * den)
        if abs(x - num / den) < 2e-4:       # catalogues round 64ths to four places
            return "%d/%d in" % (num, den)
    return "%.4f in" % x
