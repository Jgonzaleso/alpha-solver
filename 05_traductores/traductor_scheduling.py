"""
traductor_scheduling.py — Track C1
===================================
Traduce un problema de Interval Scheduling (1 recurso) al framework
de grafos residuales y lo resuelve con BT + bitmask de T bits.

Convención:
  Tarea i: dur_i, release_i (earliest start), deadline_i (must FINISH by, exclusive)
  Dominio(i) = { t : release_i <= t AND t + dur_i <= deadline_i }
           = range(release_i, deadline_i - dur_i + 1)

Bitmask:
  'occupied' es un entero Python de T bits.
  bit k = 1  sii el slot k ya está ocupado.
  Colocar tarea i en t → ocupar bits [t, t+dur_i).
  Verificar: (occupied >> t) & mask_dur_i == 0.

Analogía con N-Queens:
  Variable i  = tarea i   (cf. fila)
  Dominio     = slots libres (cf. columnas disponibles)
  Conflicto   = intervalo se solapa (cf. mismo col / misma diagonal)
  occupied    = 1 solo array de T bits (vs 3 arrays en queens)

Teorema análogo (completación):
  SAT  <=>  alpha_sched(instancia) = n - k
  (todas las n-k tareas libres se pueden asignar sin solapamiento)
"""
from __future__ import annotations

import random
import sys
import time
from dataclasses import dataclass
from typing import Optional

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


# ── Estructura de instancia ──────────────────────────────────────────────

@dataclass
class Task:
    idx:      int
    dur:      int
    release:  int   # earliest start
    deadline: int   # must finish by (exclusive): s + dur <= deadline

    @property
    def domain_size(self) -> int:
        return max(0, self.deadline - self.dur - self.release + 1)

    def domain(self) -> range:
        return range(self.release, self.deadline - self.dur + 1)


@dataclass
class SchedulingInstance:
    tasks:     list[Task]
    horizon:   int              # T: total time span [0, horizon)
    pre:       dict[int, int]   # {task_idx: start_time} — pre-asignadas

    @property
    def free_tasks(self) -> list[Task]:
        return [t for t in self.tasks if t.idx not in self.pre]

    @property
    def n_free(self) -> int:
        return len(self.free_tasks)

    def initial_occupied(self) -> int:
        """Bitmask de slots usados por las tareas pre-asignadas."""
        occ = 0
        for idx, start in self.pre.items():
            d = self.tasks[idx].dur
            occ |= ((1 << d) - 1) << start
        return occ


# ── Bitmask helpers ───────────────────────────────────────────────────────

def _can_place(occupied: int, start: int, dur: int) -> bool:
    return (occupied >> start) & ((1 << dur) - 1) == 0

def _place(occupied: int, start: int, dur: int) -> int:
    return occupied | (((1 << dur) - 1) << start)


# ── Backtracking con MRV ──────────────────────────────────────────────────

def _alpha_bt(free: list[Task], remaining: list[int],
              cnt: int, occ: int, best: list[int]) -> None:
    """
    Calcula alpha_sched: máximo número de tareas libres que se pueden asignar.
    remaining: índices en free[] aún sin procesar.
    """
    if cnt + len(remaining) <= best[0]:
        return
    if not remaining:
        if cnt > best[0]:
            best[0] = cnt
        return

    # MRV: tarea con dominio disponible más pequeño
    mrv_pos = -1
    mrv_cnt = -1
    for pos, fi in enumerate(remaining):
        task = free[fi]
        av = sum(1 for s in task.domain() if _can_place(occ, s, task.dur))
        if mrv_pos == -1 or av < mrv_cnt:
            mrv_cnt = av
            mrv_pos = pos
            if av == 0:
                break

    fi   = remaining[mrv_pos]
    rest = remaining[:mrv_pos] + remaining[mrv_pos + 1:]
    task = free[fi]

    # Rama: asignar la tarea en cada start válido
    for s in task.domain():
        if _can_place(occ, s, task.dur):
            _alpha_bt(free, rest, cnt + 1, _place(occ, s, task.dur), best)

    # Rama: saltar la tarea (no asignarla)
    _alpha_bt(free, rest, cnt, occ, best)


