import csv
import io

from src.config import BASELINE, EX_COMPILE_TESTS, EX_RUNTIME_TESTS
from src.benchmarks import is_excluded
from src.fallbacks import compiletime_fallbacks, runtime_fallbacks
from src.helper import print_table, run_task
from src.runs import CompileTimeConfig, RunTimeConfig


def compiletime_results(db, config: CompileTimeConfig, backends):
    """Prints and returns the requested results in {backend: {benchmark: samples}}"""

    output = run_task("Reading the compiletime results",
                      [
                          "sqlite3", "-header", "-csv", db,
                          f"""
                     SELECT a.name as compiler, s.crate as benchmark, s.profile, p.value as seconds
                        FROM artifact a
                        JOIN pstat p ON a.id = p.aid
                        JOIN pstat_series s ON p.series = s.id
                        WHERE s.metric = 'wall-time' AND s.profile = 'debug';
                     """
                      ],
                      cwd="deps/rustc-perf")
    results = parse_results(output)

    results = filter_results(results, backends, EX_COMPILE_TESTS)

    print_table(results, config.name(), BASELINE, marked=compiletime_fallbacks(config))
    return results

def runtime_results(db, config: RunTimeConfig, backends):
    """Prints and returns the requested results in {backend: {benchmark: samples}}"""

    output = run_task("Reading the runtime results",
             [
                 "sqlite3", "-header", "-csv", db,
                 """
                 SELECT a.name AS compiler, s.benchmark AS benchmark, p.value / 1e9 AS seconds
                    FROM artifact a
                    JOIN runtime_pstat p ON a.id = p.aid
                    JOIN runtime_pstat_series s ON p.series = s.id
                    WHERE s.metric = 'wall-time';
                 """
             ],
             cwd="deps/rustc-perf")
    results = parse_results(output)

    results = filter_results(results, backends, EX_RUNTIME_TESTS)

    print_table(results, config.name(), BASELINE, marked=runtime_fallbacks(config))
    return results

def parse_results(output) -> dict[str, dict[str, list[float]]]:
    samples = {}
    for row in csv.DictReader(io.StringIO(output)):
        samples.setdefault(row["compiler"], {}).setdefault(row["benchmark"], []).append(float(row["seconds"]))
    return samples

def filter_results(results, backends: list[str], excluded: list[str]):
    return {
        name: {
            benchmark: results[name][benchmark]
            for benchmark in results[name].keys() if not is_excluded(benchmark, excluded)
        }
        for name in backends if name in results
    }
