"""Small expression builder for nTop's Notebook API. Runs inside nTop's Python console
(`notebook` is bound there); load it with tools/ntc.py -f ntop/build/nb.py.

A model is written as nested expressions and named variables:

    section("00 Params", "00 PARAMS. Every value a designer edits lives here.")
    var("Pitch Radius", Q(1.9, "in"), "Radius at the jet centreline.", 1.9, "1.25 to 2.75", "in")
    var("Rotor Disc", F(CYL, pt(0, neg("Half Width"), 0), pt(0, "Half Width", 0), "Disc Radius"))

Rules it enforces, from the ntop-notebook-api skill:
  * every top-level block is a named variable, and anything used twice is referenced by
    that name, never by a raw block id (reusing a raw id silently drops connections);
  * every block is hidden as it is added, before it builds;
  * each section is filled straight after it is created;
  * arithmetic picks the real or the field overload from its operands, and a bare
    number is refused where nTop cannot take one (a field input).

Expression pieces:
    "Name"            reference to a variable            R("Name", "prop")  a property of it
    1.5, 4, True      unitless literal                   Q(1.5, "in")       literal with units
    F(func, a, b...)  a block, inputs in the block's own order (None leaves an input alone)
    LIST(a, b...)     the contents of a list input
"""
import time

nb = notebook                      # noqa: F821  (bound by nTop's console)

SIG = {}          # function id -> ([(input name, type)...], return type)
TYPES = {}        # variable name -> type
STATE = {"section": "", "first": None, "count": 0, "vars": 0, "t0": time.time(), "log": None}

PROP_TYPE = {
    ("vector_field", "x"): "real_field", ("vector_field", "y"): "real_field",
    ("vector_field", "z"): "real_field", ("vector_field", "length"): "real_field",
    ("vector_field_2d", "x"): "real_field", ("vector_field_2d", "y"): "real_field",
    ("vector_field_2d", "length"): "real_field",
    ("real_field", "body"): "implicit", ("real_field", "negative"): "real_field",
    ("real_field", "normalized field"): "real_field",
    ("real", "negative"): "real", ("real", "round"): "integer", ("real", "floor"): "integer",
    ("real", "ceiling"): "integer", ("real", "scalar field"): "real_field",
    ("integer", "scalar"): "real", ("integer", "negative"): "integer",
    ("vector", "negative"): "vector", ("vector", "x"): "real", ("vector", "y"): "real",
    ("vector", "z"): "real", ("vector", "length"): "real",
    ("point", "x"): "real", ("point", "y"): "real", ("point", "z"): "real",
    ("point", "vector"): "vector", ("plane", "body"): "implicit",
    ("plane", "scalar field"): "real_field",
}
BODY_TYPES = ("implicit", "box", "cylinder", "cone", "sphere", "torus")
for _t in BODY_TYPES:
    PROP_TYPE[(_t, "scalar field")] = "real_field"
    PROP_TYPE[(_t, "bounding box")] = "bounding_box"
    PROP_TYPE[(_t, "body")] = "implicit"
    PROP_TYPE[(_t, "inverted")] = "implicit"


def Q(value, units=""):
    return ("l", value, units)


def R(name, *props):
    return ("r", name, ".".join(props))


def F(func, *args):
    return ("f", func, args)


def LIST(*items):
    return ("list", items)


def B(expr, prop="body"):
    """A property of an unnamed expression, by default the body of a field."""
    return ("prop", _norm(expr), prop)


Z0 = ("l", 0.0, "in")              # a zero that carries length units


def _norm(x):
    """Turn shorthand (a name, a number) into an expression tuple."""
    if isinstance(x, tuple) and x and x[0] in ("l", "r", "f", "list", "op", "prop"):
        return x
    if isinstance(x, str):
        return ("r", x, "")
    if isinstance(x, (bool, int, float)):
        return ("l", x, "")
    raise TypeError("not an expression: %r" % (x,))


def OP(name, *args):
    """Arithmetic that picks its overload (real or real_field) from its operands."""
    return ("op", name, args)


def add(a, b): return OP("add", a, b)
def sub(a, b): return OP("subtract", a, b)
def mul(a, b): return OP("multiply", a, b)
def div(a, b): return OP("divide", a, b)
def fmin(a, b): return OP("min", a, b)
def fmax(a, b): return OP("max", a, b)
def fabs(a): return OP("abs", a)
def sqrt(a): return OP("sqrt", a)
def sin(a): return OP("sin", a)
def cos(a): return OP("cos", a)
def tan(a): return OP("tan", a)
def asin(a): return OP("asin", a)
def acos(a): return OP("acos", a)
def atan(a): return OP("atan", a)
def atan2(a, b): return OP("atan2", a, b)
def mod(a, b): return OP("mod", a, b)
def half(a): return mul(a, 0.5)
def twice(a): return mul(a, 2.0)
def sq(a): return mul(a, a)


