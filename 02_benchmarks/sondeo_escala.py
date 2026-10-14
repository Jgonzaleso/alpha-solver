"""
sondeo_escala.py
================
Sondeo rápido: ¿en qué N empieza OR-Tools a tardar segundos?
Prueba 20 instancias random con k≈0.4N por cada N.
Solo mide tiempos — no espera más de 60s por instancia.
"""
import sys, time, random
sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
from collections import defaultdict
from ortools.sat.python import cp_model

TIMEOUT = 60.0

def build_board(N):
    adj = defaultdict(set)
    for r1 in range(N):
        for c1 in range(N):
            for c2 in range(N):
                if c2 != c1: adj[(r1,c1)].add((r1,c2))
            for r2 in range(N):
                if r2 != r1: adj[(r1,c1)].add((r2,c1))
            for d in range(1, N):
                for dr,dc in [(d,d),(d,-d),(-d,d),(-d,-d)]:
                    r2,c2=r1+dr,c1+dc
                    if 0<=r2<N and 0<=c2<N:
                        adj[(r1,c1)].add((r2,c2))
    all_cells = frozenset((r,c) for r in range(N) for c in range(N))
    closed = {v: frozenset(adj[v]|{v}) for v in all_cells}
    return all_cells, adj, closed

def random_placement(N, k, rng):
    rows=rng.sample(range(N),k); rows.sort()
    cols=set(); d1=set(); d2=set(); placed=[]
    for r in rows:
        av=[c for c in range(N) if c not in cols and (r-c) not in d1 and (r+c) not in d2]
        if not av: return None
        c=rng.choice(av); cols.add(c); d1.add(r-c); d2.add(r+c); placed.append((r,c))
    return tuple(placed)

def ort_solve(N, qp, timeout=TIMEOUT):
    model = cp_model.CpModel()
    q = [model.new_int_var(0,N-1,f'q{i}') for i in range(N)]
    model.add_all_different(q)
    model.add_all_different([q[i]+i for i in range(N)])
    model.add_all_different([q[i]-i for i in range(N)])
    for r,c in qp: model.add(q[r]==c)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.max_time_in_seconds = timeout
    solver.parameters.log_search_progress = False
    t0=time.perf_counter()
    status=solver.solve(model)
    elapsed=time.perf_counter()-t0
    labels={cp_model.INFEASIBLE:'UNSAT',cp_model.OPTIMAL:'SAT',
            cp_model.FEASIBLE:'SAT',cp_model.UNKNOWN:'TO'}
    return labels.get(status,'?'), elapsed, int(solver.num_branches)

print(f"{'N':>5} {'k':>4}  {'#SAT':>5} {'#UNSAT':>7} {'#TO':>5}  "
      f"{'t_mean':>8} {'t_max':>8} {'br_max':>9} {'%UNSAT':>7}")
print("-"*78)

for N in [24, 28, 32, 36, 40, 48, 56, 64]:
    k = round(0.4*N)
    all_cells, adj, closed = build_board(N)
    rng = random.Random(42)
    times=[]; results=[]; branches=[]
    n_sat=0; n_unsat=0; n_to=0
    attempts=0
    while len(times) < 20 and attempts < 500:
        attempts+=1
        q=random_placement(N,k,rng)
        if q is None: continue
        s,t,br=ort_solve(N,list(q))
        times.append(t); results.append(s); branches.append(br)
        if s=='SAT': n_sat+=1
        elif s=='UNSAT': n_unsat+=1
        else: n_to+=1

    if not times: continue
    mu=sum(times)/len(times); mx=max(times); br_mx=max(branches)
    total_dec = n_sat + n_unsat  # instancias decididas (no TO)
    pct_unsat = 100.0*n_unsat/len(times) if times else 0
    print(f"{N:>5} {k:>4}  {n_sat:>5} {n_unsat:>7} {n_to:>5}  "
          f"{mu:>8.3f} {mx:>8.3f} {br_mx:>9} {pct_unsat:>6.1f}%", flush=True)
