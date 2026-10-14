"""
reverify_demo_zone.py — Re-verificación LIMPIA de la zona demo con alpha_solve_general.
Objetivo: confirmar que para k < K_min TODO es SAT (100%) y rápido, ahora que
descartamos el buggy alpha_solve_sat.

Compara también contra K_min teórico: si aparece un UNSAT en k<K_min es
- un bug residual, o
- K_min sobreestimado.
En ambos casos lo verificamos con un BT MRV independiente.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import ctypes, os, time, random, statistics

REYNAS = r"C:\Users\PC\Desktop\REYNAS"
DLL = os.path.join(REYNAS, "VIRAL_LAUNCH", "01_solver", "alpha_general.dll")
_I = ctypes.c_int; _IP = ctypes.POINTER(ctypes.c_int)
lib = ctypes.CDLL(DLL)
lib.alpha_build_general.argtypes=[_I,_I,_IP,_IP,_I]; lib.alpha_build_general.restype=_I
lib.alpha_solve_general.argtypes=[]; lib.alpha_solve_general.restype=_I
lib.alpha_nodes_general.argtypes=[]; lib.alpha_nodes_general.restype=ctypes.c_uint64

def kmin(N):
    _K={8:2,9:2,10:2,12:3,16:4,20:5,24:6,28:7,32:9,40:12,50:17,64:23,
        100:38,200:81,500:210}
    return _K.get(N, max(2, round(0.431*N-4.92)))

def gen_queens(N,k,rng):
    for _ in range(500):
        rows=list(range(N)); rng.shuffle(rows)
        pl,cols,d1,d2=[],set(),set(),set(); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if c not in cols and (r-c) not in d1 and (r+c) not in d2]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); cols.add(c); d1.add(r-c); d2.add(r+c)
        if ok and len(pl)==k: return pl
    return None

def build(N,q):
    pr={r for r,c in q}; pc={c for r,c in q}; pd1={r-c for r,c in q}; pd2={r+c for r,c in q}
    fr=[r for r in range(N) if r not in pr]; nv=len(fr); nvals=N
    dom=[0]*(nv*nvals)
    for vi,r in enumerate(fr):
        for a in range(N):
            if a not in pc and (r-a) not in pd1 and (r+a) not in pd2: dom[vi*nvals+a]=1
    confs=[]
    for vi in range(nv):
        ri=fr[vi]
        for vj in range(vi+1,nv):
            dr=abs(ri-fr[vj])
            for a in range(N):
                if not dom[vi*nvals+a]: continue
                for b in (a,a-dr,a+dr):
                    if 0<=b<N and dom[vj*nvals+b]: confs.append((vi,a,vj,b))
    return nv,nvals,dom,confs,fr

def solve_general(N,q):
    nv,nvals,dom,confs,fr=build(N,q)
    for vi in range(nv):
        if not any(dom[vi*nvals+a] for a in range(nvals)): return False,0,0.0,nv
    da=(ctypes.c_int*len(dom))(*dom); ca=(ctypes.c_int*(len(confs)*4))()
    for i,(vi,a,vj,b) in enumerate(confs): ca[4*i]=vi;ca[4*i+1]=a;ca[4*i+2]=vj;ca[4*i+3]=b
    rc=lib.alpha_build_general(nv,nvals,da,ca,len(confs))
    if rc!=0:   # 🔴 build falló (overflow límites DLL). No correr solve (daría estado stale).
        raise RuntimeError(f"build rc={rc} N={N} nv={nv} nvals={nvals} confs={len(confs)}")
    t=time.perf_counter(); alpha=lib.alpha_solve_general(); ms=(time.perf_counter()-t)*1000
    return (alpha==nv), lib.alpha_nodes_general(), ms, nv

def mrv_bt(N,q,timeout_ms=20000):
    pr={r for r,c in q}; cols={c for r,c in q}; d1={r-c for r,c in q}; d2={r+c for r,c in q}
    free=[r for r in range(N) if r not in pr]; t0=time.perf_counter()
    def av(r,cc,cd1,cd2): return [c for c in range(N) if c not in cc and (r-c) not in cd1 and (r+c) not in cd2]
    def bt(rem,cc,cd1,cd2):
        if (time.perf_counter()-t0)*1000>timeout_ms: raise TimeoutError
        if not rem: return True
        best=None;bestav=None
        for r in rem:
            a=av(r,cc,cd1,cd2)
            if bestav is None or len(a)<len(bestav):
                best=r;bestav=a
                if not a: break
        if not bestav: return False
        rest=[r for r in rem if r!=best]
        for c in bestav:
            cc.add(c);cd1.add(best-c);cd2.add(best+c)
            if bt(rest,cc,cd1,cd2): return True
            cc.discard(c);cd1.discard(best-c);cd2.discard(best+c)
        return False
    try: return bt(free,set(cols),set(d1),set(d2))
    except TimeoutError: return None

SEED=2026_10_10
TESTS=[
    (30,5,200),(30,7,200),(50,8,150),(50,12,150),(50,16,150),
    (100,10,60),(100,20,60),(100,30,40),(100,37,40),
    (200,10,25),(200,40,25),(200,80,15),
]
print("="*94)
print("RE-VERIFICACIÓN zona demo con alpha_solve_general (SAT ⟺ α==n_vars)")
print(f"DLL: {DLL}")
print("="*94)
print(f"{'N':>5}{'k':>5}{'K_min':>7}{'n':>6}  {'%SAT':>7}  {'p50ms':>8}{'p90ms':>8}{'p99ms':>9}{'maxms':>10}  {'anomalías'}")
print("-"*94)

anomalies_global=[]
for N,k,ns in TESTS:
    rng=random.Random(SEED)
    km=kmin(N); times=[]; sat=0; tot=0; anoms=[]
    for _ in range(ns):
        q=gen_queens(N,k,rng)
        if q is None: continue
        tot+=1
        s,nodes,ms,nv=solve_general(N,q)
        times.append(ms)
        if s: sat+=1
        elif k<km:  # UNSAT en zona garantizada → verificar
            ref=mrv_bt(N,q)
            verdict=("BUG(C-UNSAT,Py-SAT)" if ref is True else
                     "TRUE-UNSAT(K_min bajo)" if ref is False else "Py-timeout")
            anoms.append((q,verdict))
            anomalies_global.append((N,k,q,verdict))
    times.sort(); n=len(times)
    def pct(p): return times[min(int(p*n/100),n-1)] if n else 0
    flag="✅" if (sat==tot and pct(99)<50) else ("⚠️" if sat==tot else "❌")
    print(f"{N:>5}{k:>5}{km:>7}{tot:>6}  {100*sat/tot:>6.1f}%  "
          f"{pct(50):>8.3f}{pct(90):>8.3f}{pct(99):>9.2f}{max(times):>10.2f}  "
          f"{flag} {len(anoms) if k<km else '-'}")
    for q,v in anoms[:3]:
        print(f"        anomalía k<K_min: {v}  {q}")

print("\n"+"="*94)
if not anomalies_global:
    print("✅ RESULTADO: 100% SAT en toda la zona k<K_min. Ninguna anomalía.")
    print("   El 'exponencial / false-UNSAT' anterior era SOLO el bug de alpha_solve_sat.")
else:
    bugs=[a for a in anomalies_global if a[3].startswith("BUG")]
    trueu=[a for a in anomalies_global if a[3].startswith("TRUE")]
    print(f"Anomalías k<K_min: {len(anomalies_global)}  (bugs={len(bugs)}, true-unsat={len(trueu)})")
    if bugs: print("   ❌ QUEDAN BUGS en alpha_solve_general — investigar.")
    if trueu: print("   ⚠️ K_min sobreestimado para esos N — actualizar tabla.")
