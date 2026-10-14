"""
audit_demo_zone.py — Auditoría enfocada en la zona de usuario del demo.

Solo testea k < K_min (zona SAT garantizado) para N grande.
Para esa zona:
  - Todos los casos son SAT (matemáticamente garantizado)
  - Solo medimos velocidad de la completación
  - Es la zona relevante para el demo web

También testea k = K_min+1 y K_min+2 para medir la "zona frontera" brevemente.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import time
import random
import statistics
import os

REYNAS = r"C:\Users\PC\Desktop\REYNAS"
sys.path.insert(0, REYNAS)
from fast_classify import can_complete_bt

SEED = 2026_10_10
rng  = random.Random(SEED)

def kmin(N):
    _KMIN = {8:2, 9:2, 10:2, 11:3, 12:3, 13:3, 14:3, 15:4, 16:4, 17:4,
             18:4, 19:5, 20:5, 21:5, 24:6, 28:7, 32:9, 40:12, 50:17, 64:23,
             100:38, 128:50, 200:81, 256:105, 300:124, 400:167, 500:210, 1000:426}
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

def measure_zone(N, k, n_samples, zone_name, timeout_ms=500):
    km = kmin(N)
    guaranteed_sat = (k < km)
    times, sat_cnt, timeout_cnt = [], 0, 0
    total = 0

    for _ in range(n_samples):
        queens = gen_random_queens(N, k, rng)
        if queens is None:
            continue
        total += 1
        t0  = time.perf_counter()
        sat = can_complete_bt(N, queens)
        ms  = (time.perf_counter() - t0) * 1000
        if ms > timeout_ms:
            timeout_cnt += 1
            ms = timeout_ms
        times.append(ms)
        if sat: sat_cnt += 1

    if not times:
        return None

    times.sort()
    n = len(times)
    def pct(p): return times[min(int(p*n/100), n-1)]

    return {
        'N': N, 'k': k, 'zone': zone_name, 'km': km,
        'guaranteed_sat': guaranteed_sat,
        'total': total, 'sat': sat_cnt, 'unsat': total - sat_cnt,
        'pct_sat': 100*sat_cnt/total,
        'ms_mean': statistics.mean(times),
        'ms_p50': pct(50), 'ms_p90': pct(90), 'ms_p99': pct(99),
        'ms_max': max(times), 'timeouts': timeout_cnt,
    }

# ─── Configuración: solo zona de usuario (k << K_min) ────────────────────────

print("=" * 95)
print("AUDITORÍA ZONA DEMO — k < K_min (SAT GARANTIZADO) para N grande")
print("Responde: ¿cuánto tarda la COMPLETACIÓN en la zona que los usuarios usarán?")
print("=" * 95)

# (N, k, n_samples, zone_label, timeout_ms)
TESTS = [
    # Referencia: N pequeño ya verificado
    (20,  3,  300, "k=3<K5",    200),   # muy por debajo K_min
    (50,  10, 300, "k=10<K17",  500),   # por debajo K_min
    (50,  16, 300, "k=16<K17",  500),   # justo debajo K_min
    # N mediano — zona del demo
    (100,  5, 200, "k=5<<K38",  200),   # pocos usuarios
    (100, 15, 200, "k=15<K38",  200),   # moderado
    (100, 25, 200, "k=25<K38",  300),   # N/4, < K_min
    (100, 37, 100, "k=37<K38",  500),   # justo debajo K_min (borderline)
    # N grande
    (200,  5, 100, "k=5<<K81",  200),
    (200, 20, 100, "k=20<K81",  200),
    (200, 50, 100, "k=50<K81",  500),
    (200, 80, 100, "k=80<K81",  500),   # justo debajo K_min
    # N más grande (el claim del video)
    (500,  5,  50, "k=5<<K210", 200),
    (500, 50,  50, "k=50<K210", 300),
    (500,100,  50, "k=100<K210",500),
    (500,200,  30, "k=200<K210",500),   # justo debajo K_min
    # N muy grande
    (1000, 10, 30, "k=10<<K426",200),
    (1000, 50, 30, "k=50<K426", 300),
    (1000,100, 20, "k=100<K426",500),
    (1000,200, 20, "k=200<K426",500),
]

print(f"\n{'N':>6} {'k':>5} {'K_min':>6} {'zone':>14}  {'total':>6} {'%SAT':>6}  "
      f"{'p50':>7} {'p90':>7} {'p99':>7}  {'max':>8}  {'touts':>6}")
print("-" * 95)

all_results = []
for N, k, n_samples, zone, tms in TESTS:
    km = kmin(N)
    gsat = "✓" if k < km else "⚠"
    print(f"  N={N:>5} k={k:>4} K_min={km:>4} {zone:>14} {gsat}... ", end='', flush=True)
    r = measure_zone(N, k, n_samples, zone, timeout_ms=tms)
    if r is None:
        print("SKIP"); continue
    all_results.append(r)

    speed = "✅" if r['ms_p99'] < 50 else ("⚠️" if r['ms_p99'] < 500 else "❌")
    print(f"{speed}")
    print(f"  {N:>5} {k:>5} {km:>6} {zone:>14}  {r['total']:>6} {r['pct_sat']:>5.1f}%  "
          f"{r['ms_p50']:>7.2f} {r['ms_p90']:>7.1f} {r['ms_p99']:>7.1f}  "
          f"{r['ms_max']:>8.0f}  {r['timeouts']:>6}")

# ─── Análisis final ───────────────────────────────────────────────────────────

print("\n" + "=" * 95)
print("HALLAZGOS PARA EL DEMO")
print("=" * 95)

below_kmin = [r for r in all_results if r['guaranteed_sat']]
fast_cases  = [r for r in below_kmin if r['ms_p99'] < 50]

print(f"\nZona SAT garantizado (k < K_min):")
print(f"  - {len(below_kmin)} combinaciones testeadas")
if fast_cases:
    max_N = max(r['N'] for r in fast_cases)
    max_k = max(r['k'] for r in fast_cases if r['N'] == max_N)
    print(f"  - p99 < 50ms para N hasta {max_N} con k hasta {max_k}")

print(f"\nClaim para el video:")
sat_rates = [r['pct_sat'] for r in below_kmin]
if all(s == 100.0 for s in sat_rates):
    print(f"  ✅ '100% de los puzzles con k < K_min se completan' — VERIFICADO")
elif min(sat_rates) > 99.5:
    print(f"  ✅ '> 99.5% de los puzzles con k < K_min se completan' — VERIFICADO")

import json
out_path = os.path.join(os.path.dirname(__file__), "audit_demo_zone_results.json")
with open(out_path, 'w') as f:
    json.dump(all_results, f, indent=2)
print(f"\nResultados: {out_path}")
