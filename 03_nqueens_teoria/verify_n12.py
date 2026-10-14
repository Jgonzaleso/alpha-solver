"""
verify_n12.py — Verifica si theta=9 para N=12,k=3 es genuino o artefacto numérico.

Usa CLARABEL (más preciso) si disponible, luego SCS con eps muy bajo.
También implementa can_complete2 independiente para confirmar UNSAT.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict

# ─── Setup ────────────────────────────────────────────────────────────────────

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

# ─── can_complete2: implementación limpia ─────────────────────────────────────

def can_complete2(N, queens):
    """
    Intenta completar queens a N non-attacking queens.
    Backtrack limpio: una reina por fila, en orden de filas libres.
    """
    placed_rows = set(r for r, c in queens)
    placed_cols = set(c for r, c in queens)
    placed_d1   = set(r-c for r, c in queens)
    placed_d2   = set(r+c for r, c in queens)
    free_rows = sorted(set(range(N)) - placed_rows)
    needed = len(free_rows)

    found = [False]

    def bt(i, cols, d1, d2):
        if found[0]: return
        if i == needed:
            found[0] = True
            return
        r = free_rows[i]
        for c in range(N):
            if c in cols or (r-c) in d1 or (r+c) in d2: continue
            bt(i+1, cols|{c}, d1|{r-c}, d2|{r+c})
            if found[0]: return

    bt(0, placed_cols, placed_d1, placed_d2)
    return found[0]

# ─── Theta con múltiples solvers ─────────────────────────────────────────────

def theta_all_solvers(avail, adj):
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

    results = {}

    # CLARABEL
    try:
        prob.solve(solver=cp.CLARABEL, verbose=False)
        results['CLARABEL'] = float(prob.value) if prob.value is not None else float('nan')
    except Exception as e:
        results['CLARABEL'] = f'ERROR: {e}'

    # SCS eps=1e-9
    try:
        prob.solve(solver=cp.SCS, verbose=False, eps=1e-9, max_iters=1000000)
        results['SCS_1e-9'] = float(prob.value) if prob.value is not None else float('nan')
    except Exception as e:
        results['SCS_1e-9'] = f'ERROR: {e}'

    # SCS eps=1e-11
    try:
        prob.solve(solver=cp.SCS, verbose=False, eps=1e-11, max_iters=2000000)
        results['SCS_1e-11'] = float(prob.value) if prob.value is not None else float('nan')
    except Exception as e:
        results['SCS_1e-11'] = f'ERROR: {e}'

    return results, n

# ─── Configuraciones a verificar ─────────────────────────────────────────────

N = 12
all_cells, adj, closed = setup(N)

# Las 5 configs reportadas como CONTRAEJEMPLO
suspects = [
    ((0,0),(1,2),(5,7)),
    ((0,0),(1,2),(11,8)),
    ((0,0),(1,2),(11,9)),
    ((0,0),(1,3),(8,6)),
    ((0,0),(1,3),(9,8)),
]

print("="*72)
print(f"VERIFICACIÓN CONTRAEJEMPLOS N=12, k=3, N-k=9")
print("="*72)
print()

for queens in suspects:
    avail = residual(queens, closed, all_cells)
    n_av = len(avail)
    completable = can_complete2(N, queens)

    print(f"queens={queens}  n={n_av}  completable={completable}")
    results, _ = theta_all_solvers(avail, adj)
    for solver, val in results.items():
        if isinstance(val, float):
            gap = 9 - val
            flag = "← gap=0!" if abs(gap) < 0.001 else f"← gap={gap:.6f}"
            print(f"  {solver:15s}: theta={val:.8f}  {flag}")
        else:
            print(f"  {solver:15s}: {val}")
    print()

# ─── Análisis: si theta=9 exacto es matemáticamente posible ─────────────────

print("="*72)
print("ANÁLISIS: ¿puede theta=N-k=9 para UNSAT con alpha=8?")
print("="*72)
print()
print("Sabemos:")
print("  α(G) ≤ θ(G) siempre (relajación)")
print("  Para SAT: IS de tamaño 9 → B = ee^T/9 → theta ≥ 9 → theta ≥ N-k ✓")
print("  Para UNSAT: ¿puede theta = 9 aún con α = 8?")
print()
print("Si CLARABEL confirma theta=9 para config UNSAT → contraejemplo al teorema")
print("  (el teorema dice: SAT ↔ θ ≥ N-k, pero aquí UNSAT y θ = N-k)")
print()
print("Si CLARABEL da theta < 9 → era imprecisión SCS, teorema intacto")
