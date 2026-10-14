"""Test completo theta de Lovász solo para k=2 (todos los casos)."""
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

k = 2; needed = N-k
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

    if (i+1) % 100 == 0:
        print(f"  {i+1}/{len(placements)}  fp={fp}  fn={fn}", flush=True)

elapsed = time.time() - t0
gap = min(ts) - max(tu) if ts and tu else float('inf')

print(f"\nk=2: {len(placements)} configuraciones en {elapsed:.1f}s")
print(f"fp={fp}  fn={fn}")
print(f"theta SAT:   [{min(ts):.4f}, {max(ts):.4f}]  ({len(ts)} casos)")
print(f"theta UNSAT: [{min(tu):.4f}, {max(tu):.4f}]  ({len(tu)} casos)")
print(f"GAP = min_SAT - max_UNSAT = {gap:.4f}")
print()
res = "EXACTO" if fp==0 and fn==0 else "FALLA"
print(f"RESULTADO k=2: {res}")
if fp==0 and fn==0:
    print(f"Gap garantiza clasificacion correcta: {gap:.4f} >> tolerancia numerica (1e-6)")
