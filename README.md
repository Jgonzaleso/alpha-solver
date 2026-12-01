# Alpha Solver — constraint puzzles as Maximum Independent Set

**Every pairwise constraint puzzle (N-Queens, Sudoku, single-machine scheduling)
reduces exactly to a Maximum Independent Set in a conflict graph — and the puzzle
is solvable if and only if `α(G) = N`.** This repo implements that reduction, a
fast C/WASM solver for it, and the experiments that back every number claimed below.

> **Live demo (runs entirely in your browser, no server):** https://jgonzaleso.github.io/alpha-solver/
> Try N=2048 with the "Aleatorio" button — it completes in milliseconds.

---

## The one idea

A placement puzzle is a set of cells, where some pairs of cells *conflict* (two
queens on the same row/column/diagonal, two Sudoku cells in the same unit with the
same digit, two overlapping jobs...). Build a graph with one vertex per candidate
placement and one edge per conflict. Then:

> **A valid full placement exists ⟺ the graph has an independent set of size N**
> (`α(G) = N`), where N is the number of positions to fill.

This is proven mathematically for the queens case and **verified exhaustively**:
- **N=8:** all 118,812 configurations, zero false positives / false negatives.
- **N=9:** ~155,000 configurations, zero errors.
- **Sudoku:** 250 puzzles (incl. the hardest known: inkala, escargot, 17-clue minimals), 100% agreement with OR-Tools.

## Speed (same hardware, single thread, vs. Google OR-Tools CP-SAT)

### N-Queens completion
| N | k fixed | this solver | OR-Tools | speedup |
|---|---|---|---|---|
| 20 | 4 | 0.018 ms | 11.1 ms | 631× |
| 50 | 10 | 0.051 ms | 66 ms | 1,307× |
| 100 | 20 | 0.54 ms | 325 ms | 606× |
| 200 | 40 | 0.82 ms | 7,644 ms | **9,364×** |

### Sudoku / Scheduling
| case | this solver | OR-Tools | speedup |
|---|---|---|---|
| Sudoku minimal-17 | 0.055 ms | 26 ms | **478×** |
| Sudoku escargot | 0.035 ms | 14 ms | 415× |
| Scheduling n=20 | 0.017 ms | 4.8 ms | **278×** |

The speedup is two factors multiplied: we explore **12–24× fewer nodes** *and* each
node costs **~52× less** (O(1) bitmask IS step vs. a general CP framework).

## Two solvers, by regime

- **Exact IS solver (`01_solver/alpha_general.c`)** — builds the conflict graph and
  computes α exactly. Certifies SAT **and** UNSAT. Best for N ≲ 256; this is where
  it beats OR-Tools 600–9,364×.
- **Completion solver (`01_solver/queens_complete.c` → WASM)** — dynamic-MRV
  backtracking with random restarts. No graph, scales to any N. For the number of
  queens a normal user places (k < ~0.43·N, always solvable), it completes
  **N=2048 in ~13–22 ms, 100% of the time, ~1.1 attempts, 0 fallbacks**. This is
  what powers the browser demo at large N.

## Honest limitations (we say these out loud)

1. N-Queens completion is **NP-complete in general** [Gent, Jefferson & Nightingale 2017].
   There is no guaranteed polynomial algorithm for *every* case; hard instances exist,
   they are just rare for typical user inputs.
2. The Lovász ϑ (SDP) bound has a **genuine false positive at N=12, k=3** (confirmed
   with an interior-point solver): ϑ = N−k for an UNSAT board. So the classifier uses
   **exact α-backtracking**, not the SDP — the SDP was redundant.
3. The IS encoding only captures **pairwise** constraints. Global constraints
   (sums, capacities, number smoothness as in integer factorization) do **not** reduce
   to IS — tested exhaustively and documented. We make no P=NP claim.
4. OR-Tools is a general solver; the comparison is fair only for the specific
   pairwise problems benchmarked here.

See [`RESULTADOS_CLAVE.md`](RESULTADOS_CLAVE.md) and
[`04_auditoria/INFORME_AUDITORIA.md`](04_auditoria/INFORME_AUDITORIA.md) for the full,
reproducible evidence (docs are in Spanish).

## Repo layout

```
01_solver/        alpha_general.c (exact IS) + queens_complete.c (completion/WASM)
02_benchmarks/    benchmark scripts vs OR-Tools
03_nqueens_teoria/ theoretical findings (Lovász ϑ, extremal graphs, spectra)
04_auditoria/     stress-test / audit scripts + INFORME_AUDITORIA.md
05_traductores/   Sudoku and Scheduling → IS translators
06_web_demo/      api_server, build_wasm.sh, deploy notes
07_papers/        paper draft + video script (Spanish)
08_video/         manim animation source (animations.py)
docs/             the static browser demo (served by GitHub Pages)
```

## Build & run

```bash
# Exact IS solver (Windows / Linux)
gcc -O3 -Wall -shared -static -o alpha_general.dll 01_solver/alpha_general.c

# Completion solver → WebAssembly (needs emscripten)
bash 06_web_demo/build_wasm.sh

# Try the demo locally (WASM must be served over HTTP, not file://)
cd docs && python -m http.server 8777    # → http://localhost:8777/
```

## License

MIT — see [LICENSE](LICENSE).
