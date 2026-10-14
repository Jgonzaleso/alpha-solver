"""
espectro_balanceado.py — Espectro vs α, test balanceado con UNSAT explícitos

Exp 5 revisado: en vez de 5000 aleatorios (0.2% UNSAT),
usa 400 UNSAT generados explícitamente + 400 SAT.
Pregunta: ¿hay dos residuales con mismo espectro pero distinto α?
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

def spectrum(avail):
    nodes = sorted(avail); n = len(nodes); idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    ev = np.linalg.eigvalsh(A)
    return tuple(round(x, 5) for x in sorted(ev))  # 5 decimales

# ─── Generar casos balanceados ────────────────────────────────────────────────
sat_cases = []; unsat_cases = []

def gen(row, cols, d1, d2, placed):
    if len(sat_cases) >= 500 and len(unsat_cases) >= 500: return
    if len(placed) == k:
        av = residual(tuple(placed)); al = alpha_rows(av)
        if al == needed and len(sat_cases) < 500:
            sat_cases.append(av)
        elif al == needed-1 and len(unsat_cases) < 500:
            if not can_complete(tuple(placed)):
                unsat_cases.append(av)
        return
    if row >= N or N-row < k-len(placed): return
    for c in range(N):
        if c in cols or (row-c) in d1 or (row+c) in d2: continue
        gen(row+1, cols|{c}, d1|{row-c}, d2|{row+c}, placed+[(row,c)])
        if len(sat_cases) >= 500 and len(unsat_cases) >= 500: return
    gen(row+1, cols, d1, d2, placed)

print("Generando casos...", flush=True)
t0 = time.perf_counter()
gen(0, set(), set(), set(), [])
print(f"  SAT: {len(sat_cases)}, UNSAT: {len(unsat_cases)}  ({time.perf_counter()-t0:.1f}s)\n")

# ─── Calcular espectros ───────────────────────────────────────────────────────
print("Calculando espectros...", flush=True)
t0 = time.perf_counter()
sat_specs  = [spectrum(av) for av in sat_cases]
unsat_specs = [spectrum(av) for av in unsat_cases]
print(f"  Listo ({time.perf_counter()-t0:.1f}s)\n")

# ─── Buscar colisiones ────────────────────────────────────────────────────────
# Colisión = mismo espectro, un SAT y un UNSAT
spec_to_alpha = {}  # spec → set of alpha values seen
for sp in sat_specs:   spec_to_alpha.setdefault(sp, set()).add('SAT')
for sp in unsat_specs: spec_to_alpha.setdefault(sp, set()).add('UNSAT')

collisions = {sp: v for sp, v in spec_to_alpha.items() if len(v) > 1}

print("="*65)
print("RESULTADO: espectro vs α (test balanceado)")
print("="*65)
print(f"  SAT residuales:   {len(sat_cases)}")
print(f"  UNSAT residuales: {len(unsat_cases)}")
print(f"  Espectros únicos SAT:   {len(set(sat_specs))}")
print(f"  Espectros únicos UNSAT: {len(set(unsat_specs))}")
print(f"  Espectros compartidos (colisiones): {len(collisions)}")

if not collisions:
    print()
    print("  ✅ 0 COLISIONES — espectro determina α")
    print("  → Eigenvalues (O(n³)) podrían ser certificado polinomial implícito")
    print("  → CONJETURA: espectro de G_res → α(G_res) función bien definida")
else:
    print(f"\n  ❌ {len(collisions)} COLISIONES — espectro NO determina α")
    for sp, labels in list(collisions.items())[:3]:
        print(f"    espectro (primeros 3): {sp[:3]}... labels={labels}")

# ─── Verificar dentro de SAT: ¿isoespectrales siempre igual n,edges? ──────────
print()
print("="*65)
print("ANÁLISIS ISOESPECTRAL dentro de SAT")
print("="*65)
from collections import Counter
sat_spec_count = Counter(sat_specs)
iso_groups = {sp: cnt for sp, cnt in sat_spec_count.items() if cnt >= 2}
print(f"  Grupos isospectrales SAT (≥2): {len(iso_groups)}")
print(f"  Residuales en grupos:         {sum(iso_groups.values())}")

unsat_spec_count = Counter(unsat_specs)
iso_unsat = {sp: cnt for sp, cnt in unsat_spec_count.items() if cnt >= 2}
print(f"  Grupos isospectrales UNSAT:   {len(iso_unsat)}")
