"""
espectro_vs_alpha.py — ¿El espectro completo del residual determina α?

Hipótesis: sorted(eigenvalues(G_res)) → α es una función.
Si ningún par de residuales comparte espectro con α distinto
→ el espectro es certificado polinomial implícito de α (y por tanto de SAT/UNSAT).

Experimento:
  N=12, k=3 (K_min): 5000+ residuales aleatorios únicos
  Para cada uno: espectro (autovalores ordenados, redondeados a PREC decimales)
                 y alpha_rows (exacto).
  ¿Existe algún par con mismo espectro pero diferente α? → COLISIÓN

Si COLISIÓN → hipótesis refutada (espectro no determina α).
Si sin colisión → hipótesis sobrevive en esta muestra.
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict
import numpy as np
import random, time

N = 12; k = 3

# ─── Construir grafo de queens ────────────────────────────────────────────────
cells = [(r, c) for r in range(N) for c in range(N)]
all_cells = frozenset(cells)
adj = defaultdict(set)
closed = {}
for r1, c1 in cells:
    nbhd = {(r1, c1)}
    for r2, c2 in cells:
        if (r1, c1) != (r2, c2) and (r1==r2 or c1==c2 or abs(r1-r2)==abs(c1-c2)):
            adj[(r1, c1)].add((r2, c2))
            nbhd.add((r2, c2))
    closed[(r1, c1)] = frozenset(nbhd)

def residual(q):
    bl = set()
    for v in q: bl |= closed[v]
    return frozenset(all_cells - bl)

def alpha_rows(avail):
    rows = defaultdict(list)
    for v in avail: rows[v[0]].append(v)
    rids = sorted(rows.keys()); nr = len(rids); best = [0]
    def bt(ri, cnt, excl):
        if cnt + (nr - ri) <= best[0]: return
        if ri >= nr: best[0] = max(best[0], cnt); return
        for v in rows[rids[ri]]:
            if v not in excl: bt(ri+1, cnt+1, excl | (adj[v] & avail))
        bt(ri+1, cnt, excl)
    bt(0, 0, frozenset())
    return best[0]

def compute_spectrum(avail, prec=5):
    nodes = sorted(avail); n = len(nodes)
    idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n), dtype=float)
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    eigvals = np.linalg.eigvalsh(A)  # ascendente, usa simetría
    return tuple(round(float(x), prec) for x in eigvals)

def random_queens(rng):
    """k reinas en k filas distintas, columnas sin conflicto (greedy+random)."""
    rows = rng.sample(range(N), k)
    cols_used = set(); d1_used = set(); d2_used = set()
    queens = []
    for r in sorted(rows):
        cands = [c for c in range(N)
                 if c not in cols_used
                 and (r - c) not in d1_used
                 and (r + c) not in d2_used]
        if not cands: return None
        c = rng.choice(cands)
        queens.append((r, c))
        cols_used.add(c); d1_used.add(r - c); d2_used.add(r + c)
    return tuple(queens)

# ─── Parámetros ───────────────────────────────────────────────────────────────
TARGET = 5000
PREC = 5
SEED = 42

rng = random.Random(SEED)
seen_residuals = {}            # frozenset → (alpha, spectrum_tuple)
spec_to_alphas = defaultdict(set)   # spectrum_tuple → {alphas vistos}
spec_to_first  = {}            # spectrum_tuple → (alpha, avail) primer ejemplo
collisions = []                # lista de colisiones encontradas
total_tried = 0
t0 = time.perf_counter()

print(f"N={N}, k={k}  |  target={TARGET} residuales únicos  |  prec={PREC} decimales")
print()

# ─── Loop principal ───────────────────────────────────────────────────────────
while len(seen_residuals) < TARGET:
    total_tried += 1
    q = random_queens(rng)
    if q is None: continue
    av = residual(q)
    if av in seen_residuals: continue          # ya visto

    al = alpha_rows(av)
    sp = compute_spectrum(av, PREC)

    seen_residuals[av] = (al, sp)
    spec_to_alphas[sp].add(al)

    if len(spec_to_alphas[sp]) == 1:
        spec_to_first[sp] = (al, av)          # guardar primer ejemplo
    elif al not in {spec_to_first[sp][0]}:    # nueva alpha para este espectro
        prev_al, prev_av = spec_to_first[sp]
        collisions.append({
            'spectrum': sp,
            'alpha_A': prev_al, 'avail_A': prev_av,
            'alpha_B': al,      'avail_B': av,
        })
        print(f"  *** COLISION #{len(collisions)} en residual #{len(seen_residuals)}: "
              f"espectro compartido → α={prev_al} y α={al}")

    if len(seen_residuals) % 500 == 0:
        elapsed = time.perf_counter() - t0
        print(f"  {len(seen_residuals):5d} residuales | "
              f"{len(spec_to_alphas):5d} espectros únicos | "
              f"colisiones={len(collisions)} | {elapsed:.1f}s", flush=True)

elapsed = time.perf_counter() - t0

# ─── Estadísticas ──────────────────────────────────────────────────────────────
print()
print("=" * 70)
print("RESUMEN FINAL")
print("=" * 70)
print(f"  Residuales únicos        : {len(seen_residuals)}")
print(f"  Espectros únicos         : {len(spec_to_alphas)}")
print(f"  Intentos totales         : {total_tried}")
print(f"  Tiempo                   : {elapsed:.1f}s")
print()

alpha_dist = defaultdict(int)
spec_count = defaultdict(int)
by_alpha_specs = defaultdict(set)
for av, (al, sp) in seen_residuals.items():
    alpha_dist[al] += 1
    spec_count[sp] += 1
    by_alpha_specs[al].add(sp)

print("  Distribución de α:")
for al in sorted(alpha_dist):
    sat_tag = " ← SAT" if al == N - k else (" ← UNSAT borderline" if al == N - k - 1 else "")
    print(f"    α={al}: {alpha_dist[al]:5d} residuales{sat_tag}")

print()

multi_alpha_specs = {sp: als for sp, als in spec_to_alphas.items() if len(als) > 1}
total_in_shared = sum(cnt for cnt in spec_count.values() if cnt > 1)
n_shared_specs = sum(1 for cnt in spec_count.values() if cnt > 1)

print(f"  Espectros compartidos (≥2 residuales) : {n_shared_specs}")
print(f"  Residuales en espectros compartidos   : {total_in_shared}")

print()
if not collisions:
    print("  ✅ NINGUNA COLISION — espectro determina α en esta muestra")
    print()
    print("  Verificación: ¿algún espectro tiene 2 alphas distintos?")
    if multi_alpha_specs:
        print(f"  ❌ Sí — {len(multi_alpha_specs)} espectros con alphas múltiples (revisar)")
        for sp, als in list(multi_alpha_specs.items())[:3]:
            print(f"    espectro {sp[:4]}... → alphas {als}")
    else:
        print("  ✅ No — cada espectro tiene exactamente 1 valor de α")
else:
    print(f"  ❌ {len(collisions)} COLISIONES — espectro NO determina α")
    for i, col in enumerate(collisions[:5]):
        sp = col['spectrum']
        print(f"\n  Colisión #{i+1}:")
        print(f"    Espectro (5 primeros): {sp[:5]}")
        print(f"    α={col['alpha_A']}  vs  α={col['alpha_B']}")
        nodes_A = len(col['avail_A']); nodes_B = len(col['avail_B'])
        print(f"    |V_res|: {nodes_A}  vs  {nodes_B}")

# ─── Por clase α ──────────────────────────────────────────────────────────────
print()
print("  Espectros por clase α:")
for al in sorted(by_alpha_specs):
    print(f"    α={al}: {len(by_alpha_specs[al])} espectros distintos")

# ─── Conclusión ────────────────────────────────────────────────────────────────
print()
print("=" * 70)
print("CONCLUSION")
print("=" * 70)
if not collisions and not multi_alpha_specs:
    print("  El espectro del grafo residual determina α en los 5000+ casos.")
    print()
    print("  Implicación: dado G_res, calcular eigenvalues (O(n³)) determina")
    print("  si α ≥ N-k (SAT) o α < N-k (UNSAT) → certificado polinomial implícito.")
    print()
    print("  Próximo paso: verificar para N=16, 20 (Experimento 1 + esta misma idea).")
elif collisions:
    print("  Hipótesis refutada: el espectro no es suficiente para determinar α.")
    print("  Los contraejemplos concretos están en la variable 'collisions'.")
else:
    print("  Resultado ambiguo — revisar los espectros con múltiples alphas.")
