"""
fast_classify.py — Clasificador SAT/UNSAT por capas para N-Queens Completion.

MOTIVACIÓN:
  Para escalar a N grande, el SDP de Lovász theta (O(n³) donde n~N²) es el cuello
  de botella. La mayoría de configs pueden clasificarse SIN el SDP usando filtros
  combinatoriales más rápidos. Solo los casos "fronterizos" (α = N-k-1, gap mínimo)
  necesitan el SDP completo.

CAPAS (en orden de velocidad):

  Capa 0 — Trivial O(N²):
    • Residual vacío → UNSAT (ninguna celda disponible)
    • n < N-k → UNSAT (imposible tener IS de tamaño N-k)
    • Ninguna fila libre tiene celda → UNSAT (fila completamente bloqueada)

  Capa 1 — Hall matching O(N^2.5):
    • Bipartite matching: filas libres ↔ celdas disponibles en esa fila
    • Si matching_max < N-k → HALL FAIL → UNSAT (necesariamente)
    • Nota: NO captura UNSAT por diagonales (esos necesitan más)

  Capa 2 — Alpha backtrack, caso fácil O(fast):
    • Calcula α(G_res) vía backtracking row-by-row
    • Si α ≥ N-k → SAT  (IS de tamaño correcto existe)
    • Si α ≤ N-k-2 → UNSAT  (demasiado pequeño, gap ≥ 1)
    • Si α = N-k-1 → borderline, requiere Capa 3

  Capa 3 — Lovász theta SDP, solo para borderline:
    • Precisión adaptativa: eps = min(gap_pred/4, 1e-6)
    • gap_pred = 1/n para Lema Reforzado (o menor si tendencia exponencial)
    • Si θ < N-k → UNSAT; si θ ≥ N-k → SAT

INTERFAZ:
  resultado = classify(N, queens)
  → {'sat': bool, 'layer': int, 'alpha': int, 'theta': float, 'gap': float, 'n': int, 'time_ms': float}

BENCHMARK:
  Al final, prueba sobre N=8 (completo) y reporta distribución de capas.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict
import time
import math

# ─── Utilidades de tablero ────────────────────────────────────────────────────

_board_cache = {}

def get_board(N):
    if N not in _board_cache:
        cells = [(r, c) for r in range(N) for c in range(N)]
        all_cells = frozenset(cells)
        adj = defaultdict(set)
        closed = {}
        for r1, c1 in cells:
            nbhd = {(r1, c1)}
            for r2, c2 in cells:
                if (r1,c1) != (r2,c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
                    adj[(r1,c1)].add((r2,c2))
                    nbhd.add((r2,c2))
            closed[(r1,c1)] = frozenset(nbhd)
        _board_cache[N] = (all_cells, adj, closed)
    return _board_cache[N]

def get_residual(N, queens):
    all_cells, adj, closed = get_board(N)
    blocked = set()
    for q in queens:
        blocked |= closed[q]
    return frozenset(all_cells - blocked)

# ─── Capa 0: checks triviales ─────────────────────────────────────────────────

def layer0_trivial(avail, N, k):
    """Returns 'UNSAT', 'UNKNOWN', or info dict."""
    needed = N - k
    n = len(avail)
    if n == 0:
        return 'UNSAT', 'vacío'
    if n < needed:
        return 'UNSAT', f'n={n} < needed={needed}'

    # Check: ¿alguna fila libre sin celdas?
    free_rows = set(r for (r, c) in avail)
    all_rows = set(range(N))
    queens_rows = set()  # se pasa desde classify
    return 'UNKNOWN', None

def layer0_full(avail, queens, N, k):
    needed = N - k
    n = len(avail)
    if n == 0:
        return 'UNSAT', 'vacío'
    if n < needed:
        return 'UNSAT', f'n={n}<needed'

    # Filas ocupadas por reinas
    queens_rows = set(r for (r, c) in queens)
    free_rows = set(range(N)) - queens_rows

    # Celdas disponibles por fila libre
    cells_by_free_row = defaultdict(list)
    for (r, c) in avail:
        if r in free_rows:
            cells_by_free_row[r].append((r, c))

    # Fila completamente bloqueada
    for r in free_rows:
        if not cells_by_free_row[r]:
            return 'UNSAT', f'fila {r} bloqueada'

    return 'UNKNOWN', None

# ─── Capa 1: Hall bipartite matching ─────────────────────────────────────────

def layer1_hall(avail, queens, N, k):
    """
    Construye bipartite graph: filas libres ↔ celdas disponibles en esa fila.
    Si matching_max < N-k → HALL FAIL → UNSAT.

    Implementado con augmenting paths (Hopcroft-Karp simplificado).
    """
    needed = N - k
    queens_rows = set(r for (r, c) in queens)
    free_rows = sorted(set(range(N)) - queens_rows)

    # Celdas disponibles por fila libre
    row_cells = {}
    for r in free_rows:
        row_cells[r] = [c for (r2, c2) in avail if r2 == r for c in [c2]]

    # Augmenting path matching (simple DFS)
    # match_col[c] = r si columna c está matcheada con fila r, else -1
    # Pero aquí matcheamos a CELDAS, no solo columnas
    # match_cell[(r,c)] = True si celda usada

    # Hopcroft-Karp sería más rápido pero este es suficiente para N≤32
    match_row = {}   # row → cell matched
    match_cell = {}  # cell → row matched

    def augment(r, visited):
        for c in row_cells.get(r, []):
            cell = (r, c)
            if cell in visited:
                continue
            visited.add(cell)
            prev_r = match_cell.get(cell)
            if prev_r is None or augment(prev_r, visited):
                match_row[r] = cell
                match_cell[cell] = r
                return True
        return False

    matching_size = 0
    for r in free_rows:
        if augment(r, set()):
            matching_size += 1

    if matching_size < needed:
        return 'UNSAT', f'Hall: matching={matching_size}<{needed}'
    return 'UNKNOWN', None

# ─── Capa 2: Alpha backtracking row-by-row ───────────────────────────────────

def layer2_alpha(avail, N, k):
    """
    Calcula α(G_res) via backtrack row-by-row exacto.
    Retorna ('SAT'|'UNSAT', alpha_value).

    α(G_res) = N-k ↔ SAT (IS de tamaño N-k = completación válida existe).
    α(G_res) < N-k → UNSAT definitivamente (no hay IS suficiente).

    Nota: α=N-k-1 (borderline) también es UNSAT — no necesita SDP.
    El SDP puede dar θ=N-k para estos casos (observado N=12,k=3) pero
    α<N-k es condición suficiente para UNSAT sin importar θ.
    """
    needed = N - k
    _, adj, _ = get_board(N)

    rows = defaultdict(list)
    for v in avail:
        rows[v[0]].append(v)
    row_ids = sorted(rows.keys())
    nr = len(row_ids)
    best = [0]

    def bt(ri, cnt, excl):
        if cnt + (nr - ri) <= best[0]:
            return
        if best[0] >= needed:
            return  # encontramos IS de tamaño N-k, SAT confirmado
        if ri >= nr:
            best[0] = max(best[0], cnt)
            return
        for v in rows[row_ids[ri]]:
            if v not in excl:
                bt(ri + 1, cnt + 1, excl | (adj[v] & avail))
        bt(ri + 1, cnt, excl)

    bt(0, 0, frozenset())
    alpha = best[0]

    if alpha >= needed:
        return 'SAT', alpha
    else:
        return 'UNSAT', alpha  # alpha < needed → UNSAT (incluye alpha=N-k-1)

# ─── Can complete (exacto, para verificar borderline) ────────────────────────

def can_complete_bt(N, queens):
    """
    Backtrack exacto: ¿se pueden colocar N-k reinas no atacantes en filas libres?
    Retorna True (SAT) o False (UNSAT).
    """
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

# ─── Capa 3: Lovász theta SDP + verificación exacta para borderline ───────────

def layer3_theta(avail, queens, N, k, alpha):
    """
    SDP con precisión adaptativa + can_complete como verificación final.

    El SDP es confiable para UNSAT (fn=0 demostrado para todo N).
    Para SAT (theta ≥ N-k), verificamos con can_complete para evitar fp
    cuando el Lema falla (observado en N=12, k=3).

    Flujo:
    1. SDP → si theta < N-k - margin: UNSAT seguro (fn=0 garantiza no perdemos SAT)
    2. Si theta ≥ N-k - margin: SAT tentativo → verificar con can_complete
    """
    needed = N - k
    avail_sorted = sorted(avail)
    n = len(avail_sorted)
    _, adj, _ = get_board(N)

    eps_use = max(1.0 / (10.0 * n), 1e-6)

    idx = {v: i for i, v in enumerate(avail_sorted)}
    B = cp.Variable((n, n), symmetric=True)
    ones = np.ones(n)
    C = [B >> 0, cp.trace(B) == 1]
    for v in avail_sorted:
        for u in adj[v]:
            if u in idx and idx[u] > idx[v]:
                C.append(B[idx[v], idx[u]] == 0)

    prob = cp.Problem(cp.Maximize(ones @ B @ ones), C)
    try:
        prob.solve(solver=cp.SCS, verbose=False, eps=eps_use, max_iters=200000)
        th = float(prob.value) if prob.value is not None else float('nan')
    except Exception:
        th = float('nan')

    if math.isnan(th):
        # SDP falló: usar can_complete como fallback
        sat = can_complete_bt(N, queens)
        return ('SAT' if sat else 'UNSAT'), float('nan'), eps_use

    margin = eps_use * 10
    if th < needed - margin:
        # SDP dice UNSAT con margen claro — fiable por fn=0 theorem
        return 'UNSAT', th, eps_use
    else:
        # SDP dice SAT (theta ≈ N-k) — verificar exactamente para evitar fp
        # (Lema puede fallar en N≥12, k=K_min, dando theta=N-k para UNSAT)
        sat = can_complete_bt(N, queens)
        return ('SAT' if sat else 'UNSAT'), th, eps_use

# ─── Clasificador principal ───────────────────────────────────────────────────

def classify(N, queens):
    """
    Clasifica (N, queens) como SAT o UNSAT usando el enfoque por capas.

    Returns dict:
      sat: bool
      layer: 0..3 (qué capa resolvió)
      alpha: int o None
      theta: float o None
      gap: float o None
      n: int
      time_ms: float
    """
    t0 = time.time()
    k = len(queens)
    all_cells, adj, closed = get_board(N)
    avail = frozenset(all_cells - frozenset().union(*[closed[q] for q in queens]))
    n = len(avail)
    needed = N - k

    # Capa 0
    result0, reason0 = layer0_full(avail, queens, N, k)
    if result0 == 'UNSAT':
        return {'sat': False, 'layer': 0, 'alpha': 0, 'theta': None,
                'gap': float(needed), 'n': n, 'time_ms': (time.time()-t0)*1000,
                'reason': reason0}

    # Capa 1: Hall
    result1, reason1 = layer1_hall(avail, queens, N, k)
    if result1 == 'UNSAT':
        return {'sat': False, 'layer': 1, 'alpha': None, 'theta': None,
                'gap': None, 'n': n, 'time_ms': (time.time()-t0)*1000,
                'reason': reason1}

    # Capa 2: Alpha (exacto — si SAT/UNSAT aquí, no necesita SDP)
    result2, alpha = layer2_alpha(avail, N, len(queens))
    if result2 == 'SAT':
        return {'sat': True, 'layer': 2, 'alpha': alpha, 'theta': None,
                'gap': 0.0, 'n': n, 'time_ms': (time.time()-t0)*1000}
    if result2 == 'UNSAT':
        return {'sat': False, 'layer': 2, 'alpha': alpha, 'theta': None,
                'gap': float(needed - alpha), 'n': n,
                'time_ms': (time.time()-t0)*1000}

    # Capa 3: SDP informativo (theta) + verificación exacta
    # Solo llega aquí si layer2_alpha no resolvió (no debería ocurrir con alpha exacto,
    # pero mantenemos por compatibilidad y para obtener theta)
    result3, theta, eps_used = layer3_theta(avail, queens, N, len(queens), alpha)
    gap = (needed - theta) if not math.isnan(theta) else None
    sat = (result3 == 'SAT')
    return {'sat': sat, 'layer': 3, 'alpha': alpha, 'theta': theta,
            'gap': gap, 'n': n, 'time_ms': (time.time()-t0)*1000,
            'eps_used': eps_used}

# ─── Generador de placements para benchmark ───────────────────────────────────

def gen_placements_nq(N, k, max_n=None):
    """Genera placements válidos de k reinas en N×N."""
    placements = []

    def bt(row, cols, d1, d2, placed):
        if len(placed) == k:
            placements.append(tuple(placed))
            return
        if max_n and len(placements) >= max_n:
            return
        if row >= N:
            return
        for col in range(N):
            if col in cols or (row-col) in d1 or (row+col) in d2:
                continue
            bt(row+1, cols|{col}, d1|{row-col}, d2|{row+col}, placed+[(row,col)])
        remaining = N - row - 1
        queens_left = k - len(placed)
        if remaining >= queens_left:
            bt(row+1, cols, d1, d2, placed)

    bt(0, set(), set(), set(), [])
    return placements

def solve_nqueens_full(N):
    """Genera todas las soluciones completas de N-Queens."""
    sols = []
    def bt(row, cols, d1, d2, placed):
        if row == N:
            sols.append(frozenset(placed))
            return
        for col in range(N):
            if col in cols or (row-col) in d1 or (row+col) in d2:
                continue
            bt(row+1, cols|{col}, d1|{row-col}, d2|{row+col}, placed+[(row,col)])
    bt(0, set(), set(), set(), [])
    return sols

# ─── Benchmark sobre N=8 ─────────────────────────────────────────────────────

if __name__ == '__main__':
    print("="*72)
    print("BENCHMARK: fast_classify sobre N=8 (todas las configs)")
    print("="*72)

    N = 8
    sols8 = solve_nqueens_full(N)
    sols8_set = [frozenset(s) for s in sols8]

    layer_counts = defaultdict(int)
    fp = fn = 0
    total = 0
    total_time = 0.0

    for k in range(2, N):
        placements = gen_placements_nq(N, k, max_n=None)
        k_fp = k_fn = 0

        for queens in placements:
            real_sat = any(all(q in sol for q in queens) for sol in sols8_set)
            res = classify(N, queens)
            total += 1
            total_time += res['time_ms']
            layer_counts[res['layer']] += 1

            if res['sat'] and not real_sat:
                fp += 1; k_fp += 1
            if not res['sat'] and real_sat:
                fn += 1; k_fn += 1

        configs = len(placements)
        mark = "✓" if k_fp == 0 and k_fn == 0 else "✗"
        print(f"  k={k}: {configs:6d} configs  fp={k_fp} fn={k_fn}  {mark}")

    print(f"\n  TOTAL: {total} configs | fp={fp} fn={fn} | {total_time:.1f}ms total | {total_time/total:.2f}ms/config")
    print(f"\n  Distribución por capa:")
    for layer in sorted(layer_counts):
        name = {0: "trivial", 1: "Hall", 2: "alpha-BB", 3: "SDP"}[layer]
        cnt = layer_counts[layer]
        pct = 100.0 * cnt / total
        print(f"    Capa {layer} ({name}): {cnt:6d} ({pct:.1f}%)")

    sdp_calls = layer_counts[3]
    print(f"\n  SDP solo necesario en {sdp_calls}/{total} casos ({100.0*sdp_calls/total:.1f}%)")
    print(f"  Speedup estimado vs SDP-only: {total/max(sdp_calls,1):.1f}×")