def neg(a):
    a = _norm(a)
    if a[0] == "r":
        return ("r", a[1], (a[2] + "." if a[2] else "") + "negative")
    return mul(a, -1.0)


def pt(x, y, z): return F("point<real,real,real>", x, y, z)
def vec(x, y, z): return F("vector<real,real,real>", x, y, z)


def sig(func, bid=None):
    """Input names/types and return type of a block function, read once from nTop."""
    if func not in SIG:
        tmp = None
        if bid is None:
            tmp = nb.add_block(func, STATE["section"])["id"]
        ins = nb.list_block_inputs(bid or tmp)
        SIG[func] = ([(i["name"], i["type"]) for i in ins if not i["isReturnValue"]],
                     [i["type"] for i in ins if i["isReturnValue"]][0])
        if tmp:
            nb.delete_block(tmp)
    return SIG[func]


def type_of(e):
    """Type of an expression that needs no new blocks (literal or reference)."""
    e = _norm(e)
    if e[0] == "l":
        v = e[1]
        if isinstance(v, bool): return "bool"
        if isinstance(v, int): return "integer"
        if isinstance(v, float): return "real"
        if isinstance(v, str): return "text"
        return "vector"
    if e[0] == "r":
        t = TYPES.get(e[1])
        if t is None:
            raise KeyError("unknown variable %r" % e[1])
        for p in [p for p in e[2].split(".") if p]:
            if (t, p) not in PROP_TYPE:
                raise KeyError("no known type for property %r of %s (%s)" % (p, e[1], t))
            t = PROP_TYPE[(t, p)]
        return t
    return None


def _hide(bid):
    try:
        nb.set_block_visibility(bid, False)
    except Exception:
        pass


def emit(e):
    """Create the blocks for an expression; returns (block id, type). Literals and
    references create nothing and return (None, type)."""
    e = _norm(e)
    kind = e[0]
    if kind in ("l", "r"):
        return None, type_of(e)
    if kind == "op":
        made = [(a, emit(a)) for a in map(_norm, e[2])]
        field = any(t == "real_field" for _, (_, t) in made)
        scalar = "real_field" if field else "real"
        func = "%s<%s>" % (e[1], ",".join([scalar] * len(made)))
        bid = nb.add_block(func, STATE["section"])["id"]
        _hide(bid)
        names, ret = sig(func, bid)
        # Field operands go in first: a real wired into an empty field block makes nTop
        # ask for the real overload, but it is accepted once a field is already there.
        pairs = list(zip(names, made))
        for (name, typ), (a, (cid, ctype)) in sorted(pairs, key=lambda p: p[1][1][1] != "real_field"):
            _feed(bid, name, typ, a, cid)
        STATE["count"] += 1
        return bid, ret
    if kind == "f":
        func, args = e[1], e[2]
        bid = nb.add_block(func, STATE["section"])["id"]
        _hide(bid)
        names, ret = sig(func, bid)
        if len(args) > len(names):
            raise ValueError("%s takes %d inputs, got %d" % (func, len(names), len(args)))
        for (name, typ), a in zip(names, args):
            if a is not None:
                _feed(bid, name, typ, a, None)
        STATE["count"] += 1
        return bid, ret
    raise TypeError("cannot emit %r" % (e,))


def _feed(bid, name, typ, a, made_id):
    """Put one argument into input `name` of block `bid`."""
    if isinstance(a, tuple) and a and a[0] == "list":
        for item in a[1]:
            item = _norm(item)
            if item[0] == "r" and not item[2]:
                nb.append_to_list(item[1], bid, name)
            elif item[0] in ("f", "op"):
                cid, _ = emit(item)
                nb.append_to_list(cid, bid, name)
            else:
                raise TypeError("a list item must be a variable or a block: %r" % (item,))
        return
    a = _norm(a)
    if a[0] == "l":
        if typ == "real_field":
            raise TypeError("input %r is a field and cannot take the bare number %r; "
                            "wire a variable or a real expression instead" % (name, a[1]))
        value = a[1]
        if typ == "real" and isinstance(value, int) and not isinstance(value, bool):
            value = float(value)
        if a[2]:
            nb.set_block_input(bid, name, value, a[2])
        else:
            nb.set_block_input(bid, name, value)
    elif a[0] == "r":
        nb.connect_block_property(a[1], a[2], bid, name)
    elif a[0] == "prop":
        cid = emit(a[1])[0]
        nb.connect_block_property(cid, a[2], bid, name)
    else:
        cid = made_id if made_id is not None else emit(a)[0]
        nb.connect_block_property(cid, "", bid, name)


