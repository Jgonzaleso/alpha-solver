"""
espectro_knotkmin.py — ¿El espectro separa SAT/UNSAT para k > K_min?

Para N=12, k=4 (K_min=3): deg_seq FALLA (6 solapamientos/5K).
¿El espectro completo (que tiene más info) sigue separando?

Si sí → el espectro sería clasificador polinomial para TODOS los k.
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict, Counter
import numpy as np, time, random

N = 12; k = 4; needed = N - k  # 8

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

def spectrum(avail, decimals=5):
    nodes = sorted(avail); n = len(nodes); idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    ev = np.linalg.eigvalsh(A)
    return tuple(round(x, decimals) for x in sorted(ev))

def rnd_placement():
    random.seed(None)
    rows = random.sample(range(N), k); rows.sort()
    cols=set(); d1=set(); d2=set(); placed=[]
    for r in rows:
        av=[c for c in range(N) if c not in cols and (r-c) not in d1 and (r+c) not in d2]
        if not av: return None
        c=random.choice(av); cols.add(c); d1.add(r-c); d2.add(r+c); placed.append((r,c))
    return tuple(placed)

# ─── Generar 1000 SAT + 1000 UNSAT (k=4, muestreo aleatorio) ─────────────────
print(f"N={N}, k={k}, needed={needed}")
print("Generando casos (aleatorio)...", flush=True)
random.seed(42)
sat_avails = []; unsat_avails = []
attempts = 0
t0 = time.perf_counter()
while (len(sat_avails) < 1000 or len(unsat_avails) < 1000) and attempts < 500000:
    q = rnd_placement()
    if q is None: attempts += 1; continue
    av = residual(q); al = alpha_rows(av); attempts += 1
    if al == needed and len(sat_avails) < 1000: sat_avails.append(av)
    elif al == needed-1 and len(unsat_avails) < 1000: unsat_avails.append(av)

print(f"  SAT: {len(sat_avails)}, UNSAT: {len(unsat_avails)}, "
      f"intentos: {attempts}, t={time.perf_counter()-t0:.1f}s\n")

# ─── Espectros ────────────────────────────────────────────────────────────────
print("Calculando espectros...", flush=True)
t0 = time.perf_counter()
sat_specs   = [spectrum(av) for av in sat_avails]
unsat_specs = [spectrum(av) for av in unsat_avails]
print(f"  Listo ({time.perf_counter()-t0:.1f}s)\n")

# ─── Colisiones ───────────────────────────────────────────────────────────────
spec_to_labels = {}
for sp in sat_specs:   spec_to_labels.setdefault(sp, set()).add('SAT')
for sp in unsat_specs: spec_to_labels.setdefault(sp, set()).add('UNSAT')
collisions = {sp: v for sp, v in spec_to_labels.items() if len(v) > 1}

print("="*65)
print(f"RESULTADO espectro vs α — N={N}, k={k} (k > K_min={N//4})")
print("="*65)
print(f"  SAT:   {len(sat_avails)} casos, {len(set(sat_specs))} espectros únicos")
print(f"  UNSAT: {len(unsat_avails)} casos, {len(set(unsat_specs))} espectros únicos")
print(f"  Colisiones (mismo espectro, distinto α): {len(collisions)}")

if not collisions:
    print()
    print("  ✅ 0 COLISIONES — espectro separa SAT/UNSAT para k > K_min también")
    print("  → CONJETURA FUERTE: espectro determina α para cualquier k")
else:
    print(f"\n  ❌ {len(collisions)} colisiones — espectro NO separa cuando k > K_min")
    print("  → El espectro no es suficiente certificado")
    for sp, labels in list(collisions.items())[:2]:
        print(f"    ejemplo spec (5 primeros): {sp[:5]}...")

# ─── Test con mayor precisión si hay colisiones ───────────────────────────────
if collisions:
    print("\n--- Retest con 8 decimales (mayor precisión) ---")
    sat_specs8   = [spectrum(av, 8) for av in sat_avails]
    unsat_specs8 = [spectrum(av, 8) for av in unsat_avails]
    spec8 = {}
    for sp in sat_specs8:   spec8.setdefault(sp, set()).add('SAT')
    for sp in unsat_specs8: spec8.setdefault(sp, set()).add('UNSAT')
    col8 = {sp: v for sp, v in spec8.items() if len(v) > 1}
    print(f"  Colisiones con 8 decimales: {len(col8)}")
    if not col8:
        print("  → Las colisiones eran artefactos de precisión (eigenvalores muy cercanos)")
    else:
        print("  → Colisiones genuinas — el espectro NO determina α")
