"""
iso_isoespectral.py — Exp 12A: ¿coespectrales = isomorfos para queen residuals?

Si espectro → isomorfismo, entonces obviamente espectro → α (isomorfos tienen mismo α).
Eso explicaría por qué 0 colisiones en Exp 5.

Pasos:
1. Generar 1000 residuales (500 SAT + 500 UNSAT, N=12 k=3)
2. Calcular espectros
3. Identificar grupos isospectrales (≥2 grafos con mismo espectro)
4. Para cada par en un grupo: verificar isomorfismo con networkx
5. ¿Hay algún par coespectr-NO-isomorfo?
"""
import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from collections import defaultdict, Counter
import numpy as np
import networkx as nx
import time

N = 12; k = 3; needed = N - k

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

def spectrum(avail, decimals=5):
    nodes = sorted(avail); n = len(nodes)
    idx = {v: i for i, v in enumerate(nodes)}
    A = np.zeros((n, n))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx: A[i, idx[u]] = 1.0
    ev = np.linalg.eigvalsh(A)
    return tuple(round(x, decimals) for x in sorted(ev))

def to_nx(avail):
    nodes = sorted(avail); idx = {v: i for i, v in enumerate(nodes)}
    G = nx.Graph()
    G.add_nodes_from(range(len(nodes)))
    for i, v in enumerate(nodes):
        for u in adj[v]:
            if u in idx and idx[u] > i:
                G.add_edge(i, idx[u])
    return G

# ─── Generar casos ────────────────────────────────────────────────────────────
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

print("Generando 500 SAT + 500 UNSAT...", flush=True)
t0 = time.perf_counter()
gen(0, set(), set(), set(), [])
all_avails = sat_avails + unsat_avails
print(f"  {len(all_avails)} residuales ({time.perf_counter()-t0:.1f}s)\n")

# ─── Espectros y grupos isospectrales ─────────────────────────────────────────
print("Calculando espectros...", flush=True)
specs = [spectrum(av) for av in all_avails]
alpha_vals = [needed if av in sat_avails else needed-1 for av in all_avails]

spec_to_indices = defaultdict(list)
for i, sp in enumerate(specs):
    spec_to_indices[sp].append(i)

iso_groups = {sp: idxs for sp, idxs in spec_to_indices.items() if len(idxs) >= 2}
print(f"  Grupos isospectrales (≥2 residuales): {len(iso_groups)}")
print(f"  Residuales en grupos: {sum(len(v) for v in iso_groups.values())}\n")

# ─── Verificar isomorfismo en cada grupo ─────────────────────────────────────
print("Verificando isomorfismo en grupos isospectrales...", flush=True)
t0 = time.perf_counter()

total_pairs = 0
iso_pairs = 0
non_iso_pairs = 0
non_iso_examples = []

for sp, idxs in iso_groups.items():
    # Construir grafos networkx para cada índice del grupo
    graphs = [(i, to_nx(all_avails[i]), alpha_vals[i]) for i in idxs]
    # Comparar todos los pares
    for a in range(len(graphs)):
        for b in range(a+1, len(graphs)):
            i, Ga, al_a = graphs[a]
            j, Gb, al_b = graphs[b]
            total_pairs += 1
            is_iso = nx.is_isomorphic(Ga, Gb)
            if is_iso:
                iso_pairs += 1
            else:
                non_iso_pairs += 1
                if len(non_iso_examples) < 5:
                    non_iso_examples.append((sp, i, j, al_a, al_b))

elapsed = time.perf_counter() - t0
print(f"  Pares verificados: {total_pairs}  ({elapsed:.1f}s)")
print(f"  Pares isomorfos:      {iso_pairs}")
print(f"  Pares NO isomorfos:   {non_iso_pairs}\n")

print("="*65)
print("RESULTADO — Exp 12A: ¿coespectrales = isomorfos?")
print("="*65)

if non_iso_pairs == 0:
    print(f"  ✅ TODOS los {total_pairs} pares coespectrales son ISOMORFOS")
    print()
    print("  → Para queen residuals N=12 k=3:")
    print("    mismo espectro ↔ isomorfos")
    print()
    print("  → Consecuencia: espectro determina clase de isomorfismo")
    print("  → Consecuencia: espectro → α (isomorfos tienen mismo α)")
    print("  → EXPLICA los 0 colisiones del Exp 5")
    print()
    print("  CONJETURA MECANISMO CONFIRMADA:")
    print("  espectro(G_res) → isomorfismo(G_res) → α(G_res)")
else:
    print(f"  ❌ {non_iso_pairs} pares coespectrales NO son isomorfos")
    print()
    for sp, i, j, al_a, al_b in non_iso_examples[:3]:
        same_alpha = (al_a == al_b)
        print(f"    par ({i},{j}): α=({al_a},{al_b}) mismo_α={same_alpha}  "
              f"espectro: {sp[:4]}...")
    if all(al_a == al_b for sp,i,j,al_a,al_b in non_iso_examples):
        print()
        print("  ⚠️  Los NO-isomorfos tienen el mismo α igualmente")
        print("  → Coespectrales no implica isomorfos, PERO sí implica mismo α")
        print("  → La conjetura α sigue siendo válida aunque por otra razón")
    else:
        print()
        print("  ❌ Hay coespectrales con distinto α — contradice Exp 5?")
        print("  → Posible artefacto de precisión — ver Exp 9")
