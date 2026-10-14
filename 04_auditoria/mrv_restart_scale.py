"""
mrv_restart_scale.py — MRV dinámico CON REINICIOS ALEATORIOS.

Problema detectado: el MRV dinámico plano es rápido en la mediana pero tiene
una cola patológica: raros k<K_min donde el backtracking cronológico hace
>1,000,000 de retrocesos (timeout), pese a ser SAT.

Idea (la del usuario, bien aplicada): como el tablero es SAT-denso, la mayoría
de las ramas llevan a solución. Si un intento se atasca (supera un PRESUPUESTO
pequeño de backtracks), REINICIAR con orden de valores aleatorizado. Unos pocos
reinicios casi siempre caen en una rama buena -> solución en ms.

  attempt(budget B, seed): MRV dinámico, value-order aleatorio, aborta si bt>B.
  repetir con semillas distintas hasta R intentos.
  Si los R fallan -> PROBABLE caso duro (cerca de K_min) -> marcar para solver robusto.

Mide: %resuelto por reinicios, intentos medios, tiempo, y cuántos quedan para fallback.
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

def mrv_attempt(N, fixed, rng, budget):
    """Un intento MRV dinámico con value-order aleatorio. Aborta si backtracks>budget.
    Retorna (True|False|None) : resuelto / insatisfacible-probado / presupuesto-agotado."""
    FULL=(1<<N)-1
    fr_set={r for r,c in fixed}
    free=[r for r in range(N) if r not in fr_set]
    cols0=0; diag=set(); anti=set()
    for r,c in fixed:
        cols0|=(1<<c); diag.add(r-c); anti.add(r+c)
    def row_mask(r):
        m=FULL & ~cols0
        for dv in diag:
            c=r-dv
            if 0<=c<N: m&=~(1<<c)
        for av in anti:
            c=av-r
            if 0<=c<N: m&=~(1<<c)
        return m
    mask={r:row_mask(r) for r in free}
    remaining=set(free); stack=[]
    backtracks=0
    def pick_val(m):
        # value-order aleatorio: elegir un bit set al azar
        bits=m
        # contar y elegir el j-ésimo bit set sin materializar lista grande:
        k=m.bit_count()
        j=rng.randrange(k)
        # avanzar j bits set
        while j:
            bits&=bits-1; j-=1
        return bits & (-bits)
    while True:
        if len(stack)==len(free):
            return True, backtracks
        best=None; bestpc=10**9
        for r in remaining:
            pc=mask[r].bit_count()
            if pc<bestpc:
                bestpc=pc; best=r
                if pc<=1: break
        if bestpc==0:
            # backtrack
            if backtracks>=budget: return None, backtracks
            ok=False
            while stack:
                r,tried,affected=stack.pop()
                for rr,cb in affected: mask[rr]|=cb
                remaining.add(r)
                avail_left=mask[r] & ~tried
                if avail_left:
                    backtracks+=1
                    bit=pick_val(avail_left)
                    _place(N,r,bit,mask,remaining,stack,tried|bit)
                    ok=True; break
            if not ok: return False, backtracks
            continue
        r=best; bit=pick_val(mask[r])
        _place(N,r,bit,mask,remaining,stack,bit)

def _place(N,r,bit,mask,remaining,stack,tried):
    c=bit.bit_length()-1
    remaining.discard(r)
    affected=[]
    for rr in remaining:
        rm=mask[rr]; drow=rr-r
        cc2=c+drow; cc3=c-drow
        clearb=(bit | ((1<<cc2) if 0<=cc2<N else 0) | ((1<<cc3) if 0<=cc3<N else 0)) & rm
        if clearb:
            mask[rr]=rm & ~clearb; affected.append((rr,clearb))
    stack.append((r,tried,affected))

def solve_restart(N, fixed, rng, budget, max_restarts):
    """MRV con reinicios. Retorna (ok, intentos_usados, backtracks_tot)."""
    bt_tot=0
    for attempt in range(1, max_restarts+1):
        res,bt=mrv_attempt(N,fixed,rng,budget)
        bt_tot+=bt
        if res is True: return True, attempt, bt_tot
        if res is False: return False, attempt, bt_tot   # probado UNSAT (no debería en k<K_min)
    return None, max_restarts, bt_tot  # agotó reinicios -> fallback

print("="*100)
print("MRV dinámico CON REINICIOS ALEATORIOS — completación tableros grandes, k<K_min")
print("budget=presupuesto de backtracks por intento; si lo supera, reinicia con otra semilla")
print("="*100)
print(f"{'N':>6}{'k':>7}{'K_min':>7}{'n':>5} {'budget':>7}{'maxR':>5}  "
      f"{'%resuelto':>10}{'intentos_med':>13}{'p50ms':>9}{'p99ms':>9}{'maxms':>10}{'fallback':>9}")
print("-"*100)
SEED=2026_10_10
# budget pequeño: fuerza reinicio rápido ante atasco. maxR: nº de reinicios.
CONFIGS=[
    (100,10,200),(100,25,200),(200,20,150),(200,60,150),
    (512,50,100),(512,180,100),(1024,80,60),(1024,350,60),
    (2048,150,30),(2048,700,30),
]
BUDGET=200; MAXR=40
for N,k,ns in CONFIGS:
    rng=random.Random(SEED); km=kmin(N)
    solved=fb=tot=0; attempts=[]; times=[]
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        t=time.perf_counter()
        ok,att,bt=solve_restart(N,st,rng,BUDGET,MAXR)
        times.append((time.perf_counter()-t)*1000); attempts.append(att)
        if ok is True: solved+=1
        else: fb+=1
    times.sort(); n=len(times)
    def pct(p): return times[min(int(p*n/100),n-1)]
    flag="✅" if solved==tot else ("⚠️" if solved>=0.98*tot else "❌")
    print(f"{N:>6}{k:>7}{km:>7}{tot:>5} {BUDGET:>7}{MAXR:>5}  "
          f"{100*solved/tot:>9.1f}%{statistics.mean(attempts):>13.2f}{pct(50):>9.2f}{pct(99):>9.2f}{max(times):>10.2f}{fb:>9}  {flag}")
    sys.stdout.flush()
print("\nSi %resuelto~100 con intentos_med~1 -> los reinicios eliminan la cola patológica.")
print("fallback = casos que ni con 40 reinicios se resolvieron (candidatos a solver robusto / posible duro).")
