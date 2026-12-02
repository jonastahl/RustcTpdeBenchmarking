cd deps/RustcTpde
cargo build
cd ../..

deps/rust/x.py test tests/ui \
  --stage 1 \
  --target x86_64-unknown-linux-gnu \
  -- \
  --skip tests/ui/debuginfo \
  --skip tests/ui/asm \
  --target-rustcflags="-Zcodegen-backend=deps/RustcTpde/target/debug/librustc_codegen_tpde.so" \
  --target-rustcflags="-Zthreads=1" \
  --host-rustcflags="-Zcodegen-backend=deps/RustcTpde/target/debug/librustc_codegen_tpde.so" \
  --host-rustcflags="-Zthreads=1" \
  --force-rerun
