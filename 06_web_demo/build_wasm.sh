#!/usr/bin/env bash
# build_wasm.sh — compila queens_complete.c a WASM para el demo in-browser (sin servidor).
# Requiere emscripten activo (source .../emsdk/emsdk_env.sh).
set -e
SRC="../01_solver/queens_complete.c"
OUT="frontend/queens_complete.js"   # genera queens_complete.js + queens_complete.wasm

emcc -O3 "$SRC" -o "$OUT" \
  -sEXPORTED_FUNCTIONS=_qc_solve,_qc_get_solution,_qc_last_attempts,_qc_last_backtracks,_qc_set_limits,_malloc,_free \
  -sEXPORTED_RUNTIME_METHODS=ccall,cwrap,getValue,setValue \
  -sALLOW_MEMORY_GROWTH=1 \
  -sMODULARIZE=1 -sEXPORT_NAME=QCModule \
  -sENVIRONMENT=web

echo "OK -> frontend/queens_complete.js + frontend/queens_complete.wasm"
