import argparse
import shlex
import shutil
import tomllib
from pathlib import Path

from src.helper import TMP_DIR, run_task
from src.benchmarks import COMPILE_BENCH_ROOT, DEV_PROFILE
from src.config import HOST
from src.self_profile import TOOLCHAIN, cargo_build, find_profiles
from src.setup import RUST_STAGE1_RUSTC, build_rustc_stage1_profiling, update_modules

BENCHMARK = "cranelift-codegen-0.119.0"
CGUS = [1, 2, 16]
PROFILER_DIR = Path(__file__).resolve().parent / "profiler"
OUT_FILE = "chrome-profile-tpde.json"
PERF_FILE = "perf.data"
PERF_SCRIPT_FILE = "perf-tpde.txt"
FLAMEGRAPH_FILE = "flamegraph-tpde.svg"
FLAMECHART_FILE = "flamechart-tpde.svg"
BACKEND_FLAMEGRAPH_FILE = "flamegraph-backend.svg"
BACKEND_FLAMECHART_FILE = "flamechart-backend.svg"

# Keeps only the stacks below codegen_crate, which becomes their root
BACKEND_ONLY = (r"grep -E ';(rustc_codegen_ssa::base::)?codegen_crate(::)?<' "
                r"| sed -E 's/^.*;((rustc_codegen_ssa::base::)?codegen_crate(::)?<)/\1/'")
# Folds the perf script samples into one line per sample, keeping their order (inferno-collapse-perf merges and sorts them)
FOLD_SAMPLES = (r'''NF==0{if(s!="")print s" "w; s=""; next} /^[^ \t]/{w=$(NF-1); s=""; next} '''
                r'''{sub(/^[ \t]*[0-9a-f]+ /,""); sub(/\+0x[0-9a-f]+ \(.*$/,""); sub(/ \(.*$/,""); gsub(/;/,":"); '''
                r'''s=(s==""?$0:$0";"s)} END{if(s!="")print s" "w}''')
# The compile thread of the benchmark crate is the thread with the most samples in codegen_crate
CODEGEN_THREAD = (r'''/^[^ \t]/{t=$(NF-3); next} /^[ \t]+[0-9a-f]+ (rustc_codegen_ssa::base::)?codegen_crate(::)?</{n[t]++} '''
                  r'''END{for(t in n)print n[t], t}''')

def package_name(benchmark):
    manifest = tomllib.loads((COMPILE_BENCH_ROOT / benchmark / "Cargo.toml").read_text())
    return manifest["package"]["name"]


def profile(benchmark, backend, cgu):
    bench_dir = COMPILE_BENCH_ROOT / benchmark

    prof_dir = Path(TMP_DIR) / benchmark / backend
    shutil.rmtree(prof_dir, ignore_errors=True)
    target_dir = prof_dir / "target"

    out_dir = PROFILER_DIR / benchmark / backend / f"cgu-{cgu}"
    out_dir.mkdir(parents=True, exist_ok=True)
    perf_file = out_dir / PERF_FILE
    perf_script_file = out_dir / PERF_SCRIPT_FILE

    env = ["env", f"RUSTC={RUST_STAGE1_RUSTC}", f"RUSTFLAGS=-Znext-solver=coherence -Zcodegen-backend={backend}",
           "CARGO_INCREMENTAL=0"]
    profile_settings = {**dict(setting.split("=", 1) for setting in DEV_PROFILE), "codegen-units": str(cgu)}
    cargo = lambda *rustc_args: [*env, *cargo_build(benchmark, target_dir, profile_settings, rustc_args)]
    clean = [*env, "cargo", TOOLCHAIN, "clean", "--target", HOST, "--target-dir", str(target_dir),
             "-p", package_name(benchmark)]

    # Build everything to only measure final crate
    run_task(f"Build {benchmark} with {backend} ({cgu} CGUs) and its dependencies", cargo(), cwd=bench_dir)

    run_task(f"Clean {benchmark}", clean, cwd=bench_dir)
    run_task(f"Perf profile {benchmark} with {backend} ({cgu} CGUs)",
             ["perf", "record", "--call-graph", "fp", "-o", perf_file, "--", *cargo()], cwd=bench_dir)
    threads = run_task("Find the compile thread",
                       ["sh", "-c", f"perf script -i '{perf_file}' 2>/dev/null | rustfilt "
                                    f"| awk {shlex.quote(CODEGEN_THREAD)} | sort -rn | head -1"])
    tid = threads.split()[-1]
    run_task("Export the samples of the compile thread",
             ["sh", "-c", f"perf script -i '{perf_file}' --tid {tid} | rustfilt > '{perf_script_file}'"])
    run_task("Create flamegraph",
             ["sh", "-c",
              f"inferno-collapse-perf '{perf_script_file}' | grep -E '^rustc;(__GI___)?clone3;start_thread;' "
              f"| inferno-flamegraph > '{out_dir / FLAMEGRAPH_FILE}'"])
    # The flame chart draws the lines in reverse order
    run_task("Create flame chart",
             ["sh", "-c",
              f"awk {shlex.quote(FOLD_SAMPLES)} '{perf_script_file}' | grep -E '^(__GI___)?clone3;start_thread;' "
              f"| tac | inferno-flamegraph --flamechart > '{out_dir / FLAMECHART_FILE}'"])
    run_task("Create backend flamegraph",
             ["sh", "-c", f"inferno-collapse-perf '{perf_script_file}' | {BACKEND_ONLY} "
                          f"| inferno-flamegraph > '{out_dir / BACKEND_FLAMEGRAPH_FILE}'"])
    run_task("Create backend flame chart",
             ["sh", "-c", f"awk {shlex.quote(FOLD_SAMPLES)} '{perf_script_file}' | {BACKEND_ONLY} | tac "
                          f"| inferno-flamegraph --flamechart > '{out_dir / BACKEND_FLAMECHART_FILE}'"])

    run_task(f"Clean {benchmark}", clean, cwd=bench_dir)
    run_task(f"Self profile {benchmark} with {backend} ({cgu} CGUs)", cargo(f"-Zself-profile={prof_dir}"), cwd=bench_dir)

    self_profile, = find_profiles(prof_dir)
    # crox always writes chrome_profiler.json into its cwd
    run_task("Convert the profile to a chrome trace", ["crox", "--collapse-threads", self_profile], cwd=prof_dir)
    shutil.move(prof_dir / "chrome_profiler.json", out_dir / OUT_FILE)

def main():
    # update_modules()
    # build_rustc_stage1_profiling()
    run_task("Install crox", ["cargo", "install", "--git", "https://github.com/rust-lang/measureme", "crox"])
    run_task("Install inferno and rustfilt", ["cargo", "install", "inferno", "rustfilt"])

    for cgu in CGUS:
        profile(BENCHMARK, "tpde", cgu)

    # The raw profile is large, only the chrome trace is kept
    shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("params", nargs="*", metavar="benchmark backend",
                        help=f"The profiled benchmark and backend")
    args = parser.parse_args()

    if len(args.params) == 0:
        main()
    elif len(args.params) == 2:
        benchmark, backend = args.params
        profile(benchmark, backend, 16)
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    else:
        parser.error("Specify both arguments or none")

