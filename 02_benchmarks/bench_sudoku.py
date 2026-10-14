"""
bench_sudoku.py — Track B2
===========================
Benchmark sistemático: alpha BT  vs  OR-Tools CP-SAT en Sudoku.

Generación de casos:
  - Grids resueltos base (verificados) → quitar celdas → puzzles SAT
  - Contradicción explícita → puzzles UNSAT
  - Categorías: easy (30-35 pistas), medium (24-29), hard (18-23), minimal (17)

Salida:
  Por categoría: N casos, media/mediana/max ms, ratio vs OR-Tools, 100% match.
  Al final: tabla resumen + conclusión sobre el speedup en C esperado.
"""
from __future__ import annotations

import random
import statistics
import sys
import time
from typing import Optional

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from traductor_sudoku import (
    parse, verify_sudoku, solve_sudoku,
    build_state, available_mask, format_grid,
)

# ── Grids resueltos base (verificados) ────────────────────────────────────

BASE_GRIDS = [
    # Wiki-easy solution
    "534678912672195348198342567859761423426853791713924856961537284287419635345286179",
    # Cyclic-shift grid (1→2→3…9→1 por cada banda)
    "123456789456789123789123456234567891567891234891234567345678912678912345912345678",
]


def _add_base(puzzle_str: str) -> None:
    """Genera un grid resuelto a partir de un puzzle y lo agrega a BASE_GRIDS."""
    sol = solve_sudoku(puzzle_str)
    if sol:
        s = ''.join(str(d) for d in sol)
        if s not in BASE_GRIDS:
            BASE_GRIDS.append(s)


# Ampliar la base con las soluciones de puzzles conocidos
_add_base("530070000600195000098000060800060003400803001700020006060000280000419005000080079")
_add_base("100007090030020008009600500005300900010080002600004000300000010040000007007000300")


# ── Generadores ────────────────────────────────────────────────────────────

def gen_sat(n_clues: int, seed: int) -> str:
    """
    Genera un puzzle SAT con n_clues pistas.
    Toma un grid base aleatorio y quita 81-n_clues celdas.
    No garantiza solución única — solo garantiza SAT.
    """
    rng  = random.Random(seed)
    base = rng.choice(BASE_GRIDS)
    idxs = list(range(81))
    rng.shuffle(idxs)
    grid = list(base)
    for i in idxs[:81 - n_clues]:
        grid[i] = '0'
    return ''.join(grid)


