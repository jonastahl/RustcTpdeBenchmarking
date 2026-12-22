from pathlib import Path

NIGHTLY = "nightly-2026-11-20"
LLVM_VERSION = "23.1.5"
HOST = "x86_64-unknown-linux-gnu"

COMPILE_ITERATIONS = 5
RUNTIME_ITERATIONS = 5

CGU_DEFAULT = 16
CORES_DEFAULT = 8
THREADS_DEFAULT = 2

DEV_PROFILE = [
    "opt-level=0",
    "debug=0",
    "debug-assertions=true",
    "overflow-checks=true",
]

BASELINE = "LLVM"

LLVM_PASS_SECTIONS = {
    "MIR2": (None, ["-Zmir-opt-level=2"]),
    "IR-O1": ("default<O1>", []),
    "MIR2 IR-O1": ("default<O1>", ["-Zmir-opt-level=2"]),

    # SelectionDAG for instruction selection
    "SelectionDAG": (None, ["-Cllvm-args=-fast-isel=false"]),
    # Greedy register allocation
    "Greedy register": (None, ["-Cllvm-args=-optimize-regalloc", "-Cllvm-args=-regalloc=greedy"]),
    "DAG+Greedy": (None, ["-Cllvm-args=-fast-isel=false", "-Cllvm-args=-optimize-regalloc",
                               "-Cllvm-args=-regalloc=greedy"]),

    "MIR2 IR-O1 DAG+Greedy": ("default<O1>", ["-Zmir-opt-level=2", "-Cllvm-args=-fast-isel=false",
                                          "-Cllvm-args=-optimize-regalloc", "-Cllvm-args=-regalloc=greedy"]),
}

SIMPLIFYCFG_MIN = "simplifycfg<bonus-inst-threshold=0;no-forward-switch-cond;no-switch-range-to-icmp;no-switch-to-arithmetic;no-switch-to-lookup;keep-loops;no-hoist-common-insts;no-hoist-loads-stores-with-cond-faulting;no-sink-common-insts;no-speculate-blocks;no-simplify-cond-branch;no-speculate-unpredictables>"
SIMPLIFYCFG_O1 = "simplifycfg<bonus-inst-threshold=1;no-forward-switch-cond;switch-range-to-icmp;no-switch-to-arithmetic;no-switch-to-lookup;keep-loops;no-hoist-common-insts;no-hoist-loads-stores-with-cond-faulting;no-sink-common-insts;speculate-blocks;simplify-cond-branch;no-speculate-unpredictables>"

LLVM_PASS_OPTIMIZATIONS = {
    "inline": ("cgscc(inline)", []),

    "inl+mem2reg": ("cgscc(inline,function(mem2reg))", []),
    "inl+sroa": ("cgscc(inline,function(sroa<modify-cfg>))", []),
    "inl+memcpyopt": ("cgscc(inline,function(memcpyopt))", [], ),

    "inl+simplifycfg_min": (f"cgscc(inline,function({SIMPLIFYCFG_MIN}))", [],),

    "inl+m2r+simplifycfg_min": (f"cgscc(inline,function(mem2reg,{SIMPLIFYCFG_MIN}))", [],),
    "inl+sroa+simplifycfg_min": (f"cgscc(inline,function(sroa<modify-cfg>,{SIMPLIFYCFG_MIN}))", [],),
    "inl+sroa+instsimplify": ("cgscc(inline,function(sroa<modify-cfg>,instsimplify))", []),

    "inl+sroa+sccp+simplifycfg_min": (f"cgscc(inline,function(sroa<modify-cfg>,sccp,{SIMPLIFYCFG_MIN}))", [],),
    "inl+sroa+sccp+simplifycfg_o1": (f"cgscc(inline,function(sroa<modify-cfg>,sccp,{SIMPLIFYCFG_O1}))", []),
}

LLVM_PASS_BACKENDS = {
    **LLVM_PASS_OPTIMIZATIONS,
    **LLVM_PASS_SECTIONS,
}

FAST_CODEGEN = ["-Cllvm-args=-fast-isel=true",
                "-Cllvm-args=-optimize-regalloc=false", "-Cllvm-args=-regalloc=fast"]

