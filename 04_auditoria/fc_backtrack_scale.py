"""
fc_backtrack_scale.py — Completación determinista para tableros GRANDES.

Método: backtracking con forward-checking, filas libres en orden MRV estático
(ordenadas por disponibilidad inicial ascendente). SIN grafo de conflictos,
SIN tablas, SIN el DLL. Iterativo (no recursivo) para soportar N=8192 sin
reventar la pila.

Por qué este y no los otros:
  - Aleatorio greedy puro: 0% (se pinta en esquina, no puede deshacer). Refutado.
  - min-conflicts: no convergió bien para N>=200 en Python. Descartado aquí.
  - FC-backtracking: COMPLETO (encuentra solución si existe, certifica UNSAT si no),
    y en zona k<K_min casi nunca retrocede -> ~O(N^2), rápido. Reproducible.

Mide: %éxito, tiempo, nodos, BACKTRACKS (clave: si ~0 -> es casi-lineal en la práctica).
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

def fc_backtrack(N, fixed, rng, timeout_ms=10000):
    """Completa 'fixed' a N reinas. Retorna (ok|None_si_timeout, nodes, backtracks, ms)."""
    col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N); frows=set()
    for r,c in fixed:
        col[c]=1; d1[r-c+N]=1; d2[r+c]=1; frows.add(r)
    free=[r for r in range(N) if r not in frows]
    def avail(r):
        return [c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
    # MRV estático: filas con menos opciones primero (1 sola pasada)
    free.sort(key=lambda r: len(avail(r)))
    m=len(free)
    # pila iterativa: para cada nivel i, lista de columnas candidatas y el índice actual
    cand=[None]*m; idx=[0]*m
    nodes=0; backtracks=0; t0=time.perf_counter()
    i=0
    while True:
        if (nodes & 1023)==0 and (time.perf_counter()-t0)*1000>timeout_ms:
            return None, nodes, backtracks, (time.perf_counter()-t0)*1000
        if i==m:
            return True, nodes, backtracks, (time.perf_counter()-t0)*1000
        r=free[i]
        if cand[i] is None:
            nodes+=1
            cand[i]=avail(r); idx[i]=0
        # buscar siguiente columna válida (pueden haberse ocupado por niveles previos)
        placed=False
        ci=idx[i]; lst=cand[i]
        while ci < len(lst):
            c=lst[ci]; ci+=1
            if not col[c] and not d1[r-c+N] and not d2[r+c]:
                col[c]=1; d1[r-c+N]=1; d2[r+c]=1
                idx[i]=ci
                # guardar la columna elegida para poder deshacer
                cand_choice[i]=c
                placed=True
                break
        if placed:
            i+=1
        else:
            # backtrack
            cand[i]=None; idx[i]=0
            i-=1
            if i<0:
                return False, nodes, backtracks, (time.perf_counter()-t0)*1000
            backtracks+=1
            c=cand_choice[i]
            col[c]=0; d1[free[i]-c+N]=0; d2[free[i]+c]=0

# columna elegida por nivel (global para evitar recrear)
cand_choice=[0]*20000

print("="*96)
print("FC-backtracking (MRV estático, iterativo) — completación de tableros grandes, k<K_min")
print("SIN grafo, SIN tablas, SIN DLL. COMPLETO (resuelve SAT y certifica UNSAT).")
print("="*96)
print(f"{'N':>6}{'k':>7}{'K_min':>7}{'k/N':>6}{'n':>5}  {'%exito':>8}{'p50ms':>9}{'p99ms':>9}{'maxms':>10}"
      f"{'nodos_med':>10}{'bt_med':>8}{'bt_max':>8}")
print("-"*96)
SEED=2026_10_10
CONFIGS=[
    (100,10),(100,25),(200,20),(200,60),(512,50),(512,180),
    (1024,80),(1024,350),(2048,150),(2048,700),(4096,300),(4096,1500),(8192,500),
]
for N,k in CONFIGS:
    if N>len(cand_choice): cand_choice=[0]*(N+10)
    rng=random.Random(SEED); km=kmin(N)
    ns = 50 if N<=512 else (25 if N<=2048 else 10)
    ms_list=[]; nodes_list=[]; bt_list=[]; ok_cnt=tot=to_cnt=0
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        ok,nodes,bt,ms=fc_backtrack(N,st,rng,timeout_ms=15000)
        ms_list.append(ms); nodes_list.append(nodes); bt_list.append(bt)
        if ok is True: ok_cnt+=1
        elif ok is None: to_cnt+=1
    ms_list.sort(); n=len(ms_list)
    def pct(p): return ms_list[min(int(p*n/100),n-1)]
    flag="✅" if ok_cnt==tot else ("⚠️" if ok_cnt>=0.95*tot else "❌")
    print(f"{N:>6}{k:>7}{km:>7}{k/N:>6.2f}{tot:>5}  {100*ok_cnt/tot:>7.1f}%{pct(50):>9.2f}{pct(99):>9.2f}{max(ms_list):>10.2f}"
          f"{statistics.median(nodes_list):>10.0f}{statistics.median(bt_list):>8.0f}{max(bt_list):>8}  {flag}"
          + (f" TO={to_cnt}" if to_cnt else ""))
    sys.stdout.flush()

print("\nCLAVE: si bt_med~0 y %exito=100 -> en zona k<K_min el BT casi nunca retrocede:")
print("es ~O(N^2) en Python, y seria <100ms en C/WASM. ESTE es el solver del demo grande.")
