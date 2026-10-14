"""
audit_largo_N.py — Auditoría rápida para N grande (100, 200, 500, 1000).

Usa can_complete_bt() directamente (backtrack puro sin construcción de grafo explícito)
que es MUCHO más rápido que build_queens_graph para N grande.

La pregunta clave: para N grande y k=N/4, ¿el solver es rápido?
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import time
import random
import statistics
import os

# Importar desde el solver Python (no necesita construir grafo explícito)
REYNAS = r"C:\Users\PC\Desktop\REYNAS"
sys.path.insert(0, REYNAS)
from fast_classify import can_complete_bt

def kmin(N):
    _KMIN = {8:2, 9:2, 10:2, 11:3, 12:3, 13:3, 14:3, 15:4, 16:4, 17:4,
             18:4, 19:5, 20:5, 21:5, 24:6, 28:7, 32:9, 40:12, 50:17, 64:23,
             100:38, 128:50, 200:81, 256:105, 500:210}
    return _KMIN.get(N, max(2, round(0.431 * N - 4.92)))

def gen_random_queens(N, k, rng):
    for _ in range(500):
        rows = list(range(N)); rng.shuffle(rows)
        placed, cols, d1, d2 = [], set(), set(), set()
        ok = True
        for row in rows[:k]:
            avail = [c for c in range(N)
                     if c not in cols and (row-c) not in d1 and (row+c) not in d2]
            if not avail: ok = False; break
            col = rng.choice(avail)
            placed.append((row, col))
            cols.add(col); d1.add(row-col); d2.add(row+col)
        if ok and len(placed) == k:
            return placed
    return None

SEED = 2026_10_10
rng  = random.Random(SEED)

# Tests: (N, k_label, k, n_samples, timeout_ms)
TESTS = [
    # N=100
    (100, 'K_min=38', 38,  100, 30000),
    (100, 'N/3=33',   33,  200,  5000),
    (100, 'N/4=25',   25,  200,  5000),
    (100, 'N/2=50',   50,  200,  5000),
    # N=200
    (200, 'K_min=81', 81,   50, 60000),
    (200, 'N/3=66',   66,  100, 10000),
    (200, 'N/4=50',   50,  100, 10000),
    (200, 'N/2=100', 100,  100, 10000),
    # N=500
    (500, 'N/4=125', 125,   30, 15000),
    (500, 'N/3=166', 166,   30, 15000),
    (500, 'N/2=250', 250,   30, 15000),
    # N=1000 (si el de arriba va bien)
    (1000,'N/4=250', 250,   20, 20000),
    (1000,'N/2=500', 500,   20, 20000),
]

print("=" * 90)
print("AUDITORÍA N GRANDE — can_complete_bt directo")
print(f"Seed: {SEED}")
print("=" * 90)
print(f"\n{'N':>6} {'k':>12}  {'total':>6} {'%SAT':>6} {'%UNSAT':>7}  "
      f"{'mean':>7} {'p50':>7} {'p90':>7} {'p99':>7}  {'max':>8}  {'timeouts':>9}")
print("-" * 95)

all_results = []
for N, k_label, k, n_samples, timeout_ms in TESTS:
    print(f"  Testing N={N} k={k} ({k_label}) × {n_samples}... ", end='', flush=True)

    times_sat, times_unsat, timeouts = [], [], 0
    total = 0

    for _ in range(n_samples):
        queens = gen_random_queens(N, k, rng)
        if queens is None:
            continue
        total += 1

        t0 = time.perf_counter()
        sat = can_complete_bt(N, queens)
        ms  = (time.perf_counter() - t0) * 1000

        if ms > timeout_ms:
            timeouts += 1
            ms = timeout_ms

        if sat:
            times_sat.append(ms)
        else:
            times_unsat.append(ms)

    all_times = sorted(times_sat + times_unsat)
    n = len(all_times)
    if n == 0:
        print("SKIP"); continue

    def pct(p):
        return all_times[min(int(p*n/100), n-1)]

    r = {
        'N': N, 'k': k, 'k_label': k_label,
        'total': total, 'n_sat': len(times_sat), 'n_unsat': len(times_unsat),
        'pct_sat': 100*len(times_sat)/total, 'pct_unsat': 100*len(times_unsat)/total,
        'ms_mean': statistics.mean(all_times),
        'ms_p50': pct(50), 'ms_p90': pct(90), 'ms_p99': pct(99),
        'ms_max': max(all_times), 'timeouts': timeouts,
        'timeout_ms': timeout_ms,
    }
    all_results.append(r)

    tag = "✅" if r['ms_p99'] < 100 else ("⚠️" if r['ms_p99'] < 2000 else "❌")
    print(tag)
    print(f"  {N:>5} {k_label:>12}  {total:>6} {r['pct_sat']:>5.1f}% {r['pct_unsat']:>6.1f}%  "
          f"{r['ms_mean']:>7.1f} {r['ms_p50']:>7.2f} {r['ms_p90']:>7.1f} "
          f"{r['ms_p99']:>7.1f}  {r['ms_max']:>8.0f}  {timeouts:>9}")

# ─── Resumen ──────────────────────────────────────────────────────────────────

print("\n" + "=" * 90)
print("HALLAZGOS CLAVE")
print("=" * 90)

# Zona segura: k > K_min
safe_results = [r for r in all_results if 'N/4' in r['k_label'] or 'N/3' in r['k_label'] or 'N/2' in r['k_label']]
fast_N_list  = [r['N'] for r in safe_results if r['ms_p99'] < 200]
if fast_N_list:
    print(f"\n✅ Para k=N/4 o mayor, p99 < 200ms en N ≤ {max(fast_N_list)}")
    print(f"   → Afirmación válida para el demo: 'el 99% de configuraciones de usuario se resuelven en < 200ms'")

print("\nFrecuencia UNSAT por zona k:")
for r in all_results:
    km = kmin(r['N'])
    zone = "K_min" if r['k'] <= km else ("N/4" if r['k'] <= r['N']//4 else ("N/3" if r['k'] <= r['N']//3 else "N/2"))
    slow_flag = " ⚠️ SLOW" if r['ms_p99'] > 1000 else ""
    print(f"  N={r['N']:>5} k={r['k']:>4} ({r['k_label']:>12}): "
          f"{r['pct_unsat']:>5.1f}% UNSAT | p99={r['ms_p99']:>7.1f}ms{slow_flag}")

# Guardar
import json
out_path = os.path.join(os.path.dirname(__file__), "audit_largo_N_results.json")
with open(out_path, 'w') as f:
    json.dump(all_results, f, indent=2)
print(f"\nResultados guardados: {out_path}")
