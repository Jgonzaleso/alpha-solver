"""
characterize_hard.py — Caracteriza la zona k >= K_min (donde pueden existir UNSAT).

Dos preguntas:
  A) En N=256 (donde el solver IS exacto SÍ corre y certifica SAT/UNSAT), ¿los casos
     que qc_solve (MRV+reinicios) NO resuelve son UNSAT reales? Es decir: ¿qc da algún
     FALSO no-resuelto sobre una instancia SAT? (no debería, o sería un problema)
  B) Para N grande, ¿con qué frecuencia qc agota los reinicios al cruzar K_min? Eso
     marca la frontera donde el demo debe decir "probable UNSAT / caso difícil".

Barrido de k alrededor de K_min(N) ~ 0.43 N.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import ctypes, os, random, time, statistics

SOLVER=os.path.join(os.path.dirname(os.path.dirname(__file__)),"01_solver")
_I=ctypes.c_int; _IP=ctypes.POINTER(_I)

# qc (completación MRV+reinicios)
qc=ctypes.CDLL(os.path.join(SOLVER,"queens_complete.dll"))
qc.qc_solve.argtypes=[_I,_I,_IP,_IP,ctypes.c_uint32,_I,_I]; qc.qc_solve.restype=_I
qc.qc_last_attempts.argtypes=[]; qc.qc_last_attempts.restype=_I

# IS exacto (certifica SAT/UNSAT, solo N<=256)
ex=ctypes.CDLL(os.path.join(SOLVER,"alpha_general.dll"))
ex.alpha_build_general.argtypes=[_I,_I,_IP,_IP,_I]; ex.alpha_build_general.restype=_I
ex.alpha_solve_general.argtypes=[]; ex.alpha_solve_general.restype=_I

def kmin(N): return max(2, round(0.431*N-4.92))

def gen_start(N,k,rng):
    for _ in range(2000):
        rows=list(range(N)); rng.shuffle(rows)
        pl=[]; col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); col[c]=1; d1[r-c+N]=1; d2[r+c]=1
        if ok and len(pl)==k: return pl
    return None

def qc_solve(N, fixed, seed, budget=500, maxr=100):
    k=len(fixed)
    rows=(_I*max(1,k))(*[r for r,c in fixed]); cols=(_I*max(1,k))(*[c for r,c in fixed])
    t=time.perf_counter(); res=qc.qc_solve(N,k,rows,cols,seed&0xffffffff,budget,maxr)
    return res, (time.perf_counter()-t)*1000, qc.qc_last_attempts()

def exact_sat(N, fixed):
    """IS exacto: SAT <=> alpha == n_vars. Devuelve True/False o None si build overflow."""
    pr={r for r,c in fixed}; pc={c for r,c in fixed}; pd1={r-c for r,c in fixed}; pd2={r+c for r,c in fixed}
    free=[r for r in range(N) if r not in pr]; nv=len(free); nvals=N
    dom=[0]*(nv*nvals)
    for vi,r in enumerate(free):
        for a in range(N):
            if a not in pc and (r-a) not in pd1 and (r+a) not in pd2: dom[vi*nvals+a]=1
    confs=[]
    for vi in range(nv):
        ri=free[vi]
        for vj in range(vi+1,nv):
            dr=abs(ri-free[vj])
            for a in range(N):
                if not dom[vi*nvals+a]: continue
                for b in (a,a-dr,a+dr):
                    if 0<=b<N and dom[vj*nvals+b]: confs.append((vi,a,vj,b))
    for vi in range(nv):
        if not any(dom[vi*nvals+a] for a in range(nvals)): return False  # dominio vacío => UNSAT
    da=(_I*len(dom))(*dom); ca=(_I*(len(confs)*4))()
    for i,(vi,a,vj,b) in enumerate(confs): ca[4*i]=vi;ca[4*i+1]=a;ca[4*i+2]=vj;ca[4*i+3]=b
    rc=ex.alpha_build_general(nv,nvals,da,ca,len(confs))
    if rc!=0: return None  # overflow límites DLL
    return ex.alpha_solve_general()==nv

SEED=20261010

# ─── A) N=256: ¿qc da falsos "no-resuelto" sobre instancias SAT? ───────────────
print("="*92)
print("A) N=256 — qc (MRV+reinicios) vs IS exacto (certifica SAT/UNSAT) alrededor de K_min")
print(f"   K_min(256)≈{kmin(256)}")
print("="*92)
print(f"{'k':>6}{'k/N':>7}{'n':>5}  {'exact_SAT%':>11}{'qc_solved%':>11}{'qc_sobre_SAT':>13}{'falso_noresuelto':>17}{'p99ms':>8}")
print("-"*92)
N=256
for k in [90, 105, 120, 150]:
    rng=random.Random(SEED)
    tot=0; exact_sat_cnt=0; qc_solved=0; qc_solved_on_sat=0; false_unsolved=0
    overflow=0; times=[]; sat_total=0
    ns=25
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        esat=exact_sat(N,st)
        if esat is None: overflow+=1; continue
        tot+=1
        if esat: sat_total+=1
        res,ms,att=qc_solve(N,st,rng.randrange(1,2**31))
        times.append(ms)
        if res==1: qc_solved+=1
        if esat and res==1: qc_solved_on_sat+=1
        if esat and res!=1: false_unsolved+=1   # ¡esto sería un problema!
    if tot==0:
        print(f"{k:>6}{k/N:>7.2f}{tot:>5}  (sin muestras / overflow={overflow})"); continue
    times.sort(); p99=times[min(int(0.99*len(times)),len(times)-1)]
    qc_on_sat = f"{qc_solved_on_sat}/{sat_total}" if sat_total else "0/0"
    print(f"{k:>6}{k/N:>7.2f}{tot:>5}  {100*sat_total/tot:>10.1f}%{100*qc_solved/tot:>10.1f}%"
          f"{qc_on_sat:>13}{false_unsolved:>17}{p99:>8.2f}")
    sys.stdout.flush()
print("  (falso_noresuelto debe ser 0: qc nunca debe fallar en una instancia realmente SAT)")

# ─── B) N grande: frecuencia de "agota reinicios" al cruzar K_min ──────────────
print("\n"+"="*92)
print("B) N grande — qc: %resuelto y tiempo al barrer k alrededor de K_min (sin oráculo)")
print("   'no_resuelto' = agotó 100 reinicios => PROBABLE UNSAT o caso genuinamente duro")
print("="*92)
print(f"{'N':>6}{'k':>7}{'k/N':>7}{'K_min':>7}{'n':>5}  {'qc_resuelto%':>13}{'att_med':>8}{'p50ms':>9}{'p99ms':>9}")
print("-"*92)
for N in (512, 1024):
    km=kmin(N)
    for frac in (0.30, 0.40, km/N, 0.45):
        k=int(frac*N)
        rng=random.Random(SEED)
        ns=30
        solved=tot=0; atts=[]; times=[]
        for _ in range(ns):
            st=gen_start(N,k,rng)
            if st is None: continue
            tot+=1
            res,ms,att=qc_solve(N,st,rng.randrange(1,2**31),budget=500,maxr=100)
            times.append(ms); atts.append(att)
            if res==1: solved+=1
        if tot==0:
            print(f"{N:>6}{k:>7}{frac:>7.2f}{km:>7}{tot:>5}  (sin muestras generables)"); continue
        times.sort(); p50=times[len(times)//2]; p99=times[min(int(0.99*len(times)),len(times)-1)]
        print(f"{N:>6}{k:>7}{k/N:>7.2f}{km:>7}{tot:>5}  {100*solved/tot:>12.1f}%{statistics.mean(atts):>8.2f}{p50:>9.2f}{p99:>9.2f}")
        sys.stdout.flush()
print("\nInterpretación: donde qc_resuelto% < 100 empieza la zona dura (k>=K_min).")
print("El demo: en esa zona, mostrar 'probable sin solución' tras agotar reinicios (honesto).")
