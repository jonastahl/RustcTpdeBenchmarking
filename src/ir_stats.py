import json
import subprocess

from src.benchmarks import COMPILE_BENCH_ROOT
from src.config import TOOLCHAIN
from src.helper import run_task
from src.self_profile import BACKENDS

BENCHMARKS = [
    "bitmaps-3.2.1", "deeply-nested-multi", "derive-stress", "enum-stress", "html5ever-0.31.0",
    "hyper-1.6.0", "issue-46449", "issue-88862", "libc-0.2.172", "many-assoc-items", "regex-automata-0.4.8",
    "regression-31157", "serde-1.0.219", "syn-2.0.101", "tokio-1.53.1", "ucd",
    "unicode-normalization-0.1.24",

    # selected ones
    "cranelift-codegen-0.119.0", "coercions", "ctfe-stress-5", "include-blob", "large-workspace", "ripgrep-14.1.1",
    "tt-muncher"
]
IR_DATA = "ir_data.jsonl"


def collect_ir_infos():
    backend_config = BACKENDS["Zunder inline,promote"]
    rustflags = backend_config['flag']

    for benchmark in BENCHMARKS:
        folder = COMPILE_BENCH_ROOT / benchmark
        ir_data = folder / IR_DATA
        ir_data.unlink(missing_ok=True)

        name = json.loads(run_task("Find benchmark name",
                                   ["cargo", TOOLCHAIN, "metadata", "--no-deps", "--format-version", "1"],
                                   cwd=folder))["packages"][0]["name"]

        run_task("Full build for IR stats",
                 [
                     "env", f"RUSTFLAGS={rustflags}",
                     "cargo", TOOLCHAIN, "build",
                 ],
                 cwd=folder)
        run_task("Clean up main crate for IR stats",
                 [
                     "env", f"RUSTFLAGS={rustflags}",
                     "cargo", TOOLCHAIN, "clean", "-p", name
                 ],
                 cwd=folder)
        run_task("Collect IR stats",
                 [
                     "env", f"RUSTFLAGS={rustflags}",
                     "env", f"TPDE_IR_STATS={ir_data.absolute()}",
                     "cargo", TOOLCHAIN, "build",
                 ],
                 cwd=folder)

def evaluate_ir_infos():
    for benchmark in BENCHMARKS:
        print(benchmark)
        folder = COMPILE_BENCH_ROOT / benchmark
        ir_data = folder / IR_DATA
        if ir_data.exists():
            with open(ir_data, "r", encoding="utf-8") as file:
                before = {}
                after = {}
                for line in file:
                    clean_line = line.rstrip("\n")
                    data = json.loads(clean_line)
                    stats = data["stats"]
                    if data["phase"] == "before":
                        merge(before, stats)
                    else:
                        merge(after, stats)
                print(before)
                (b_len, b_unused, b_cap) = summarize(before)
                print(after)
                (a_len, a_unused, a_cap) = summarize(after)

                print(f"len: +{a_len-b_len}, unused: +{a_unused-b_unused}, cap: +{a_cap-b_cap}")
                if b_len > 0:
                    print(f"len: +{(a_len/b_len-1)*100:.1f}%")
                if b_unused > 0:
                    print(f"unused: +{(a_unused/b_unused-1)*100:.1f}%")
                if b_cap > 0:
                    print(f"cap: +{(a_cap/b_cap-1)*100:.1f}%")
                print(f"usage before: {((b_len - b_unused) / b_cap) * 100:.1f}%")
                print(f"usage after: {((a_len - a_unused) / a_cap) * 100:.1f}%")


def merge(a, b):
    for name, el in b.items():
        if isinstance(el, int):
            if name == "elem":
                a["elem"] = max(a["elem"], el)
            elif name in a:
                a[name] = a[name] + el
            else:
                a[name] = el
        elif isinstance(el, dict):
            if name in a:
                merge(a[name], el)
            else:
                a[name] = el
        else:
            print(f"Unknown type: {el}")


def summarize(a):
    len = 0
    unused = 0
    cap = 0
    for name, el in a.items():
        if isinstance(el, dict):
            size = el["elem"]
            len += el["len"] * size
            cap += el["cap"] * size
            unused += el["unused"] * size
    print(f"len: {len}, unused: {unused}, cap: {cap}")
    return (len, unused, cap)