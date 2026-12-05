import statistics
from pathlib import Path

from src.config import LLVM_PASS_SECTIONS, HOST, TOOLCHAIN
from src.helper import run_task
from src.plots.data import relative_to_one_baseline
from src.plots.heatmap import generate_heatmap
from src.plots.helpers import save_result
from src.runs import RunTime

BACKENDS = ("LLVM", *LLVM_PASS_SECTIONS, "LLVM O1")

def get_runs():
    return [
        RunTime(BACKENDS)
    ]


def evaluate(results):
    runs = list(get_runs())
    generate_heatmap("llvm_pass_sections_heatmap", map(relative_to_one_baseline, results), runs)

    results = results[0]
    for variant in BACKENDS[1:]:
        ratios = [statistics.median(samples) / statistics.median(results["LLVM"][benchmark])
                  for benchmark, samples in results[variant].items() if benchmark in results["LLVM"]]
        change = (statistics.geometric_mean(ratios) - 1) * 100
        save_result(f"pass_sections_rt_{variant.replace(' ', '_')}",
                    f"{change:+.1f}".replace("-", "$-$") + r"\,\%")

PIPELINE_LEVEL = "O1"


def format_pipeline(pipeline):
    """One pass per line, nested passes indented."""
    lines, current, nesting, params = [], "", 0, 0

    def flush():
        nonlocal current
        if current:
            lines.append("  " * nesting + current)
        current = ""

    for char in pipeline:
        # Parameters like simplifycfg<...> are part of their pass
        if char == "<":
            params += 1
        elif char == ">":
            params -= 1
        if params == 0 and char == "(":
            current += char
            flush()
            nesting += 1
        elif params == 0 and char == ",":
            flush()
        elif params == 0 and char == ")":
            flush()
            nesting -= 1
            current = char
        else:
            current += char
    flush()
    return "\n".join(lines)


def print_pipeline():
    """Prints the passes of the PIPELINE_LEVEL pipeline and writes them to results/."""
    sysroot = run_task("Finding the sysroot", ["rustc", TOOLCHAIN, "--print", "sysroot"])
    opt = Path(sysroot) / "lib/rustlib" / HOST / "bin/opt"
    if not opt.exists():
        raise SystemExit(f"opt not found: {opt}\nInstall it with: rustup component add llvm-tools {TOOLCHAIN}")
    pipeline = run_task(f"Printing the {PIPELINE_LEVEL} pipeline",
                        [str(opt), f"-passes=default<{PIPELINE_LEVEL}>", "-print-pipeline-passes", "-disable-output",
                         "/dev/null"])
    path = Path(__file__).resolve().parent.parent / "results" / f"{PIPELINE_LEVEL}_pipeline.txt"
    path.parent.mkdir(exist_ok=True)
    path.write_text(pipeline + "\n\n" + format_pipeline(pipeline) + "\n")
    print(format_pipeline(pipeline))
    print(f"\nWritten to {path}")


if __name__ == "__main__":
    print_pipeline()
