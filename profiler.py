"""Self-profiles the cranelift-codegen crate with the TPDE backend of the stage 1 rustc in deps/rust and converts the
profile to the chrome trace chrome-profile-tpde.json (open in https://ui.perfetto.dev). A separate compilation is recorded
with perf into perf.data (perf report -i perf.data). The samples of its compile thread are written to perf-tpde.txt (open in
https://www.speedscope.app or https://profiler.firefox.com) and drawn as the flamegraph flamegraph-tpde.svg and the flame
chart (time ordered) flamechart-tpde.svg, the part below codegen_crate also as flamegraph-backend.svg and
flamechart-backend.svg. Both compile without incremental compilation."""
import shlex
import shutil
from pathlib import Path

from src.helper import TMP_DIR, run_task
from src.benchmarks import COMPILE_BENCH_ROOT
from src.config import HOST
from src.self_profile import TOOLCHAIN, find_profiles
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


def main():
    update_modules()
    build_rustc_stage1_profiling()
    run_task("Install crox", ["cargo", "install", "--git", "https://github.com/rust-lang/measureme", "crox"])
    run_task("Install inferno and rustfilt", ["cargo", "install", "inferno", "rustfilt"])

    cargo = ["env", f"RUSTC={RUST_STAGE1_RUSTC}", "RUSTFLAGS=-Znext-solver=coherence -Zcodegen-backend=tpde",
             "CARGO_INCREMENTAL=0", "cargo", TOOLCHAIN, "rustc", "--target", HOST]
    for cgu in CGUS:
        prof_dir = Path(TMP_DIR) / BENCHMARK
        shutil.rmtree(prof_dir, ignore_errors=True)
        out_dir = PROFILER_DIR / f"cgu-{cgu}"
        out_dir.mkdir(parents=True, exist_ok=True)
        perf_file = out_dir / PERF_FILE
        perf_script_file = out_dir / PERF_SCRIPT_FILE
        cgu_args = [f"-Ccodegen-units={cgu}"]
        run_task(f"Perf profile {BENCHMARK} with TPDE ({cgu} CGUs)",
                 ["perf", "record", "--call-graph", "fp", "-o", perf_file, "--",
                  *cargo, "--target-dir", prof_dir / "target-perf", "--", *cgu_args],
                 cwd=COMPILE_BENCH_ROOT / BENCHMARK)
        threads = run_task("Find the compile thread",
                           ["sh", "-c", f"perf script -i '{perf_file}' 2>/dev/null | rustfilt "
                                        f"| awk {shlex.quote(CODEGEN_THREAD)} | sort -rn | head -1"])
        tid = threads.split()[-1]
        run_task("Export the samples of the compile thread",
                 ["sh", "-c", f"perf script -i '{perf_file}' --tid {tid} | rustfilt > '{perf_script_file}'"])
        run_task("Create flamegraph",
                 ["sh", "-c", f"inferno-collapse-perf '{perf_script_file}' | grep -E '^rustc;(__GI___)?clone3;start_thread;' "
                              f"| inferno-flamegraph > '{out_dir / FLAMEGRAPH_FILE}'"])
        # The flame chart draws the lines in reverse order
        run_task("Create flame chart",
                 ["sh", "-c", f"awk {shlex.quote(FOLD_SAMPLES)} '{perf_script_file}' | grep -E '^(__GI___)?clone3;start_thread;' "
                              f"| tac | inferno-flamegraph --flamechart > '{out_dir / FLAMECHART_FILE}'"])
        run_task("Create backend flamegraph",
                 ["sh", "-c", f"inferno-collapse-perf '{perf_script_file}' | {BACKEND_ONLY} "
                              f"| inferno-flamegraph > '{out_dir / BACKEND_FLAMEGRAPH_FILE}'"])
        run_task("Create backend flame chart",
                 ["sh", "-c", f"awk {shlex.quote(FOLD_SAMPLES)} '{perf_script_file}' | {BACKEND_ONLY} | tac "
                              f"| inferno-flamegraph --flamechart > '{out_dir / BACKEND_FLAMECHART_FILE}'"])
        run_task(f"Self profile {BENCHMARK} with TPDE ({cgu} CGUs)",
                 [*cargo, "--target-dir", prof_dir / "target", "--", *cgu_args, f"-Zself-profile={prof_dir}"],
                 cwd=COMPILE_BENCH_ROOT / BENCHMARK)

        profile, = find_profiles(prof_dir)
        # crox always writes chrome_profiler.json into its cwd
        run_task("Convert the profile to a chrome trace", ["crox", "--collapse-threads", profile], cwd=prof_dir)
        shutil.move(prof_dir / "chrome_profiler.json", out_dir / OUT_FILE)

    # The raw profile is large, only the chrome trace is kept
    shutil.rmtree(TMP_DIR, ignore_errors=True)


if __name__ == '__main__':
    main()
