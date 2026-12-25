"""Materialize a standalone, prover-free compiler source closure for Linux."""

import hashlib
import json
import re
import sys
import shutil
from pathlib import Path as P

r = P(sys.argv[1]).resolve()
out = P(sys.argv[2])
if not __debug__:
    raise SystemExit("Enable Python assertions")
out.mkdir(parents=True)
gen = P(__file__).resolve().parent.parent / "generated"
cli = "compiler/cli/rattle"
src = r / cli / "src"
# The ordinary CLI shares one file between verdict and build. Keep only the
# functions for build. No AnTT FFI or image is linked into this host tool.
main = (src / "main.rt").read_text()
main = (
    main[: main.index("ghost {")]
    + """mod bodies;
mod build;
mod config;
mod foreign;
mod notes;
mod proved;

"""
    + main[main.index("use cli::arguments") :]
)
main = main.replace("    panics_only_if { AnttMayPanic }\n", "").replace(
    "            panics_only_if { AnttMayPanic }\n", ""
)
main = (
    main[: main.index("    if !arguments.if_io_tests")]
    + main[main.index("    // The other steps") :]
)
main = (
    main[: main.index("        Step::Expand")]
    + main[main.index("        Step::Build =>") :]
)
main = main.replace(
    "Step::TestList => testing::list(&arguments, &pool),",
    '_ => Err(String::from("error: this is the standalone codegen driver; use the separate checker for proofs")),',
)
main = main.replace(
    'format!("{USAGE}\\n")',
    'format!("standalone codegen (no proofs, interpreter, tests or expansion); shared options follow\\n{USAGE}\\n")',
)
proved = (src / "proved.rt").read_text()
proved = (
    proved[: proved.index("//!")]
    + """//! Shared build path, without the verdict entry points.
use crate::{config, notes};
use backend::{Built, Config, Program, Retry};
use cli::arguments::Arguments;
use cli::messages;
use codegen::BuildError;
use pool::Pool;

"""
    + proved[proved.index("/// Builds the program, and prints") :]
)
crates = {}


def visit(label):
    path = label.split(":")[0]
    name = label.split(":")[-1].split("/")[-1]
    if name in crates:
        assert crates[name][0] == path
        return name
    deps = [] if name == "core" else ["library/core"]
    for dep in re.findall(
        r'^ *(?:deps = \[)?"//([^"\n]+)', (r / path / "BUILD.bazel").read_text(), re.M
    ):
        if path == cli and dep.startswith(
            ("compiler/proving/", "compiler/antt", "compiler/interpreter")
        ):
            continue
        if dep not in deps:
            deps.append(dep)
    needs = [visit(dep) for dep in deps]
    dest = out / path / "src"
    dest.mkdir(exist_ok=True, parents=True)
    if name == "table_listings":
        text = (gen / "listings.txt").read_text()
        assert text.startswith('"pub const COUNT:')
        (dest / "lib.rt").write_text(
            (r / path / "line.rt").read_text() + "\n" + text.replace('"', "")
        )
    elif name != "compiler_source":
        for f in (r / path / "src").rglob("*.rt"):
            rel = f.relative_to(r / path / "src")
            target = dest / rel
            if path == cli and rel.parts[0] not in (
                "main.rt",
                "bodies.rt",
                "build",
                "build.rt",
                "config.rt",
                "foreign.rt",
                "notes.rt",
                "proved.rt",
            ):
                continue
            target.parent.mkdir(exist_ok=True, parents=True)
            if path == cli and str(rel) in ("main.rt", "proved.rt"):
                target.write_text(main if str(rel) == "main.rt" else proved)
            else:
                shutil.copyfile(f, target)
    entry = "main.rt" if path == cli else "lib.rt"
    crates[name] = [path, str((dest / entry).relative_to(out)), needs]
    return name


visit(cli)
assert "compiler_source" in crates
h = hashlib.sha256()
for f in sorted(out.rglob("*.rt")):
    if "source-hash" in f.parts:
        continue
    h.update(
        str(f.relative_to(out)).encode()
        + b"\0"
        + hashlib.sha256(f.read_bytes()).digest()
    )
(out / "compiler/cli/source-hash/src/lib.rt").write_text(
    '#![dialect(Rust)]\npub const HASH: &[u8] = b"' + h.hexdigest() + '";\n'
)
for name, (path, entry, deps) in crates.items():
    assert (out / entry).exists(), name
(out / "graph.json").write_text(json.dumps(crates, indent=1))
print(
    len(crates), "crates", sum(1 for p in out.rglob("*.rt")), "sources", h.hexdigest()
)

# Verify the pinned source set including the graph, before running a compiler.
pin = json.loads((gen.parent / "evidence/source.json").read_bytes())
files = {
    f.relative_to(out).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest()
    for f in out.rglob("*")
    if f.is_file()
}
assert len(files) == pin["sources"] + 1 and len(crates) == pin["crates"]
assert (
    hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    == pin["closure"]
), "source closure mismatch"
print("Pinned source closure verified")
