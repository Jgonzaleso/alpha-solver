"""
debug_unsat_cases.py — Reproducir y verificar los casos UNSAT que reporta el C solver
para k < K_min (zona donde TODOS deberían ser SAT).

HIPÓTESIS A: Los casos son VERDADERAMENTE UNSAT → K_min está sobreestimado
HIPÓTESIS B: El solver C tiene un bug → false negatives

MÉTODO: Reproducir los mismos casos con la misma semilla, verificar con
Python BT directo (sin encodificación IS) para cada caso que el C dice UNSAT.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import ctypes, os, time, random

REYNAS = r"C:\Users\PC\Desktop\REYNAS"
DLL_PATH = os.path.join(REYNAS, "VIRAL_LAUNCH", "01_solver", "alpha_general.dll")
if not os.path.exists(DLL_PATH):
    DLL_PATH = os.path.join(REYNAS, "alpha_general.dll")

_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)
lib = ctypes.CDLL(DLL_PATH)
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]; lib.alpha_build_general.restype = _I
lib.alpha_solve_sat.argtypes     = [_I];                   lib.alpha_solve_sat.restype     = _I
lib.alpha_nodes_general.argtypes = [];                     lib.alpha_nodes_general.restype = ctypes.c_uint64

SEED = 2026_10_10

# ─── K_min table exacta ───────────────────────────────────────────────────────
def kmin(N):
    _KMIN = {8:2,9:2,10:2,11:3,12:3,13:3,14:3,15:4,16:4,17:4,18:4,19:5,
             20:5,21:5,24:6,28:7,32:9,40:12,50:17,64:23,100:38,128:50,
             200:81,256:105,300:124,400:167,500:210,1000:426}
    return _KMIN.get(N, max(2, round(0.431*N - 4.92)))

# ─── Generación idéntica a audit_c_demo_zone.py ───────────────────────────────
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
            placed.append((row, col)); cols.add(col); d1.add(row-col); d2.add(row+col)
        if ok and len(placed) == k: return placed
    return None

def validate_placement(N, queens):
    """Verificar que la colocación es válida (no-atacantes)."""
    for i, (r1, c1) in enumerate(queens):
        for j, (r2, c2) in enumerate(queens):
            if i >= j: continue
            if r1 == r2 or c1 == c2 or abs(r1-r2) == abs(c1-c2):
                return False, f"Queens {i}({r1},{c1}) y {j}({r2},{c2}) se atacan"
    return True, "ok"

# ─── Solver C (via IS encoding) ───────────────────────────────────────────────
def build_queens_graph(N, placed_queens):
    pr  = {r for r,c in placed_queens}; pc  = {c for r,c in placed_queens}
    pd1 = {r-c for r,c in placed_queens}; pd2 = {r+c for r,c in placed_queens}
    free_rows = [r for r in range(N) if r not in pr]
    n_vars, n_vals = len(free_rows), N
    domains = [0]*(n_vars*n_vals)
    for vi, r in enumerate(free_rows):
        for a in range(N):
            if a not in pc and (r-a) not in pd1 and (r+a) not in pd2:
                domains[vi*n_vals+a] = 1
    confs = []
    for vi in range(n_vars):
        ri = free_rows[vi]
        for vj in range(vi+1, n_vars):
            rj = free_rows[vj]; dr = abs(ri-rj)
            for a in range(N):
                if not domains[vi*n_vals+a]: continue
                for b in [a, a-dr, a+dr]:
                    if 0 <= b < N and domains[vj*n_vals+b]:
                        confs.append((vi, a, vj, b))
    return n_vars, n_vals, domains, confs, free_rows

def solve_c(N, queens):
    n_vars, n_vals, domains, confs, free_rows = build_queens_graph(N, queens)
    # Verificar dominios vacíos
    empty_domains = []
    for vi in range(n_vars):
        vals = [a for a in range(n_vals) if domains[vi*n_vals+a]]
        if not vals:
            empty_domains.append((vi, free_rows[vi]))
    if empty_domains:
        return False, 0, 0.0, "empty_domain", empty_domains, free_rows, domains
    dom_arr  = (ctypes.c_int*len(domains))(*domains)
    conf_arr = (ctypes.c_int*(len(confs)*4))()
    for i,(vi,a,vj,b) in enumerate(confs):
        conf_arr[4*i]=vi; conf_arr[4*i+1]=a; conf_arr[4*i+2]=vj; conf_arr[4*i+3]=b
    lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
    t0 = time.perf_counter()
    sat = bool(lib.alpha_solve_sat(n_vars))
    ms = (time.perf_counter()-t0)*1000
    return sat, lib.alpha_nodes_general(), ms, "solver", [], free_rows, domains

# ─── Verificador Python BT DIRECTO (sin encodificación IS) ────────────────────
def python_bt_direct(N, queens, timeout_ms=30000):
    """
    Backtracking directo sobre el tablero N×N.
    Intenta completar la colocación parcial sin usar IS encoding.
    Mucho más lento pero completamente independiente del C solver.
    """
    placed_rows = {r for r,c in queens}
    used_cols   = {c for r,c in queens}
    used_d1     = {r-c for r,c in queens}
    used_d2     = {r+c for r,c in queens}
    free_rows   = [r for r in range(N) if r not in placed_rows]

    calls = [0]
    t_start = time.perf_counter()

    def bt(idx, cur_cols, cur_d1, cur_d2):
        calls[0] += 1
        if (time.perf_counter()-t_start)*1000 > timeout_ms:
            raise TimeoutError
        if idx == len(free_rows):
            return True
        r = free_rows[idx]
        for c in range(N):
            if c in cur_cols or (r-c) in cur_d1 or (r+c) in cur_d2:
                continue
            cur_cols.add(c); cur_d1.add(r-c); cur_d2.add(r+c)
            if bt(idx+1, cur_cols, cur_d1, cur_d2):
                return True
            cur_cols.remove(c); cur_d1.remove(r-c); cur_d2.remove(r+c)
        return False

    try:
        result = bt(0, set(used_cols), set(used_d1), set(used_d2))
        ms = (time.perf_counter()-t_start)*1000
        return result, calls[0], ms, False
    except TimeoutError:
        ms = (time.perf_counter()-t_start)*1000
        return None, calls[0], ms, True  # timeout

# ─── Análisis de dominios ─────────────────────────────────────────────────────
def analyze_domains(N, queens, domains, free_rows):
    """Para cada fila libre, mostrar cuántos valores quedan."""
    n_vals = N
    stats = []
    for vi, r in enumerate(free_rows):
        vals = [a for a in range(n_vals) if domains[vi*n_vals+a]]
        stats.append((r, len(vals), vals[:8]))  # primeros 8 valores
    return stats

# ─── EXPERIMENTO PRINCIPAL ───────────────────────────────────────────────────
def debug_zone(N, k, n_samples, label):
    print(f"\n{'='*80}")
    print(f"DEBUGGING N={N} k={k} K_min={kmin(N)} label={label}")
    print(f"Generando {n_samples} casos con semilla {SEED}...")
    print(f"{'='*80}")

    rng = random.Random(SEED)
    unsat_cases = []
    sat_count = 0
    total = 0

    for trial in range(n_samples):
        q = gen_random_queens(N, k, rng)
        if q is None: continue
        total += 1

        sat, nodes, ms, reason, empty_doms, free_rows, domains = solve_c(N, q)

        if sat:
            sat_count += 1
        else:
            print(f"\n  !! CASO {trial+1}: C solver dice UNSAT (k={k} < K_min={kmin(N)})")
            print(f"     Placement: {q}")
            print(f"     Razón: {reason}")
            if empty_doms:
                print(f"     Filas con dominio vacío: {empty_doms}")

            # Validar que la colocación es correcta
            valid, msg = validate_placement(N, q)
            print(f"     Colocación válida: {valid} ({msg})")

            if valid:
                # Mostrar dominios para las filas libres
                n_vars, n_vals2, domains2, confs, free_rows2 = build_queens_graph(N, q)
                domain_stats = analyze_domains(N, q, domains2, free_rows2)
                min_dom = min(cnt for _, cnt, _ in domain_stats)
                max_dom = max(cnt for _, cnt, _ in domain_stats)
                print(f"     Dominio min={min_dom} max={max_dom} en {len(domain_stats)} filas libres")
                if min_dom == 0:
                    empty = [(r, cnt) for r, cnt, _ in domain_stats if cnt == 0]
                    print(f"     Filas con dominio VACÍO: {empty}")
                elif min_dom <= 2:
                    small = [(r, cnt, v) for r, cnt, v in domain_stats if cnt <= 2]
                    print(f"     Filas con dominio pequeño (≤2): {small}")

                # Verificar con Python BT directo
                print(f"     Verificando con Python BT directo (timeout=15s)...")
                t_ref = time.perf_counter()
                py_sat, py_calls, py_ms, py_timeout = python_bt_direct(N, q, timeout_ms=15000)
                print(f"     Python BT: {'TIMEOUT' if py_timeout else ('SAT' if py_sat else 'UNSAT')}")
                print(f"     Python BT calls={py_calls} ms={py_ms:.1f}")

                if py_timeout:
                    verdict = "INDETERMINADO (BT timeout)"
                elif py_sat:
                    verdict = "BUG EN C SOLVER (C dice UNSAT, Python dice SAT)"
                else:
                    verdict = "VERDADERO UNSAT — K_min sobreestimado!"

                print(f"     VEREDICTO: {verdict}")
                unsat_cases.append({
                    'trial': trial+1, 'queens': q, 'py_result': py_sat,
                    'py_timeout': py_timeout, 'verdict': verdict,
                    'nodes': nodes, 'ms_c': ms
                })

    print(f"\n{'─'*80}")
    print(f"RESUMEN N={N} k={k}: {sat_count}/{total} SAT ({100*sat_count/total:.1f}%)")
    print(f"Casos UNSAT encontrados: {len(unsat_cases)}")
    for c in unsat_cases:
        print(f"  Trial {c['trial']}: {c['verdict']}")
    print(f"{'─'*80}")
    return unsat_cases

# ─── EJECUTAR ─────────────────────────────────────────────────────────────────

# Prioridad 1: N=30 k=5 — primer caso anómalo
print("DIAGNÓSTICO: Reproduciendo casos UNSAT para k < K_min")
print(f"DLL: {DLL_PATH}")
print("Objetivo: determinar si son bug del solver o K_min sobreestimado\n")

# N=30 k=5 (K_min=8 teórico) — rápido, reproducir todos 200 casos
debug_zone(30, 5, 200, "k=5<<K8")

# N=50 k=8 (K_min=17 teórico) — más tiempo, solo reproducir para verificar
debug_zone(50, 8, 50, "k=8<K17")

# N=50 k=16 (K_min=17 teórico) — justo debajo K_min
debug_zone(50, 16, 50, "k=16<K17")

print("\n" + "="*80)
print("CONCLUSIÓN FINAL")
print("="*80)
print("Si todos los UNSAT son 'BUG EN C SOLVER' → arreglar el DLL")
print("Si todos son 'VERDADERO UNSAT' → K_min sobreestimado (hallazgo nuevo!)")
print("Si hay 'TIMEOUT' → necesitamos OR-Tools para verificar")
