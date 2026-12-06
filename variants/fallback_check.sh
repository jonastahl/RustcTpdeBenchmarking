#!/bin/bash
# never use for measuring, only counting the fallbacks of LLVM TPDE

args=()
crate=""
types=()
previous=""
for arg in "$@"; do
  if [[ $previous == --cap-lints && $arg == allow ]]; then
    arg=warn
  elif [[ $arg == --cap-lints=allow ]]; then
    arg=--cap-lints=warn
  fi
  [[ $previous == --crate-name ]] && crate=$arg
  [[ $previous == --crate-type ]] && types+=("$arg")
  args+=("$arg")
  previous=$arg
done

stderr=$(mktemp)
"$FALLBACK_CHECK_RUSTC" "${args[@]}" 2> "$stderr"
status=$?
cat "$stderr" >&2

if [[ -n $crate ]] && grep -q "TPDE compilation failed" "$stderr"; then
  printf '%s\t%s\t%s\n' "$crate" "${CARGO_PRIMARY_PACKAGE:+primary}" "${types[*]}" >> "$FALLBACK_CHECK_LOG"
fi
rm -f "$stderr"
exit $status
