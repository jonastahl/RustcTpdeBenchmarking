import json
import os
import shutil
from pathlib import Path

from src.config import NIGHTLY, HOST, LLVM_VERSION
from src.benchmarks import COMPILE_BENCH_ROOT, RT_PREFIX, RUNTIME_BENCH_ROOT, runtime_benchmark_groups
from src.helper import run_task, GREEN, RESET

RUST_DIR = Path("deps/rust").absolute()
RUST_BUILD_DIR = RUST_DIR / "build-release"
RUST_INSTALL_DIR = RUST_DIR / "rustc-tpde-release"
RUST_STAGE1_RUSTC = RUST_DIR / "build" / HOST / "stage1" / "bin" / "rustc"

def update_modules():
    """We update our own modules always to the newest state, others stay to their fixed commits.
    Additionally, we also initialize everything recursively if needed"""

    OWN_MODULES = ["deps/rust", "deps/RustcTpde"]
    OTHER_MODULES = ["deps/rustc-perf", "deps/wasmtime", "deps/sightglass", "deps/turso", "deps/rustfish"]

    run_task("Loading own submodules",
             ["git", "submodule", "update", "--init", "--remote", "--", *OWN_MODULES])

    for dep in OWN_MODULES:
        run_task(f"Loading submodules of {dep}", ["git", "submodule", "update", "--init", "--recursive"], cwd=dep)

    run_task("Initializing other submodules",
             ["git", "submodule", "update", "--init", "--", *OTHER_MODULES])

def build_tpde():
    # Installing cxxbridge for cmake
    run_task("Install cxxbridge-cmd for cmake",
             ["cargo", "install", "cxxbridge-cmd"],
             "deps/RustcTpde")

    # Building backend
    run_task("Building tpde backend",
             ["cargo", "build", "--release"],
             "deps/RustcTpde")

    # Build backend without caching
    run_task("Building tpde backend no-cache",
             ["cargo", "build", "--release", "--features", "no-cache", "--target-dir", "target-no-cache"],
             "deps/RustcTpde")

LLVM_MAJOR = LLVM_VERSION.split(".")[0]
LLVM_DIR = Path("llvm").absolute()
LLVM_TOOLS = ["clang", "clang++", f"clang-{LLVM_MAJOR}", "lld", "ld.lld", "llvm-bolt", "merge-fdata", "llvm-profdata"]
def download_llvm():
    """We download it manually as we have conflicts if not the exact version is being used"""
    if (LLVM_DIR / "bin" / "clang").exists():
        return

    name = f"LLVM-{LLVM_VERSION}-Linux-X64.tar.xz"
    tarball = LLVM_DIR / name
    shutil.rmtree(LLVM_DIR, ignore_errors=True)
    os.makedirs(LLVM_DIR)

    run_task(f"Downloading LLVM {LLVM_VERSION} (~2 GB)",
             ["curl", "-fsSL", "-o", str(tarball),
              f"https://github.com/llvm/llvm-project/releases/download/llvmorg-{LLVM_VERSION}/{name}"])
    run_task(f"Unpacking LLVM {LLVM_VERSION}",
             ["tar", "-xJf", str(tarball), "-C", str(LLVM_DIR), "--strip-components=1", "--wildcards",
              *[f"*/bin/{tool}" for tool in LLVM_TOOLS],
              "*/lib/libbolt_rt_*.a", f"*/lib/clang/{str(LLVM_MAJOR)}/*"])
    # set downloaded lld
    for driver in ["clang", "clang++"]:
        with open(LLVM_DIR / "bin" / f"{driver}.cfg", "w") as config:
            config.write("-fuse-ld=lld\n")
    os.remove(tarball)

def build_rustc_stage1_profiling():
    """Builds the stage one compiler of rustc with activated profiling settings"""
    run_task("Building stage 1 rustc",
             ["./x", "build", "--stage", "1", "library", "--set", "rust.lto=off", "--set", "rust.codegen-units=16",
              "--set", "rust.frame-pointers=true", "--set", "rust.debuginfo-level-rustc=line-tables-only"],
             cwd=RUST_DIR)

