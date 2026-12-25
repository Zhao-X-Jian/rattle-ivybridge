"""Build position independent software FMA fragments, before compiling any .rt.
Requires GNU as, ld, ar, objcopy on x86-64 Linux, and the pinned musl libc.a.
"""

import hashlib
import pathlib
import subprocess as sp
import sys
import tempfile

P = pathlib.Path
lib = P(sys.argv[1]).resolve()
if not __debug__:
    raise SystemExit("Enable Python assertions")
assert (
    hashlib.sha256(lib.read_bytes()).hexdigest()
    == "45c21eb737ac78fe24927036d06003bb632054587fcbfde4a797eda51e2e6d8e"
)
# MulAdd in baseline is emitted only for sum=xmm0, left=xmm1, right=xmm2.
# Preserve flags and the SysV volatile GPRs. xmm0..7 are the entire baseline
# register set. XMM14/15 are scratch for separate wide memory sequences.
save = "rax rcx rdx rsi rdi r8 r9 r10 r11 rbp".split()
parts = ["// Generated from musl (see LICENSE-MUSL); no external calls or relocations."]
with tempfile.TemporaryDirectory(dir="scratch") as d:

    def run(*cmd):
        return sp.check_output(cmd, cwd=d)

    for fn, objs in [
        ("fma", ["fma.lo", "scalbn.lo"]),
        ("fmaf", ["fmaf.lo", "fenv.lo"]),
    ]:
        run("ar", "x", str(lib), *objs)
        src = [
            ".intel_syntax noprefix",
            '.section .entry,"ax"',
            "pushfq",
            *["push " + r for r in save],
            "mov rbp,rsp",
            "and rsp,-16",
            "sub rsp,128",
        ]
        src.extend(f"movdqu [rsp+{i * 16}],xmm{i}" for i in range(1, 8))
        src.extend(
            [
                "movaps xmm3,xmm0",
                "movaps xmm0,xmm1",
                "movaps xmm1,xmm2",
                "movaps xmm2,xmm3",
                "call " + fn,
            ]
        )
        src.extend(f"movdqu xmm{i},[rsp+{i * 16}]" for i in range(1, 8))
        src.extend(
            ["mov rsp,rbp", *["pop " + r for r in save[::-1]], "popfq", "jmp done"]
        )
        (P(d) / "entry.s").write_text("\n".join(src) + "\n")
        (P(d) / "layout.ld").write_text(
            "SECTIONS { . = 0; .code : { *(.entry) *(.text*) } .data : { *(.rodata*) } done = .; /DISCARD/ : { *(*) } }"
        )
        run("as", "--64", "entry.s", "-o", "entry.o")
        run("ld", "-T", "layout.ld", "-o", "fragment", "entry.o", *objs)
        run("objcopy", "-O", "binary", "fragment", "raw")
        blob = (P(d) / "raw").read_bytes()
        assert int(
            next(
                line.split()[0]
                for line in run("nm", "fragment").decode().splitlines()
                if line.endswith(" done")
            ),
            16,
        ) == len(blob)
        print(fn, len(blob), hashlib.sha256(blob).hexdigest())
        parts.append(
            "pub const "
            + fn.upper()
            + ": &[u8] = &["
            + ", ".join(map(str, blob))
            + "];"
        )
P("math.rt").write_text("\n".join(parts) + "\n")
