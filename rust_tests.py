import re
import subprocess
from pathlib import Path

RUST = Path("deps/rust").resolve()
BACKEND = Path("deps/RustcTpde/target/debug/librustc_codegen_tpde.so").resolve()
NIGHTLY = "nightly-2026-11-20"

SKIP_DIRS = ("debuginfo/", "backtrace/", "lto/", "c-variadic/", "explicit-tail-calls/", "sanitizer/", "eii/",
             "limits/", "target-feature/", "print-request/", "instrument-coverage/", "codegen/equal-pointers-unequal/",
             "codegen/virtual-function-elimination/", "llvm", "debug", "backtrace",
             "StackColoring-not-blowup-stack-issue-40883", "huge-stacks", "init-large-type") # wants us to reuse stack slots, we dont do that
# Header lines (//@ ...) that need debuginfo, LTO, sanitizers or other LLVM features, or test an LLVM bug
SKIP_HEADER = re.compile(r"^\s*//@.*([\s:]-g\b|debuginfo=(1|2|full|limited|line)|lto|llvm|passes|remark|sanitizer|"
                         r"target-feature|stack-protector|probe|known-bug)", re.MULTILINE)
# Features TPDE doesn't support
SKIP_SOURCE = ("asm!", "c_variadic", "explicit_tail_calls", "repr(simd)", "link_llvm_intrinsics", "#[linkage",
               "f16", r"\.\.\.\s*\)")


def skip(test):
    path = RUST / test.partition("#")[0]
    source = path.read_text(errors="replace")
    stderr = path.with_suffix(".stderr")
    return (str(path.relative_to(RUST / "tests/ui")).startswith(SKIP_DIRS)
            or SKIP_HEADER.search(source)
            or any(s in source for s in SKIP_SOURCE)
            or (stderr.exists() and "LLVM" in stderr.read_text(errors="replace")))


def which(tool):
    return subprocess.check_output(["rustup", f"+{NIGHTLY}", "which", tool], text=True).strip()


def failed_tests(*rustc_args):
    out = subprocess.run(["./x", "test", "tests/ui", "--stage", "0", "--force-rerun",
                          "--set", "build.compiletest-allow-stage0=true",
                          "--set", f"build.rustc={which('rustc')}", "--set", f"build.cargo={which('cargo')}",
                          *[f"--compiletest-rustc-args={a}" for a in ["-Zthreads=1", *rustc_args]]],
                         cwd=RUST, capture_output=True, text=True)
    return set(re.findall(r"^\s+\[ui\] (\S+)$", out.stdout + out.stderr, re.MULTILINE))


def target(test):
    path, _, rev = test.partition("#")
    found = None
    for line in (RUST / path).read_text(errors="replace").splitlines():
        m = re.match(r"\s*//@\s*(?:\[([^\]]+)\])?\s*compile-flags:.*--target[= ](\S+)", line)
        if m and (not m[1] or rev in m[1].split(",")):
            found = m[2]
    return found


subprocess.run(["cargo", "build"], cwd="deps/RustcTpde", check=True)
llvm = failed_tests()
tpde = failed_tests(f"-Zcodegen-backend={BACKEND}")
count = 0
skipped = 0
for test in sorted(tpde - llvm):
    if not skip(test) and ((t := target(test)) is None or t.startswith("x86_64")):
        print(test)
        count += 1
    else:
        skipped += 1

print(f"Failed tests: {count}, skipped: {skipped}, llvm-failed: {len(llvm)}")
