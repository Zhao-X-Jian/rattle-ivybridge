"""Run inside a trusted SDK. No network or external project is needed."""

import argparse
import hashlib
import json
import os
import random
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

if not __debug__:
    raise SystemExit("Enable Python assertions (no -O or PYTHONOPTIMIZE)")
root = Path(__file__).resolve().parents[1]
cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument(
    "--rebuild",
    action="store_true",
    help="also bootstrap the compiler and rebuild the standard library (requires Git)",
)
args = cli.parse_args()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*cmd, cwd=root, status=0, **kw):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=600, **kw)
    if proc.returncode != status:
        raise RuntimeError(
            (cmd[:5], proc.returncode, proc.stderr[-1200:], proc.stdout[-600:])
        )
    return proc.stdout


def integrity():
    run("sha256sum", "--quiet", "-c", "SHA256SUMS")
    return sha(root / "SHA256SUMS")


def rebuild(d):
    tree = d / "tree"
    shutil.copytree(root / "upstream", tree)
    env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(d))
    for stage in (["--check"], []):
        run(
            "git",
            "apply",
            "--no-index",
            *stage,
            root / "ivybridge.patch",
            cwd=tree,
            env=env,
        )
    pin = json.loads((root / "evidence/source.json").read_bytes())
    assert sha(root / "ivybridge.patch") == pin["patch"]
    assert all(sha(tree / k) == v for k, v in pin["files"].items())
    src = d / "src"
    scripts = root / "scripts"
    run(sys.executable, "-B", scripts / "prepare.py", tree / "rattle", src)
    run(
        sys.executable,
        "-B",
        scripts / "bootstrap.py",
        root / "bin/rattle",
        src,
        d / "self",
        "--ivy",
        "--threads",
        "1",
    )
    assert (d / "self").read_bytes() == (root / "bin/rattle").read_bytes(), (
        "compiler differs"
    )
    run(
        sys.executable,
        "-B",
        scripts / "stdlib.py",
        d / "self",
        src,
        d / "lib",
        "ivybridge",
    )
    original = {f.name: sha(f) for f in (root / "lib").iterdir()}
    assert (
        len(original) == 42
        and {f.name: sha(f) for f in (d / "lib").iterdir()} == original
    ), "library differs"
    return {
        "self_host": True,
        "libraries": len(original),
        "crates": pin["crates"],
        "sources": pin["sources"],
    }


initial = integrity()
# Integer reference independent of Rattle, including arithmetic shifts, bit
# scans on zero and high halves. SIMD shifts are modulo lane width.
U = (1 << 64) - 1
V = (1 << 32) - 1
rng = random.Random(1793)
nums = (
    [0, 1, U, 1 << 63, U - 1, 1 << 32, V]
    + [1 << k for k in range(64)]
    + [rng.getrandbits(64) for _ in range(1024)]
)


def clz(x):
    return 64 - x.bit_length()


def ctz(x):
    return (x & -x).bit_length() - 1 if x else 64


def expected():
    acc = 19
    for x in nums:
        for k in range(129):
            y = acc
            t = k % 64
            z = (
                (x << t)
                ^ (y >> t)
                ^ ((x - (1 << 64) if x >> 63 else x) >> t)
                ^ (x & -x)
                ^ (y & (y - 1))
                ^ (~x & y)
                ^ (clz(x) * 257 + ctz(y))
                ^ ((x * y) >> 64)
            )
            z &= U
            w = ((z << 17) & U) | (z >> 47)
            a = [x & V, y & V, x & V, 3, 7, y & V, 11, 19]
            b = y & V
            c = [((v + b) ^ (v * b)) & V for v in a]
            s = 0
            for j, v in enumerate(c):
                s = (s * 17 + ((v << (a[j] & 31)) ^ c[7 - j])) & V
            acc = w ^ s
        yield f"{acc} {clz(x)} {ctz(x)}"
    # exact single-round cancellation: (1+2^-p)(1-2^-p)-1
    yield f"{int.from_bytes(struct.pack('>d', -(2.0**-104)), 'big')} {int.from_bytes(struct.pack('>f', -(2.0**-46)), 'big')}"


result = ("\n".join(expected()) + "\n").encode()

assert len(nums) == 1095
with TemporaryDirectory(dir=root) as tmp:
    work = Path(tmp)
    launcher = root / "ivy"
    for mode in ["base", "dev", "o3"]:
        for name, values, answer in [
            ("empty", [], b""),
            ("hello", [], b"hello\n"),
            ("features", nums, result),
        ]:
            target = work / (mode + "-" + name)
            run(
                launcher,
                root / "tests" / (name + ".rt"),
                "--mode",
                mode,
                "-o",
                target,
                cwd=work,
            )
            assert run(target, *map(str, values), cwd=work) == answer, (name, mode)
        print(mode, "OK", flush=True)
    changed = work / "greeting with spaces.rt"
    changed.write_text(
        (root / "tests/hello.rt").read_text().replace("hello", "new source")
    )
    target = work / "hello world"
    run(launcher, changed, "-o", target, cwd=work)
    assert run(target) == b"new source\n"
    before = sha(target)
    run(launcher, root / "tests/empty.rt", "-o", target, status=2, cwd=work)
    assert sha(target) == before
    symlink = work / "broken-link"
    symlink.symlink_to(work / "missing")
    run(launcher, changed, "-o", symlink, status=2, cwd=work)
    assert symlink.is_symlink() and not (work / "missing").exists()
    report = {
        "compiler": sha(root / "bin/rattle"),
        "inputs": len(nums),
        "rounds_per_mode": len(nums) * 129,
        "reference_output": hashlib.sha256(result).hexdigest(),
        "manifest": initial,
        "modes": ["base", "dev", "o3"],
        "new_source": True,
        "no_overwrite": True,
    }
    if args.rebuild:
        print("Checking offline bootstrap and standard library...", flush=True)
        report.update(rebuild(work))
    assert integrity() == initial
    print(json.dumps(dict(status="SDK_OK", **report), sort_keys=True))