BACKENDS = {
    "Cranelift": ("rustc_cranelift.sh", []),
    "LLVM": ("rustc_llvm.sh", []),
    "LLVM O1": ("rustc_llvm.sh", ["opt-level=1"]),
    "LLVM O2": ("rustc_llvm.sh", ["opt-level=2"]),
    "LLVM O3": ("rustc_llvm.sh", ["opt-level=3"]),
    "LLVM O1 noLTO": ("rustc_llvm.sh", ["opt-level=1", 'lto="off"']),
    "LLVM O2 noLTO": ("rustc_llvm.sh", ["opt-level=2", 'lto="off"']),
    "LLVM O3 noLTO": ("rustc_llvm.sh", ["opt-level=3", 'lto="off"']),
    "LLVM O1 fast-codegen": ("rustc_llvm.sh", ["opt-level=1"], FAST_CODEGEN),
    "LLVM O2 fast-codegen": ("rustc_llvm.sh", ["opt-level=2"], FAST_CODEGEN),
    "LLVM O3 fast-codegen": ("rustc_llvm.sh", ["opt-level=3"], FAST_CODEGEN),
    "TPDE LLVM": ("rustc_llvm_tpde.sh", []),
    "TPDE": ("rustc_tpde.sh", []),
    "TPDE no-cache": ("rustc_tpde_no_cache.sh", []),
    "TPDE inline": ("rustc_tpde_inline.sh", []),
    "TPDE inline,promote": ("rustc_tpde_inline_promote.sh", []),
    "TPDE MIR2": ("rustc_tpde.sh", ["opt-level=2"]),
    "TPDE inline MIR2": ("rustc_tpde_inline.sh", ["opt-level=2"]),
    "TPDE inline,promote MIR2": ("rustc_tpde_inline_promote.sh", ["opt-level=2"]),
    # Kept at opt-level 1 like their earlier results
    **{f"TPDE inline {cost}": (f"rustc_tpde_inline_cost_{cost}.sh", []) for cost in [10, 20, 50, 100, 500]},
    "Custom LLVM": ("rustc_custom_llvm.sh", []),
    "Custom TPDE": ("rustc_custom_tpde.sh", []),
    **{name: ("rustc_llvm.sh", [], [*flags, *([f"-Cpasses={passes}"] if passes else [])])
       for name, (passes, flags) in LLVM_PASS_BACKENDS.items()},
}

EX_COMPILE_TESTS = [
    # asm
    "cargo", "eza", "image", "stm32",
    # duplicates
    "bitmaps-3.2.1-new-solver", "clap_derive-4.5.32", "deeply-nested-multi-new-solver",
    "html5ever-0.31.0-new-solver", "ripgrep-14.1.1-nll",
    "serde-1.0.219-new-solver", "serde-1.0.219-nll", "serde_derive-1.0.219", "syn-2.0.101-new-solver",
    # sort out everything with stdev > 10% of runtime -> ~ <10ms
    "await-call-tree", "externs", "helloworld", "next-solver-stress", "token-stream-stress", "unify-linearly",
    "wf-projection-stress-65510", "wg-grammar",
    # heavy frontend, backend is mainly monomorphisation and MIR cleanup dominated
    "deep-vector", "derive-stress", "diesel-2.2.10", "enum-stress", "libc-0.2.172", "many-assoc-items", "nalgebra-0.33.0",
    "projection-caching", "tuple-stress", "typenum-1.18.0", "unused-warnings"
]
EX_RUNTIME_TESTS = [
    # asm
    "css",
    # sort out everything with stdev > 10% of runtime -> ~ <10ms
    "arc_decrement", "arc_deref", "arc_deref_slice", "arc_increment", "derive-stress", "next-solver-stress",
    "rc_decrement", "rc_deref", "rc_deref_slice", "rc_increment"
]

RT_PREFIX = "rt-"
SUITES = ["compile", "runtime"]
TOOLCHAIN = f"+{NIGHTLY}"

ROOT = Path(__file__).resolve().parent.parent