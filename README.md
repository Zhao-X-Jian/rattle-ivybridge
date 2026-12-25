# Rattle for Ivy Bridge

[简体中文](README.zh-CN.md) · [**Download the Linux x86-64 SDK**](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/download/v0.1.0/rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz) · [SHA-256](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/download/v0.1.0/rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz.sha256) · [Release notes](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/tag/v0.1.0)

**Try [Rattle](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) on an older laptop without building the compiler first.** The download includes the compiler and a matching standard library. Both the compiler and the programs it emits run natively on Ivy Bridge. You don't need AVX2, a build server, Bazel, Rust, QEMU or an ELF converter.

On an **Intel Core i3-3110M**, compiling the bundled `hello` took **166 ms** (warm median, including the Python launcher). That's a small program with prebuilt libraries, not a compiler rebuild. [Measurements](evidence/hello.json)

## First run

Use **x86-64 Linux** with **AVX, SSE4.2 and POPCNT** enabled, Python 3 and a filesystem that allows executables and hard links. The launcher checks the CPU flags exposed by Linux. Windows users can try a Linux distribution in WSL2 on compatible hardware; unpack in the Linux home directory. This is **not** a build for pre-AVX processors, ARM or native Windows/macOS.

Download the two files above into an empty directory. Choose the SDK, **not** GitHub's automatic “Source code” archives. No installation, root access or network is needed after download.

```sh
sha256sum -c rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz.sha256 && tar -xzf rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz
cd rattle-ivybridge-v0.1.0-linux-x86_64
./ivy tests/hello.rt -o hello && ./hello
```

The output is `hello`. The message `this build checks no proof` is expected. **This is an independent code-generation port, not the full proof checker.** Use the upstream toolchain for verification. Only compile and run trusted code.

## Write your own program

Save the following as `my-first.rt` in the extracted directory:

```rust
#![dialect(Rust)]

fn main() {
    println!("Hello from Ivy Bridge!");
}
```

```sh
./ivy my-first.rt -o my-first && ./my-first
```

You'll see `Hello from Ivy Bridge!`. You can also use the absolute path to `ivy` from another directory. Choose a new output name each time; the launcher refuses overwrites. Avoid commas in the source and SDK paths. `--mode dev` is the default; `base` and `o3` select other code generators, not other CPUs.

## What changed

The [patch](ivybridge.patch) adds `--processor ivybridge` to the pinned [upstream revision](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56). It lowers operations such as variable shifts, wide multiplies and vector broadcasts before final instruction encoding. Some operations fall back to the baseline generator. Scalar fused multiply-add uses software fragments from musl to keep single rounding. **Use `./ivy`**: the raw driver still defaults to x86-64-v3. Do not mix target-specific library objects.

This is a tested target, not a guarantee that every instruction sequence, external object or inline assembly will work. The new backend and its executables are not formally verified.

## Verify or rebuild offline

From the extracted SDK, in a writable directory with Python assertions enabled:

```sh
python3 -B tests/release.py
python3 -B tests/release.py --rebuild
```

The first command checks the manifest, compiles and executes tests in three modes, compares integer, SIMD and fused arithmetic against a Python reference, and tests new source and overwrite protection. The second repeats those checks and also uses Git **locally** to apply the patch to a temporary copy of the included upstream inputs. It regenerates the 195-crate source set, bootstraps the compiler, and compares the executable and 42 library files byte for byte. Look for `SDK_OK`. Git and the rebuild are optional for ordinary use.

The repository holds the patch, build helpers, tests and measurements. The SDK additionally carries `bin/`, `lib/`, `notices/`, and a minimal, unmodified `upstream/` snapshot with links materialized. It does not need a separate upstream checkout. [Source hashes](evidence/source.json) identify the upstream tree and all 18 patched paths. `scripts/prepare.py` selects the build-only CLI; `generated/listings.txt` contains the pinned ABI table input. [License](LICENSE) · [Third-party credits](NOTICE) · [musl](LICENSE-MUSL)

<details>
<summary>How the timings were measured</summary>

[`hello`](evidence/hello.json): one warm-up, then seven separate invocations of `./ivy` with a fresh output file. Median wall time including startup, excluding the time to run `hello`. Each binary was run and checked. `maxrss_kib` is Linux `RUSAGE_CHILDREN.ru_maxrss` for each isolated invocation, not total machine memory or a RAM requirement.

[Application timings](evidence/benchmarks.json) are historical measurements from a separate workload, not included in the SDK. Each engine time is the median of 12 samples, each normalized to one batch after 20 consecutive batches. `ram_s` includes the surrounding Python, database and export work on a RAM filesystem. The old converter is a separate, earlier configuration; these are not isolated speedups from one compiler change.

| CPU / host | Ivy dev | Ivy o3 | Prior ELF conversion | Upstream v3 O3 |
|---|---:|---:|---:|---:|
| i3-3110M / Linux | 23.55 ms | 51.42 ms | 42.93 ms | — |
| i5-7500T / WSL2 | 12.32 ms | 27.38 ms | 24.41 ms | 9.10 ms |

On this workload `dev` beat `o3` on both CPUs. If you can run upstream v3 and want its full commands, use upstream.

</details>
