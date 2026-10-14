"""
validate_qc.py — Valida queens_complete.dll (C): correctitud + velocidad real.

1. Correctitud: la solución devuelta es un tablero N-Queens válido que respeta las
   reinas fijas (vs verificación directa + referencia MRV Python para SAT/UNSAT).
2. Velocidad: tiempos REALES en C (este es el solver del demo para N grande).
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import ctypes, os, random, time, statistics

DLL=os.path.join(os.path.dirname(os.path.dirname(__file__)),"01_solver","queens_complete.dll")
_I=ctypes.c_int; _IP=ctypes.POINTER(ctypes.c_int); _U64=ctypes.c_uint64
lib=ctypes.CDLL(DLL)
lib.qc_solve.argtypes=[_I,_I,_IP,_IP,ctypes.c_uint32,_I,_I]; lib.qc_solve.restype=_I
lib.qc_get_solution.argtypes=[_IP]; lib.qc_get_solution.restype=None
lib.qc_last_attempts.argtypes=[]; lib.qc_last_attempts.restype=_I
lib.qc_last_backtracks.argtypes=[]; lib.qc_last_backtracks.restype=ctypes.c_long

def kmin(N):
    return max(2, round(0.431*N-4.92)) if N>28 else {8:2,9:2,10:2,12:3,16:4,20:5,24:6,28:7}.get(N,2)

def gen_start(N,k,rng):
    for _ in range(500):
        rows=list(range(N)); rng.shuffle(rows)
        pl=[]; col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); col[c]=1; d1[r-c+N]=1; d2[r+c]=1
        if ok and len(pl)==k: return pl
    return None

def solve_c(N, fixed, seed, budget=200, maxr=40):
    k=len(fixed)
    rows=(_I*max(1,k))(*[r for r,c in fixed]); cols=(_I*max(1,k))(*[c for r,c in fixed])
    t=time.perf_counter()
    res=lib.qc_solve(N,k,rows,cols,seed,budget,maxr)
    ms=(time.perf_counter()-t)*1000
    out=(_I*N)(); lib.qc_get_solution(out)
    return res, list(out), ms, lib.qc_last_attempts(), lib.qc_last_backtracks()

def verify_solution(N, fixed, sol):
    """La solución es válida y respeta las fijas."""
    fx={r:c for r,c in fixed}
    for r,c in fixed:
        if sol[r]!=c: return False, f"fija ({r},{c}) movida a {sol[r]}"
    cols=set(); d1=set(); d2=set()
    for r in range(N):
        c=sol[r]
        if c<0 or c>=N: return False, f"fila {r} sin columna ({c})"
        if c in cols or (r-c) in d1 or (r+c) in d2: return False, f"conflicto fila {r} col {c}"
        cols.add(c); d1.add(r-c); d2.add(r+c)
    return True, "ok"

def ref_mrv(N, fixed):
    pr={r for r,c in fixed}; cols={c for r,c in fixed}; d1={r-c for r,c in fixed}; d2={r+c for r,c in fixed}
    free=[r for r in range(N) if r not in pr]
    def av(r,cc,cd1,cd2): return [c for c in range(N) if c not in cc and (r-c) not in cd1 and (r+c) not in cd2]
    def bt(rem,cc,cd1,cd2):
        if not rem: return True
        best=None;ba=None
        for r in rem:
            a=av(r,cc,cd1,cd2)
            if ba is None or len(a)<len(ba):
                best=r;ba=a
                if not a: break
        if not ba: return False
        rest=[r for r in rem if r!=best]
        for c in ba:
            if bt(rest,cc|{c},cd1|{best-c},cd2|{best+c}): return True
        return False
    return bt(free,cols,d1,d2)

# 1) correctitud N<=40 vs referencia + verificación de la solución
print("1) Correctitud (N<=40): solución válida + coincide SAT con referencia MRV")
rng=random.Random(7); bad=0; chk=0
for _ in range(500):
    N=rng.randint(8,40); k=rng.randint(1,max(1,kmin(N)-1))
    st=gen_start(N,k,rng)
    if st is None: continue
    chk+=1
    res,sol,ms,att,btk=solve_c(N,st,rng.randrange(1,2**63))
    ref=ref_mrv(N,st)
    if res==1:
        ok,msg=verify_solution(N,st,sol)
        if not ok: bad+=1; print(f"  SOL INVÁLIDA N={N} k={k}: {msg}")
        if not ref: bad+=1; print(f"  C=SAT pero ref=UNSAT N={N} k={k} {st}")
    else:
        if ref: bad+=1; print(f"  C=no-resuelto pero ref=SAT N={N} k={k} {st}")
print(f"   revisados={chk} fallos={bad}\n")

# 2) velocidad real en C (k<K_min), hasta N=4096
print("2) Velocidad REAL en C (k<K_min). budget=200, max_restarts=40")
print(f"{'N':>6}{'k':>7}{'K_min':>7}{'n':>5}  {'%resuelto':>10}{'att_med':>8}{'p50ms':>9}{'p99ms':>9}{'maxms':>9}{'bt_med':>8}")
print("-"*78)
SEED=20261010
CONFIGS=[(100,25),(200,60),(512,180),(1024,350),(2048,150),(2048,700),(4096,300),(4096,1500)]
for N,k in CONFIGS:
    rng=random.Random(SEED)
    ns=200 if N<=512 else (100 if N<=2048 else 50)
    times=[]; atts=[]; bts=[]; solved=tot=0
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        res,sol,ms,att,btk=solve_c(N,st,rng.randrange(1,2**63))
        times.append(ms); atts.append(att); bts.append(btk)
        if res==1: solved+=1
    times.sort(); n=len(times)
    def pct(p): return times[min(int(p*n/100),n-1)]
    flag="✅" if solved==tot else "⚠️"
    print(f"{N:>6}{k:>7}{kmin(N):>7}{tot:>5}  {100*solved/tot:>9.1f}%{statistics.mean(atts):>8.2f}"
          f"{pct(50):>9.3f}{pct(99):>9.3f}{max(times):>9.3f}{statistics.median(bts):>8.0f}  {flag}")
    sys.stdout.flush()
print("\nEstos SÍ son los tiempos del demo (C nativo). WASM ~1.5-3x más lento que esto.")
