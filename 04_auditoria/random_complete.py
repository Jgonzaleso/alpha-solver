"""
random_complete.py — Estrategia de completación aleatoria para k << K_min.

IDEA:
  Para k reinas ya colocadas donde k << K_min(N), casi todas las configuraciones
  son SAT. En lugar de calcular alpha exacto (que puede ser lento en el peor caso),
  intentamos completar de forma aleatoria:

  1. Tomamos las k reinas colocadas.
  2. Intentamos colocar N-k reinas adicionales de forma aleatoria (greedy).
  3. Si algún intento funciona → SAT garantizado, sin backtracking.
  4. Si N_INTENTOS fallan → pasamos al solver exacto.

PREGUNTA A RESPONDER:
  ¿Cuántos intentos aleatorios necesitamos para encontrar SAT con probabilidad ≥ 99%?
  ¿Para qué valores de (N, k) funciona esto de forma confiable?

IMPORTANTE: Este método solo certifica SAT (si encuentra solución). Para UNSAT
necesitamos el solver exacto. Pero si UNSAT es muy raro para k << K_min, la
estrategia aleatoria primero es un gran speedup práctico.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ctypes
import os
import time
import random
import statistics
from collections import defaultdict

# ─── Cargar DLL ───────────────────────────────────────────────────────────────

DLL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "01_solver", "alpha_general.dll")
if not os.path.exists(DLL_PATH):
    DLL_PATH = r"C:\Users\PC\Desktop\REYNAS\alpha_general.dll"

_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)

lib = ctypes.CDLL(DLL_PATH)
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]
lib.alpha_build_general.restype  = _I
# 🔴 NO usar alpha_solve_sat (línea RSA, FALSE-UNSAT). Ver PROHIBIDO_LINEA_RSA.md
lib.alpha_solve_general.argtypes = []
lib.alpha_solve_general.restype  = _I
lib.alpha_nodes_general.argtypes = []
lib.alpha_nodes_general.restype  = ctypes.c_uint64

# ─── K_min ────────────────────────────────────────────────────────────────────

def kmin(N):
    _KMIN = {8:2, 9:2, 10:2, 11:3, 12:3, 13:3, 14:3, 15:4,
             16:4, 17:4, 18:4, 19:5, 20:5, 21:5, 24:6, 28:7, 32:9,
             40:12, 50:17, 64:23, 100:38, 200:81, 500:210}
    return _KMIN.get(N, max(2, round(0.431 * N - 4.92)))

# ─── Completación aleatoria pura (sin DLL) ────────────────────────────────────

def try_random_complete(N, placed_queens, rng):
    """
    Intenta completar de forma aleatoria. Si logra colocar N-k reinas
    en las filas libres → retorna la lista completa. Si falla → None.
    """
    pr  = {r for r, c in placed_queens}
    pc  = set(c for r, c in placed_queens)
    pd1 = {r - c for r, c in placed_queens}
    pd2 = {r + c for r, c in placed_queens}

    free_rows = [r for r in range(N) if r not in pr]
    rng.shuffle(free_rows)  # orden aleatorio

    solution = list(placed_queens)
    for r in free_rows:
        avail = [c for c in range(N)
                 if c not in pc and (r - c) not in pd1 and (r + c) not in pd2]
        if not avail:
            return None
        col = rng.choice(avail)
        solution.append((r, col))
        pc.add(col)
        pd1.add(r - col)
        pd2.add(r + col)
    return solution

def random_complete_n_tries(N, placed_queens, n_tries, rng):
    """
    Intenta completar n_tries veces. Si alguna funciona, retorna la solución
    y el número de intentos usados. Si todas fallan, retorna (None, n_tries).
    """
    for attempt in range(1, n_tries + 1):
        sol = try_random_complete(N, placed_queens, rng)
        if sol is not None:
            return sol, attempt
    return None, n_tries

# ─── Generador de placements aleatorios ──────────────────────────────────────

def gen_random_queens(N, k, rng):
    for _ in range(200):
        rows = list(range(N))
        rng.shuffle(rows)
        placed = []
        cols, d1, d2 = set(), set(), set()
        ok = True
        for row in rows[:k]:
            avail = [c for c in range(N)
                     if c not in cols and (row - c) not in d1 and (row + c) not in d2]
            if not avail:
                ok = False
                break
            col = rng.choice(avail)
            placed.append((row, col))
            cols.add(col); d1.add(row - col); d2.add(row + col)
        if ok and len(placed) == k:
            return placed
    return None

# ─── Experimento 1: Tasa de éxito por número de intentos ─────────────────────

def exp1_success_rate(N, k, n_samples, max_tries, rng):
    """
    Para n_samples configuraciones aleatorias, mide:
    - Tasa de éxito con 1, 2, 5, 10, 20, 50 intentos aleatorios
    - Tiempo promedio de la estrategia aleatoria
    """
    results = {t: 0 for t in [1, 2, 5, 10, 20, 50] if t <= max_tries}
    total = 0
    times = []

    for _ in range(n_samples):
        queens = gen_random_queens(N, k, rng)
        if queens is None:
            continue
        total += 1

        t0 = time.perf_counter()
        sol, attempts_used = random_complete_n_tries(N, queens, max_tries, rng)
        elapsed = (time.perf_counter() - t0) * 1000
        times.append(elapsed)

        if sol is not None:
            for t in results:
                if attempts_used <= t:
                    results[t] += 1

    rates = {t: (results[t] / total * 100 if total > 0 else 0) for t in results}
    return {
        'N': N, 'k': k, 'total': total,
        'success_rates': rates,
        'ms_mean': statistics.mean(times) if times else 0,
        'ms_p99': sorted(times)[int(0.99 * len(times))] if times else 0,
    }

# ─── Experimento 2: Comparar random vs solver exacto ─────────────────────────

def build_queens_graph(N, placed_queens):
    pr  = {r for r, c in placed_queens}
    pc  = {c for r, c in placed_queens}
    pd1 = {r - c for r, c in placed_queens}
    pd2 = {r + c for r, c in placed_queens}
    free_rows = [r for r in range(N) if r not in pr]
    n_vars = len(free_rows)
    n_vals = N
    domains = [0] * (n_vars * n_vals)
    for vi, r in enumerate(free_rows):
        for a in range(N):
            if a not in pc and (r - a) not in pd1 and (r + a) not in pd2:
                domains[vi * n_vals + a] = 1
    confs = []
    for vi in range(n_vars):
        ri = free_rows[vi]
        for vj in range(vi + 1, n_vars):
            rj = free_rows[vj]
            dr = abs(ri - rj)
            for a in range(N):
                if not domains[vi * n_vals + a]:
                    continue
                for b in [a, a - dr, a + dr]:
                    if 0 <= b < N and domains[vj * n_vals + b]:
                        confs.append((vi, a, vj, b))
    return n_vars, n_vals, domains, confs

def exp2_hybrid_strategy(N, k, n_samples, n_random_tries, rng):
    """
    Estrategia híbrida:
      1. Intenta random n_random_tries veces (muy rápido)
      2. Si falla, usa solver exacto (lento pero correcto)

    Mide:
    - % resueltos por random (sin necesitar solver exacto)
    - Tiempo promedio total (random + solver cuando necesario)
    - Tiempo promedio si solo usáramos solver exacto
    """
    solved_by_random = 0
    total = 0
    times_hybrid = []
    times_exact = []

    for _ in range(n_samples):
        queens = gen_random_queens(N, k, rng)
        if queens is None:
            continue
        total += 1

        # Estrategia 1: random primero
        t0 = time.perf_counter()
        sol, _ = random_complete_n_tries(N, queens, n_random_tries, rng)
        if sol is not None:
            solved_by_random += 1
            times_hybrid.append((time.perf_counter() - t0) * 1000)
        else:
            # Fallback al solver exacto
            n_vars, n_vals, domains, confs = build_queens_graph(N, queens)
            for vi in range(n_vars):
                if not any(domains[vi * n_vals + a] for a in range(n_vals)):
                    times_hybrid.append((time.perf_counter() - t0) * 1000)
                    break
            else:
                dom_arr  = (ctypes.c_int * len(domains))(*domains)
                conf_arr = (ctypes.c_int * (len(confs) * 4))()
                for i, (vi, a, vj, b) in enumerate(confs):
                    conf_arr[4*i]=vi; conf_arr[4*i+1]=a; conf_arr[4*i+2]=vj; conf_arr[4*i+3]=b
                lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
                lib.alpha_solve_general()
                times_hybrid.append((time.perf_counter() - t0) * 1000)

        # Estrategia 2: solver exacto solo (para comparar)
        n_vars, n_vals, domains, confs = build_queens_graph(N, queens)
        dom_arr  = (ctypes.c_int * len(domains))(*domains)
        conf_arr = (ctypes.c_int * (len(confs) * 4))()
        for i, (vi, a, vj, b) in enumerate(confs):
            conf_arr[4*i]=vi; conf_arr[4*i+1]=a; conf_arr[4*i+2]=vj; conf_arr[4*i+3]=b
        t1 = time.perf_counter()
        lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
        lib.alpha_solve_general()
        times_exact.append((time.perf_counter() - t1) * 1000)

    return {
        'N': N, 'k': k, 'total': total,
        'pct_random_solves': 100 * solved_by_random / total if total else 0,
        'n_random_tries': n_random_tries,
        'ms_hybrid_mean': statistics.mean(times_hybrid) if times_hybrid else 0,
        'ms_hybrid_p99':  sorted(times_hybrid)[int(0.99 * len(times_hybrid))] if times_hybrid else 0,
        'ms_exact_mean':  statistics.mean(times_exact) if times_exact else 0,
        'ms_exact_p99':   sorted(times_exact)[int(0.99 * len(times_exact))] if times_exact else 0,
    }

# ─── Ejecución principal ──────────────────────────────────────────────────────

SEED = 2026_10_10
rng = random.Random(SEED)

print("=" * 80)
print("RANDOM COMPLETE — Estrategia de completación aleatoria")
print(f"Seed: {SEED}")
print("=" * 80)

# Experimento 1: Tasa de éxito por número de intentos
print("\n--- EXPERIMENTO 1: ¿Cuántos intentos necesitamos? ---")
print(f"\n{'N':>5} {'k':>6} {'1 try%':>7} {'5 try%':>7} {'10 try%':>8} {'20 try%':>8} {'ms_mean':>8}")
print("-" * 60)

E1_TESTS = [
    (20,  5,  500),   # N/4
    (20,  2,  500),   # K_min (difícil)
    (50,  12, 300),   # N/4
    (50,  17, 300),   # K_min
    (100, 25, 200),   # N/4
    (100, 38, 200),   # K_min
    (200, 50, 100),   # N/4
    (200, 81, 100),   # K_min
    (500, 125, 50),   # N/4
]

e1_results = []
for N, k, n_samples in E1_TESTS:
    km = kmin(N)
    label = f"K_min={km}" if k == km else f"N/{N//k if N//k > 0 else '?'}={k}"
    r = exp1_success_rate(N, k, n_samples, max_tries=50, rng=rng)
    e1_results.append(r)
    sr = r['success_rates']
    print(f"  {N:>4} {k:>5} ({label})  "
          f"{sr.get(1,0):>6.1f}% {sr.get(5,0):>6.1f}% {sr.get(10,0):>7.1f}% "
          f"{sr.get(20,0):>7.1f}%  {r['ms_mean']:>7.2f}")

# Experimento 2: Estrategia híbrida vs solo solver exacto
print("\n--- EXPERIMENTO 2: Híbrido (random+exacto) vs solo exacto ---")
print(f"\n{'N':>5} {'k':>5} {'%randSolve':>11} {'hybrid_mean':>12} {'exact_mean':>11} {'speedup':>8}")
print("-" * 70)

E2_TESTS = [
    (50,  12, 200, 20),   # N/4, 20 intentos random
    (100, 25, 100, 20),   # N/4
    (200, 50,  50, 20),   # N/4
    (500, 125, 30, 20),   # N/4
]

for N, k, n_samples, n_rand in E2_TESTS:
    r = exp2_hybrid_strategy(N, k, n_samples, n_rand, rng)
    speedup = r['ms_exact_mean'] / r['ms_hybrid_mean'] if r['ms_hybrid_mean'] > 0 else 0
    print(f"  {N:>4} {k:>4}   {r['pct_random_solves']:>10.1f}%  "
          f"{r['ms_hybrid_mean']:>11.2f}  {r['ms_exact_mean']:>10.2f}  {speedup:>7.1f}×")

print("\n" + "=" * 80)
print("CONCLUSIONES")
print("=" * 80)
print("\nSi 'pct_random_solves' > 95% → la estrategia aleatoria funciona para k=N/4.")
print("Si speedup > 3× → vale la pena integrar random_complete en el solver.")
print("Si speedup < 1× → la estrategia aleatoria añade overhead innecesario.")
print("\nVer audit_masivo.py para análisis de frecuencia UNSAT.")
