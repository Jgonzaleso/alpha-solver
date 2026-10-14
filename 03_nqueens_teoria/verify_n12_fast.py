"""
verify_n12_fast.py — Verificación rápida N=12,k=3 con CLARABEL únicamente.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict

def setup(N):
    cells = [(r, c) for r in range(N) for c in range(N)]
    all_cells = frozenset(cells)
    adj = defaultdict(set)
    closed = {}
    for r1, c1 in cells:
        nbhd = {(r1, c1)}
        for r2, c2 in cells:
            if (r1,c1)!=(r2,c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
                adj[(r1,c1)].add((r2,c2)); nbhd.add((r2,c2))
        closed[(r1,c1)] = frozenset(nbhd)
    return all_cells, adj, closed

def residual(queens, closed, all_cells):
    bl = set()
    for q in queens: bl |= closed[q]
    return frozenset(all_cells - bl)

def can_complete(N, queens):
    placed_rows = set(r for r, c in queens)
    placed_cols = set(c for r, c in queens)
    placed_d1   = set(r-c for r, c in queens)
    placed_d2   = set(r+c for r, c in queens)
    free_rows = sorted(set(range(N)) - placed_rows)
    found = [False]
    def bt(i, cols, d1, d2):
        if found[0]: return
        if i == len(free_rows): found[0] = True; return
        r = free_rows[i]
        for c in range(N):
            if c in cols or (r-c) in d1 or (r+c) in d2: continue
            bt(i+1, cols|{c}, d1|{r-c}, d2|{r+c})
            if found[0]: return
    bt(0, placed_cols, placed_d1, placed_d2)
    return found[0]

def theta_solver(avail, adj, solver='CLARABEL', eps=1e-8):
    avail = sorted(avail); n = len(avail)
    idx = {v:i for i,v in enumerate(avail)}
    B = cp.Variable((n, n), symmetric=True)
    ones = np.ones(n)
    C = [B >> 0, cp.trace(B) == 1]
    for v in avail:
        for u in adj[v]:
            if u in idx and idx[u] > idx[v]:
                C.append(B[idx[v], idx[u]] == 0)
    prob = cp.Problem(cp.Maximize(ones @ B @ ones), C)
    try:
        if solver == 'CLARABEL':
            prob.solve(solver=cp.CLARABEL, verbose=False)
        elif solver == 'SCS':
            prob.solve(solver=cp.SCS, verbose=False, eps=eps, max_iters=500000)
        val = float(prob.value) if prob.value is not None else float('nan')
        status = prob.status
    except Exception as e:
        val = float('nan'); status = str(e)
    return val, status

N = 12
all_cells, adj, closed = setup(N)

suspects = [
    ((0,0),(1,2),(5,7)),
    ((0,0),(1,2),(11,8)),
    ((0,0),(1,2),(11,9)),
    ((0,0),(1,3),(8,6)),
    ((0,0),(1,3),(9,8)),
]

print("="*72)
print(f"VERIFICACIÓN RÁPIDA N=12, k=3, N-k=9")
print(f"Solver: CLARABEL + SCS eps=1e-8/500K iter")
print("="*72)
print(f"\n{'queens':40s} n    CLARABEL         SCS_1e-8         completable")
print("-"*80)

for queens in suspects:
    avail = residual(queens, closed, all_cells)
    n_av = len(avail)
    completable = can_complete(N, queens)

    val_cl, st_cl = theta_solver(avail, adj, 'CLARABEL')
    val_sc, st_sc = theta_solver(avail, adj, 'SCS', eps=1e-8)

    def fmt(v, st):
        if isinstance(v, float) and not (v != v):
            gap = 9 - v
            flag = "=9!" if abs(gap) < 0.001 else f"gap={gap:.5f}"
            return f"{v:.8f} ({flag})"
        return f"ERR:{st[:10]}"

    print(f"  {str(queens):38s} {n_av:3d}  {fmt(val_cl,st_cl):20s}  {fmt(val_sc,st_sc):20s}  {completable}", flush=True)

print()
print("INTERPRETACIÓN:")
print("  Si CLARABEL < 9 (~8.99x): SCS overshoot, Lema intacto.")
print("  Si CLARABEL = 9 exacto:   contraejemplo genuino al Lema.")
