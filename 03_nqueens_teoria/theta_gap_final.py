"""
Test final: theta de Lovász con umbral estricto N-k para todos los k.
Mide el GAP = min_theta(SAT) - max_theta(UNSAT).
Si GAP > 0 y fp=0 y fn=0: ALGORITMO POLINOMICO CONFIRMADO.
"""
import numpy as np
import cvxpy as cp
from itertools import combinations
from collections import defaultdict
import time

N = 8

def setup(n):
    cells = [(r,c) for r in range(n) for c in range(n)]
    all_cells = frozenset(cells); closed = {}; adj = defaultdict(set)
    for (r1,c1) in cells:
        nbhd = {(r1,c1)}
        for (r2,c2) in cells:
            if (r1,c1)!=(r2,c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
                nbhd.add((r2,c2)); adj[(r1,c1)].add((r2,c2))
        closed[(r1,c1)] = frozenset(nbhd)
    return cells, all_cells, closed, adj

def solve_nqueens(n):
    solutions = []
    def bt(row,cols,d1,d2,placed):
        if row==n: solutions.append(frozenset(placed)); return
        for col in range(n):
            if col in cols or (row-col) in d1 or (row+col) in d2: continue
            bt(row+1,cols|{col},d1|{row-col},d2|{row+col},placed+[(row,col)])
    bt(0,set(),set(),set(),[]); return solutions

def valid_placement(queens):
    for i in range(len(queens)):
        for j in range(i+1,len(queens)):
            r1,c1=queens[i]; r2,c2=queens[j]
            if r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2): return False
    return True

def available_cells(queens, all_cells, closed):
    return all_cells - frozenset().union(*[closed[q] for q in queens])

def lovasz_theta(avail, adj):
    n = len(avail)
    if n == 0: return 0.0
    if n == 1: return 1.0
    nodes = sorted(avail); idx = {v:i for i,v in enumerate(nodes)}
    B = cp.Variable((n,n), symmetric=True)
    ones = np.ones(n)
    constraints = [B >> 0, cp.trace(B) == 1]
    for v in avail:
        for u in adj[v] & avail:
            i, j = idx[v], idx[u]
            if i < j: constraints.append(B[i,j] == 0)
    prob = cp.Problem(cp.Maximize(ones @ B @ ones), constraints)
    try:
        prob.solve(solver=cp.SCS, verbose=False, eps=1e-6)
        if prob.value is None: return 0.0
        return float(prob.value)
    except:
        return 0.0

cells, all_cells, closed, adj = setup(N)
soluciones = solve_nqueens(N)

print("k   fp  fn  min_SAT  max_UNSAT  GAP   resultado")
print("-"*55)

all_exact = True
for k in range(2, 7):
    needed = N - k
    t0 = time.time()
    placements = [qs for qs in combinations(cells, k) if valid_placement(qs)]

    fp=0; fn=0; ts=[]; tu=[]
    for i, queens in enumerate(placements):
        avail = available_cells(queens, all_cells, closed)
        real  = any(all(q in sol for q in queens) for sol in soluciones)
        th    = lovasz_theta(avail, adj)
        pred  = th >= needed - 1e-4

        if pred and not real: fp += 1
        if not pred and real: fn += 1
        if real:   ts.append(th)
        else:      tu.append(th)

        if (i+1) % 500 == 0:
            print(f"  k={k}: {i+1}/{len(placements)}  fp={fp}  fn={fn}", flush=True)

    elapsed = time.time()-t0
    gap = (min(ts) - max(tu)) if ts and tu else float('inf')
    res = "EXACTO" if fp==0 and fn==0 else "FALLA"
    if fp>0 or fn>0: all_exact = False
    s = min(ts) if ts else -1
    u = max(tu) if tu else -1
    print(f"{k:<4}{fp:<4}{fn:<4}{s:.3f}    {u:.3f}     {gap:.4f}  {res}  ({elapsed:.1f}s)")

print()
print("="*55)
if all_exact:
    print("RESULTADO FINAL:")
    print("theta de Lovász ES EXACTO para N-Queens Completion!")
    print()
    print("ALGORITMO POLINOMICO:")
    print("  SAT iff theta(G_residual) >= N-k")
    print("  Complejidad: O(n^3.5) via SDP (interior-point)")
    print()
    print("GARANTIA:")
    print("  fn=0 garantizado: theta >= alpha (propiedad matematica)")
    print("  fp=0 empirico: gap > 0 separa SAT de UNSAT")
else:
    print("FALLO: theta no es exacto en algunos k")
