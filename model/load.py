"""The load bank: which resistances the organisers' resistors can make, and how to wire them.

The bank is 6 x 1 ohm, 4 x 10 ohm and 2 x 33 ohm, 1,000 W each, wired in series and parallel
on request. Listed here is every series-parallel network of up to MOST resistors from the
bank. For each resistance the network with the fewest resistors is kept: fewer resistors are
fewer joints to wire wrongly or to come open, and an open load is the fault that overspeeds
the generator.

    python model/load.py 8.2        # the nearest values to 8.2 ohm and how to wire them
"""
import itertools
import sys

try:
    from . import params
except ImportError:
    import params

MOST = 4          # resistors in the largest network listed


def _key(net):
    """A sortable, hashable form of a network: ('R', ohms) or ('S' | 'P', (child, child, ...))."""
    return net if net[0] == "R" else (net[0], tuple(sorted(_key(c) for c in net[1])))


def ohms(net):
    if net[0] == "R":
        return net[1]
    if net[0] == "S":
        return sum(ohms(c) for c in net[1])
    return 1.0 / sum(1.0 / ohms(c) for c in net[1])


def resistors(net):
    """The single resistors of a network, as a list of their values."""
    return [net[1]] if net[0] == "R" else [r for c in net[1] for r in resistors(c)]


def shares(net):
    """[(ohms, share of the network's power)] for each resistor: in series the power divides as
    the resistance, in parallel as its inverse."""
    if net[0] == "R":
        return [(net[1], 1.0)]
    total = ohms(net)
    out = []
    for c in net[1]:
        part = ohms(c) / total if net[0] == "S" else total / ohms(c)
        out += [(r, part * s) for r, s in shares(c)]
    return out


def describe(net, top=True):
    """How to ask for a network, in words."""
    if net[0] == "R":
        return "%g ohm" % net[1]
    word = "series" if net[0] == "S" else "parallel"
    kids = sorted(net[1], key=_key)
    if all(k == kids[0] for k in kids) and kids[0][0] == "R":
        text = "%d x %g ohm in %s" % (len(kids), kids[0][1], word)
    else:
        parts = []
        for k, group in itertools.groupby(kids, key=_key):
            n = len(list(group))
            one = describe(k, top=False)
            parts.append(one if n == 1 else ("%d x %s" if k[0] == "R" else "%d of %s") % (n, one))
        text = (" in %s with " % word).join(parts)
    return text if top else "(%s)" % text


def _networks():
    """Every distinct series-parallel network of 1 to MOST resistors the bank has the parts for."""
    bank = params.LOAD_BANK["ohms"]
    stock = {k: bank.count(k) for k in set(bank)}
    by_size = {1: {("R", k) for k in stock}}
    for n in range(2, MOST + 1):
        found = set()
        for kind in ("S", "P"):
            # every way to split n resistors over two or more children, none of them of the same kind
            def splits(left, largest):
                if left == 0:
                    yield ()
                for first in range(min(left, largest), 0, -1):
                    for rest in splits(left - first, first):
                        yield (first,) + rest
            for sizes in splits(n, n - 1):
                if len(sizes) < 2:
                    continue
                pools = [[c for c in by_size[size] if c[0] != kind] for size in sizes]
                for combo in itertools.product(*pools):
                    net = (kind, tuple(sorted(combo, key=_key)))
                    used = resistors(net)
                    if all(used.count(k) <= stock[k] for k in stock):
                        found.add(_key(net))
        by_size[n] = found
    return [net for size in sorted(by_size) for net in by_size[size]]


_CACHE = {}


def arrangements():
    """{ohms: (how to wire it, resistors used, the network)}: for each value, the fewest resistors."""
    if not _CACHE:
        out = {}
        for net in sorted(_networks(), key=lambda t: (len(resistors(t)), _key(t))):
            key = round(ohms(net), 4)
            if key not in out:
                out[key] = (describe(net), len(resistors(net)), net)
        _CACHE.update(sorted(out.items()))
    return dict(_CACHE)


def values():
    return sorted(arrangements())


def worst_resistor_watts(value, amps):
    """Most power any one resistor of the arrangement carries at the given current through the load."""
    net = arrangements()[round(value, 4)][2]
    return max(s for _, s in shares(net)) * amps * amps * ohms(net)


if __name__ == "__main__":
    want = float(sys.argv[1]) if len(sys.argv) > 1 else 8.0
    table = arrangements()
    print("%d different values from %.3g to %.4g ohm with up to %d resistors" % (len(table), min(table), max(table), MOST))
    for value in sorted(table, key=lambda v: abs(v - want))[:8]:
        text, used, net = table[value]
        print("  %7.3f ohm: %-52s %d resistors, the hottest takes %.0f%% of the power" % (value, text, used, 100 * max(s for _, s in shares(net))))
