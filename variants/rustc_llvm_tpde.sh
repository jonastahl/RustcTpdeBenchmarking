#!/bin/bash
# rustc_llvm_tpde.sh

exec rustc \
  +nightly-2026-11-20 \
  -Zllvm-tpde \
  "$@"