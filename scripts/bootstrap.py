"""Compile the standalone Rattle host, using the pinned distribution or the previous stage."""

import argparse
import hashlib
import json
import pathlib
import subprocess
import time
import resource
import sys

P = pathlib.Path
p = argparse.ArgumentParser()
p.add_argument("compiler", type=P)
p.add_argument("source", type=P)
p.add_argument("output", type=P)
p.add_argument("--ivy", action="store_true")
p.add_argument("--level", choices=["baseline", "dev", "o3"], default="dev")
p.add_argument("--threads", default="2")
a = p.parse_args()
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
cc = a.compiler.resolve()
dest = a.output.resolve()
if not __debug__ or a.output.is_symlink() or dest.exists():
    raise SystemExit("Enable assertions and specify an unused output path")
graph = json.loads((a.source / "graph.json").read_text())
words = [k + "=" + ",".join([s] + d) for k, (_, s, d) in graph.items()]
opts = {"baseline": ["--baseline"], "dev": [], "o3": ["-O3"]}[a.level]
if a.ivy:
    opts += ["--processor", "ivybridge"]
cmd = [
    cc,
    "build",
    "--unproved",
    "--threads",
    a.threads,
    "--crate-name",
    "rattle",
    "--output",
    dest,
    "--library-crates",
    "core,os,access,heap,global,alloc,std",
    *opts,
    *words,
]


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


print("bootstrap", len(words), a.level, "ivy", a.ivy, sha(cc), flush=True)
t = time.monotonic()
proc = subprocess.run(cmd, cwd=a.source)
print(
    "result",
    proc.returncode,
    "seconds",
    time.monotonic() - t,
    "maxrss_KiB",
    resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
    flush=True,
)
if proc.returncode:
    sys.exit(1)
print(dest.name, sha(dest), dest.stat().st_size, flush=True)
