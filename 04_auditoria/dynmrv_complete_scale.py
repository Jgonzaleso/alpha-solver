"""
dynmrv_complete_scale.py — El solver de completación CORRECTO para N grande.

Resultado de la auditoría de métodos (todos sin grafo, k<K_min):
  - aleatorio greedy puro ............ 0% éxito (se pinta en esquina)
  - BT orden MRV estático ............ thrashing (timeout en N=100)
  - BT bitwise en orden de fila ...... thrashing (timeout en N=30 con reinas dispersas)
  - BT con MRV DINÁMICO .............. ✅ converge sin retroceder  <-- ESTE

MRV dinámico: en cada paso elige la fila libre con MENOS columnas disponibles.
Mantiene por fila libre una máscara de bits de columnas disponibles; al colocar
una reina, cada fila libre restante pierde <=3 columnas (misma col + 2 diagonales),
actualización O(#libres). Selección MRV = min popcount (int.bit_count, nivel C).

Mide %éxito, tiempo, nodos y BACKTRACKS. Si bt~0 -> es ~O(N^2) -> rápido en C/WASM.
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

def dynmrv_complete(N, fixed, timeout_ms=15000):
    """Completa 'fixed' a N reinas con MRV dinámico + máscaras de bits.
    Retorna (ok|None_timeout, nodes, backtracks, ms)."""
    FULL=(1<<N)-1
    fr_set={r for r,c in fixed}
    free=[r for r in range(N) if r not in fr_set]
    # máscara inicial de columnas disponibles por fila libre (bloqueadas por reinas fijas)
    cols0=0; diag=set(); anti=set()
    for r,c in fixed:
        cols0|=(1<<c); diag.add(r-c); anti.add(r+c)
    def row_mask(r):
        m=FULL & ~cols0
        # quitar columnas en diagonales ocupadas por fijas
        for dv in diag:
            c=r-dv
            if 0<=c<N: m&=~(1<<c)
        for av in anti:
            c=av-r
            if 0<=c<N: m&=~(1<<c)
        return m
    mask={r:row_mask(r) for r in free}

    nodes=0; backtracks=0; t0=time.perf_counter()
    # DFS iterativo. Frame guarda lo necesario para deshacer:
    #   (r_elegida, bit, rem_mask_de_r, afectadas:list[(r,bit_quitado)])
    stack=[]; remaining=set(free)
    TMASK=255
    while True:
        if len(stack)==len(free):
            return True, nodes, backtracks, (time.perf_counter()-t0)*1000
        if (nodes & TMASK)==0 and (time.perf_counter()-t0)*1000>timeout_ms:
            return None, nodes, backtracks, (time.perf_counter()-t0)*1000
        # elegir fila libre restante con menos opciones (MRV dinámico)
        nodes+=1
        best=None; bestpc=10**9
        for r in remaining:
            pc=mask[r].bit_count()
            if pc<bestpc:
                bestpc=pc; best=r
                if pc<=1: break
        if bestpc==0:
            # dead end -> backtrack
            if not _bt(stack, mask, remaining):
                return False, nodes, backtracks, (time.perf_counter()-t0)*1000
            backtracks+=1
            continue
        r=best; m=mask[r]
        bit=m & (-m); rem=m ^ bit
        c=bit.bit_length()-1
        # colocar: actualizar filas afectadas (misma col + 2 diagonales)
        affected=[]
        remaining.discard(r)
        for rr in remaining:
            rm=mask[rr]
            drow=rr-r
            rmbits=0
            b1=bit                      # misma columna
            cc2=c+drow;  b2=(1<<cc2) if 0<=cc2<N else 0   # diagonal \
            cc3=c-drow;  b3=(1<<cc3) if 0<=cc3<N else 0   # diagonal /
            clearb=(b1|b2|b3) & rm
            if clearb:
                mask[rr]=rm & ~clearb
                affected.append((rr,clearb))
        stack.append((r,bit,rem,affected))

def _bt(stack, mask, remaining):
    """Deshace hasta encontrar una fila con alternativas. True si pudo, False si agotó."""
    while stack:
        r,bit,rem,affected=stack.pop()
        # restaurar máscaras afectadas
        for rr,clearb in affected:
            mask[rr]|=clearb
        remaining.add(r)
        if rem:
            # reintentar r con el siguiente bit
            b=rem & (-rem); rem2=rem ^ b
            c=b.bit_length()-1
            affected2=[]
            remaining.discard(r)
            for rr in remaining:
                rm=mask[rr]; drow=rr-r
                cc2=c+drow; cc3=c-drow
                clearb=(b | ((1<<cc2) if 0<=cc2<len_bits else 0) | ((1<<cc3) if 0<=cc3<len_bits else 0)) & rm
                if clearb:
                    mask[rr]=rm & ~clearb; affected2.append((rr,clearb))
            stack.append((r,b,rem2,affected2))
            return True
    return False

len_bits=0  # se fija en main por N

def ref_mrv(N, fixed):
    """Referencia independiente: BT con MRV dinámico vía conjuntos (ya validada
    antes contra el DLL y fuerza bruta). Rápida, sin bitmasks."""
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

# correctitud
print("Chequeo de correctitud (N<=40 vs referencia MRV independiente)...")
rng=random.Random(1); mism=0; chk=0
for _ in range(400):
    N=rng.randint(8,40)
    globals()['len_bits']=N
    k=rng.randint(1,max(1,kmin(N)-1))
    st=gen_start(N,k,rng)
    if st is None: continue
    chk+=1
    ok,_,_,_=dynmrv_complete(N,st,5000)
    ref=ref_mrv(N,st)
    if (ok is True)!=ref: mism+=1; print(f"  MISMATCH N={N} k={k} dyn={ok} ref={ref} {st}")
print(f"  mismatches: {mism}/{chk}\n")

print("="*96)
print("MRV dinámico — completación de tableros grandes (k<K_min), SIN grafo/tablas/DLL")
print("="*96)
print(f"{'N':>6}{'k':>7}{'K_min':>7}{'k/N':>6}{'n':>5}  {'%exito':>8}{'p50ms':>9}{'p99ms':>9}{'maxms':>10}"
      f"{'nodos_med':>10}{'bt_med':>8}{'bt_max':>8}")
print("-"*96)
SEED=2026_10_10
CONFIGS=[(100,10),(100,25),(200,20),(200,60),(512,50),(512,180),(1024,80),(1024,350),(2048,150),(2048,700)]
for N,k in CONFIGS:
    globals()['len_bits']=N
    rng=random.Random(SEED); km=kmin(N)
    ns = 40 if N<=512 else (15 if N<=1024 else 8)
    ms_list=[]; nodes_list=[]; bt_list=[]; ok_cnt=tot=to_cnt=0
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        ok,nodes,bt,ms=dynmrv_complete(N,st,15000)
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
print("\nbt_med~0 -> casi nunca retrocede en k<K_min. O(N^2) en Python; <ms en C/WASM.")
