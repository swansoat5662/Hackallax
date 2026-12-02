"""The load bank: which resistances the organisers' resistors can make, and how to wire them.

The bank is 6 x 1 ohm, 4 x 10 ohm and 2 x 33 ohm, 1,000 W each, wired in series and parallel
on request. The arrangements listed here are the plain ones, easy to ask for and to check:
groups of equal resistors in parallel, the groups in series.

    python model/load.py 8.2        # the nearest values to 8.2 ohm and how to wire them
"""
import itertools
import sys

try:
    from . import params
except ImportError:
    import params


def partitions(n, largest=None):
    """Ways to split up to n equal resistors into parallel groups: tuples of group sizes."""
    largest = largest or n
    yield ()
    for first in range(min(n, largest), 0, -1):
        for rest in partitions(n - first, first):
            yield (first,) + rest


def arrangements():
    """{ohms: description} for every series string of parallel groups the bank can make."""
    bank = params.LOAD_BANK["ohms"]
    kinds = sorted(set(bank))
    choices = [list(partitions(bank.count(k))) for k in kinds]
    out = {}
    for combo in itertools.product(*choices):
        if not any(combo):
            continue
        ohms = sum(k / size for k, groups in zip(kinds, combo) for size in groups)
        parts = []
        for k, groups in zip(kinds, combo):
            for size in sorted(set(groups), reverse=True):
                count = groups.count(size)
                name = "%g ohm" % k if size == 1 else "%d x %g ohm in parallel" % (size, k)
                parts.append(("%d of (%s)" % (count, name)) if count > 1 and size > 1 else ("%d x %s" % (count, name)) if count > 1 else name)
        text = " in series with ".join(parts)
        used = sum(sum(groups) for groups in combo)
        key = round(ohms, 4)
        if key not in out or used < out[key][1]:
            out[key] = (text, used, combo)
    return {k: v for k, v in sorted(out.items())}


def values():
    return sorted(arrangements())


def worst_resistor_watts(ohms, amps):
    """Most power any one resistor of the arrangement carries at the given current."""
    kinds = sorted(set(params.LOAD_BANK["ohms"]))
    combo = arrangements()[round(ohms, 4)][2]
    return max(k * (amps / size) ** 2 for k, groups in zip(kinds, combo) for size in groups)


if __name__ == "__main__":
    want = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    table = arrangements()
    print("%d different values from %.3g to %.4g ohm" % (len(table), min(table), max(table)))
    for ohms in sorted(table, key=lambda v: abs(v - want))[:6]:
        print("  %7.3f ohm: %s" % (ohms, table[ohms][0]))
