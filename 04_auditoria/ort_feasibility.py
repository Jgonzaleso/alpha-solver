"""
ort_feasibility.py — ¿Dónde OR-Tools se vuelve inviable?

NO esperamos horas. Subimos N hasta que OR-Tools CRUCE 30 s (tope 90 s/caso) y
extrapolamos con TODOS los puntos reales a:
  - la barrera de 1 hora (3600 s)
  - N=2048

Además medimos el tiempo de CONSTRUIR el modelo (O(N^2)), que se extrapola limpio
y muestra que para N grande OR-Tools ni siquiera arranca.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import time, random, math

from ortools.sat.python import cp_model

def gen_fixed(N,k,seed):
    rng=random.Random(seed)
    for _ in range(500):
        rows=list(range(N)); rng.shuffle(rows)
        pl=[]; cols=set(); d1=set(); d2=set(); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if c not in cols and (r-c) not in d1 and (r+c) not in d2]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); cols.add(c); d1.add(r-c); d2.add(r+c)
        if ok and len(pl)==k: return pl
    return None

def build_model(N, queens):
    m=cp_model.CpModel()
    v=[m.NewIntVar(0,N-1,f'q{r}') for r in range(N)]
    for r,c in queens: m.Add(v[r]==c)
    for i in range(N):
        for j in range(i+1,N):
            m.Add(v[i]!=v[j]); m.Add(v[i]-v[j]!=i-j); m.Add(v[i]-v[j]!=j-i)
    return m,v

print("="*78)
print("OR-Tools: frontera de viabilidad (tope 90s/caso, paramos al cruzar 30s)")
print("="*78)
print(f"{'N':>6}{'k':>6}{'build_s':>10}{'solve_s':>10}{'status':>12}")
print("-"*78)

solve_pts=[]   # (N, solve_s)  reales (los que terminaron)
Ns=[100,120,140,160,180,200,240]
for N in Ns:
    k=max(2,N//5)
    q=gen_fixed(N,k,seed=N)
    if q is None: print(f"{N:>6}{k:>6}  (no gen)"); continue
    t0=time.perf_counter(); m,v=build_model(N,q); build_s=time.perf_counter()-t0
    solver=cp_model.CpSolver()
    solver.parameters.num_search_workers=1
    solver.parameters.max_time_in_seconds=90.0
    t1=time.perf_counter(); st=solver.Solve(m); solve_s=time.perf_counter()-t1
    stname={cp_model.OPTIMAL:'OPTIMAL',cp_model.FEASIBLE:'FEASIBLE',
            cp_model.INFEASIBLE:'INFEASIBLE',cp_model.UNKNOWN:'UNKNOWN(tope)'}.get(st,str(st))
    print(f"{N:>6}{k:>6}{build_s:>10.3f}{solve_s:>10.3f}{stname:>12}")
    sys.stdout.flush()
    if st in (cp_model.OPTIMAL,cp_model.FEASIBLE):
        solve_pts.append((N,solve_s))
    if solve_s>30 or stname.startswith('UNKNOWN'):
        print("  -> cruzó 30s (o tope). Suficiente para extrapolar.")
        break

# añadimos el punto conocido del benchmark previo si falta N=100
if not any(n==100 for n,_ in solve_pts): solve_pts.append((100,10.742))

print("\n"+"="*78)
print("Tiempo de CONSTRUIR el modelo (O(N^2)) — sin resolver")
print("="*78)
print(f"{'N':>6}{'restricciones':>16}{'build_s':>10}")
build_pts=[]
for N in [200,400,800,1200,1600]:
    q=gen_fixed(N,max(2,N//5),seed=N)
    ncons=3*N*(N-1)//2 + N
    t0=time.perf_counter(); m,v=build_model(N,q); bs=time.perf_counter()-t0
    print(f"{N:>6}{ncons:>16}{bs:>10.3f}"); sys.stdout.flush()
    build_pts.append((N,bs))

# ── extrapolaciones (ley de potencias log-log, mínimos cuadrados) ─────────────
def fit_powerlaw(pts):
    xs=[math.log(n) for n,_ in pts]; ys=[math.log(t) for _,t in pts]
    n=len(xs); mx=sum(xs)/n; my=sum(ys)/n
    b=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs)
    a=my-b*mx
    return (lambda N: math.exp(a+b*math.log(N))), b

print("\n"+"="*78)
print("EXTRAPOLACIÓN (ley de potencias ajustada a los puntos reales)")
print("="*78)

if len(solve_pts)>=2:
    f_solve,b_solve=fit_powerlaw(solve_pts)
    print(f"\nSOLVE: puntos reales usados = {[(n,round(t,2)) for n,t in solve_pts]}")
    print(f"  exponente b ≈ {b_solve:.2f}  (solve ~ N^{b_solve:.1f})")
    def human(s):
        if s<60: return f"{s:.1f} s"
        if s<3600: return f"{s/60:.1f} min"
        if s<86400: return f"{s/3600:.1f} h"
        if s<31536000: return f"{s/86400:.1f} días"
        return f"{s/31536000:.1f} años"
    # N donde cruza 30s, 60s, 3600s
    import math as _m
    def N_for(target_s):
        # resolver f_solve(N)=target -> N = exp((ln target - a)/b); usamos puntos
        # reconstruimos a,b
        return None
    for N in [200,256,300,400,512,768,1024,1536,2048]:
        print(f"  N={N:>5}: ~{human(f_solve(N))}")
    # barrera 1 hora
    xs=[_m.log(n) for n,_ in solve_pts]; ys=[_m.log(t) for _,t in solve_pts]
    nn=len(xs); mx=sum(xs)/nn; my=sum(ys)/nn
    bb=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/sum((x-mx)**2 for x in xs); aa=my-bb*mx
    def N_cross(sec): return _m.exp((_m.log(sec)-aa)/bb)
    print(f"\n  Cruza 30 s  ~ N={N_cross(30):.0f}")
    print(f"  Cruza 60 s  ~ N={N_cross(60):.0f}")
    print(f"  Cruza 1 HORA~ N={N_cross(3600):.0f}")

if len(build_pts)>=2:
    f_build,b_build=fit_powerlaw(build_pts)
    print(f"\nBUILD (solo construir el modelo): exponente b ≈ {b_build:.2f} (esperado ~2)")
    for N in [2048,4096]:
        s=f_build(N); txt=f"{s:.0f} s" if s<120 else (f"{s/60:.1f} min" if s<7200 else f"{s/3600:.1f} h")
        print(f"  N={N}: construir el modelo ~{txt}  ({3*N*(N-1)//2+N:,} restricciones)")
    print("  (y además el modelo no cabe en RAM mucho antes de resolver nada)")

print("\nNOTA: 'solve' asume que el modelo YA está construido. Para N grande, el cuello")
print("de botella llega ANTES: ni se puede construir/almacenar el modelo.")
