"""
Formas algebraicas de theta_max_UNSAT para k=2 y k=3 en N=8.

Estado actual:
  k=6: θ = 1           (poly x-1)
  k=5: θ = √5          (poly x²-5)
  k=4: θ = (11-√17)/2  (poly x²-11x+26)
  k=3: θ ≈ ?           <- objetivo
  k=2: θ ≈ ?           <- objetivo

Estrategia:
  1. Escanear todos los placements validos para k=2,3 en N=8 con alpha pre-filtro.
  2. Para cada UNSAT con alpha=needed-1, calcular theta (eps=1e-7).
  3. Registrar la config de maximo theta.
  4. Refinar theta con eps=1e-10 (alta precision).
  5. Buscar polinomio minimo: grado 2 (coef ±60) y grado 3 (coef ±20).
  6. Analizar el grafo residual: n, aristas, grados, autovalores.
  7. Verificar si theta es raiz de char_poly(A) o subfactor.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict
from itertools import product as iprod
import math, time

N = 8

def setup(n):
    cells = [(r,c) for r in range(n) for c in range(n)]
    all_cells = frozenset(cells); closed = {}; adj = defaultdict(set)
    for r1,c1 in cells:
        nbhd = {(r1,c1)}
        for r2,c2 in cells:
            if (r1,c1)!=(r2,c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
                nbhd.add((r2,c2)); adj[(r1,c1)].add((r2,c2))
        closed[(r1,c1)] = frozenset(nbhd)
    return cells, all_cells, closed, adj

def solve_nqueens(n):
    solutions = []
    def bt(row, cols, d1, d2, placed):
        if row == n: solutions.append(frozenset(placed)); return
        for col in range(n):
            if col in cols or (row-col) in d1 or (row+col) in d2: continue
            bt(row+1, cols|{col}, d1|{row-col}, d2|{row+col}, placed+[(row,col)])
    bt(0, set(), set(), set(), [])
    return solutions

def gen_partial_placements(n, k, max_placements=None):
    placements = []
    def bt(row, cols, d1, d2, placed):
        if len(placed) == k:
            placements.append(tuple(placed)); return
        if max_placements and len(placements) >= max_placements: return
        if row >= n: return
        for col in range(n):
            if col in cols or (row-col) in d1 or (row+col) in d2: continue
            bt(row+1, cols|{col}, d1|{row-col}, d2|{row+col}, placed+[(row,col)])
        if n - row - 1 >= k - len(placed):
            bt(row+1, cols, d1, d2, placed)
    bt(0, set(), set(), set(), [])
    return placements

def alpha_rows(avail, adj):
    rows = defaultdict(list)
    for v in avail: rows[v[0]].append(v)
    row_ids = sorted(rows.keys())
    best = [0]
    def bt(ri, cnt, excl):
        if ri >= len(row_ids):
            if cnt > best[0]: best[0] = cnt; return
        if cnt + len(row_ids) - ri <= best[0]: return
        for v in rows[row_ids[ri]]:
            if v not in excl:
                bt(ri+1, cnt+1, excl | adj[v])
        bt(ri+1, cnt, excl)
    bt(0, 0, set())
    return best[0]

def lovasz_theta(avail, adj, eps=1e-7):
    n = len(avail)
    if n == 0: return 0.0
    if n == 1: return 1.0
    nodes = sorted(avail); idx = {v:i for i,v in enumerate(nodes)}
    B = cp.Variable((n,n), symmetric=True)
    ones = np.ones(n)
    C = [B >> 0, cp.trace(B) == 1]
    for v in avail:
        for u in adj[v] & avail:
            i,j = idx[v], idx[u]
            if i < j: C.append(B[i,j] == 0)
    prob = cp.Problem(cp.Maximize(ones @ B @ ones), C)
    try:
        prob.solve(solver=cp.SCS, verbose=False, eps=eps, max_iters=200000)
        return float(prob.value) if prob.value is not None else 0.0
    except: return 0.0

def analyze_graph(avail, adj):
    nodes = sorted(avail); n = len(nodes); idx = {v:i for i,v in enumerate(nodes)}
    A = np.zeros((n,n), dtype=int)
    for v in avail:
        for u in adj[v] & avail:
            A[idx[v], idx[u]] = 1
    degs = list(A.sum(axis=1).astype(int))
    edges = sum(degs) // 2
    eigvals = sorted(np.linalg.eigvalsh(A.astype(float)).tolist())
    return A, nodes, degs, edges, eigvals

def search_poly_deg2(theta, coef_range=60):
    """Busca x² + bx + c = 0 con coef en [-coef_range, coef_range]."""
    best_val = float('inf'); best = None
    # theta^2 + b*theta + c ≈ 0  =>  c ≈ -theta^2 - b*theta
    th2 = theta * theta
    for b in range(-coef_range, coef_range+1):
        c_exact = -th2 - b * theta
        c_round = round(c_exact)
        for c in [c_round-1, c_round, c_round+1]:
            val = th2 + b * theta + c
            if abs(val) < abs(best_val):
                best_val = val; best = (1, b, c)
    return best, best_val

def search_poly_deg3(theta, coef_range=20):
    """Busca x³ + ax² + bx + c = 0."""
    best_val = float('inf'); best = None
    th2 = theta * theta; th3 = th2 * theta
    for a in range(-coef_range, coef_range+1):
        for b in range(-coef_range, coef_range+1):
            c_exact = -th3 - a*th2 - b*theta
            c = round(c_exact)
            val = th3 + a*th2 + b*theta + c
            if abs(val) < abs(best_val):
                best_val = val; best = (1, a, b, c)
    return best, best_val

def verify_quadratic(theta, b, c, disc_tol=0.01):
    """Verifica si theta es raiz de x^2 + bx + c, revisa si discriminante es perfecto."""
    disc = b*b - 4*c
    if disc < 0: return False, None, None
    sqrt_disc = math.sqrt(disc)
    r1 = (-b + sqrt_disc) / 2.0
    r2 = (-b - sqrt_disc) / 2.0
    close = min(abs(r1 - theta), abs(r2 - theta))
    # Verificar si disc es cuadrado perfecto o cerca de entero
    disc_int = round(sqrt_disc * sqrt_disc)
    is_exact = abs(disc_int - disc) < 0.001
    return close < 0.005, r1, r2

cells, all_cells, closed, adj = setup(N)
soluciones = solve_nqueens(N)

for k in [3, 2]:
    needed = N - k
    print(f"\n{'='*65}")
    print(f"k = {k}  (needed = {needed})")
    print(f"{'='*65}")

    t0 = time.time()
    placements = gen_partial_placements(N, k)
    print(f"Placements totales: {len(placements)}", flush=True)

    # Paso 1: Scan rápido (eps=1e-6) para encontrar max theta UNSAT
    max_th = 0.0; max_queens = None; unsat_count = 0; sdp_runs = 0

    for queens in placements:
        avail = all_cells - frozenset().union(*[closed[q] for q in queens])
        real = any(all(q in sol for q in queens) for sol in soluciones)
        al = alpha_rows(avail, adj)

        if real: continue   # SAT: omitir (theta=needed exactamente)
        unsat_count += 1

        # Pre-filtro: si alpha <= needed-2, theta < needed-1 < needed: saltar
        if al <= needed - 2: continue

        # Solo llegar aquí para alpha = needed-1 (candidatos a max theta UNSAT)
        th = lovasz_theta(avail, adj, eps=1e-6)
        sdp_runs += 1
        if th > max_th:
            max_th = th; max_queens = queens

    print(f"UNSAT total: {unsat_count}, SDPs corridos: {sdp_runs}")
    print(f"theta_max_UNSAT (eps=1e-6) = {max_th:.8f}")
    print(f"Config max: {max_queens}")
    print(f"Tiempo scan: {time.time()-t0:.1f}s", flush=True)

    if max_queens is None:
        print("ERROR: no se encontró config UNSAT con alpha=needed-1"); continue

    # Paso 2: Alta precisión sobre la config ganadora
    avail_max = all_cells - frozenset().union(*[closed[q] for q in max_queens])
    print(f"\nRefinando precision (eps=1e-10)...", flush=True)
    theta_hp = lovasz_theta(avail_max, adj, eps=1e-10)
    print(f"theta (eps=1e-10) = {theta_hp:.12f}")

    # Paso 3: Estructura del grafo residual
    A, nodes, degs, edges, eigvals = analyze_graph(avail_max, adj)
    n_g = len(nodes)
    print(f"\nGrafo residual:")
    print(f"  n = {n_g}, aristas = {edges}")
    print(f"  Grados (sorted): {sorted(degs)}")
    print(f"  Autovalores A: {[round(e,5) for e in eigvals]}")
    print(f"  λ_max = {eigvals[-1]:.6f}, λ_min = {eigvals[0]:.6f}")

    # Verificar si theta es raiz del char_poly de A
    cp_coeffs = np.poly(A.astype(float))
    val_at_theta = np.polyval(cp_coeffs, theta_hp)
    print(f"\n  char_poly(A) evaluado en theta: {val_at_theta:.6f}")
    print(f"  (≈0 si theta es autovalor de A)")

    # Autovalores > needed-1 (candidatos a theta)
    cands = [e for e in eigvals if e > needed - 1.5]
    print(f"  Autovalores > {needed-1.5:.1f}: {[round(c,6) for c in cands]}")
    for c in cands:
        print(f"    diff con theta: {abs(c - theta_hp):.6f}")

    # Paso 4: Búsqueda de polinomio mínimo
    theta_val = theta_hp

    print(f"\nBúsqueda de polinomio mínimo para theta = {theta_val:.10f}:")

    # Grado 2 (exacto para coef ≤60)
    poly2, val2 = search_poly_deg2(theta_val, coef_range=60)
    print(f"\n  Grado 2 (coef ±60):")
    print(f"    Mejor: x² + {poly2[1]}x + {poly2[2]} = 0")
    print(f"    |p(theta)| = {abs(val2):.8f}")
    ok2, r1_2, r2_2 = verify_quadratic(theta_val, poly2[1], poly2[2])
    if ok2:
        disc = poly2[1]**2 - 4*poly2[2]
        sqrt_d = math.sqrt(max(disc, 0))
        print(f"    Raíces: {r1_2:.6f}, {r2_2:.6f}")
        print(f"    Discriminante = {disc} = {sqrt_d:.6f}²")
        # Forma simbólica
        if disc > 0:
            print(f"    theta = ({-poly2[1]} - √{disc})/2 = {(-poly2[1] - sqrt_d)/2:.6f}")
            print(f"    theta = ({-poly2[1]} + √{disc})/2 = {(-poly2[1] + sqrt_d)/2:.6f}")
        if abs(val2) < 0.005:
            print(f"    *** POLINOMIO CANDIDATO: x² + {poly2[1]}x + {poly2[2]} ***")

    # Grado 3
    poly3, val3 = search_poly_deg3(theta_val, coef_range=20)
    print(f"\n  Grado 3 (coef ±20):")
    print(f"    Mejor: x³ + {poly3[1]}x² + {poly3[2]}x + {poly3[3]} = 0")
    print(f"    |p(theta)| = {abs(val3):.8f}")
    if abs(val3) < 0.005:
        roots3 = sorted(np.roots([1, poly3[1], poly3[2], poly3[3]]).real)
        print(f"    Raíces reales: {[round(r,6) for r in roots3]}")
        print(f"    *** POLINOMIO CANDIDATO grado 3 ***")

    # Paso 5: Prueba hipotesis para k=3: theta = 7 - sqrt(6)?
    if k == 3:
        hyp = 7.0 - math.sqrt(6)
        print(f"\n  HIPÓTESIS k=3: theta = 7 - √6 ≈ {hyp:.8f}")
        print(f"  Diff con theta medido: {abs(theta_val - hyp):.8f}")
        # poly: (x-7)^2 = 6 => x^2 - 14x + 43 = 0
        v = theta_val**2 - 14*theta_val + 43
        print(f"  x² - 14x + 43 evaluado en theta: {v:.8f}")

        # Hipotesis alternativa: theta = (9+sqrt(r))/2?
        print(f"\n  Búsqueda sistemática (a+sqrt(d))/2 o (a-sqrt(d))/2 con a,d enteros:")
        for sign in [+1, -1]:
            for a in range(7, 12):
                for d in range(1, 30):
                    val_hyp = (a + sign * math.sqrt(d)) / 2.0
                    if abs(val_hyp - theta_val) < 0.005:
                        print(f"    theta ≈ ({a} {'+' if sign>0 else '-'} √{d})/2 = {val_hyp:.6f}  diff={abs(val_hyp-theta_val):.6f}")

    # Paso 6: Prueba hipotesis para k=2: theta = 6 - something?
    if k == 2:
        print(f"\n  Búsqueda sistemática (a+sqrt(d))/2 o (a-sqrt(d))/2 con a,d enteros:")
        for sign in [+1, -1]:
            for a in range(10, 14):
                for d in range(1, 50):
                    val_hyp = (a + sign * math.sqrt(d)) / 2.0
                    if abs(val_hyp - theta_val) < 0.005:
                        print(f"    theta ≈ ({a} {'+' if sign>0 else '-'} √{d})/2 = {val_hyp:.6f}  diff={abs(val_hyp-theta_val):.6f}")

    print(f"\nTiempo total k={k}: {time.time()-t0:.1f}s", flush=True)

# ─── Resumen del patrón algebraico ───────────────────────────────────────────
print(f"\n\n{'='*65}")
print(f"PATRÓN ALGEBRAICO theta_max_UNSAT(k) para N=8:")
print(f"{'='*65}")
print(f"  k=6: θ = 1                     poly: x - 1 = 0")
print(f"  k=5: θ = √5 ≈ 2.236            poly: x² - 5 = 0")
print(f"  k=4: θ = (11-√17)/2 ≈ 3.438   poly: x² - 11x + 26 = 0")
print(f"  k=3: θ = ?  ≈ 4.548            poly: ???")
print(f"  k=2: θ = ?  ≈ 5.685            poly: ???")
print()
print(f"Observación: los polinomios conocidos tienen discriminante = número primo")
print(f"  x² - 5 = 0: disc = 0 (no aplica) vs k=5 theta = sqrt(5)")
print(f"  x² - 11x + 26 = 0: disc = 121 - 104 = 17 (primo)")
print(f"  Conjetura: k=3 tiene poly cuadrático con discriminante primo.")
