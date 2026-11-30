"""Units for the scripts that run in nTop's console.

The notebook is authored in inches: every value is sent to nTop with its unit. But the
console answers in the application's own unit setting, which belongs to the user's nTop
session and is not stored in the notebook file. A session set to millimetres returns
66.8 for a 2.63 in radius, and the camera takes millimetres too. Every script therefore
reads values through read() and scales camera positions by app_scale(), so the results
are the same whatever the session is set to.

Loaded by the other scripts with exec(); nothing here changes the notebook.
"""
_PER_INCH = {"in": 1.0, "mm": 25.4, "cm": 2.54, "m": 0.0254, "ft": 1.0 / 12.0, "um": 25400.0}


def to_inches(value, units):
    """A length, area or volume in the named unit, converted to in, in2 or in3. Angles,
    ratios and anything else come back unchanged."""
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not units:
        return value
    for name in sorted(_PER_INCH, key=len, reverse=True):
        if units == name:
            return value / _PER_INCH[name]
        if units.startswith(name) and units[len(name):].lstrip("^") in ("2", "3"):
            return value / _PER_INCH[name] ** int(units[-1])
    return value


def read(name, input_name="Input"):
    """The value a variable or block input holds, in inch units."""
    meta = notebook.get_block_input_meta(name, input_name)                      # noqa: F821
    if isinstance(meta, dict) and "value" in meta and meta["value"] is not None:
        return to_inches(meta["value"], meta.get("units"))
    return notebook.get_block_input(name, input_name)                           # noqa: F821


def app_scale(length_variable="Pitch Radius"):
    """Application length units per inch: 1 in an inch session, 25.4 in a millimetre one."""
    return _PER_INCH.get(notebook.get_block_input_units(length_variable, "Input"), 1.0)   # noqa: F821
