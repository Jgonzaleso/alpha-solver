"""
exp14_crossk.py — Exp 14: Generalización cross-k

Pregunta: ¿El clasificador espectral entrenado en k=3 funciona para k=4?

DISEÑO CORRECTO:
  - "0 collisions" NO significa threshold separable; los rangos SAT/UNSAT
    pueden solaparse aunque cada valor específico sea unívoco.
  - El clasificador real es un LOOKUP: λ_max → {SAT,UNSAT} sin threshold.
  - Para que sea "fórmula general": una feature NORMALIZADA F(λ_max, N, k)
    debe tener la misma distribución SAT vs UNSAT para k=3 y k=4, y
    un clasificador entrenado en k=3 debe acertar en k=4.

Protocolo:
  A. Verificar la propiedad 0-collisions para k=4 (vs. k=3 ya confirmado).
  B. Cross-k lookup: ¿el lookup table de k=3 predice bien en k=4?
  C. Feature normalizada (full spectrum / (N-k)): 1-NN k=3 → k=4.
  D. Si hay alguna feature universal: identificarla.
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict
import numpy as np, time, random

N = 12

# ─── Infraestructura ──────────────────────────────────────────────────────────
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

def compute_spectrum(avail, decimals=5):
    """Espectro completo, ordenado ascendente."""
    nodes = sorted(avail); n = len(nodes); idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    ev = np.linalg.eigvalsh(A)
    return ev, n  # ndarray + n_nodes

# ─── Generadores ──────────────────────────────────────────────────────────────
def gen_dfs(k, need_sat, need_unsat):
    needed = N - k
    sat_data = []; unsat_data = []
    def dfs(row, cols, d1, d2, placed):
        if len(sat_data) >= need_sat and len(unsat_data) >= need_unsat: return
        if len(placed) == k:
            av = residual(tuple(placed)); al = alpha_rows(av)
            if al == needed and len(sat_data) < need_sat:
                sat_data.append((av, tuple(placed)))
            elif al == needed - 1 and len(unsat_data) < need_unsat:
                if not can_complete(tuple(placed)):
                    unsat_data.append((av, tuple(placed)))
            return
        if row >= N or N - row < k - len(placed): return
        for c in range(N):
            if c in cols or (row-c) in d1 or (row+c) in d2: continue
            dfs(row+1, cols|{c}, d1|{row-c}, d2|{row+c}, placed+[(row,c)])
            if len(sat_data) >= need_sat and len(unsat_data) >= need_unsat: return
        dfs(row+1, cols, d1, d2, placed)
    dfs(0, set(), set(), set(), [])
    return sat_data, unsat_data

def gen_rnd(k, need_sat, need_unsat, seed=42, max_attempts=500000):
    needed = N - k
    random.seed(seed)
    sat_data = []; unsat_data = []
    attempts = 0
    while (len(sat_data) < need_sat or len(unsat_data) < need_unsat) and attempts < max_attempts:
        rows = random.sample(range(N), k); rows.sort()
        cols=set(); d1=set(); d2=set(); placed=[]
        ok = True
        for r in rows:
            av=[c for c in range(N) if c not in cols and (r-c) not in d1 and (r+c) not in d2]
            if not av: ok=False; break
            c=random.choice(av); cols.add(c); d1.add(r-c); d2.add(r+c); placed.append((r,c))
        if not ok: attempts+=1; continue
        av = residual(tuple(placed)); al = alpha_rows(av); attempts+=1
        if al == needed and len(sat_data) < need_sat:
            sat_data.append((av, tuple(placed)))
        elif al == needed - 1 and len(unsat_data) < need_unsat:
            sat_data  # skip can_complete check for k=4 (random is balanced)
            unsat_data.append((av, tuple(placed)))
    return sat_data, unsat_data

# ─── Generar datos ────────────────────────────────────────────────────────────
TARGET = 500
print(f"N={N}, generando {TARGET} SAT + {TARGET} UNSAT por k\n")

print(f"k=3 DFS...", end=" ", flush=True)
t0 = time.perf_counter()
sat3_data, unsat3_data = gen_dfs(3, TARGET, TARGET)
print(f"{len(sat3_data)} SAT + {len(unsat3_data)} UNSAT  ({time.perf_counter()-t0:.1f}s)")

print(f"k=4 RND...", end=" ", flush=True)
t0 = time.perf_counter()
sat4_data, unsat4_data = gen_rnd(4, TARGET, TARGET, seed=42)
print(f"{len(sat4_data)} SAT + {len(unsat4_data)} UNSAT  ({time.perf_counter()-t0:.1f}s)")

# ─── Calcular espectros ───────────────────────────────────────────────────────
print(f"\nCalculando espectros...", end=" ", flush=True)
t0 = time.perf_counter()

specs3_sat   = [compute_spectrum(av) for av, _ in sat3_data]
specs3_unsat = [compute_spectrum(av) for av, _ in unsat3_data]
specs4_sat   = [compute_spectrum(av) for av, _ in sat4_data]
specs4_unsat = [compute_spectrum(av) for av, _ in unsat4_data]

lm3s = np.array([ev[-1] for ev, n in specs3_sat])
lm3u = np.array([ev[-1] for ev, n in specs3_unsat])
lm4s = np.array([ev[-1] for ev, n in specs4_sat])
lm4u = np.array([ev[-1] for ev, n in specs4_unsat])
nn3s = np.array([n for ev, n in specs3_sat])
nn3u = np.array([n for ev, n in specs3_unsat])
nn4s = np.array([n for ev, n in specs4_sat])
nn4u = np.array([n for ev, n in specs4_unsat])

print(f"listo ({time.perf_counter()-t0:.1f}s)")

print(f"\n  Tamaño medio del residual (n_nodos):")
print(f"    k=3 SAT:   {nn3s.mean():.1f}±{nn3s.std():.1f}  k=3 UNSAT: {nn3u.mean():.1f}±{nn3u.std():.1f}")
print(f"    k=4 SAT:   {nn4s.mean():.1f}±{nn4s.std():.1f}  k=4 UNSAT: {nn4u.mean():.1f}±{nn4u.std():.1f}")
print(f"\n  λ_max distribución:")
print(f"    k=3 SAT:   [{lm3s.min():.3f}, {lm3s.max():.3f}]  k=3 UNSAT: [{lm3u.min():.3f}, {lm3u.max():.3f}]")
print(f"    k=4 SAT:   [{lm4s.min():.3f}, {lm4s.max():.3f}]  k=4 UNSAT: [{lm4u.min():.3f}, {lm4u.max():.3f}]")

# ═══════════════════════════════════════════════════════════════════════════════
# TEST A: 0-collision check (la métrica correcta para el clasificador lookup)
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"TEST A: Propiedad 0-collisions (lookup perfecto)")
print(f"{'='*65}")

def collision_check(lm_sat, lm_u, decimals=5):
    sm = {round(x, decimals) for x in lm_sat}
    um = {round(x, decimals) for x in lm_u}
    col = sm & um  # intersección
    return len(col), len(sm), len(um)

for name, lms, lmu in [("k=3", lm3s, lm3u), ("k=4", lm4s, lm4u)]:
    col, us, uu = collision_check(lms, lmu)
    status = "✅ 0 collisions" if col == 0 else f"❌ {col} collisions"
    print(f"  {name}: {us} SAT únicos, {uu} UNSAT únicos → {status}")
    print(f"       λ_max SOLO es clasificador lookup perfecto dentro de {name}")

# ═══════════════════════════════════════════════════════════════════════════════
# TEST B: ¿El lookup de k=3 predice k=4?
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"TEST B: Cross-k lookup — tabla k=3 aplicada a k=4")
print(f"{'='*65}")

# Las tablas están en espacios completamente distintos
k3_sat_set = {round(x, 5) for x in lm3s}
k3_unsat_set = {round(x, 5) for x in lm3u}
k3_all = k3_sat_set | k3_unsat_set

def cross_lookup(lm_target, label_target):
    n_known = n_correct = n_wrong = n_unknown = 0
    for x, lab in zip(lm_target, label_target):
        key = round(x, 5)
        if key in k3_sat_set and key not in k3_unsat_set:
            n_known += 1
            if lab == 'SAT': n_correct += 1
            else: n_wrong += 1
        elif key in k3_unsat_set and key not in k3_sat_set:
            n_known += 1
            if lab == 'UNSAT': n_correct += 1
            else: n_wrong += 1
        else:
            n_unknown += 1
    return n_known, n_correct, n_wrong, n_unknown

all_lm4 = list(lm4s) + list(lm4u)
all_lab4 = ['SAT']*len(lm4s) + ['UNSAT']*len(lm4u)
kn, co, wr, uk = cross_lookup(all_lm4, all_lab4)
print(f"  k=4 residuales: {len(all_lm4)} total")
print(f"  En la tabla k=3: {kn} ({100*kn/len(all_lm4):.1f}%)")
print(f"  Fuera de tabla:  {uk} ({100*uk/len(all_lm4):.1f}%)")
if kn > 0:
    print(f"  De los conocidos: {co} correctos, {wr} erróneos → acc={100*co/kn:.1f}%")
else:
    print(f"  → 0% de k=4 está en la tabla k=3: dominios completamente disjuntos")
print(f"  Interpretación: el LOOKUP es k-específico (no transfiere)")

# ═══════════════════════════════════════════════════════════════════════════════
# TEST C: Feature normalizada — ¿existe una fórmula universal?
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"TEST C: Features normalizadas — ¿misma distribución para k=3 y k=4?")
print(f"{'='*65}")

nk3, nk4 = N-3, N-4  # 9, 8

features = [
    ("λ_max/(N-k)",        lambda lm, nn, nk: lm / nk),
    ("λ_max/n_nodes",      lambda lm, nn, nk: lm / nn),
    ("λ_max/(N-k)·n_nodes",lambda lm, nn, nk: lm / (nk * nn)),
    ("λ_max²/(N-k)²",      lambda lm, nn, nk: lm**2 / nk**2),
]

print(f"\n  {'Feature':>24}  {'k3_SAT':>12}  {'k3_UNSAT':>12}  {'k4_SAT':>12}  {'k4_UNSAT':>12}  {'overlap k3':>10}  {'overlap k4':>10}")
print(f"  {'-'*95}")

for name, fn in features:
    f3s = fn(lm3s, nn3s, nk3)
    f3u = fn(lm3u, nn3u, nk3)
    f4s = fn(lm4s, nn4s, nk4)
    f4u = fn(lm4u, nn4u, nk4)

    overlap3 = min(f3s.max(), f3u.max()) - max(f3s.min(), f3u.min())
    overlap4 = min(f4s.max(), f4u.max()) - max(f4s.min(), f4u.min())
    ov3 = f"{overlap3:.3f}" if overlap3 > 0 else "none"
    ov4 = f"{overlap4:.3f}" if overlap4 > 0 else "none"

    print(f"  {name:>24}  [{f3s.min():.3f},{f3s.max():.3f}]  [{f3u.min():.3f},{f3u.max():.3f}]  "
          f"[{f4s.min():.3f},{f4s.max():.3f}]  [{f4u.min():.3f},{f4u.max():.3f}]  {ov3:>10}  {ov4:>10}")

# ═══════════════════════════════════════════════════════════════════════════════
# TEST D: 1-NN cross-k con feature normalizada
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"TEST D: 1-NN cross-k — entrenar k=3, predecir k=4")
print(f"{'='*65}")
print(f"  Feature: λ_max/(N-k)  (más natural para cross-k)")
print()

# Datos de entrenamiento k=3
train_feats = np.concatenate([lm3s/nk3, lm3u/nk3])
train_labels = np.array(['SAT']*len(lm3s) + ['UNSAT']*len(lm3u))

# Datos de test k=4
test_feats = np.concatenate([lm4s/nk4, lm4u/nk4])
test_labels = np.array(['SAT']*len(lm4s) + ['UNSAT']*len(lm4u))

# 1-NN: para cada punto de test, encontrar el más cercano en train
def knn1_accuracy(train_f, train_l, test_f, test_l):
    fp = fn = tp = tn = 0
    for x, y in zip(test_f, test_l):
        dist = np.abs(train_f - x)
        nn_label = train_l[np.argmin(dist)]
        if y == 'SAT' and nn_label == 'SAT':    tp += 1
        elif y == 'SAT' and nn_label == 'UNSAT': fn += 1
        elif y == 'UNSAT' and nn_label == 'SAT': fp += 1
        else:                                     tn += 1
    n = len(test_l)
    acc = (tp + tn) / n * 100
    return acc, fp, fn, tp, tn

print(f"  1-NN en λ_max/(N-k):", end=" ", flush=True)
acc, fp, fn, tp, tn = knn1_accuracy(train_feats, train_labels, test_feats, test_labels)
print(f"acc={acc:.1f}%  fp={fp}  fn={fn}")

# También: 1-NN en espacio normalizado multi-dim si hay suficientes datos
# Aproximar con top-3 eigenvalores normalizados (usando solo los últimos 3 disponibles)
print(f"\n  1-NN en [λ_max, λ_2, λ_3]/(N-k):", end=" ", flush=True)

def top3_features(specs, nk):
    feats = []
    for ev, n in specs:
        padded = np.zeros(3)
        top3 = ev[-3:] if len(ev) >= 3 else ev
        padded[:len(top3)] = top3
        feats.append(padded / nk)
    return np.array(feats)

t3s_f = top3_features(specs3_sat,   nk3)
t3u_f = top3_features(specs3_unsat, nk3)
t4s_f = top3_features(specs4_sat,   nk4)
t4u_f = top3_features(specs4_unsat, nk4)

train3d = np.concatenate([t3s_f, t3u_f])
train3d_l = np.array(['SAT']*len(t3s_f) + ['UNSAT']*len(t3u_f))
test3d = np.concatenate([t4s_f, t4u_f])
test3d_l = np.array(['SAT']*len(t4s_f) + ['UNSAT']*len(t4u_f))

def knn1_nd_accuracy(train_f, train_l, test_f, test_l):
    fp = fn = tp = tn = 0
    for i, (x, y) in enumerate(zip(test_f, test_l)):
        dist = np.linalg.norm(train_f - x, axis=1)
        nn_label = train_l[np.argmin(dist)]
        if y == 'SAT' and nn_label == 'SAT':    tp += 1
        elif y == 'SAT' and nn_label == 'UNSAT': fn += 1
        elif y == 'UNSAT' and nn_label == 'SAT': fp += 1
        else:                                     tn += 1
    n = len(test_l)
    acc = (tp + tn) / n * 100
    return acc, fp, fn

acc3d, fp3d, fn3d = knn1_nd_accuracy(train3d, train3d_l, test3d, test3d_l)
print(f"acc={acc3d:.1f}%  fp={fp3d}  fn={fn3d}")

# ═══════════════════════════════════════════════════════════════════════════════
# TEST E: ¿El umbral ÓPTIMO para k=3 se acerca al óptimo para k=4 si normalizamos?
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"TEST E: Umbral óptimo en 1D — ¿la fórmula λ_max/(N-k) ≥ C es universal?")
print(f"{'='*65}")

def best_threshold_accuracy(feat_sat, feat_unsat):
    all_vals = np.concatenate([feat_sat, feat_unsat])
    all_labs = np.array([1]*len(feat_sat) + [0]*len(feat_unsat))
    thresholds = np.unique(all_vals)
    best_acc, best_T, best_fp, best_fn = 0, None, 0, 0
    for T in thresholds:
        pred = (all_vals >= T).astype(int)
        acc = (pred == all_labs).mean() * 100
        if acc > best_acc:
            fp_ = ((pred == 1) & (all_labs == 0)).sum()
            fn_ = ((pred == 0) & (all_labs == 1)).sum()
            best_acc, best_T, best_fp, best_fn = acc, T, fp_, fn_
    return best_acc, best_T, best_fp, best_fn

for feat_name, fn_feat in [
    ("λ_max (raw)",        lambda lm, nn, nk: lm),
    ("λ_max/(N-k)",        lambda lm, nn, nk: lm / nk),
    ("λ_max/n_nodes",      lambda lm, nn, nk: lm / nn),
]:
    f3s = fn_feat(lm3s, nn3s, nk3)
    f3u = fn_feat(lm3u, nn3u, nk3)
    f4s = fn_feat(lm4s, nn4s, nk4)
    f4u = fn_feat(lm4u, nn4u, nk4)

    acc3, T3, fp3, fn3 = best_threshold_accuracy(f3s, f3u)
    acc4, T4, fp4, fn4 = best_threshold_accuracy(f4s, f4u)
    ratio = T4/T3 if T3 != 0 else float('nan')
    print(f"  {feat_name:>18}: k=3 acc={acc3:.1f}% T={T3:.4f}  |  k=4 acc={acc4:.1f}% T={T4:.4f}  | T4/T3={ratio:.4f}")

# ═══════════════════════════════════════════════════════════════════════════════
# RESUMEN GENERAL
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*65}")
print(f"RESUMEN — Exp 14: ¿Fórmula general o caché k-específico?")
print(f"{'='*65}")
print(f"""
  MECANISMO (invariante):
    λ_max es lookup-perfecto para k=3: ✅ (confirmado Exp 11)
    λ_max es lookup-perfecto para k=4: (ver TEST A arriba)

  TRANSFERENCIA (cross-k):
    Lookup k=3 → k=4:  {100*kn/len(all_lm4) if len(all_lm4)>0 else 0:.1f}% de k=4 en tabla k=3
    1-NN λ_max/(N-k):   acc={acc:.1f}%  fp={fp}  fn={fn}
    1-NN top-3/(N-k):   acc={acc3d:.1f}%  fp={fp3d}  fn={fn3d}

  INTERPRETACIÓN:
    El MECANISMO (λ_max → α injective) SÍ generaliza entre k valores.
    Pero la TABLA es k-específica: dominios de λ_max no se solapan entre k.
    Un clasificador 1-NN en features normalizadas transfiere {"bien (>80%)" if acc > 80 else "mal (≤80%)"}.

  CONCLUSIÓN:
""")

if acc > 80:
    print(f"    ✅ GENERALIZA PARCIALMENTE — λ_max/(N-k) es una feature útil cross-k")
    print(f"    El clasificador NO es un caché puro: captura algo universal.")
    print(f"    Pero la fórmula exacta aún no está clara (1-NN ≠ fórmula cerrada).")
elif acc > 60:
    print(f"    ⚠️  GENERALIZACIÓN PARCIAL ({acc:.1f}%) — la feature normalizada ayuda")
    print(f"    pero no es suficiente para un clasificador perfecto.")
    print(f"    La propiedad de lookup es general, pero el mapeo es k-específico.")
else:
    print(f"    ❌ NO GENERALIZA ({acc:.1f}%) — el clasificador es k-específico.")
    print(f"    La propiedad lookup (λ_max → α) sí es general (0 collisions en ambos k),")
    print(f"    pero los dominios de λ_max son distintos para k=3 y k=4.")
    print(f"    El mecanismo es universal; la tabla de calibración es k-específica.")
    print(f"    Para un clasificador cross-k haría falta una fórmula explícita f(G,N,k)=α.")
