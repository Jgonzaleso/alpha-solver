"""
hybrid_random_first.py — Estrategia híbrida que pidió el usuario.

IDEA:
  Para k < K_min (zona SAT-densa), NO construir el grafo (que para N grande es
  inviable: O(n_vars^2 * N) aristas, y el DLL topa en MAX_VARS=256 / MAX_VALS=1024).
  En su lugar:
    1. Intentar completación ALEATORIA greedy (colocar reinas al azar en filas libres).
       Cada intento es O(free * N). En zona SAT-densa casi siempre funciona.
    2. Reintentar R veces. Cada éxito evita por completo el solver de grafo.
    3. Si tras R intentos no se logra -> es un PROBABLE UNSAT (o k cerca de K_min)
       -> recién ahí aplicar el algoritmo exacto (BT/solver).

MIDE:
  A. % de éxito de UN intento aleatorio, por fracción de llenado k/N.
     (¿Dónde "los SAT abundan" para que la aleatoriedad funcione?)
  B. Intentos R necesarios para éxito acumulado >= 99%.
  C. Variante barata tipo-MRV: ordenar filas por disponibilidad inicial (1 sola vez,
     sin rescans) -> ¿sube mucho el éxito?
  D. Escala a N=4096 (claim del demo para tableros grandes).
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import random, time, statistics

def kmin(N):
    _K={8:2,9:2,10:2,12:3,16:4,20:5,24:6,28:7,32:9,40:12,50:17,64:23,
        100:38,128:50,200:81,256:105,512:216,1024:437,2048:877,4096:1760}
    return _K.get(N, max(2, round(0.431*N-4.92)))

def gen_start(N, k, rng):
    """k reinas iniciales válidas (lo que coloca el usuario)."""
    for _ in range(500):
        rows=list(range(N)); rng.shuffle(rows)
        pl=[]; col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N); ok=True
        for r in rows[:k]:
            av=[c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
            if not av: ok=False; break
            c=rng.choice(av); pl.append((r,c)); col[c]=1; d1[r-c+N]=1; d2[r+c]=1
        if ok and len(pl)==k: return pl
    return None

def random_greedy(N, start, rng, static_order=False, target=None):
    """
    Completa desde 'start' colocando reinas al azar.
    target=None -> completar TODO el tablero (N reinas).
    target=t    -> colocar solo hasta tener t reinas (llenado parcial).
    static_order: ordena filas libres por disponibilidad inicial (MRV barato, 1 pasada).
    Retorna (solucion|None, n_colocadas). O(free*N).
    """
    col=bytearray(N); d1=bytearray(2*N); d2=bytearray(2*N)
    prows=set()
    for r,c in start:
        col[c]=1; d1[r-c+N]=1; d2[r+c]=1; prows.add(r)
    free=[r for r in range(N) if r not in prows]
    if static_order:
        # disponibilidad inicial de cada fila (1 sola pasada)
        def avail_count(r):
            return sum(1 for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c])
        free.sort(key=avail_count)
    else:
        rng.shuffle(free)
    placed=list(start)
    limit = target if target is not None else N
    for r in free:
        if len(placed) >= limit: break
        av=[c for c in range(N) if not col[c] and not d1[r-c+N] and not d2[r+c]]
        if not av: return None, len(placed)   # dead end
        c=rng.choice(av); placed.append((r,c)); col[c]=1; d1[r-c+N]=1; d2[r+c]=1
    return placed, len(placed)

# ─── A/C: éxito de completación aleatoria FULL, random vs static-order ─────────
print("="*92)
print("A+C: Completación aleatoria greedy a tablero COMPLETO (k<K_min)")
print("     ¿1 intento basta? ¿el orden barato tipo-MRV ayuda?")
print("="*92)
print(f"{'N':>6}{'k':>6}{'K_min':>7}{'k/N':>6}{'muestra':>8}  "
      f"{'rand%':>7}{'rand_ms':>8}  {'order%':>7}{'order_ms':>9}")
print("-"*92)
SEED=2026_10_10
CONFIGS=[
    (100,10),(100,25),(200,20),(200,50),(512,30),(512,150),
    (1024,50),(1024,300),(2048,100),(2048,500),(4096,200),(4096,1000),
]
rows_A=[]
for N,k in CONFIGS:
    rng=random.Random(SEED); km=kmin(N)
    ns = 60 if N<=512 else (30 if N<=1024 else 15)
    r_ok=r_t=o_ok=o_t=tot=0; r_times=[]; o_times=[]
    for _ in range(ns):
        st=gen_start(N,k,rng)
        if st is None: continue
        tot+=1
        t=time.perf_counter(); sol,_=random_greedy(N,st,rng,static_order=False); r_times.append((time.perf_counter()-t)*1000)
        if sol is not None: r_ok+=1
        t=time.perf_counter(); sol2,_=random_greedy(N,st,rng,static_order=True); o_times.append((time.perf_counter()-t)*1000)
        if sol2 is not None: o_ok+=1
    rows_A.append((N,k,km,tot,100*r_ok/tot,statistics.median(r_times),100*o_ok/tot,statistics.median(o_times)))
    print(f"{N:>6}{k:>6}{km:>7}{k/N:>6.2f}{tot:>8}  "
          f"{100*r_ok/tot:>6.1f}%{statistics.median(r_times):>8.2f}  "
          f"{100*o_ok/tot:>6.1f}%{statistics.median(o_times):>9.2f}")

# ─── B: intentos R para éxito acumulado >= 99% (orden aleatorio puro) ──────────
print("\n"+"="*92)
print("B: ¿cuántos reintentos aleatorios (orden puro) para éxito acumulado >=99%?")
print("   (si 1 intento tiene prob p, R intentos dan 1-(1-p)^R)")
print("="*92)
print(f"{'N':>6}{'k':>6}{'p_1intento':>12}{'R(99%)':>9}{'R(99.9%)':>10}")
print("-"*92)
import math
for (N,k,km,tot,rp,rms,op,oms) in rows_A:
    p=rp/100
    if p>=1.0: R99=R999=1
    elif p<=0: R99=R999=float('inf')
    else:
        R99 = math.ceil(math.log(0.01)/math.log(1-p))
        R999= math.ceil(math.log(0.001)/math.log(1-p))
    print(f"{N:>6}{k:>6}{rp:>11.1f}%{str(R99):>9}{str(R999):>10}")

# ─── D: ¿dónde el grafo se reduce y los SAT abundan? barrido de llenado ────────
print("\n"+"="*92)
print("D: Barrido de fracción de llenado — éxito de 1 intento aleatorio vs k/N")
print("   Busca el 'punto dulce' donde SAT abunda (aleatorio funciona casi siempre)")
print("="*92)
for N in (512, 2048):
    km=kmin(N)
    print(f"\n  N={N}  K_min={km} (k/N={km/N:.2f})")
    print(f"  {'k':>6}{'k/N':>7}{'<K_min?':>9}{'rand%(1 intento)':>18}{'free_rows_resid':>17}")
    rng=random.Random(SEED)
    for frac in (0.05,0.1,0.15,0.2,0.25,0.30,0.35,0.40,0.45):
        k=max(1,int(frac*N)); ns=40 if N<=512 else 15
        ok=tot=0
        for _ in range(ns):
            st=gen_start(N,k,rng)
            if st is None: continue
            tot+=1
            sol,_=random_greedy(N,st,rng,static_order=False)
            if sol is not None: ok+=1
        if tot:
            print(f"  {k:>6}{frac:>7.2f}{str(k<km):>9}{100*ok/tot:>17.1f}%{N-k:>17}")

print("\n"+"="*92)
print("CONCLUSIONES")
print("="*92)
print("- Si rand% es alto para k<K_min -> el demo grande NO necesita grafo: aleatorio basta.")
print("- static-order (MRV barato) deberia subir el exito sin costo extra de rescans.")
print("- El exacto (DLL/BT) queda SOLO como fallback para probables-UNSAT (k>=K_min).")
