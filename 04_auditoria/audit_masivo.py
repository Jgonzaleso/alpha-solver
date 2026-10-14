"""
audit_masivo.py — Auditoría sistemática del solver para el lanzamiento viral.

PREGUNTAS CLAVE:
  1. Para k=N/4 (zona práctica de usuario): ¿qué % son UNSAT? ¿qué tan rápido?
  2. Para k=K_min (zona peligrosa teórica): ¿cuántos casos exponenciales hay?
  3. Para k=N/2 (muchas reinas): ¿siempre rápido?
  4. ¿Cuál es el N máximo con p99 < 100ms?

METODOLOGÍA:
  - Usa alpha_general.dll (C, -O3) vía ctypes — el solver real
  - Genera placements ALEATORIOS (no enumerados) para N grandes
  - Mide distribución de tiempos: mean, p50, p90, p99, p99.9, max
  - Mide frecuencia UNSAT por (N, k)
  - Registra casos lentos para análisis posterior

SALIDA:
  - Tabla por (N, k) con todos los percentiles
  - Lista de los 10 casos más lentos por (N, k)
  - audit_results.md con conclusiones

IMPORTANTE: No usa tablas precomputadas. El solver trabaja desde cero en cada instancia.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ctypes
import os
import time
import random
import math
import statistics
from collections import defaultdict

# ─── Cargar DLL ───────────────────────────────────────────────────────────────

DLL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "01_solver", "alpha_general.dll")
if not os.path.exists(DLL_PATH):
    # fallback: buscar en REYNAS raíz
    DLL_PATH = r"C:\Users\PC\Desktop\REYNAS\alpha_general.dll"

_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)
_U64 = ctypes.c_uint64

lib = ctypes.CDLL(DLL_PATH)
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]
lib.alpha_build_general.restype  = _I
lib.alpha_solve_sat.argtypes     = [_I]
lib.alpha_solve_sat.restype      = _I
lib.alpha_solve_general.argtypes = []
lib.alpha_solve_general.restype  = _I
lib.alpha_nodes_general.argtypes = []
lib.alpha_nodes_general.restype  = _U64

print(f"DLL cargada: {DLL_PATH}")

# ─── K_min de referencia ──────────────────────────────────────────────────────

_KMIN = {8:2, 9:2, 10:2, 11:3, 12:3, 13:3, 14:3, 15:4,
         16:4, 17:4, 18:4, 19:5, 20:5, 21:5, 24:6, 28:7, 32:9,
         40:12, 50:17, 64:23, 100:38, 200:81, 500:210}

def kmin(N):
    return _KMIN.get(N, max(2, round(0.431 * N - 4.92)))

# ─── Construcción del grafo de conflictos para N-Queens ──────────────────────

def build_queens_graph(N, placed_queens):
    """
    Dado un tablero NxN con 'placed_queens' ya colocadas, construye el grafo
    de conflictos para las filas libres.
    Retorna (n_vars, n_vals, domains_flat, confs_list).
    """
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

def solve_queens_c(N, placed_queens, mode='is'):
    """
    Resuelve N-Queens completion en C.
    🔴 SOLO modo 'is': usa alpha_solve_general (IS máximo). SAT ⟺ alpha == n_vars.
    El modo 'sat' (alpha_solve_sat) está PROHIBIDO: da FALSE-UNSAT (línea RSA).
    Ver VIRAL_LAUNCH/PROHIBIDO_LINEA_RSA.md
    Retorna (sat: bool, nodes: int, time_ms: float)
    """
    n_vars, n_vals, domains, confs = build_queens_graph(N, placed_queens)
    needed = n_vars  # necesitamos asignar TODAS las filas libres

    # Chequeo trivial: algún dominio vacío
    for vi in range(n_vars):
        if not any(domains[vi * n_vals + a] for a in range(n_vals)):
            return False, 0, 0.0

    dom_arr  = (ctypes.c_int * len(domains))(*domains)
    conf_arr = (ctypes.c_int * (len(confs) * 4))()
    for i, (vi, a, vj, b) in enumerate(confs):
        conf_arr[4*i] = vi; conf_arr[4*i+1] = a
        conf_arr[4*i+2] = vj; conf_arr[4*i+3] = b

    rc = lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
    if rc != 0:
        # 🔴 build falló (overflow límites DLL: MAX_VARS=256/MAX_VALS=1024/MAX_CONFS=12M).
        # NO devolver False (se confundiría con UNSAT) ni correr solve (daría estado stale).
        raise RuntimeError(f"alpha_build_general rc={rc} N={N} n_vars={n_vars} n_vals={n_vals} confs={len(confs)}")

    t0 = time.perf_counter()
    alpha = lib.alpha_solve_general()          # IS máximo (único modo permitido)
    sat = (alpha == needed)                      # SAT ⟺ se cubren todas las filas libres
    elapsed = (time.perf_counter() - t0) * 1000
    nodes = lib.alpha_nodes_general()
    return sat, nodes, elapsed

# ─── Generador de placements ALEATORIOS ──────────────────────────────────────

def gen_random_queens(N, k, rng):
    """
    Genera un placement VÁLIDO de k reinas en NxN de forma aleatoria.
    Devuelve lista de (row, col) o None si no encuentra en límite de intentos.
    Las reinas no se atacan entre sí.
    """
    MAX_ATTEMPTS = 200
    for _ in range(MAX_ATTEMPTS):
        rows = list(range(N))
        rng.shuffle(rows)
        placed = []
        cols = set()
        d1 = set()
        d2 = set()
        ok = True
        for row in rows[:k]:
            # Columnas disponibles para esta fila
            avail_cols = [c for c in range(N)
                          if c not in cols and (row - c) not in d1 and (row + c) not in d2]
            if not avail_cols:
                ok = False
                break
            col = rng.choice(avail_cols)
            placed.append((row, col))
            cols.add(col)
            d1.add(row - col)
            d2.add(row + col)
        if ok and len(placed) == k:
            return placed
    return None

# ─── Runner de auditoría ──────────────────────────────────────────────────────

def audit_cell(N, k, n_samples, rng, timeout_ms=5000):
    """
    Audita una celda (N, k): genera n_samples configs aleatorias y mide:
    - % SAT, % UNSAT
    - Distribución de tiempos
    - Casos lentos (> timeout_ms se abortan con nota)
    """
    times_sat   = []
    times_unsat = []
    nodes_all   = []
    slow_cases  = []
    generated   = 0
    skipped     = 0

    for _ in range(n_samples):
        queens = gen_random_queens(N, k, rng)
        if queens is None:
            skipped += 1
            continue
        generated += 1

        sat, nodes, ms = solve_queens_c(N, queens, mode='sat')
        nodes_all.append(nodes)

        if ms > timeout_ms:
            slow_cases.append({'queens': queens, 'sat': sat, 'ms': ms, 'nodes': nodes})
            ms = timeout_ms  # cap para estadísticas
            # lo contamos pero anotamos como timeout

        if sat:
            times_sat.append(ms)
        else:
            times_unsat.append(ms)

    total = generated
    if total == 0:
        return None

    all_times = times_sat + times_unsat
    all_times.sort()
    n = len(all_times)

    def pct(p):
        idx = min(int(p * n / 100), n - 1)
        return all_times[idx] if all_times else 0.0

    return {
        'N': N, 'k': k,
        'total': total,
        'skipped': skipped,
        'n_sat': len(times_sat),
        'n_unsat': len(times_unsat),
        'pct_sat': 100 * len(times_sat) / total if total else 0,
        'pct_unsat': 100 * len(times_unsat) / total if total else 0,
        'ms_mean': statistics.mean(all_times) if all_times else 0,
        'ms_p50':  pct(50),
        'ms_p90':  pct(90),
        'ms_p99':  pct(99),
        'ms_p999': pct(99.9),
        'ms_max':  max(all_times) if all_times else 0,
        'nodes_mean': statistics.mean(nodes_all) if nodes_all else 0,
        'nodes_max':  max(nodes_all) if nodes_all else 0,
        'slow_cases': slow_cases,
        'timeout_ms': timeout_ms,
    }

# ─── Configuración de la auditoría ───────────────────────────────────────────

# (N, k_description, k_value, n_samples)
# k_description: 'kmin', 'N/4', 'N/3', 'N/2'
def make_tests():
    tests = []
    configs = [
        # N pequeño — referencia (sabemos los resultados exactos)
        (8,   None, 50),
        (12,  None, 200),
        (16,  None, 200),
        (20,  None, 300),
        # N mediano — zona importante para el demo
        (30,  None, 300),
        (50,  None, 500),
        (100, None, 500),
        # N grande — el claim del video
        (200, None, 300),
        (500, None, 100),
    ]
    for N, _, n_samples in configs:
        km = kmin(N)
        k_quarter = max(km, N // 4)
        k_third   = max(km, N // 3)
        k_half    = N // 2

        tests.append((N, f'K_min={km}',   km,        n_samples))
        if k_quarter != km:
            tests.append((N, f'N/4={k_quarter}', k_quarter, n_samples))
        if k_third != km and k_third != k_quarter:
            tests.append((N, f'N/3={k_third}',   k_third,   n_samples))
        tests.append((N, f'N/2={k_half}',  k_half,    n_samples))
    return tests

# ─── Ejecución principal ──────────────────────────────────────────────────────

SEED = 2026_10_10
rng = random.Random(SEED)

print("=" * 90)
print("AUDITORÍA MASIVA — Alpha Solver N-Queens Completion")
print(f"Seed: {SEED}  |  DLL: {os.path.basename(DLL_PATH)}")
print("=" * 90)
print(f"\n{'N':>5} {'k':>12} {'total':>6} {'%SAT':>6} {'%UNSAT':>7} "
      f"{'mean':>7} {'p50':>7} {'p90':>7} {'p99':>7} {'p99.9':>7} {'max':>8} {'nodes_mean':>11}")
print("-" * 90)

all_results = []
TESTS = make_tests()

for N, k_desc, k, n_samples in TESTS:
    print(f"  Testing N={N} k={k} ({k_desc}) × {n_samples}... ", end='', flush=True)
    r = audit_cell(N, k, n_samples, rng, timeout_ms=10000)
    if r is None:
        print("SKIP (no placements)")
        continue
    all_results.append(r)

    tag = "⚠" if r['ms_p99'] > 1000 else ("✓" if r['ms_p99'] < 100 else "~")
    print(f"{tag}")
    print(f"  {N:>5} {k_desc:>12} {r['total']:>6} {r['pct_sat']:>5.1f}% {r['pct_unsat']:>6.1f}%  "
          f"{r['ms_mean']:>7.2f} {r['ms_p50']:>7.2f} {r['ms_p90']:>7.2f} "
          f"{r['ms_p99']:>7.1f} {r['ms_p999']:>7.1f} {r['ms_max']:>8.1f}  "
          f"{r['nodes_mean']:>11.0f}")

    if r['slow_cases']:
        print(f"    *** {len(r['slow_cases'])} caso(s) lento(s) (>{r['timeout_ms']}ms):")
        for sc in r['slow_cases'][:3]:
            print(f"      SAT={sc['sat']} ms={sc['ms']:.0f} nodes={sc['nodes']} queens={sc['queens'][:4]}...")

# ─── Tabla resumen final ──────────────────────────────────────────────────────

print("\n" + "=" * 90)
print("TABLA RESUMEN")
print("=" * 90)
print(f"\n{'N':>5} {'k':>12}  {'%SAT':>6} {'%UNSAT':>7}  {'p99 ms':>8}  {'max ms':>8}  {'Estado'}")
print("-" * 70)
for r in all_results:
    if r['ms_p99'] < 10:
        estado = "✅ EXCELENTE (<10ms p99)"
    elif r['ms_p99'] < 100:
        estado = "✅ BUENO (<100ms p99)"
    elif r['ms_p99'] < 1000:
        estado = "⚠️  ACEPTABLE (<1s p99)"
    else:
        estado = "❌ LENTO (>1s p99)"
    print(f"  {r['N']:>3} {r['k_desc'] if hasattr(r,'k_desc') else '':>12}  "
          f"{r['pct_sat']:>5.1f}% {r['pct_unsat']:>6.1f}%  "
          f"{r['ms_p99']:>8.1f}  {r['ms_max']:>8.1f}  {estado}")

# ─── Análisis de UNSAT para k=N/4 ────────────────────────────────────────────

print("\n" + "=" * 90)
print("ANÁLISIS CLAVE: Frecuencia UNSAT para k≈N/4 (zona de usuario)")
print("=" * 90)
quarter_results = [r for r in all_results if 'N/4' in str(r.get('k', '')) or
                   abs(r['k'] - r['N']//4) <= 2]

for r in quarter_results:
    print(f"\n  N={r['N']}, k={r['k']}:")
    print(f"    SAT: {r['n_sat']}/{r['total']} ({r['pct_sat']:.1f}%)")
    print(f"    UNSAT: {r['n_unsat']}/{r['total']} ({r['pct_unsat']:.1f}%)")
    print(f"    Tiempo p99: {r['ms_p99']:.1f}ms | max: {r['ms_max']:.1f}ms")
    if r['pct_unsat'] < 1.0:
        print(f"    → ✅ UNSAT es muy raro (<1%). Argumento 'Miller-Rabin' VÁLIDO.")
    elif r['pct_unsat'] < 5.0:
        print(f"    → ⚠️  UNSAT es raro (<5%). Argumento válido con matiz.")
    else:
        print(f"    → ❌ UNSAT no es tan raro ({r['pct_unsat']:.1f}%). Revisar argumento.")

# ─── Guardar resultados ───────────────────────────────────────────────────────

import json

output_path = os.path.join(os.path.dirname(__file__), "audit_results.json")
with open(output_path, 'w') as f:
    # No guardar los slow_cases completos (demasiado grande), solo conteo
    save_results = []
    for r in all_results:
        r2 = {k: v for k, v in r.items() if k != 'slow_cases'}
        r2['n_slow'] = len(r.get('slow_cases', []))
        save_results.append(r2)
    json.dump(save_results, f, indent=2)
print(f"\nResultados guardados en: {output_path}")

# ─── Conclusión para el paper ────────────────────────────────────────────────

print("\n" + "=" * 90)
print("CONCLUSIONES PARA EL VIDEO/PAPER")
print("=" * 90)

fast_N = [r['N'] for r in all_results if r['ms_p99'] < 100]
if fast_N:
    print(f"\n✅ Claim afirmable: 'p99 < 100ms para N ≤ {max(fast_N)}'")
else:
    print("\n⚠️  Ningún N tiene p99 < 100ms. Revisar solver o ajustar claim.")

print("\n(Ejecutar audit_kmin_freq.py para análisis más detallado de k=K_min)")
print("(Ejecutar random_complete.py para probar estrategia de completación aleatoria)")
