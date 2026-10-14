"""
diagnose_lema.py — Verifica si N=11,k=3 y N=12,k=3 son
  (a) Bug en alpha_rows: el alpha real es N-k (SAT) pero alpha_rows dice N-k-1
  (b) Contraejemplo al Lema: alpha real es N-k-1 (UNSAT) pero theta = N-k

Para cada config sospechosa:
  1. Calcula alpha_rows (del lema_scale)
  2. Verifica alpha con COMPLETACIÓN DIRECTA (backtrack)
  3. Calcula theta exacto
  4. Concluye si es bug o contraejemplo
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict
import warnings
warnings.filterwarnings('ignore')

# ─── Setup ───────────────────────────────────────────────────────────────────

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

# ─── Alpha versión 1: lema_scale (frozenset excl) ────────────────────────────

def alpha_v1(avail, adj):
    """Como en lema_scale.py: excl como frozenset, intersección con avail."""
    rows = defaultdict(list)
    for v in avail: rows[v[0]].append(v)
    row_ids = sorted(rows.keys()); nr = len(row_ids)
    best = [0]
    def bt(ri, cnt, excl):
        if cnt + (nr - ri) <= best[0]: return
        if ri >= nr: best[0] = max(best[0], cnt); return
        for v in rows[row_ids[ri]]:
            if v not in excl:
                bt(ri+1, cnt+1, excl | (adj[v] & avail))
        bt(ri+1, cnt, excl)
    bt(0, 0, frozenset())
    return best[0]

# ─── Alpha versión 2: generalize_main (set excl, adj sin intersectar) ────────

def alpha_v2(avail, adj):
    """Como en generalize_main.py: excl como set, adj[v] completo."""
    rows = defaultdict(list)
    for v in avail: rows[v[0]].append(v)
    row_ids = sorted(rows.keys())
    best = [0]
    def bt(ri, cnt, excl):
        if ri >= len(row_ids):
            if cnt > best[0]: best[0] = cnt
            return
        if cnt + len(row_ids) - ri <= best[0]: return
        for v in rows[row_ids[ri]]:
            if v not in excl:
                bt(ri+1, cnt+1, excl | adj[v])
        bt(ri+1, cnt, excl)
    bt(0, 0, set())
    return best[0]

# ─── Alpha versión 3: backtrack IS estándar (sin explotar filas) ──────────────

def alpha_v3(avail, adj):
    """Max IS via backtrack estándar, sin explotar estructura de filas."""
    avail = sorted(avail)
    n = len(avail)
    adj_local = {v: frozenset(adj[v] & set(avail)) for v in avail}
    best = [0]
    def bt(i, current, rem_candidates):
        if len(current) + len(rem_candidates) <= best[0]: return
        if not rem_candidates:
            best[0] = max(best[0], len(current))
            return
        v = rem_candidates[0]
        # Include v
        new_rem = [u for u in rem_candidates[1:] if u not in adj_local[v]]
        bt(i+1, current + [v], new_rem)
        # Exclude v
        bt(i+1, current, rem_candidates[1:])
    bt(0, [], avail)
    return best[0]

# ─── Completación directa: intenta completar queens a N queens ───────────────

def can_complete(N, queens, closed, all_cells, adj):
    """
    Intenta completar queens (k queens) a N non-attacking queens.
    Retorna True si hay completación, False si UNSAT.
    """
    needed = N - len(queens)
    avail = sorted(residual(queens, closed, all_cells))

    found = [False]

    def bt(placed_avail, remaining_count):
        if found[0]: return
        if remaining_count == 0:
            found[0] = True
            return
        # Find free rows (rows with no queen placed so far)
        used_cols = set(c for r, c in placed_avail) | set(c for r, c in queens)
        used_d1  = set(r-c for r, c in placed_avail) | set(r-c for r, c in queens)
        used_d2  = set(r+c for r, c in placed_avail) | set(r+c for r, c in queens)
        placed_rows = set(r for r, c in placed_avail) | set(r for r, c in queens)

        # Try each free row (rows not yet occupied)
        free_rows = sorted(set(range(N)) - placed_rows)
        if not free_rows: return
        r = free_rows[0]  # try first free row

        for c in range(N):
            if c in used_cols or (r-c) in used_d1 or (r+c) in used_d2: continue
            cell = (r, c)
            if cell not in frozenset(avail) - frozenset(placed_avail):
                continue
            # Check it's actually available (not attacked by placed queens)
            if any((r==qr or c==qc or abs(r-qr)==abs(c-qc)) for qr,qc in queens):
                continue
            if any((r==pr or c==pc or abs(r-pr)==abs(c-pc)) for pr,pc in placed_avail):
                continue
            bt(placed_avail + [(r,c)], remaining_count - 1)
            if found[0]: return

    bt([], needed)
    return found[0]

# ─── Theta preciso ───────────────────────────────────────────────────────────

def theta_precise(avail, adj, eps=1e-9):
    avail = sorted(avail); n = len(avail)
    if n == 0: return 0.0
    idx = {v:i for i,v in enumerate(avail)}
    B = cp.Variable((n,n), symmetric=True)
    ones = np.ones(n)
    C = [B >> 0, cp.trace(B)==1]
    for v in avail:
        for u in adj[v]:
            if u in idx and idx[u]>idx[v]: C.append(B[idx[v],idx[u]]==0)
    prob = cp.Problem(cp.Maximize(ones @ B @ ones), C)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        prob.solve(solver=cp.SCS, verbose=False, eps=eps, max_iters=500000)
    return float(prob.value) if prob.value is not None else float('nan')

# ─── Generador placements ─────────────────────────────────────────────────────

def gen_placements(N, k, max_n=500):
    placements = []
    def bt(row, cols, d1, d2, placed):
        if len(placed) == k:
            placements.append(tuple(placed)); return
        if len(placements) >= max_n: return
        if row >= N: return
        remaining = N - row; queens_left = k - len(placed)
        if remaining < queens_left: return
        for col in range(N):
            if col in cols or (row-col) in d1 or (row+col) in d2: continue
            bt(row+1, cols|{col}, d1|{row-col}, d2|{row+col}, placed+[(row,col)])
            if len(placements) >= max_n: return
        if remaining - 1 >= queens_left:
            bt(row+1, cols, d1, d2, placed)
    bt(0, set(), set(), set(), [])
    return placements

# ─── Diagnóstico principal ───────────────────────────────────────────────────

for N, k in [(11, 3), (12, 3), (12, 4)]:
    needed = N - k
    print(f"\n{'='*65}")
    print(f"DIAGNÓSTICO N={N}, k={k}, needed={needed}")
    print(f"{'='*65}")

    all_cells, adj, closed = setup(N)
    placements = gen_placements(N, k, max_n=500)
    print(f"Placements generados: {len(placements)}")

    suspects = []  # configs con alpha_v1 = needed-1
    for queens in placements:
        avail = residual(queens, closed, all_cells)
        n = len(avail)
        if n == 0: continue
        a1 = alpha_v1(avail, adj)
        if a1 == needed - 1:
            suspects.append((queens, avail, n, a1))
        elif a1 == needed:
            pass  # SAT, no interesa

    print(f"Configs con alpha_v1 = {needed-1} (borderline): {len(suspects)}")

    if not suspects:
        print(f"  Sin borderline → no hay caso problemático en muestra.")
        continue

    # Verificar las primeras 5 para no tardar mucho
    for i, (queens, avail, n, a1) in enumerate(suspects[:5]):
        print(f"\n  Config {i+1}: queens={queens}, n={n}")

        # Verificación independiente de alpha
        a2 = alpha_v2(avail, adj)
        a3 = alpha_v3(avail, adj) if n <= 30 else None

        # Completación directa
        completable = can_complete(N, queens, closed, all_cells, adj)

        # Theta
        th = theta_precise(avail, adj, eps=1e-7)

        print(f"    alpha_v1 (lema_scale):    {a1}")
        print(f"    alpha_v2 (generalize):     {a2}")
        if a3 is not None:
            print(f"    alpha_v3 (IS estándar):    {a3}")
        print(f"    can_complete (backtrack):  {completable}")
        print(f"    alpha correcto:            {needed if completable else needed-1}")
        print(f"    theta (eps=1e-7):          {th:.6f}")
        print(f"    N-k:                       {needed}")
        print(f"    gap = N-k - theta:         {needed - th:.6f}")

        if completable:
            if a1 == needed - 1:
                print(f"    *** BUG en alpha_v1: config es SAT pero retorna {a1} ***")
            else:
                print(f"    Config SAT, alpha_v1 correcto ({a1} = needed = {needed})")
        else:  # UNSAT
            if abs(th - needed) < 0.01:
                print(f"    *** CONTRAEJEMPLO AL LEMA: UNSAT (alpha={a1}) pero theta≈{needed} ***")
            else:
                print(f"    Config UNSAT, gap = {needed - th:.5f} (Lema OK si gap > 0)")

print("\n\nCONCLUSIÓN:")
print("  Si 'BUG en alpha_v1': el lema_scale tiene alpha incorrecto, no hay problema.")
print("  Si 'CONTRAEJEMPLO AL LEMA': el Lema falla para ese N,k.")
print("  Si alpha_v1 = alpha_v2 = alpha correcto Y theta < N-k: solo problema numérico SCS.")
