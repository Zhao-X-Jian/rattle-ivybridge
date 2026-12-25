# 在老电脑上用 Rattle

[English](README.md) · [**下载 Linux x86-64 离线包**](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/download/v0.1.0/rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz) · [SHA-256 校验文件](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/download/v0.1.0/rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz.sha256) · [发行说明](https://github.com/Zhao-X-Jian/rattle-ivybridge/releases/tag/v0.1.0)

**想试试 [Rattle](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)，不用先找一台高性能电脑把编译器编出来。** 这个包带有预编译的编译器和配套标准库。在没有 AVX2 的 Ivy Bridge 上，编译器和它生成的程序都能直接运行。不用 Bazel、Rust、QEMU，也不需要先生成 ELF 再转换。

实测 **Intel Core i3-3110M** 编译自带的 `hello` 用时 **166 毫秒**。这是标准库已就绪时，小程序预热后的编译耗时中位数，包含 Python 启动时间，不是重建编译器的耗时。[原始计时](evidence/hello.json)

## 第一次运行

需要 **Linux x86-64、AVX、SSE4.2、POPCNT** 和 Python 3。启动器会检查 Linux 暴露的 CPU 指令集。Windows 用户可在硬件符合条件的 WSL2 里试用，建议解压到 Linux 家目录。文件系统须允许执行程序和创建硬链接。不支持缺少 AVX 的处理器、ARM、原生 Windows 或 macOS。

把上方两个文件下载到一个空目录。**不要选 GitHub 自动生成的 Source code 压缩包**，里面没有编译器。下载后不需要联网、安装软件包或使用管理员权限。

```sh
sha256sum -c rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz.sha256 && tar -xzf rattle-ivybridge-v0.1.0-linux-x86_64.tar.gz
cd rattle-ivybridge-v0.1.0-linux-x86_64
./ivy tests/hello.rt -o hello && ./hello
```

看到 `hello` 就跑通了。编译时出现 `this build checks no proof` 是正常提示。**这是独立维护的代码生成版，不包含完整证明检查器。** 要验证源码契约，请用上游工具链。只编译和运行可信源码。

## 换成自己的代码

在解压后的目录中，把下面的代码保存为 `my-first.rt`：

```rust
#![dialect(Rust)]

fn main() {
    println!("Hello from Ivy Bridge!");
}
```

```sh
./ivy my-first.rt -o my-first && ./my-first
```

输出为 `Hello from Ivy Bridge!`。在别的目录也可以用 `ivy` 的绝对路径编译。每次请给输出选一个新文件名，启动器拒绝覆盖已有文件。源码和 SDK 路径不要含逗号。默认 `--mode dev`，也可选 `base` 或 `o3`；模式控制代码生成方式，不切换 CPU 目标。

## 兼容性和验证

[后端补丁](ivybridge.patch) 在[固定上游版本](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)上增加了 `--processor ivybridge`。它在指令编码之前处理可变移位、宽乘法、向量广播等操作，必要时回退到兼容的基础生成器。标量融合乘加用 musl 的软件实现保留单次舍入。**日常请用 `./ivy`**，直接调用 `bin/rattle` 时默认目标仍是 x86-64-v3，不要混用不同目标的标准库对象。

在解压后的可写目录中运行，保留 Python 断言：

```sh
python3 -B tests/release.py
python3 -B tests/release.py --rebuild
```

第一条检查包内清单、三种编译模式、整数与 SIMD 运算、融合乘加、改写源码和拒绝覆盖。第二条还会用本机 Git 在临时副本中应用补丁，离线生成 195 个 crate 的源码集合，自举编译器，并逐字节核对编译器和 42 个库文件。成功时输出 `SDK_OK`。普通使用无需 Git，也不用重建编译器。

仓库提供补丁、构建脚本、测试和实测数据。离线包另含 `bin/`、`lib/`、`notices/` 和自举所需的上游原始文件子集 `upstream/`，无需另行克隆上游。[源码清单](evidence/source.json) 记录了上游版本和 18 个补丁路径。测试不能保证任意外部对象、内联汇编或未来程序都兼容，新后端和生成的二进制也没有经过形式化证明。

[应用实测数据](evidence/benchmarks.json) 来自另一项历史负载，只公开计时，不随包提供该应用。i3-3110M 上，默认 dev 每批中位数 23.55 ms，o3 为 51.42 ms，旧转换方案为 42.93 ms。不同配置的对照不代表普遍提速。双机对照和测量方法见 [English README](README.md)。

[许可证](LICENSE) · [第三方声明](NOTICE) · [musl 许可](LICENSE-MUSL)
