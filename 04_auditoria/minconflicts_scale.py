"""
minconflicts_scale.py — El algoritmo correcto para completar tableros GRANDES.

CONTEXTO:
  - Aleatorio greedy puro: 0% éxito (se pinta en esquinas). Verificado.
  - Grafo de conflictos + DLL: tope en N~256 (MAX_VARS) y aristas O(n_vars^2*N).
  - min-conflicts (búsqueda local por reparación): el método clásico que resuelve
    N-Queens para millones de reinas en tiempo ~lineal, SIN construir grafo, SIN tablas.

ESTRATEGIA HÍBRIDA (la que pidió el usuario, corregida):
  1. min-conflicts desde las reinas del usuario (reinas fijas no se mueven).
  2. Si converge (0 conflictos) -> SAT, solución instantánea. (zona k<K_min)
  3. Si no converge en max_steps con varios restarts -> PROBABLE UNSAT -> exacto.

MIDE: % éxito, tiempo, pasos, escala hasta N=8192, para k<K_min.
Reinas fijas: NUNCA se mueven (es completación, no N-Queens desde cero).
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import random, time, statistics

def kmin(N):
    return max(2, round(0.431*N-4.92)) if N>28 else {8:2,9:2,10:2,12:3,16:4,20:5,24:6,28:7}.get(N,2)

def gen_start(N, k, rng):
    for _ in range(500):
        rows=list(range(N)); rng.shuffle(rows)
        pl=[]; col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); col[c]=1; d1[r-c+N]=1; d2[r+c]=1
        if ok and len(pl)==k: return pl
    return None

def min_conflicts(N, fixed, rng, max_steps, restarts=3):
    """Completación por min-conflicts. Reinas 'fixed' no se mueven.
    Retorna (ok, pasos_totales)."""
    fixed_rows={r for r,c in fixed}
    free=[r for r in range(N) if r not in fixed_rows]
    total_steps=0
    for attempt in range(restarts):
        colc=[0]*N; d1c=[0]*(2*N); d2c=[0]*(2*N); pos={}
        for r,c in fixed:
            pos[r]=c; colc[c]+=1; d1c[r-c+N]+=1; d2c[r+c]+=1
        # init free: greedy min-conflict con muestreo (no escanear N entero en init)
        rng.shuffle(free)
        for r in free:
            # muestrear min(N, 32) columnas al azar + elegir la de menos conflicto
            bestv=None; best=[]
            cand = range(N) if N<=64 else rng.sample(range(N), 32)
            for c in cand:
                v=colc[c]+d1c[r-c+N]+d2c[r+c]
                if bestv is None or v<bestv: bestv=v; best=[c]
                elif v==bestv: best.append(c)
            c=rng.choice(best); pos[r]=c; colc[c]+=1; d1c[r-c+N]+=1; d2c[r+c]+=1

        def conf(r):
            c=pos[r]; return (colc[c]-1)+(d1c[r-c+N]-1)+(d2c[r+c]-1)
        # conjunto de filas libres en conflicto
        confset=[r for r in free if conf(r)>0]
        steps=0
        while confset and steps<max_steps:
            steps+=1; total_steps+=1
            r=confset[rng.randrange(len(confset))]
            cold=pos[r]
            colc[cold]-=1; d1c[r-cold+N]-=1; d2c[r+cold]-=1
            # mejor columna (muestreo para N grande)
            bestv=None; best=[]
            cand = range(N) if N<=64 else rng.sample(range(N), 32)
            for c in cand:
                v=colc[c]+d1c[r-c+N]+d2c[r+c]
                if bestv is None or v<bestv: bestv=v; best=[c]
                elif v==bestv: best.append(c)
            c=rng.choice(best); pos[r]=c; colc[c]+=1; d1c[r-c+N]+=1; d2c[r+c]+=1
            # recomputar confset periódicamente (barato: cada ~sqrt(N) pasos)
            if steps % max(1,int(N**0.5))==0:
                confset=[rr for rr in free if conf(rr)>0]
            else:
                # actualización local: re-chequear r y vecinos en misma col/diag es caro;
                # mantener r si sigue en conflicto
                confset=[rr for rr in confset if rr!=r or conf(r)>0]
                if conf(r)>0 and r not in confset: confset.append(r)
        # verificación final completa
        confset=[r for r in free if conf(r)>0]
        if not confset:
            return True, total_steps
    return False, total_steps

print("="*88)
print("min-conflicts — completación de tableros grandes (k<K_min), SIN grafo, SIN tablas")
print("="*88)
print(f"{'N':>6}{'k':>7}{'K_min':>7}{'k/N':>6}{'n':>5}  {'%exito':>8}{'p50ms':>9}{'p99ms':>9}{'maxms':>9}{'pasos_med':>10}")
print("-"*88)
SEED=2026_10_10
CONFIGS=[
    (100,10),(100,25),(200,20),(200,60),(512,50),(512,180),
    (1024,80),(1024,350),(2048,150),(2048,700),(4096,300),(4096,1500),(8192,500),
]
for N,k in CONFIGS:
    rng=random.Random(SEED); km=kmin(N)
    ns = 50 if N<=512 else (25 if N<=2048 else 10)
    ms_list=[]; steps_list=[]; ok_cnt=tot=0
    max_steps = 8*N + 2000
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        t=time.perf_counter(); ok,steps=min_conflicts(N,st,rng,max_steps,restarts=4)
        ms_list.append((time.perf_counter()-t)*1000); steps_list.append(steps)
        if ok: ok_cnt+=1
    ms_list.sort(); n=len(ms_list)
    def pct(p): return ms_list[min(int(p*n/100),n-1)]
    flag="✅" if ok_cnt==tot else ("⚠️" if ok_cnt>=0.95*tot else "❌")
    print(f"{N:>6}{k:>7}{km:>7}{k/N:>6.2f}{tot:>5}  {100*ok_cnt/tot:>7.1f}%{pct(50):>9.2f}{pct(99):>9.2f}{max(ms_list):>9.2f}{statistics.median(steps_list):>10.0f} {flag}")
    sys.stdout.flush()

print("\nSi %exito=100 y tiempos bajos para k<K_min -> ESTE es el solver del demo grande.")
print("El grafo/DLL queda para N<=256 (donde gana a OR-Tools) y para certificar UNSAT.")
