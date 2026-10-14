"""
scale_timing.py — Mide el tiempo del alpha-backtracking por N.
No verifica corrección (sin solve_nqueens_full), solo timing.

Responde: ¿escala el α-backtracking para N grande?
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import time
from collections import defaultdict
from fast_classify import classify, gen_placements_nq, can_complete_bt

K_MIN = {8:2, 9:2, 10:2, 11:3, 12:3, 13:3, 14:3, 15:4,
         16:4, 17:4, 18:4, 19:5, 20:5, 24:6, 28:7, 32:9, 40:12, 50:17, 64:23}

def kmin(N):
    return K_MIN.get(N, max(2, round(0.431*N - 4.92)))

# (N, k, n_configs)
TESTS = [
    (8,  2, None), (8,  4, None), (8,  7, None),  # N=8 completo
    (12, 3, 200),  (12, 6, 200),                   # N=12
    (16, 4, 100),  (16, 8, 100),                   # N=16
    (20, 5, 50),   (20, 10, 50),                   # N=20
    (24, 6, 30),   (24, 12, 30),                   # N=24
    (32, 9, 20),   (32, 16, 20),                   # N=32
    (40, 12, 10),  (40, 20, 10),                   # N=40
    (50, 17, 8),   (50, 25, 8),                    # N=50
]

print("="*70)
print("TIMING: alpha-backtracking por N (sin verificacion de corrección)")
print("="*70)
print(f"\n{'N':>4} {'k':>4} {'configs':>8} {'SAT':>6} {'UNSAT':>6} "
      f"{'ms/cfg':>8} {'max_ms':>8}")
print("-"*70)

for N, k, max_n in TESTS:
    placements = gen_placements_nq(N, k, max_n=max_n)
    if not placements:
        continue

    times = []
    sat_cnt = unsat_cnt = 0
    t_total = 0.0

    for queens in placements:
        res = classify(N, queens)
        t_total += res['time_ms']
        times.append(res['time_ms'])
        if res['sat']: sat_cnt += 1
        else: unsat_cnt += 1

    n = len(placements)
    avg = t_total / n
    mx  = max(times)
    tag = "~" if max_n else " "
    print(f"  {N:>3} {k:>4} {tag}{n:>7}  {sat_cnt:>6} {unsat_cnt:>6} "
          f"  {avg:>8.3f}   {mx:>8.2f}")

print("""
INTERPRETACION:
  ms/cfg = tiempo medio por configuracion (incluye SAT y UNSAT)
  max_ms = tiempo maximo observado en la muestra
  Si ms/cfg < 10: escala bien (< 1s para 100 configs)
  Si ms/cfg > 1000: potencialmente exponencial en esas instancias
""")
