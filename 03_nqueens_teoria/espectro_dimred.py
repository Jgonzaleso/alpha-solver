"""
espectro_dimred.py — Exp 11: ¿cuántas dimensiones del espectro hacen falta?

Datos: N=12 k=3, 500 SAT + 500 UNSAT (igual que espectro_balanceado.py).
Espectro completo: 9 eigenvalores (N-k = 9 nodos máx en residual).

Probar clasificar con subconjuntos crecientes del espectro:
  - 1D: [λ_max]
  - 2D: [λ_1, λ_2] (top 2 mayores)
  - 3D: top 3
  - 5D: top 5
  - 9D: completo

Nota: λ_min = -4 es constante para queen residuals N=12 k=3
→ 2D [λ_max, λ_min] equivale a 1D [λ_max].
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict
import numpy as np, time

N = 12; k = 3; needed = N - k  # 9

cells = [(r,c) for r in range(N) for c in range(N)]
all_cells = frozenset(cells)
adj = defaultdict(set); closed = {}
for r1,c1 in cells:
    nbhd = {(r1,c1)}
    for r2,c2 in cells:
        if (r1,c1)!=(r2,c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
            adj[(r1,c1)].add((r2,c2)); nbhd.add((r2,c2))
    closed[(r1,c1)] = frozenset(nbhd)

def residual(q):
    bl = set()
    for v in q: bl |= closed[v]
    return frozenset(all_cells - bl)

def alpha_rows(avail):
    rows = defaultdict(list)
    for v in avail: rows[v[0]].append(v)
    rids = sorted(rows.keys()); nr = len(rids); best = [0]
    def bt(ri, cnt, excl):
        if cnt+(nr-ri) <= best[0]: return
        if ri >= nr: best[0] = max(best[0], cnt); return
        for v in rows[rids[ri]]:
            if v not in excl: bt(ri+1, cnt+1, excl|(adj[v]&avail))
        bt(ri+1, cnt, excl)
    bt(0, 0, frozenset()); return best[0]

def can_complete(q):
    pr={r for r,c in q}; pc={c for r,c in q}
    d1={r-c for r,c in q}; d2={r+c for r,c in q}
    fr=sorted(set(range(N))-pr); found=[False]
    def bt(i,cols,a1,a2):
        if found[0]: return
        if i==len(fr): found[0]=True; return
        r=fr[i]
        for c in range(N):
            if c in cols or (r-c) in a1 or (r+c) in a2: continue
            bt(i+1,cols|{c},a1|{r-c},a2|{r+c})
    bt(0,pc,d1,d2); return found[0]

def full_spectrum(avail):
    nodes = sorted(avail); n = len(nodes); idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    return np.linalg.eigvalsh(A)  # sorted ascending, exact floats

# ─── Generar 500 SAT + 500 UNSAT ─────────────────────────────────────────────
sat_avails = []; unsat_avails = []

def gen(row, cols, d1, d2, placed):
    if len(sat_avails) >= 500 and len(unsat_avails) >= 500: return
    if len(placed) == k:
        av = residual(tuple(placed)); al = alpha_rows(av)
        if al == needed and len(sat_avails) < 500:
            sat_avails.append(av)
        elif al == needed-1 and len(unsat_avails) < 500:
            if not can_complete(tuple(placed)):
                unsat_avails.append(av)
        return
    if row >= N or N-row < k-len(placed): return
    for c in range(N):
        if c in cols or (row-c) in d1 or (row+c) in d2: continue
        gen(row+1, cols|{c}, d1|{row-c}, d2|{row+c}, placed+[(row,c)])
        if len(sat_avails) >= 500 and len(unsat_avails) >= 500: return
    gen(row+1, cols, d1, d2, placed)

print(f"Generando N={N} k={k}...", flush=True)
t0 = time.perf_counter()
gen(0, set(), set(), set(), [])
all_avails = sat_avails + unsat_avails
labels = ['SAT']*len(sat_avails) + ['UNSAT']*len(unsat_avails)
print(f"  {len(sat_avails)} SAT + {len(unsat_avails)} UNSAT  ({time.perf_counter()-t0:.1f}s)\n")

# ─── Calcular espectros completos ─────────────────────────────────────────────
print("Calculando espectros completos...", flush=True)
t0 = time.perf_counter()
raw_specs = [full_spectrum(av) for av in all_avails]
print(f"  Listo ({time.perf_counter()-t0:.1f}s)\n")

# ─── Verificar λ_min constante ────────────────────────────────────────────────
lmin_vals = sorted(set(round(sp[0], 3) for sp in raw_specs))
print(f"  λ_min valores distintos: {lmin_vals}")
print()

# ─── Probar diferentes dimensiones ───────────────────────────────────────────
# Espectro ordenado ascendente: [λ_1 ≤ λ_2 ≤ ... ≤ λ_n]
# top-d = los d mayores = sp[-d:]
# "top-1" = [λ_max] = sp[-1:]

dims = [
    ("1D [λ_max]",       lambda sp: (round(sp[-1], 5),)),
    ("2D top-2",         lambda sp: tuple(round(x,5) for x in sp[-2:])),
    ("3D top-3",         lambda sp: tuple(round(x,5) for x in sp[-3:])),
    ("5D top-5",         lambda sp: tuple(round(x,5) for x in sp[-5:])),
    ("full (9D)",        lambda sp: tuple(round(x,5) for x in sp)),
]

print("="*65)
print(f"RESULTADO — Exp 11: dimensionalidad del espectro  N={N} k={k}")
print("="*65)
print(f"{'dim':>15}  {'únicos_SAT':>10}  {'únicos_UNSAT':>12}  {'colisiones':>10}  {'veredicto'}")
print("-"*70)

first_col_dim = None
for name, proj in dims:
    sat_p   = [proj(sp) for sp, lb in zip(raw_specs, labels) if lb == 'SAT']
    unsat_p = [proj(sp) for sp, lb in zip(raw_specs, labels) if lb == 'UNSAT']
    lab_map = {}
    for p in sat_p:   lab_map.setdefault(p, set()).add('SAT')
    for p in unsat_p: lab_map.setdefault(p, set()).add('UNSAT')
    col = sum(1 for v in lab_map.values() if len(v) > 1)
    us = len(set(sat_p)); uu = len(set(unsat_p))
    estado = "✅ 0" if col == 0 else f"❌ {col}"
    print(f"{name:>15}  {us:>10}  {uu:>12}  {estado:>10}")
    if col > 0 and first_col_dim is None:
        first_col_dim = name

print()
if first_col_dim is None:
    print("  ✅ Incluso λ_max solo separa SAT/UNSAT — 1D es suficiente")
    print("  → λ_max(G_res) determina α(G_res) para N=12 k=3")
    print("  → Implicación: O(n²) eigenvalue power method podría bastar")
else:
    print(f"  Primera colisión en {first_col_dim}")
    print("  → Necesitas ese número de eigenvalores para separar")

# ─── Análisis λ_max por clase ─────────────────────────────────────────────────
print()
print("─"*40)
print("Distribución de λ_max:")
import collections
lmax_sat   = collections.Counter(round(sp[-1],3) for sp, lb in zip(raw_specs, labels) if lb == 'SAT')
lmax_unsat = collections.Counter(round(sp[-1],3) for sp, lb in zip(raw_specs, labels) if lb == 'UNSAT')
all_lmax = sorted(set(lmax_sat) | set(lmax_unsat))
print(f"{'λ_max':>8}  {'#SAT':>6}  {'#UNSAT':>7}")
for lm in all_lmax:
    print(f"{lm:>8.3f}  {lmax_sat.get(lm,0):>6}  {lmax_unsat.get(lm,0):>7}")
