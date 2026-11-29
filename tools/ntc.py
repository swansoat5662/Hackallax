"""Send lines or a Python file to nTop's Python Console over SSH (localhost:2222).

    python tools/ntc.py -l "print(len(notebook.list_blocks()))"
    python tools/ntc.py -f ntop/build/s00_params.py [-t 600]
    python tools/ntc.py -l "STAGE='01'" -f ntop/build/run_stage.py

The console only accepts an interactive session, so this keeps one `ssh -tt`
process open, waits for each `>>>` prompt and sends one line at a time. A file is
sent as one line (exec of its compiled source), so tracebacks name the file and
line, and the names it defines stay bound in the console afterwards.

Needs nTop running with a notebook open and the Python Console panel open
(Ctrl+` in nTop), and the key set up as the ntop-notebook-api skill describes.
Never sends exit(): the connection is dropped instead. Only one session at a
time can use the console, so do not run two of these at once.

Exit code: 0 ok, 1 console unreachable, 2 a line raised (Traceback in output),
3 a line timed out (nTop may still be working on it).
"""
import argparse
import os
import queue
import re
import subprocess
import sys
import threading
import time

PROMPT = re.compile(r"(?:^|\n)(?:>>>|\.\.\.)[ \t]*$")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")


def clean(raw):
    text = ANSI.sub("", raw.decode("utf-8", "replace"))
    return text.replace("\r\n", "\n").replace("\r", "")


class Console:
    def __init__(self, host="localhost", port=2222, ready=15.0):
        key = os.path.join(os.path.expanduser("~"), ".ssh", "id_ntopcli")
        cmd = ["ssh", "-tt", "-i", key, "-p", str(port), "-o", "BatchMode=yes",
               "-o", "IdentitiesOnly=yes", "-o", "StrictHostKeyChecking=accept-new",
               "-o", "LogLevel=ERROR", host]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT)
        self.chunks = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        first, ok = self._read(ready)
        if not ok:
            self.close()
            raise RuntimeError("No console prompt on %s:%d. Is nTop running with the Python "
                               "Console panel open?\n%s" % (host, port, first.strip()))
        probe, ok = self.send("print(40+2)", 20.0)
        if not (ok and re.search(r"(?:^|\n)42\s*$", probe)):
            self.close()
            raise RuntimeError("Logged in, but the console did not run a test line: the "
                               "Python Console panel looks closed. Open it in nTop.")

    def _pump(self):
        for chunk in iter(lambda: self.proc.stdout.read1(65536), b""):
            self.chunks.put(chunk)
        self.chunks.put(b"")

    def _read(self, timeout):
        raw, deadline = b"", time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                chunk = self.chunks.get(timeout=0.2)
            except queue.Empty:
                continue
            if not chunk:
                return clean(raw), False
            raw += chunk
            if PROMPT.search(clean(raw)):
                return clean(raw), True
        return clean(raw), False

    def send(self, line, timeout):
        """Run one line; return (output without the echo and prompt, finished)."""
        self.proc.stdin.write((line + "\n").encode("utf-8"))
        self.proc.stdin.flush()
        text, ok = self._read(timeout)
        if text.startswith(line):
            text = text[len(line):]
        return PROMPT.sub("", text.strip("\n")).strip("\n"), ok

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-l", "--line", action="append", default=[], help="a line to run (repeatable)")
    ap.add_argument("-f", "--file", action="append", default=[], help="a .py file to run (repeatable)")
    ap.add_argument("-t", "--timeout", type=float, default=120.0, help="seconds allowed per line")
    ap.add_argument("--ready", type=float, default=15.0, help="seconds to wait for the first prompt")
    args = ap.parse_args()

    lines = list(args.line)
    for f in args.file:
        p = os.path.abspath(f).replace("\\", "/")
        if not os.path.isfile(p):
            sys.exit("No such file: %s" % f)
        lines.append('exec(compile(open(r"%s", encoding="utf-8").read(), r"%s", "exec"))' % (p, p))
    if not lines:
        sys.exit("Nothing to send: pass -l and/or -f.")

    try:
        con = Console(ready=args.ready)
    except (RuntimeError, FileNotFoundError) as ex:
        print(ex, file=sys.stderr)
        sys.exit(1)
    code = 0
    try:
        for line in lines:
            out, ok = con.send(line, args.timeout)
            if out:
                print(out)
            if not ok:
                print("TIMEOUT after %.0f s; nTop may still be working on:\n  %s"
                      % (args.timeout, line[:200]), file=sys.stderr)
                code = 3
                break
            if "Traceback (most recent call last)" in out:
                code = 2
                break
    finally:
        con.close()
    sys.exit(code)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
