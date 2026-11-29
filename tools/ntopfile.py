"""Read and rewrite the chunk container of a saved .ntop file (nTop closed, or a
different notebook open). Layout, from the ntop-view-state skill:

  header   b"MAGIC%$1" + u64 count of top-level chunks
  table    24-byte entries (u64 offset from the first chunk, 16-byte name) + sentinel
  chunk    b"MAGIC@@9" + type[16] + name[16] + u64 size + 80 zero bytes + payload

Only JSON chunk payloads are edited, and only by replacing a payload with one of a new
length; every offset after it is shifted to match.
"""
import json
import struct

MAGIC_FILE, MAGIC_CHUNK = b"MAGIC%$1", b"MAGIC@@9"


def _name(raw):
    return raw.split(b"\0", 1)[0].decode("latin-1")


def scan(data):
    """All chunk headers in file order: dicts with pos, type, name, size, payload span."""
    out, pos = [], data.find(MAGIC_CHUNK)
    while pos != -1:
        ctype, cname = _name(data[pos + 8:pos + 24]), _name(data[pos + 24:pos + 40])
        size = struct.unpack_from("<Q", data, pos + 40)[0]
        out.append({"pos": pos, "type": ctype, "name": cname, "size": size,
                    "start": pos + 128, "end": pos + 128 + size})
        pos = data.find(MAGIC_CHUNK, pos + 128 + (size if ctype.lower() == "json" else 0))
    return out


def read(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != MAGIC_FILE:
        raise ValueError("%s is not an nTop notebook" % path)
    return data


def json_chunks(data, name):
    """(chunk, parsed payload) for every JSON chunk called `name`."""
    found = []
    for c in scan(data):
        if c["name"] == name and c["type"].lower() == "json":
            found.append((c, json.loads(data[c["start"]:c["end"]].decode("utf-8"))))
    return found


def replace_payload(data, chunk, payload):
    """Return new file bytes with one JSON chunk's payload replaced. Fixes that chunk's
    size, the sizes of enclosing ntopfn groups and every table offset after it."""
    new = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    delta = len(new) - chunk["size"]
    buf = bytearray(data[:chunk["start"]] + new + data[chunk["end"]:])
    struct.pack_into("<Q", buf, chunk["pos"] + 40, len(new))
    if delta:
        first = data.find(MAGIC_CHUNK)
        count = struct.unpack_from("<Q", data, 8)[0]
        for i in range(count + 1):                       # + sentinel entry
            off = 16 + 24 * i
            rel = struct.unpack_from("<Q", buf, off)[0]
            if first + rel > chunk["pos"]:
                struct.pack_into("<Q", buf, off, rel + delta)
        for c in scan(data):                              # groups that span the edited chunk
            if c["type"].lower() != "json" and c["pos"] < chunk["pos"] and c["size"] > 8 \
                    and c["pos"] + 128 + c["size"] >= chunk["end"]:
                struct.pack_into("<Q", buf, c["pos"] + 40, c["size"] + delta)
    return bytes(buf)


if __name__ == "__main__":
    import sys
    d = read(sys.argv[1])
    print("bytes", len(d), "top-level chunks", struct.unpack_from("<Q", d, 8)[0])
    for c in scan(d):
        print("%9d  %-14s %-16s %d" % (c["pos"], c["type"], c["name"], c["size"]))