def section(name, header=""):
    """Start a new section; later var() calls land in it. The header becomes a
    floating comment at the top of the section once it has a first block."""
    _finish_section()
    STATE["section"] = nb.add_section(name)["id"]
    STATE["first"], STATE["header"], STATE["name"] = None, header, name
    log("section %s" % name)
    return STATE["section"]


def _finish_section():
    if STATE.get("header") and STATE.get("first"):
        nb.add_floating_comment(STATE["header"], STATE["first"], True)
    STATE["header"] = ""


def var(name, expr, comment="", default=None, rng=None, units=None, show=False):
    """Add a named variable holding `expr`. For a parameter, pass default, rng and
    units: they are appended to the comment as 'Default: | Range: | Units:'."""
    e = _norm(expr)
    sec = STATE["section"]
    try:
        if e[0] == "l":
            v, u = e[1], e[2]
            if isinstance(v, float):
                nb.add_real_variable(name, v, u, sec)
                typ = "real"
            elif isinstance(v, (tuple, list)):
                nb.add_vector_variable(name, list(v), u, sec)
                typ = "vector"
            else:
                typ = "bool" if isinstance(v, bool) else "integer" if isinstance(v, int) else "text"
                bid = nb.add_block("core.var<%s>" % typ, sec)["id"]
                nb.rename_variable(bid, name)
                nb.set_block_input(name, "Input", v)
        elif e[0] == "r":
            typ = type_of(e)
            if typ in BODY_TYPES:
                typ = "implicit"
            bid = nb.add_block("core.var<%s>" % typ, sec)["id"]
            _hide(bid)
            try:
                nb.connect_block_property(e[1], e[2], bid, "Input")
            except Exception:                 # a new variable can arrive holding a default
                nb.clear_block_input(bid, "Input")
                nb.connect_block_property(e[1], e[2], bid, "Input")
            nb.rename_variable(bid, name)
        elif e[0] == "prop":
            cid, ctype = emit(e[1])
            typ = PROP_TYPE[(ctype, e[2])]
            bid = nb.add_block("core.var<%s>" % typ, sec)["id"]
            _hide(bid)
            nb.connect_block_property(cid, e[2], bid, "Input")
            nb.rename_variable(bid, name)
        else:
            bid, typ = emit(e)
            nb.add_variable(name, bid)
        _hide(name)
        if default is not None:
            comment = "%s\nDefault: %s | Range: %s | Units: %s" % (comment, default, rng, units)
        if comment:
            nb.set_block_comment(name, comment)
        if show:
            nb.set_block_visibility(name, True)
    except Exception as ex:
        raise RuntimeError("while adding %r in %s: %s" % (name, STATE.get("name"), ex)) from ex
    TYPES[name] = typ
    STATE["vars"] += 1
    if STATE["first"] is None:
        STATE["first"] = name
    return name


def param(name, value, units, comment, rng, show_units=None):
    """A design parameter: a literal with units and a Default | Range | Units comment."""
    lit = Q(value, units) if not isinstance(value, tuple) else value
    shown = value if not isinstance(value, float) else ("%g" % value)
    return var(name, lit, comment, shown, rng, show_units or units or "none")


def log(msg):
    line = "%7.1f s  %4d vars %5d blocks  %s" % (time.time() - STATE["t0"], STATE["vars"],
                                                 STATE["count"], msg)
    if STATE["log"]:
        with open(STATE["log"], "a", encoding="utf-8") as f:
            f.write(line + "\n")
    print(line)


def start(log_path=None):
    """Fresh notebook and clean builder state."""
    SIG.clear(); TYPES.clear()
    STATE.update(section="", first=None, count=0, vars=0, t0=time.time(), log=log_path, header="")
    if log_path:
        open(log_path, "w").close()
    nb.new_notebook()
    return nb.list_sections()[0]["id"]


def finish(first_section_id=None):
    """Close the last section and drop the empty section a new notebook starts with."""
    _finish_section()
    if first_section_id and not nb.list_blocks(first_section_id):
        nb.delete_section(first_section_id)


def check():
    """Build state of every top-level block: returns {state: [ids]} for all not e_OK."""
    bad = {}
    for s in nb.list_sections():
        for b in nb.list_blocks(s["id"]):
            if b["funcId"] == "floating_comment":
                continue
            st = nb.block_state(b["id"])
            if st["buildState"] != "e_OK":
                bad.setdefault(st["buildState"], []).append((b["id"], st.get("error", "")))
    return bad


def value(name):
    """Current value of a real / integer / bool variable."""
    return nb.get_block_input(name, "Input")
