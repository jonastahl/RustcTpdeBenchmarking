#!/bin/bash
# not use for benchmarks, just counts the amount of fallbacks to SelectionDAG
# we wanna use the same build as the benchmark, so we hook into it with a custom rustc


args=()
crate=""
extra=""
out_dir=""
previous=""
for arg in "$@"; do
  [[ $previous == --crate-name ]] && crate=$arg
  [[ $previous == --out-dir ]] && out_dir=$arg
  [[ $arg == --out-dir=* ]] && out_dir=${arg#--out-dir=}
  [[ $previous == -C && $arg == extra-filename=* ]] && extra=${arg#extra-filename=}
  [[ $arg == -Cextra-filename=* ]] && extra=${arg#-Cextra-filename=}
  args+=("$arg")
  previous=$arg
done

if [[ -z ${CARGO_PRIMARY_PACKAGE:-} # not the primary package (set by cargo)
    || -z $crate # not a compile (e.g. version request)
    || -z $out_dir # we don't know the output dir
    || $crate == build_script_* # we don't wanna measure the build.rs file
    ]]; then
  exec "$ISEL_CHECK_RUSTC" "${args[@]}"
fi

entry=$(mktemp -d "$ISEL_CHECK_DIR/entry-XXXXXX")
"$ISEL_CHECK_RUSTC" "${args[@]}" -Csave-temps -Cllvm-args=-fast-isel-report-on-fallback -Cremark=sdagisel \
  "-Zremark-dir=$entry/remarks"
status=$?

# save all file before they get deleted
shopt -s nullglob
for file in "$out_dir/$crate$extra".*.rcgu.bc; do
  if [[ $file == *.no-opt.bc ]]; then
    rm -f "$file"
  else
    mv "$file" "$entry/"
  fi
done

printf '%s\t%s\t%s\n' "$crate" "$extra" "$entry" >> "$ISEL_CHECK_LOG"
exit $status