def alpha_sched(inst: SchedulingInstance) -> int:
    """
    Calcula el tamaño máximo del IS en el problema de scheduling.
    SAT iff resultado == inst.n_free.
    """
    free = inst.free_tasks
    if not free:
        return 0
    best = [0]
    _alpha_bt(free, list(range(len(free))), 0, inst.initial_occupied(), best)
    return best[0]


def _solve_bt(free: list[Task], remaining: list[int],
              assignment: list[int], occ: int) -> bool:
    """Retorna la primera asignación completa o False si UNSAT."""
    if not remaining:
        return True

    # MRV
    mrv_pos = -1
    mrv_cnt = -1
    for pos, fi in enumerate(remaining):
        task = free[fi]
        av = sum(1 for s in task.domain() if _can_place(occ, s, task.dur))
        if mrv_pos == -1 or av < mrv_cnt:
            mrv_cnt = av
            mrv_pos = pos
            if av == 0:
                return False   # fail-fast: tarea sin dominio disponible

    fi   = remaining[mrv_pos]
    rest = remaining[:mrv_pos] + remaining[mrv_pos + 1:]
    task = free[fi]

    for s in task.domain():
        if _can_place(occ, s, task.dur):
            assignment[fi] = s
            if _solve_bt(free, rest, assignment, _place(occ, s, task.dur)):
                return True
            assignment[fi] = -1

    return False


def solve_scheduling(inst: SchedulingInstance) -> Optional[dict[int, int]]:
    """
    Resuelve el Interval Scheduling.
    Retorna {task_idx: start_time} completo (pre + libres) o None si UNSAT.
    """
    free = inst.free_tasks
    if not free:
        return dict(inst.pre)

    assignment = [-1] * len(free)
    if _solve_bt(free, list(range(len(free))), assignment, inst.initial_occupied()):
        result = dict(inst.pre)
        for i, task in enumerate(free):
            result[task.idx] = assignment[i]
        return result
    return None


# ── Verificador O(m²) ─────────────────────────────────────────────────────

def verify(inst: SchedulingInstance, sol: dict[int, int]) -> tuple[bool, str]:
    """Verifica dominios y no-solapamiento. Retorna (ok, mensaje)."""
    for task in inst.tasks:
        if task.idx not in sol:
            return False, f"Tarea {task.idx} sin asignar"
        s = sol[task.idx]
        if s < task.release or s + task.dur > task.deadline:
            return False, f"Tarea {task.idx}: s={s} fuera de dominio [{task.release},{task.deadline})"
    idxs = sorted(sol.keys())
    for a in range(len(idxs)):
        for b in range(a + 1, len(idxs)):
            ia, ib = idxs[a], idxs[b]
            sa, sb = sol[ia], sol[ib]
            da, db = inst.tasks[ia].dur, inst.tasks[ib].dur
            if sa < sb + db and sb < sa + da:
                return False, f"Solapamiento: tarea {ia}@{sa} y tarea {ib}@{sb}"
    return True, "OK"


# ── Generadores de instancias ─────────────────────────────────────────────

def random_instance(n: int, T: int, max_dur: int = 4,
                    k_pre: int = 0, seed: int = 42) -> SchedulingInstance:
    """
    Genera n tareas aleatorias sobre horizonte T.
    k_pre: cuántas pre-asignar.
    """
    rng = random.Random(seed)
    tasks = []
    for i in range(n):
        dur      = rng.randint(1, max_dur)
        release  = rng.randint(0, max(0, T - dur))
        deadline = rng.randint(release + dur, T)   # deadline > release + dur garantizado
        tasks.append(Task(i, dur, release, deadline))

    # Pre-asignar k_pre tareas en un start válido aleatorio
    pre: dict[int, int] = {}
    idxs = rng.sample(range(n), min(k_pre, n))
    for i in idxs:
        starts = list(tasks[i].domain())
        if starts:
            pre[i] = rng.choice(starts)

    return SchedulingInstance(tasks, T, pre)


def tight_instance(m: int, T: int) -> SchedulingInstance:
    """m tareas de duración 1 con ventana completa [0, T). SAT iff T >= m."""
    tasks = [Task(i, 1, 0, T) for i in range(m)]
    return SchedulingInstance(tasks, T, {})


# ── Benchmark vs OR-Tools ─────────────────────────────────────────────────

