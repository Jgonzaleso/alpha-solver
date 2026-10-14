"""
traductor_sudoku.py — Track B1
================================
Traduce un tablero Sudoku parcial al framework de grafos residuales
y lo resuelve con BT + bitmask de 9 bits + MRV.

Mapeo al framework alpha (idéntico en estructura a N-Queens):
  Variable  = celda vacía (r, c)
  Dominio   = { d ∈ 1..9 : d no está en fila r, col c ni caja 3×3 }
  Conflicto = (c1,d) ↔ (c2,d') si c1 y c2 comparten fila/col/caja
  occupied  = 3 × 9 bitmasks de 9 bits (rows[], cols[], boxes[])
              bit k = 1  sii  dígito k+1 ya usado en esa unidad

Teorema análogo:
  SAT  <=>  alpha_sudoku(puzzle) = 81 - k   (k = celdas dadas)
"""
from __future__ import annotations

import sys
import time
from typing import Optional

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ── Puzzles de referencia ──────────────────────────────────────────────────
# Formato: 81 chars, '0' o '.' = vacía, '1'-'9' = dígito dado
PUZZLES: dict[str, str] = {
    # Wikipedia — ejemplo clásico (easy)
    "wiki_easy": (
        "530070000"
        "600195000"
        "098000060"
        "800060003"
        "400803001"
        "700020006"
        "060000280"
        "000419005"
        "000080079"
    ),
    # Royle hardest dataset (hard, solución única)
    "royle_hard": (
        "000000010"
        "400000000"
        "020000000"
        "000050407"
        "008000300"
        "001090000"
        "300400200"
        "050100000"
        "000806000"
    ),
    # Inkala 2010 "World's Hardest Sudoku"
    "inkala": (
        "800000000"
        "003600000"
        "070090200"
        "060005030"
        "004000080"
        "010006000"
        "001000068"
        "008500010"
        "090000400"
    ),
    # Inkala 2006 "AI Escargot" (verified SAT)
    "escargot": (
        "100007090"
        "030020008"
        "009600500"
        "005300900"
        "010080002"
        "600004000"
        "300000010"
        "040000007"
        "007000300"
    ),
    # Puzzle casi vacío (19 pistas) — stress test
    "minimal": (
        "000000000"
        "000000000"
        "000010000"
        "000200000"
        "500000030"
        "000004000"
        "000000060"
        "000000700"
        "080000009"
    ),
}


# ── Parsing ────────────────────────────────────────────────────────────────

def parse(puzzle: str) -> list[int]:
    """Convierte string de 81 chars a lista de 81 ints (0=vacía)."""
    out = []
    for ch in puzzle:
        if ch in '0.':
            out.append(0)
        elif '1' <= ch <= '9':
            out.append(int(ch))
    if len(out) != 81:
        raise ValueError(f"Puzzle inválido: {len(out)} celdas (esperado 81)")
    return out


def format_grid(grid: list[int]) -> str:
    """Imprime el tablero 9×9 con separadores."""
    lines = []
    for r in range(9):
        row = grid[r*9:(r+1)*9]
        parts = []
        for c in range(9):
            parts.append(str(row[c]) if row[c] else '.')
            if c in (2, 5):
                parts.append('|')
        lines.append(' '.join(parts))
        if r in (2, 5):
            lines.append('-' * 21)
    return '\n'.join(lines)


# ── Bitmasks de estado ─────────────────────────────────────────────────────