def build_rustc(rebuild):
    """Builds the full rustc with optimizations, expensive!!!"""
    if (RUST_INSTALL_DIR / "bin" / "rustc").exists() and not rebuild:
        print("[-] Custom rustc is already installed, skipping its build (pass --rebuild to rebuild it)")
        return

    # Preparation
    run_task("Building opt-dist",
             ["./x", "build", "tools/opt-dist"],
             cwd=RUST_DIR)
    download_llvm()
    clang = LLVM_DIR / "bin" / "clang"

    run_task("Building integrated llvm tpde (PGO + BOLT)",
             [
                 str((RUST_BUILD_DIR / HOST / "stage1-tools-bin" / "opt-dist")), "local",
                 "--target-triple", HOST,
                 "--checkout-dir", str(RUST_DIR),
                 "--llvm-dir", str(LLVM_DIR),
                 "--build-llvm", "false",
                 "--use-bolt",
                 "--", "./x", "install",
             ],
             cwd=RUST_DIR,
             extra_env={
                 "CC": str(clang),
                 "CXX": str(clang) + "++",
             })

    run_task("Register built rustc toolchain",
             ["rustup", "toolchain", "link", "tpde-release", str(RUST_INSTALL_DIR)])

def build_llvm_tpde():
    """We don't want to build the whole compiler as it takes forever to do all the optimizations,
    and we might still not reach the final performance. Still expensive as it builds llvm"""
    run_task("Building llvm-tpde",
             ["./x", "--config", "bootstrap.tpde.toml", "build", "tpde"],
             cwd=RUST_DIR)

    # Copy in right place
    plugin = RUST_DIR / "build-tpde" / HOST / "tpde/build/tpde-llvm/tpde-plugin.so"
    destination = Path(f"~/.rustup/toolchains/{NIGHTLY}-{HOST}/lib/rustlib/{HOST}/lib").expanduser()
    destination.expanduser().mkdir(parents=True, exist_ok=True)
    run_task("Copy llvm-tpde",
             ["cp", str(plugin), str(destination)], cwd=RUST_DIR)
    # should now be ready to use with NIGHTLY and -Zllvm-tpde


def prepare_rustc_perf():
    run_task("Building rustc-perf",
             ["cargo", "build", "--release", "-p", "collector"],
             "deps/rustc-perf")

    # Now we copy all runtime benchmarks into the compiletime folder to be able to benchmark them

    benchlib = RUNTIME_BENCH_ROOT.parent / "benchlib"
    data = RUNTIME_BENCH_ROOT / "data"

    groups = runtime_benchmark_groups()

    # Copies of groups that no longer exist or are excluded now
    for stale in COMPILE_BENCH_ROOT.glob(f"{RT_PREFIX}*"):
        if stale.name.removeprefix(RT_PREFIX) not in groups:
            shutil.rmtree(stale)

    for group in groups:
        target = COMPILE_BENCH_ROOT / f"{RT_PREFIX}{group}"
        shutil.copytree(RUNTIME_BENCH_ROOT / group, target, ignore=shutil.ignore_patterns("target"), dirs_exist_ok=True)

        manifest = target / "Cargo.toml"
        manifest.write_text(manifest.read_text().replace('"../../benchlib"', json.dumps(str(benchlib))))
        for source in (target / "src").rglob("*.rs"):
            text = source.read_text()
            if '"../../data/' in text:
                source.write_text(text.replace('"../../data/', json.dumps(f"{data}/")[:-1]))

        # Expected of compile tests
        (target / "perf-config.json").write_text(json.dumps({"category": "primary", "artifact": "binary"}, indent=4))
    print(f"[{GREEN}✔{RESET}] Copied {len(groups)} runtime benchmark groups to the compile-time benchmarks ({RT_PREFIX}*)")

def prepare_measureme():
    """Install measureme for results of self perf: summarize and flamegraph"""
    run_task("Install self-perf measureme",
             ["cargo", "install", "--git", "https://github.com/rust-lang/measureme", "summarize", "flamegraph"])

def prepare_other_backends():
    # Install the pinned nightly toolchain with cranelift and gcc components
    run_task("Install nightly toolchain with gcc and cranelift",
             [
                 "rustup", "toolchain", "install", NIGHTLY,
                 "--component", "rustc-codegen-cranelift",
                 "--component", "rustc-codegen-gcc",
             ])

    # Add gcc component
    run_task("Add gcc component for libgccjit",
             [
                 "rustup", "component", "add", "gcc-x86_64-unknown-linux-gnu-preview",
                 "--toolchain", NIGHTLY,
             ])

def run_setup(rebuild=False):
    update_modules()
    build_tpde()

    # Expensive!!
    # build_rustc(rebuild)
    build_rustc_stage1_profiling()
    build_llvm_tpde()

    prepare_rustc_perf()
    prepare_measureme()

    prepare_other_backends()
