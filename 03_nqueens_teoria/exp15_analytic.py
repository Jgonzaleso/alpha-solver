"""
Exp 15 — Función analítica directa
¿Hay f(λ₁,...,λₙ) = round(something) que dé α exactamente?

CANDIDATOS TESTADOS (todos escalares, válidos para n variable):
  H_Hoffman : Hoffman = n·(-λ_min)/(λ_max - λ_min)   [cota superior clásica]
  H_Schrijver: θ'(G) ≈ α vía B≥0 (bound espectral)
  H_Lineal  : round(a·λ_max + b)   [regresión en λ_max]
  H_Inertia : round(p - q)         [#pos - #neg eigenvalores]
  H_Sign_wt : round(∑ wᵢ·sign(λᵢ)) [user's hypothesis, múltiples pesos]
  H_Energy  : round(∑|λᵢ| / c)    [energía espectral escalada]
  H_Moments : round(combinación de ∑λᵢ^k / n^j)
  H_n_over  : round(n / λ_max)    [análogo ω = n/λ_min para cliques]

Configuración: N=12 k=3, 300 SAT + 300 UNSAT borderline (α=8)
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict
import numpy as np
from numpy.linalg import eigvalsh
import time

N = 12; k = 3; needed = N - k  # 9

# ── Tablero ──────────────────────────────────────────────────────────────────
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

def get_spectrum_and_stats(avail):
    """Devuelve (eigenvalores, n, m) del grafo residual."""
    nodes = sorted(avail); n = len(nodes); idx = {v:i for i,v in enumerate(nodes)}
    A = np.zeros((n,n))
    m = 0
    for i,v in enumerate(nodes):
        for u in adj[v]:
            if u in idx:
                A[i, idx[u]] = 1.0
                m += 1
    m //= 2
    eigs = eigvalsh(A)  # ascending
    return eigs, n, m

# ── Generar datos ─────────────────────────────────────────────────────────────
TARGET = 300
sat_data = []; unsat_data = []  # cada elemento = (avail, queens_tuple)

def gen(row, cols, d1, d2, placed):
    if len(sat_data) >= TARGET and len(unsat_data) >= TARGET: return
    if len(placed) == k:
        q = tuple(placed)
        av = residual(q); al = alpha_rows(av)
        if al == needed and len(sat_data) < TARGET:
            sat_data.append((av, q))
        elif al == needed-1 and len(unsat_data) < TARGET:
            if not can_complete(q):
                unsat_data.append((av, q))
        return
    if row >= N or N-row < k-len(placed): return
    for c in range(N):
        if c in cols or (row-c) in d1 or (row+c) in d2: continue
        gen(row+1, cols|{c}, d1|{row-c}, d2|{row+c}, placed+[(row,c)])
        if len(sat_data) >= TARGET and len(unsat_data) >= TARGET: return
    gen(row+1, cols, d1, d2, placed)

print(f"Generando N={N} k={k}, {TARGET} SAT + {TARGET} UNSAT ...", flush=True)
t0 = time.perf_counter()
gen(0, set(), set(), set(), [])
print(f"  {len(sat_data)} SAT + {len(unsat_data)} UNSAT  ({time.perf_counter()-t0:.1f}s)")

all_data   = sat_data + unsat_data
all_labels = [9]*len(sat_data) + [8]*len(unsat_data)

# ── Calcular invariantes espectrales ─────────────────────────────────────────
print("\nCalculando espectros...", flush=True)
t0 = time.perf_counter()

records = []
for (av, q), alpha in zip(all_data, all_labels):
    eigs, n, m = get_spectrum_and_stats(av)
    lmax = eigs[-1]; lmin = eigs[0]
    eps = 1e-8
    p = int(np.sum(eigs > eps))   # #positivos
    neg = int(np.sum(eigs < -eps)) # #negativos
    z = n - p - neg

    # Hoffman bound = n·(-λ_min)/(λ_max - λ_min)
    # Solo válido si λ_max > 0 > λ_min (grafo con aristas)
    denom = lmax - lmin
    hoffman = n * (-lmin) / denom if denom > 1e-12 else float('inf')

    # Energía espectral E = ∑|λᵢ|
    energy = float(np.sum(np.abs(eigs)))

    # Momentos: ∑λᵢ^k / n
    m2 = float(np.sum(eigs**2)) / n   # = 2*edges/n = avg_degree
    m3 = float(np.sum(eigs**3)) / n   # proporcional a #triangles
    m4 = float(np.sum(eigs**4)) / n

    # Inertia index: p - neg
    inertia = p - neg

    # p - neg escalado por n
    inertia_norm = inertia / n if n > 0 else 0

    # n/λ_max (análogo de cota de clique para alpha)
    n_over_lmax = n / lmax if lmax > 0 else float('inf')

    # Eigenvalor más pequeño positivo y más grande negativo
    pos_eigs = eigs[eigs > eps]; neg_eigs = eigs[eigs < -eps]
    lmin_pos = float(pos_eigs.min()) if len(pos_eigs) > 0 else 0
    lmax_neg = float(neg_eigs.max()) if len(neg_eigs) > 0 else 0

    # Varianza espectral
    var_eigs = float(np.var(eigs))

    records.append({
        'alpha': alpha,
        'n': n, 'm': m,
        'lmax': lmax, 'lmin': lmin,
        'lmax_neg': lmax_neg, 'lmin_pos': lmin_pos,
        'p': p, 'neg': neg, 'z': z,
        'inertia': inertia,
        'inertia_norm': inertia_norm,
        'hoffman': hoffman,
        'energy': energy,
        'm2': m2, 'm3': m3, 'm4': m4,
        'n_over_lmax': n_over_lmax,
        'var_eigs': var_eigs,
        'eigs': eigs,
    })

print(f"  Listo ({time.perf_counter()-t0:.2f}s)")

# ── Separar por clase ─────────────────────────────────────────────────────────
sat_r   = [r for r in records if r['alpha'] == 9]
unsat_r = [r for r in records if r['alpha'] == 8]

# ── Función para test de fórmula exacta ──────────────────────────────────────
def test_formula(name, fn, records, tol=0.5-1e-9):
    """Verifica si round(fn(r)) == r['alpha'] para todos los records."""
    ok = 0; total = len(records); errors = []
    for r in records:
        try:
            val = fn(r)
            if abs(val) == float('inf') or np.isnan(val):
                errors.append((r['alpha'], val, 'inf/nan'))
                continue
            predicted = round(val)
            if predicted == r['alpha']:
                ok += 1
            else:
                errors.append((r['alpha'], val, predicted))
        except Exception as e:
            errors.append((r['alpha'], None, str(e)))
    pct = 100*ok/total if total > 0 else 0
    status = "✅ EXACTO" if ok == total else f"❌ {ok}/{total} ({pct:.1f}%)"
    return ok, total, status, errors[:3]

# ── TABLA PRINCIPAL ───────────────────────────────────────────────────────────
print(f"\n{'='*72}")
print(f"EXP 15 — Función analítica directa  N={N} k={k}")
print(f"{'='*72}")
print(f"Dataset: {len(sat_r)} SAT (α=9) + {len(unsat_r)} UNSAT (α=8)")
print()

formulas = [
    # Fórmulas directas
    ("round(Hoffman)",          lambda r: r['hoffman']),
    ("round(2·n/lmax)",         lambda r: 2*r['n']/r['lmax']),
    ("round(n/lmax)",           lambda r: r['n']/r['lmax']),
    ("round(p - neg)",          lambda r: r['p'] - r['neg']),    # H_Inertia
    ("round(n - neg)",          lambda r: r['n'] - r['neg']),
    ("round(p)",                lambda r: r['p']),
    ("round(neg)",              lambda r: r['neg']),
    ("round(z)",                lambda r: r['z']),
    ("round(energy/c) c=2*m2",  lambda r: r['energy']/(2*r['m2']) if r['m2']>1e-12 else 0),
]

print(f"{'Fórmula':<32}  {'Resultado'}")
print(f"{'-'*32}  {'-'*30}")
for name, fn in formulas:
    ok, total, status, errs = test_formula(name, fn, records)
    print(f"  {name:<30}  {status}")
    if errs and ok < total:
        for alpha_true, val, pred in errs[:2]:
            print(f"    ej: α={alpha_true}, val={val:.4f}, pred={pred}")

# ── Análisis distribución por clase ──────────────────────────────────────────
print(f"\n{'─'*72}")
print("DISTRIBUCIÓN DE INVARIANTES POR CLASE:")
print()

def stats(vals, label):
    arr = np.array(vals, dtype=float)
    return f"{label}: min={arr.min():.4f}  max={arr.max():.4f}  mean={arr.mean():.4f}  std={arr.std():.4f}"

for inv_name in ['hoffman', 'lmax', 'lmin', 'n', 'p', 'neg', 'inertia', 'energy', 'n_over_lmax']:
    sat_vals   = [r[inv_name] for r in sat_r]
    unsat_vals = [r[inv_name] for r in unsat_r]
    print(f"  [{inv_name}]")
    print(f"    {stats(sat_vals, 'SAT  ')}")
    print(f"    {stats(unsat_vals, 'UNSAT')}")
    # ¿solapan?
    sat_arr = np.array(sat_vals); unsat_arr = np.array(unsat_vals)
    sep = not (sat_arr.min() < unsat_arr.max() and unsat_arr.min() < sat_arr.max())
    print(f"    separable: {'✅ sin solapamiento' if sep else '❌ solapan'}")
    print()

# ── Test H3 específico: ∑ wᵢ·sign(λᵢ) ───────────────────────────────────────
print(f"{'─'*72}")
print("H3 — ∑ wᵢ·sign(λᵢ): análisis detallado")
print()
print("Caso especial w_i = |λ_i|^s (pesos por magnitud):")
print()

eps = 1e-8
for s in [0, 0.5, 1, 2, 3]:
    vals_sat   = []
    vals_unsat = []
    for r in records:
        eigs = r['eigs']
        signs = np.sign(eigs)  # -1, 0, +1
        if s == 0:
            wsum = float(np.sum(signs))
        else:
            wsum = float(np.sum((np.abs(eigs)**s) * signs))
        if r['alpha'] == 9:
            vals_sat.append(wsum)
        else:
            vals_unsat.append(wsum)

    sat_arr = np.array(vals_sat); unsat_arr = np.array(vals_unsat)
    sep = not (sat_arr.min() < unsat_arr.max() and unsat_arr.min() < sat_arr.max())
    print(f"  s={s}: SAT  [{sat_arr.min():.4f}, {sat_arr.max():.4f}]  "
          f"UNSAT [{unsat_arr.min():.4f}, {unsat_arr.max():.4f}]  "
          f"{'✅ sep' if sep else '❌ solap'}")

    if sep:
        # ¿round(∑ wᵢ·sign) = α?
        all_ok = True
        for r in records:
            eigs = r['eigs']
            if s == 0:
                wsum = float(np.sum(np.sign(eigs)))
            else:
                wsum = float(np.sum((np.abs(eigs)**s) * np.sign(eigs)))
            if round(wsum) != r['alpha']:
                all_ok = False
                break
        print(f"    round(∑ |λ|^{s}·sign) = α exacto: {'✅' if all_ok else '❌'}")

# ── Regresión lineal en λ_max (H1) ───────────────────────────────────────────
print(f"\n{'─'*72}")
print("H1 — Regresión lineal: α = round(a·λ_max + b)")
print()

from numpy.linalg import lstsq as np_lstsq

lmax_all = np.array([r['lmax'] for r in records])
alpha_all = np.array([r['alpha'] for r in records], dtype=float)

X1 = np.column_stack([lmax_all, np.ones(len(lmax_all))])
coef, _, _, _ = np_lstsq(X1, alpha_all, rcond=None)
a, b = coef
print(f"  Regresión: α ≈ {a:.6f}·λ_max + {b:.6f}")

pred_lin = a * lmax_all + b
ok_lin = np.sum(np.round(pred_lin) == alpha_all)
print(f"  round(a·λ_max + b) == α: {ok_lin}/{len(records)}",
      "✅ EXACTO" if ok_lin == len(records) else f"❌ ({100*ok_lin/len(records):.1f}%)")

# Mostrar distribución de λ_max
print()
print("  Distribución λ_max por clase:")
lmax_sat   = sorted([r['lmax'] for r in sat_r])
lmax_unsat = sorted([r['lmax'] for r in unsat_r])
print(f"    SAT  : min={min(lmax_sat):.6f}  max={max(lmax_sat):.6f}")
print(f"    UNSAT: min={min(lmax_unsat):.6f}  max={max(lmax_unsat):.6f}")
threshold_candidates = sorted(set([x for x in lmax_unsat if x > min(lmax_sat)] +
                                   [x for x in lmax_sat  if x < max(lmax_unsat)]))
if not threshold_candidates:
    print("  ✅ λ_max SAT y UNSAT NO se solapan → threshold bien definido")
    gap_lo = max(lmax_unsat); gap_hi = min(lmax_sat)
    print(f"  Threshold en ({gap_lo:.6f}, {gap_hi:.6f})")
    mid_t = (gap_lo + gap_hi) / 2
    print(f"  Punto medio threshold: {mid_t:.6f}")
    print(f"  ¿threshold es 'nice'? √(integer)?")
    for k_try in range(1, 200):
        sq = k_try**0.5
        if gap_lo < sq < gap_hi:
            print(f"    → √{k_try} = {sq:.6f} ∈ ({gap_lo:.6f}, {gap_hi:.6f}) ✅")
            break
    else:
        print(f"    → No √(integer) simple en ese intervalo")
else:
    print(f"  ❌ Solapamiento en λ_max (raro si Exp 11 fue correcto)")

# ── Test Hoffman más detallado ────────────────────────────────────────────────
print(f"\n{'─'*72}")
print("H2 — Hoffman bound: α = round(Hoffman)?")
print()
h_sat   = np.array([r['hoffman'] for r in sat_r])
h_unsat = np.array([r['hoffman'] for r in unsat_r])
print(f"  SAT  : Hoffman ∈ [{h_sat.min():.4f}, {h_sat.max():.4f}], mean={h_sat.mean():.4f}")
print(f"  UNSAT: Hoffman ∈ [{h_unsat.min():.4f}, {h_unsat.max():.4f}], mean={h_unsat.mean():.4f}")

# Verificar round(Hoffman) == alpha
ok_h = sum(round(r['hoffman']) == r['alpha'] for r in records)
print(f"  round(Hoffman) == α: {ok_h}/{len(records)} {'✅ EXACTO' if ok_h==len(records) else f'❌ ({100*ok_h/len(records):.1f}%)'}")
if ok_h < len(records):
    print(f"  Fallas (Hoffman, α_real):")
    for r in records:
        h = r['hoffman']
        if round(h) != r['alpha']:
            print(f"    Hoffman={h:.4f} → round={round(h)}, α_real={r['alpha']}")
            break

# ¿Hoffman >= α siempre? (es cota superior teórica)
v1 = sum(r['hoffman'] >= r['alpha'] for r in records)
print(f"  Hoffman >= α (cota superior): {v1}/{len(records)} {'✅' if v1==len(records) else '❌'}")

# ¿Hoffman >= α para todos?
v2 = sum(r['hoffman'] < r['alpha'] for r in records)
if v2 > 0:
    print(f"  ⚠️ {v2} casos donde Hoffman < α (viola cota superior)")

# ¿floor(Hoffman) == α?
ok_floor = sum(int(r['hoffman']) == r['alpha'] for r in records)
print(f"  floor(Hoffman) == α: {ok_floor}/{len(records)} {'✅' if ok_floor==len(records) else '❌'}")

# ¿ceil(Hoffman) == α?
import math
ok_ceil = sum(math.ceil(r['hoffman']) == r['alpha'] for r in records)
print(f"  ceil(Hoffman) == α: {ok_ceil}/{len(records)} {'✅' if ok_ceil==len(records) else '❌'}")

# ── Hoffman vs α más detallado ────────────────────────────────────────────────
print()
print("  Hoffman detalle — rango de valores:")
all_hoffman = [(r['hoffman'], r['alpha']) for r in records]
all_hoffman.sort()
print(f"  {'Hoffman':>10}  {'α':>5}  {'round':>5}  {'OK?':>5}")
# Mostrar solo 20 casos: 10 más bajos y 10 más altos
sample = all_hoffman[:5] + all_hoffman[-5:]
for h, alpha in sample:
    r_pred = round(h)
    ok = "✅" if r_pred == alpha else "❌"
    print(f"  {h:>10.4f}  {alpha:>5}  {r_pred:>5}  {ok}")

# ── Regresión multivariable (n y λ_max) ──────────────────────────────────────
print(f"\n{'─'*72}")
print("Regresión multivariable: α = round(a·λ_max + b·n + c)")
print()

X2 = np.column_stack([lmax_all, np.array([r['n'] for r in records]), np.ones(len(records))])
coef2, _, _, _ = np_lstsq(X2, alpha_all, rcond=None)
a2, b2, c2 = coef2
print(f"  Coeficientes: {a2:.6f}·λ_max + {b2:.6f}·n + {c2:.6f}")
pred2 = X2 @ coef2
ok2 = int(np.sum(np.round(pred2) == alpha_all))
print(f"  round(fit) == α: {ok2}/{len(records)} {'✅' if ok2==len(records) else f'❌ ({100*ok2/len(records):.1f}%)'}")

# ── Resumen ───────────────────────────────────────────────────────────────────
print(f"\n{'='*72}")
print("RESUMEN Exp 15")
print(f"{'='*72}")
print()
print("  Fórmula candidata para α(G_res) = round(f(espectro)):")
print()

# Reportar la "mejor" fórmula encontrada
best_candidates = []
for name, fn in formulas:
    ok, total, status, _ = test_formula(name, fn, records)
    if ok == total:
        best_candidates.append(name)

if best_candidates:
    print(f"  ✅ Fórmulas EXACTAS encontradas:")
    for c in best_candidates:
        print(f"    • {c}")
else:
    print("  ❌ Ninguna fórmula simple da α exacto para todos los casos.")
    print()
    # Mostrar la mejor
    best_ok = 0; best_name = None
    for name, fn in formulas:
        ok, total, _, _ = test_formula(name, fn, records)
        if ok > best_ok:
            best_ok = ok; best_name = name
    print(f"  Mejor aproximación: {best_name} → {best_ok}/{len(records)} ({100*best_ok/len(records):.1f}%)")

print()
print("  Hipótesis H3 (∑ wᵢ·sign(λᵢ)):")
print("    Por construcción: ∑ 1·sign(λᵢ) = p - q (inertia index)")
print("    ∑ |λᵢ|¹·sign(λᵢ) = ∑λᵢ = 0 siempre (trivialmente inútil)")
print("    Pesos por potencias |λ|^s: ver resultados H3 arriba.")