def bench_vs_ortools(cases: list[tuple[int, int, int]]) -> None:
    """Imprime comparativa alpha BT vs OR-Tools. Requiere pip install ortools."""
    try:
        from ortools.sat.python import cp_model
    except ImportError:
        print("[bench] OR-Tools no disponible — pip install ortools")
        return

    print()
    print(f"{'n':>4} {'T':>5} {'k':>3} | {'alpha_ms':>10} {'ort_ms':>10} | {'SAT':>5} {'match':>6}")
    print("-" * 55)

    for n, T, seed in cases:
        inst = random_instance(n, T, seed=seed)

        # Alpha BT
        t0      = time.perf_counter()
        sol     = solve_scheduling(inst)
        ms_alpha = (time.perf_counter() - t0) * 1000
        sat_alpha = sol is not None

        # OR-Tools
        model   = cp_model.CpModel()
        stvars  = []
        ivars   = []
        for task in inst.tasks:
            hi   = task.deadline - task.dur
            sv   = model.new_int_var(task.release, max(task.release, hi), f's{task.idx}')
            stvars.append(sv)
            ivars.append(model.new_fixed_size_interval_var(sv, task.dur, f'iv{task.idx}'))
        for idx, start in inst.pre.items():
            model.add(stvars[idx] == start)
        model.add_no_overlap(ivars)

        solver = cp_model.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.log_search_progress = False
        t0    = time.perf_counter()
        st    = solver.solve(model)
        ms_ort = (time.perf_counter() - t0) * 1000
        sat_ort = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)

        match = sat_alpha == sat_ort
        print(f"{n:>4} {T:>5} {len(inst.pre):>3} | {ms_alpha:>10.3f} {ms_ort:>10.3f} | "
              f"{'SAT' if sat_alpha else 'UNS':>5} {'✓' if match else '✗ MISMATCH':>6}")


# ── Demo ──────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print("=" * 65)
    print("DEMO: Interval Scheduling via IS (Track C1)")
    print("=" * 65)

    # Ejemplo 1: manual
    print("\n[1] 4 tareas, T=10, k=1 pre-asignada")
    inst1 = SchedulingInstance(
        tasks=[
            Task(0, dur=2, release=0, deadline=5),   # domain: [0,3]
            Task(1, dur=3, release=1, deadline=7),   # domain: [1,4]
            Task(2, dur=2, release=3, deadline=9),   # domain: [3,7]
            Task(3, dur=1, release=0, deadline=10),  # domain: [0,9]
        ],
        horizon=10,
        pre={0: 0},   # tarea 0 fija en t=0 → ocupa slots [0,2)
    )
    sol1 = solve_scheduling(inst1)
    if sol1:
        print(f"  SAT → {sol1}")
        ok, msg = verify(inst1, sol1)
        print(f"  Verificación: {msg}")
    else:
        print("  UNSAT")

    # Ejemplo 2: tight SAT
    print("\n[2] Tight: 5 tareas dur=1, T=5 → SAT esperado")
    inst2 = tight_instance(5, 5)
    sol2  = solve_scheduling(inst2)
    print(f"  SAT: {sol2 is not None}  →  {sol2}")

    # Ejemplo 3: tight UNSAT
    print("\n[3] Tight: 6 tareas dur=1, T=5 → UNSAT esperado")
    inst3 = tight_instance(6, 5)
    print(f"  alpha_sched = {alpha_sched(inst3)} / {inst3.n_free}  →  UNSAT: {alpha_sched(inst3) < inst3.n_free}")

    # Ejemplo 4: random
    print("\n[4] Aleatoria: n=15, T=40, k=3")
    inst4 = random_instance(15, 40, k_pre=3, seed=7)
    t0    = time.perf_counter()
    sol4  = solve_scheduling(inst4)
    ms4   = (time.perf_counter() - t0) * 1000
    print(f"  SAT: {sol4 is not None}  ({ms4:.3f} ms)")
    if sol4:
        ok, msg = verify(inst4, sol4)
        print(f"  Verificación: {msg}")

    # Benchmark
    print("\n[5] Benchmark vs OR-Tools")
    cases = [(n, T, s) for n in [8, 12, 16, 20] for T, s in [(30, 0), (50, 1), (80, 2)]]
    bench_vs_ortools(cases)