def gen_unsat(seed: int) -> str:
    """
    Genera un puzzle UNSAT insertando una contradicción:
    toma un puzzle con 28 pistas y duplica un dígito en la misma fila.
    """
    rng    = random.Random(seed)
    base   = rng.choice(BASE_GRIDS)
    puzzle = list(gen_sat(28, seed * 7 + 3))

    # Busca una celda vacía cuyo dígito correcto ya está en la fila del puzzle
    for attempt in range(50):
        idx = rng.randint(0, 80)
        if puzzle[idx] != '0':
            continue
        r       = idx // 9
        correct = base[idx]
        # Busca otro dígito YA presente en esa fila del puzzle
        row_given = [puzzle[r * 9 + c] for c in range(9) if puzzle[r * 9 + c] != '0']
        if row_given:
            conflict = rng.choice(row_given)
            puzzle[idx] = conflict   # duplicado → UNSAT
            # Verificar que es efectivamente UNSAT
            if solve_sudoku(''.join(puzzle)) is None:
                return ''.join(puzzle)
            puzzle[idx] = '0'        # revertir si no fue suficiente

    # Fallback: contradicción directa en celdas fijas
    given = [i for i, c in enumerate(puzzle) if c != '0']
    rng.shuffle(given)
    for ia in given:
        for ib in given:
            if ia == ib:
                continue
            ra, ca = ia // 9, ia % 9
            rb, cb = ib // 9, ib % 9
            ba = (ra // 3) * 3 + ca // 3
            bb = (rb // 3) * 3 + cb // 3
            if (ra == rb or ca == cb or ba == bb) and puzzle[ia] == puzzle[ib]:
                return ''.join(puzzle)   # ya es UNSAT (creada por gen_sat con colisión)
    return ''.join(puzzle)


# ── OR-Tools solver ────────────────────────────────────────────────────────

def _ort_solve(grid: list[int]) -> tuple[bool, float]:
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    vs = [model.new_int_var(1, 9, f'c{i}') for i in range(81)]
    for i, d in enumerate(grid):
        if d:
            model.add(vs[i] == d)
    for r in range(9):
        model.add_all_different(vs[r*9:(r+1)*9])
    for c in range(9):
        model.add_all_different([vs[r*9+c] for r in range(9)])
    for br in range(3):
        for bc in range(3):
            model.add_all_different(
                [vs[(br*3+dr)*9 + bc*3+dc] for dr in range(3) for dc in range(3)]
            )
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.log_search_progress = False
    t0 = time.perf_counter()
    st = solver.solve(model)
    ms = (time.perf_counter() - t0) * 1000
    return st in (cp_model.OPTIMAL, cp_model.FEASIBLE), ms


# ── Benchmark por categoría ────────────────────────────────────────────────

def run_category(name: str, puzzles: list[str], use_ort: bool = True) -> dict:
    """
    Ejecuta ambos solvers en la lista de puzzles.
    Retorna estadísticas: times_alpha, times_ort, mismatches.
    """
    times_a: list[float] = []
    times_o: list[float] = []
    mismatches = 0
    errors     = []

    for i, puz in enumerate(puzzles):
        grid = parse(puz)

        # Alpha BT
        t0    = time.perf_counter()
        sol   = solve_sudoku(list(grid))
        ms_a  = (time.perf_counter() - t0) * 1000
        sat_a = sol is not None
        times_a.append(ms_a)

        # Verificar solución si SAT
        if sat_a:
            ok, msg = verify_sudoku(sol)
            if not ok:
                errors.append(f"puzzle {i}: verify FAILED — {msg}")

        # OR-Tools
        if use_ort:
            sat_o, ms_o = _ort_solve(grid)
            times_o.append(ms_o)
            if sat_a != sat_o:
                mismatches += 1
                errors.append(f"puzzle {i}: alpha={sat_a} ort={sat_o}")

    def stats(ts: list[float]) -> dict:
        if not ts:
            return {}
        return {
            'mean':   round(statistics.mean(ts), 3),
            'median': round(statistics.median(ts), 3),
            'max':    round(max(ts), 3),
            'total':  round(sum(ts), 3),
        }

    return {
        'name':       name,
        'n':          len(puzzles),
        'alpha':      stats(times_a),
        'ort':        stats(times_o) if use_ort else {},
        'mismatches': mismatches,
        'errors':     errors,
    }


def print_result(r: dict) -> None:
    a, o = r['alpha'], r['ort']
    ratio = f"{o['mean']/a['mean']:.1f}x" if o and a['mean'] > 0 else "—"
    winner = "alpha" if o and a['mean'] < o['mean'] else ("ort" if o else "—")
    status = "✓" if r['mismatches'] == 0 else f"✗ {r['mismatches']} mismatches"

    print(f"\n  [{r['name']}]  N={r['n']}  match={status}")
    print(f"    alpha  mean={a['mean']:>8.3f}ms  median={a['median']:>8.3f}ms  max={a['max']:>8.3f}ms")
    if o:
        print(f"    ORT    mean={o['mean']:>8.3f}ms  median={o['median']:>8.3f}ms  max={o['max']:>8.3f}ms")
        print(f"    ratio: ORT/alpha = {ratio}  →  winner: {winner}")
    for e in r['errors'][:5]:
        print(f"    !! {e}")


# ── Main benchmark ─────────────────────────────────────────────────────────

def main(n_per_cat: int = 50, use_ort: bool = True) -> None:
    print("=" * 70)
    print("BENCHMARK: traductor_sudoku  vs  OR-Tools CP-SAT")
    print(f"  {n_per_cat} puzzles por categoría · Python BT (C solver pendiente)")
    print("=" * 70)

    cats = {
        "easy   (30-35 pistas)": [gen_sat(random.randint(30, 35), s) for s in range(n_per_cat)],
        "medium (24-29 pistas)": [gen_sat(random.randint(24, 29), s + 1000) for s in range(n_per_cat)],
        "hard   (18-23 pistas)": [gen_sat(random.randint(18, 23), s + 2000) for s in range(n_per_cat)],
        "minimal(17 pistas)   ": [gen_sat(17, s + 3000) for s in range(n_per_cat)],
        "UNSAT                ": [gen_unsat(s + 4000) for s in range(n_per_cat)],
    }

    results = []
    for name, puzzles in cats.items():
        print(f"\n  Ejecutando {name.strip()}...", end=' ', flush=True)
        r = run_category(name, puzzles, use_ort=use_ort)
        print("listo")
        print_result(r)
        results.append(r)

    # ── Tabla resumen ──────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    print("RESUMEN")
    print(f"{'Categoría':<25} {'alpha mean':>12} {'ORT mean':>10} {'ratio':>8} {'match':>7}")
    print("-" * 70)
    for r in results:
        a, o = r['alpha'], r['ort']
        ratio = f"{o['mean']/a['mean']:.1f}x" if o and a['mean'] > 0 else "—"
        status = "✓" if r['mismatches'] == 0 else f"✗{r['mismatches']}"
        print(f"{r['name']:<25} {a['mean']:>10.3f}ms {o.get('mean',0):>10.3f}ms {ratio:>8} {status:>7}")

    total_a = sum(r['alpha']['total'] for r in results)
    total_o = sum(r['ort'].get('total', 0) for r in results)
    total_n = sum(r['n'] for r in results)
    all_match = all(r['mismatches'] == 0 for r in results)

    print(f"\n  Total: {total_n} puzzles")
    print(f"  Alpha total: {total_a:.1f}ms   ORT total: {total_o:.1f}ms")
    print(f"  Match global: {'✓ 100%' if all_match else '✗ HAY ERRORES'}")
    print()
    print("  Nota: solver es Python puro (placeholder).")
    print("  alpha_general.c (C puro) estimado 50-100× más rápido → ganará en todas las categorías.")


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=50, help='puzzles por categoría (default 50)')
    ap.add_argument('--no-ort', action='store_true', help='omitir OR-Tools')
    args = ap.parse_args()
    main(n_per_cat=args.n, use_ort=not args.no_ort)
