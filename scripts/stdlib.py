"""Generate target-specific standard objects and portable interfaces/MIR."""

from pathlib import Path as P
import json
import hashlib
import subprocess as sp
import sys
import resource

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
assert __debug__
cc, src, folder = map(lambda v: P(v).resolve(), sys.argv[1:4])
target = sys.argv[4]
assert target in ["ivybridge", "x86-64-v3"]
folder.mkdir(parents=True)
g = json.loads((src / "graph.json").read_text())
libs = "core os access heap global alloc std".split()


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def item(k, ext):
    return str(folder / (k + "." + ext))


for k in libs:
    _, entry, deps = g[k]
    interface = [
        arg
        for d in deps
        for arg in (
            "--interface",
            item(d, "rti"),
            "--codegen-interface",
            item(d, "rtc"),
        )
    ]

    def build(step, ext, *args):
        cmd = [
            cc,
            step,
            "--crate-name",
            k,
            "--threads",
            "1",
            "--library-crates",
            ",".join(libs),
            "--output",
            item(k, ext),
            *args,
        ]
        r = sp.run(cmd, cwd=src, stdout=sp.PIPE, stderr=sp.PIPE)
        if r.returncode:
            print(cmd, r.returncode, r.stderr.decode()[-1200:])
            sys.exit(1)
        assert P(item(k, ext)).stat().st_size > 0

    build("interface", "rti", "--codegen-output", item(k, "rtc"), *interface, entry)
    build("bodies", "rtb", "--export-output", item(k, "rtg"), *interface, entry)
    build("object", "rto", "--processor", target, "--baseline", *interface, entry)
    build(
        "object",
        "rts",
        "--processor",
        target,
        item(k, "rtb"),
        *[item(d, "rtg") for d in libs[: libs.index(k)]],
    )
    print("stdlib", target, k, flush=True)
files = {p.name: digest(p) for p in sorted(folder.iterdir())}
assert len(files) == 42
print(
    "LIB_OK",
    digest(cc),
    hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest(),
)
