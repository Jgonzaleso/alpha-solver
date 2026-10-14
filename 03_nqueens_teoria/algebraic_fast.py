"""
Versión rápida de algebraic_extremos.py.

Para k=2 y k=3 (N=8):
  - Usa eps=1e-4 para scan rápido (10x más veloz)
  - Solo refina con eps=1e-10 la config ganadora
  - Busca poly min de grado 2 (coef ±100) en O(1s)

Resultado esperado:
  k=3: identificar theta_max con precisión 4 decimales
  k=2: id theta_max, buscar poly x² + bx + c = 0
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import numpy as np
import cvxpy as cp
from collections import defaultdict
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

def gen_partial_placements(n, k):
    placements = []
    def bt(row, cols, d1, d2, placed):
        if len(placed) == k:
            placements.append(tuple(placed)); return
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
            if v not in excl: bt(ri+1, cnt+1, excl | adj[v])
        bt(ri+1, cnt, excl)
    bt(0, 0, set())
    return best[0]

def lovasz_theta(avail, adj, eps=1e-4, max_iters=5000):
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
        prob.solve(solver=cp.SCS, verbose=False, eps=eps, max_iters=max_iters)
        return float(prob.value) if prob.value is not None else 0.0
    except: return 0.0

cells, all_cells, closed, adj = setup(N)
soluciones = solve_nqueens(N)

for k in [3, 2]:
    needed = N - k
    print(f"\n{'='*60}")
    print(f"k = {k}  (needed = {needed}, busco theta_max_UNSAT)")
    print(f"{'='*60}")

    t0 = time.time()
    placements = gen_partial_placements(N, k)
    print(f"Total placements: {len(placements)}", flush=True)

    # Paso 1: Scan rápido (eps=1e-4, max_iters=5000)
    max_th = 0.0; max_queens = None; sdp_count = 0

    for i, queens in enumerate(placements):
        if i % 1000 == 0 and i > 0:
            print(f"  [{i}/{len(placements)}] max_th={max_th:.4f}  sdps={sdp_count}", flush=True)

        avail = all_cells - frozenset().union(*[closed[q] for q in queens])
        real = any(all(q in sol for q in queens) for sol in soluciones)
        if real: continue

        al = alpha_rows(avail, adj)
        if al <= needed - 2: continue   # pre-filtro: theta < needed-1

        th = lovasz_theta(avail, adj, eps=1e-4, max_iters=8000)
        sdp_count += 1
        if th > max_th:
            max_th = th; max_queens = queens

    print(f"\nScan completado: {sdp_count} SDPs en {time.time()-t0:.1f}s")
    print(f"theta_max_UNSAT (eps=1e-4) = {max_th:.6f}")
    print(f"Config max: {max_queens}", flush=True)

    if max_queens is None:
        print("ERROR: no se encontró config UNSAT"); continue

    # Paso 2: Alta precisión en la config ganadora
    avail_max = all_cells - frozenset().union(*[closed[q] for q in max_queens])
    print(f"\nRefinando con eps=1e-10...", flush=True)

    t1 = time.time()
    theta_hp = lovasz_theta(avail_max, adj, eps=1e-10, max_iters=500000)
    print(f"theta_hp (eps=1e-10) = {theta_hp:.12f}  [{time.time()-t1:.1f}s]")

    # Paso 3: Estructura del grafo residual
    nodes = sorted(avail_max); n_g = len(nodes); idx = {v:i for i,v in enumerate(nodes)}
    A = np.zeros((n_g, n_g), dtype=int)
    for v in avail_max:
        for u in adj[v] & avail_max:
            A[idx[v], idx[u]] = 1
    degs = list(A.sum(axis=1).astype(int))
    edges = sum(degs) // 2
    eigvals = sorted(np.linalg.eigvalsh(A.astype(float)).tolist())
    print(f"\nGrafo residual: n={n_g}, e={edges}")
    print(f"  Grados (sorted): {sorted(degs)}")
    print(f"  Autovalores: {[round(e,5) for e in eigvals]}")
    print(f"  α = {alpha_rows(avail_max, adj)}")

    # Paso 4: Búsqueda de polinomio mínimo grado 2
    # x^2 + bx + c = 0  =>  c = -theta^2 - b*theta
    # Para cada b entero en ±100, redondea c y verifica
    theta_val = theta_hp
    th2 = theta_val**2
    print(f"\nBúsqueda poly mínimo grado 2 (coef ±100):")
    candidates = []
    for b in range(-100, 101):
        c_exact = -th2 - b * theta_val
        for c in [round(c_exact - 0.5), round(c_exact), round(c_exact + 0.5)]:
            val = th2 + b * theta_val + c
            if abs(val) < 0.005:
                disc = b*b - 4*c
                if disc >= 0:
                    sqrtd = math.sqrt(disc)
                    r1 = (-b + sqrtd) / 2
                    r2 = (-b - sqrtd) / 2
                    candidates.append((abs(val), b, c, r1, r2, disc))

    if candidates:
        candidates.sort()
        for av, b, c, r1, r2, disc in candidates[:5]:
            print(f"  x^2 + {b}x + {c} = 0  |p(theta)|={av:.6f}  disc={disc}  raices=[{r1:.6f}, {r2:.6f}]")
            sqrtd = math.sqrt(disc) if disc >= 0 else 0
            if disc > 0:
                r_close = r1 if abs(r1-theta_val) < abs(r2-theta_val) else r2
                sign_str = "-" if r_close < (-b)/2 else "+"
                a_str = -b
                b_str = int(round(sqrtd**2))
                print(f"    theta ≈ ({a_str} {sign_str} sqrt({b_str}))/2 = {r_close:.6f}")

        # Verificar el mejor candidato
        av, b, c, r1, r2, disc = candidates[0]
        print(f"\nMEJOR CANDIDATO: x^2 + {b}x + {c} = 0")
        print(f"  disc = {disc}")
        # Verificar irreducibilidad
        from math import gcd
        g = gcd(abs(1), abs(b), abs(c)) if b != 0 else gcd(abs(c), 1)
        print(f"  gcd(1,{b},{c}) = {gcd(gcd(1, abs(b)), abs(c))}")
        sqrt_disc_int = int(round(math.sqrt(disc)))
        if sqrt_disc_int * sqrt_disc_int == disc:
            print(f"  disc={disc} es cuadrado perfecto ({sqrt_disc_int}^2) -> reducible!")
        else:
            print(f"  disc={disc} NO es cuadrado perfecto -> irreducible (algebraico de grado 2)")
        # Forma simbólica
        sqrtd = math.sqrt(disc)
        r_close = r1 if abs(r1-theta_val) < abs(r2-theta_val) else r2
        print(f"  theta = ({-b} {'- ' if r_close<(-b)/2 else '+ '}sqrt({disc}))/2")
        print(f"        = {r_close:.8f}")
        print(f"  theta_medido = {theta_val:.8f}")
        print(f"  diff = {abs(r_close - theta_val):.2e}")
    else:
        print("  No se encontró poly grado 2 con |p(theta)|<0.005 y coef ±100")
        # Intentar con tolerancia mayor
        for b in range(-100, 101):
            c_exact = -th2 - b * theta_val
            c = round(c_exact)
            val = th2 + b * theta_val + c
            if abs(val) < 0.05:
                disc = b*b - 4*c
                sqrtd = math.sqrt(max(disc,0))
                r1 = (-b + sqrtd) / 2; r2 = (-b - sqrtd) / 2
                print(f"  (tol=0.05) x^2+{b}x+{c}=0  |p|={abs(val):.4f}  disc={disc}")

    print(f"\nTiempo total k={k}: {time.time()-t0:.1f}s", flush=True)

print("\n\n" + "="*60)
print("RESUMEN PATRON ALGEBRAICO:")
print("  k=6: theta=1        poly: x-1")
print("  k=5: theta=sqrt(5)  poly: x^2-5")
print("  k=4: theta=(11-sqrt(17))/2  poly: x^2-11x+26")
print("  k=3: theta=?        poly: pendiente arriba")
print("  k=2: theta=?        poly: pendiente arriba")
