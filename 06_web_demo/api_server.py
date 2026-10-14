"""
api_server.py  —  FastAPI wrapper para alpha_v4 (N-Queens solver)

POST /solve   { n: int, queens: [[r,c],...] }
              -> { sat, alpha, needed, solution, time_ms }
GET  /health  -> { status: "ok" }

Sirve el frontend estático desde ./frontend/ en la raíz HTTP.
"""
from __future__ import annotations

import ctypes
import os
import sys
import threading
import time
from typing import Optional

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ── Cargar alpha_v4 (DLL en Windows, .so en Linux) ─────────────────────────
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
_LIB_NAME   = "alpha_v4.dll" if sys.platform == "win32" else "alpha_v4.so"
_LIB_PATH   = os.path.join(_SCRIPT_DIR, _LIB_NAME)

_INT_P = ctypes.POINTER(ctypes.c_int)
_lib   = ctypes.CDLL(_LIB_PATH)

_lib.alpha_build_v4.argtypes    = [ctypes.c_int, ctypes.c_int, _INT_P, _INT_P]
_lib.alpha_build_v4.restype     = ctypes.c_int
_lib.alpha_solve_v4.argtypes    = []
_lib.alpha_solve_v4.restype     = ctypes.c_int
_lib.alpha_solution_v4.argtypes = [_INT_P, _INT_P]
_lib.alpha_solution_v4.restype  = ctypes.c_int

# El DLL usa estado global — serializar llamadas concurrentes
_lock = threading.Lock()

# ── FastAPI ─────────────────────────────────────────────────────────────────
app = FastAPI(title="Alpha N-Queens Solver", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SolveRequest(BaseModel):
    n:      int
    queens: list[list[int]]   # [[row, col], ...]


class SolveResponse(BaseModel):
    sat:      bool
    alpha:    int
    needed:   int
    solution: Optional[list[list[int]]]
    time_ms:  float


@app.post("/solve", response_model=SolveResponse)
def solve(req: SolveRequest) -> SolveResponse:
    n = req.n
    k = len(req.queens)

    if not (1 <= n <= 2000):
        raise HTTPException(400, "n debe estar en [1, 2000]")
    if k >= n:
        raise HTTPException(400, "k debe ser < n (necesitamos colocar al menos 1 reina)")
    for q in req.queens:
        if len(q) != 2 or not (0 <= q[0] < n) or not (0 <= q[1] < n):
            raise HTTPException(400, f"reina inválida: {q}")

    q_rows = np.array([q[0] for q in req.queens], dtype=np.int32)
    q_cols = np.array([q[1] for q in req.queens], dtype=np.int32)
    rp = q_rows.ctypes.data_as(_INT_P) if k > 0 else _INT_P()
    cp = q_cols.ctypes.data_as(_INT_P) if k > 0 else _INT_P()

    needed = n - k

    with _lock:
        t0 = time.perf_counter()
        _lib.alpha_build_v4(n, k, rp, cp)
        alpha = _lib.alpha_solve_v4()
        elapsed_ms = (time.perf_counter() - t0) * 1000.0

        solution: Optional[list[list[int]]] = None
        if alpha == needed:
            out_r = np.zeros(needed, dtype=np.int32)
            out_c = np.zeros(needed, dtype=np.int32)
            nr = _lib.alpha_solution_v4(
                out_r.ctypes.data_as(_INT_P),
                out_c.ctypes.data_as(_INT_P),
            )
            if nr > 0:
                fixed = [[int(q[0]), int(q[1])] for q in req.queens]
                found = [[int(out_r[i]), int(out_c[i])] for i in range(nr)]
                solution = sorted(fixed + found)

    return SolveResponse(
        sat=bool(alpha == needed),
        alpha=alpha,
        needed=needed,
        solution=solution,
        time_ms=round(elapsed_ms, 3),
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


# ── Frontend estático ───────────────────────────────────────────────────────
_fe_dir = os.path.join(_SCRIPT_DIR, "frontend")
if os.path.isdir(_fe_dir):
    app.mount("/", StaticFiles(directory=_fe_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("api_server:app", host="0.0.0.0", port=port, reload=False)