def build_state(grid: list[int]) -> tuple[list[int], list[int], list[int]]:
    """
    Construye rows[], cols[], boxes[] desde el grid.
    rows[r] bit k = 1 sii dígito k+1 está en la fila r.
    """
    rows  = [0] * 9
    cols  = [0] * 9
    boxes = [0] * 9
    for idx, d in enumerate(grid):
        if d:
            r, c = idx // 9, idx % 9
            b    = (r // 3) * 3 + (c // 3)
            bit  = 1 << (d - 1)
            rows[r]  |= bit
            cols[c]  |= bit
            boxes[b] |= bit
    return rows, cols, boxes


def available_mask(r: int, c: int,
                   rows: list[int], cols: list[int], boxes: list[int]) -> int:
    """9-bit mask de dígitos disponibles para la celda (r,c). Bit k = dígito k+1."""
    b = (r // 3) * 3 + (c // 3)
    return (~(rows[r] | cols[c] | boxes[b])) & 0x1FF


def _popcount9(x: int) -> int:
    # bin().count es correcto para 9 bits; el truco 8-bit falla en bit 8 (dígito 9)
    return bin(x & 0x1FF).count('1')


# ── Backtracking con MRV ───────────────────────────────────────────────────

def _bt(grid: list[int], empty: list[int], pos: int,
        rows: list[int], cols: list[int], boxes: list[int]) -> bool:
    """
    BT sobre las celdas vacías en orden MRV (menor dominio primero).
    Modifica grid in-place; retorna True si SAT.
    empty[pos:] = índices de celdas aún sin asignar.
    """
    n = len(empty)
    if pos == n:
        return True

    # MRV: scan celdas restantes, elegir la con menos opciones
    best_p   = pos
    best_cnt = 10
    for p in range(pos, n):
        idx    = empty[p]
        r, c   = idx // 9, idx % 9
        av     = available_mask(r, c, rows, cols, boxes)
        cnt    = _popcount9(av)
        if cnt == 0:
            return False       # dead-end: celda sin dígito disponible
        if cnt < best_cnt:
            best_cnt = cnt
            best_p   = p
            if cnt == 1:
                break          # naked single — no hay mejor opción

    # Llevar la celda MRV al frente del segmento activo
    empty[pos], empty[best_p] = empty[best_p], empty[pos]
    idx   = empty[pos]
    r, c  = idx // 9, idx % 9
    b     = (r // 3) * 3 + (c // 3)
    av    = available_mask(r, c, rows, cols, boxes)

    while av:
        bit = av & (-av)          # bit menos significativo
        av ^= bit
        d   = bit.bit_length()    # dígito 1..9

        # Colocar
        rows[r]  |= bit
        cols[c]  |= bit
        boxes[b] |= bit
        grid[idx] = d

        if _bt(grid, empty, pos + 1, rows, cols, boxes):
            return True

        # Deshacer
        rows[r]  ^= bit
        cols[c]  ^= bit
        boxes[b] ^= bit
        grid[idx] = 0

    # Restaurar posición en empty
    empty[pos], empty[best_p] = empty[best_p], empty[pos]
    return False


def solve_sudoku(puzzle: str | list[int]) -> Optional[list[int]]:
    """
    Resuelve el puzzle.
    Acepta string de 81 chars o lista de 81 ints.
    Retorna lista de 81 ints (solución completa) o None si UNSAT.
    """
    grid  = parse(puzzle) if isinstance(puzzle, str) else list(puzzle)
    rows, cols, boxes = build_state(grid)
    empty = [i for i, d in enumerate(grid) if d == 0]

    if _bt(grid, empty, 0, rows, cols, boxes):
        return grid
    return None


# ── Verificador O(81) ──────────────────────────────────────────────────────

def verify_sudoku(grid: list[int]) -> tuple[bool, str]:
    """
    Verifica que el grid 9×9 completamente lleno es una solución válida.
    O(81): 9 filas + 9 columnas + 9 cajas = 27 checks × 9 dígitos.
    """
    digits = set(range(1, 10))

    for r in range(9):
        if set(grid[r*9:(r+1)*9]) != digits:
            return False, f"Fila {r} inválida"

    for c in range(9):
        if {grid[r*9 + c] for r in range(9)} != digits:
            return False, f"Columna {c} inválida"

    for br in range(3):
        for bc in range(3):
            vals = {grid[(br*3+dr)*9 + (bc*3+dc)]
                    for dr in range(3) for dc in range(3)}
            if vals != digits:
                return False, f"Caja ({br},{bc}) inválida"

    return True, "OK"


# ── alpha_sudoku: máximo celdas completables ───────────────────────────────

def _alpha_bt(grid: list[int], empty: list[int], pos: int,
              rows: list[int], cols: list[int], boxes: list[int],
              best: list[int]) -> None:
    """Calcula el máximo número de celdas vacías que se pueden rellenar."""
    cnt = pos   # ya colocadas
    remaining = len(empty) - pos
    if cnt + remaining <= best[0]:
        return
    if pos == len(empty):
        if cnt > best[0]:
            best[0] = cnt
        return

    # MRV
    best_p   = pos
    best_cnt = 10
    for p in range(pos, len(empty)):
        idx  = empty[p]
        r, c = idx // 9, idx % 9
        av   = available_mask(r, c, rows, cols, boxes)
        cnt2 = _popcount9(av)
        if cnt2 < best_cnt:
            best_cnt = cnt2
            best_p   = p
            if cnt2 == 0:
                break

    empty[pos], empty[best_p] = empty[best_p], empty[pos]
    idx   = empty[pos]
    r, c  = idx // 9, idx % 9
    b     = (r // 3) * 3 + (c // 3)
    av    = available_mask(r, c, rows, cols, boxes)

    while av:
        bit = av & (-av)
        av ^= bit
        d   = bit.bit_length()
        rows[r]  |= bit; cols[c] |= bit; boxes[b] |= bit
        grid[idx] = d
        _alpha_bt(grid, empty, pos + 1, rows, cols, boxes, best)
        rows[r]  ^= bit; cols[c] ^= bit; boxes[b] ^= bit
        grid[idx] = 0

    # Saltar celda (no asignar)
    _alpha_bt(grid, empty, pos + 1, rows, cols, boxes, best)

    empty[pos], empty[best_p] = empty[best_p], empty[pos]


def alpha_sudoku(puzzle: str | list[int]) -> int:
    """
    Máximo número de celdas vacías completables sin conflicto.
    SAT iff resultado == 81 - k.
    Para puzzles con solución única, coincide con 81 - k.
    """
    grid  = parse(puzzle) if isinstance(puzzle, str) else list(puzzle)
    rows, cols, boxes = build_state(grid)
    empty = [i for i, d in enumerate(grid) if d == 0]
    best  = [0]
    _alpha_bt(grid, empty, 0, rows, cols, boxes, best)
    return best[0]


# ── Benchmark vs OR-Tools ──────────────────────────────────────────────────

def bench_vs_ortools(puzzles: dict[str, str]) -> None:
    """Compara solve_sudoku vs OR-Tools CP-SAT. Requiere pip install ortools."""
    try:
        from ortools.sat.python import cp_model
    except ImportError:
        print("[bench] OR-Tools no disponible — pip install ortools")
        return

    def ort_solve(grid: list[int]) -> tuple[bool, float]:
        model = cp_model.CpModel()
        vs = [model.new_int_var(1, 9, f'c{i}') for i in range(81)]
        # Fijar pistas
        for i, d in enumerate(grid):
            if d:
                model.add(vs[i] == d)
        # Restricciones
        for r in range(9):
            model.add_all_different(vs[r*9:(r+1)*9])
        for c in range(9):
            model.add_all_different([vs[r*9+c] for r in range(9)])
        for br in range(3):
            for bc in range(3):
                model.add_all_different(
                    [vs[(br*3+dr)*9 + (bc*3+dc)] for dr in range(3) for dc in range(3)]
                )
        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.log_search_progress = False
        t0 = time.perf_counter()
        st = solver.solve(model)
        ms = (time.perf_counter() - t0) * 1000
        return st in (cp_model.OPTIMAL, cp_model.FEASIBLE), ms

    print()
    print(f"{'puzzle':<15} {'k':>4} | {'alpha_ms':>10} {'ort_ms':>10} | {'SAT':>5} {'match':>6}")
    print("-" * 55)

    for name, puz in puzzles.items():
        grid = parse(puz)
        k    = sum(1 for d in grid if d)

        t0     = time.perf_counter()
        sol    = solve_sudoku(grid)
        ms_a   = (time.perf_counter() - t0) * 1000
        sat_a  = sol is not None

        sat_o, ms_o = ort_solve(grid)

        match = sat_a == sat_o
        print(f"{name:<15} {k:>4} | {ms_a:>10.3f} {ms_o:>10.3f} | "
              f"{'SAT' if sat_a else 'UNS':>5} {'✓' if match else '✗ MISMATCH':>6}")


# ── CLI demo ───────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print("=" * 65)
    print("DEMO: traductor_sudoku.py — Track B1")
    print("=" * 65)

    for name, puz in PUZZLES.items():
        grid = parse(puz)
        k    = sum(1 for d in grid if d)
        n_empty = 81 - k
        print(f"\n[{name}]  k={k} pistas, {n_empty} celdas vacías")

        t0  = time.perf_counter()
        sol = solve_sudoku(grid)
        ms  = (time.perf_counter() - t0) * 1000

        if sol:
            ok, msg = verify_sudoku(sol)
            print(f"  SAT  ({ms:.3f} ms)  verificación: {msg}")
        else:
            print(f"  UNSAT  ({ms:.3f} ms)")

    print("\n" + "=" * 65)
    print("BENCHMARK vs OR-Tools")
    bench_vs_ortools(PUZZLES)
