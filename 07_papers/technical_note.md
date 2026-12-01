# Puzzles as Maximum Independent Set: a fast solver, a browser demo, and an honest writeup

**Author:** Joseph Armando Gonzales Oblitas
**Date:** 2026-10
**Status:** Engineering + exposition note (not a claim of new mathematics)

---

## What this is — and what it is not

**What it is.** A clean, reproducible demonstration that a family of constraint
puzzles (N-Queens completion, Sudoku, single-machine scheduling) can be phrased as
**Maximum Independent Set (MIS)** on a conflict graph, together with a small, fast C/WASM
solver for that phrasing, exhaustive correctness checks, and a browser demo you can try.

**What it is NOT.** It is **not** a new theorem, and it says **nothing** about P vs NP.
The reduction used here is classical (textbook equivalence between CSP/SAT and
independent-set/clique). Beating a *general-purpose* solver with a *specialized* one is
expected, not surprising. I state these things up front on purpose: the value of this
writeup is in careful execution and honesty, not in a breakthrough.

If you are a researcher looking for novel complexity results, this is not that. If you
want to *see* a classic reduction made tangible and runnable, read on.

---

## 1. The problem

**N-Queens Completion.** Given an N×N board with `k` non-attacking queens already placed,
can the placement be extended to a full N-queens solution? This decision problem was shown
**NP-complete** by Gent, Jefferson & Nightingale (2017). So in the worst case it is hard;
the interesting question is how it behaves *in practice*.

## 2. The reduction (classical)

Build the **residual conflict graph** `G_res`:

- **Vertices:** cells `(r,c)` that are in a still-free row and not attacked by any placed queen.
- **Edges:** connect two cells if they would attack each other (same column or diagonal).

Then:

> **A completion exists ⟺ `α(G_res) = N − k`**, where `α` is the size of the maximum
> independent set and `N − k` is the number of rows still to fill.

*Why:* a completion places exactly one queen per free row with no mutual attacks — that is
exactly an independent set touching every free row, i.e. of size `N − k`. This is the standard
CSP-to-independent-set reduction; I claim no originality for it. The same construction gives
Sudoku (`α = 81`) and interval scheduling (`α = n`). The reduction only captures **pairwise**
constraints; genuinely global constraints (e.g. number-theoretic smoothness in integer
factoring) do **not** reduce this way — I tried hard and it fails, as expected.

## 3. Making it concrete: the solver and the demo

Two implementations, by regime:

- **Exact MIS solver** (`alpha_general.c`): branch-and-bound maximum independent set with the
  usual optimizations (bitmask domains, MRV ordering, greedy lower bound, singleton propagation,
  restarts). Certifies both SAT and UNSAT. Practical up to N ≈ 256.
- **Completion solver** (`queens_complete.c` → WebAssembly): dynamic-MRV backtracking with
  random restarts; builds no graph, scales to large N. This powers the in-browser demo.

The demo runs entirely client-side (WASM, no server) and **verifies every solution in the
browser, cell by cell**, so you don't have to trust me.

## 4. Correctness (the part I actually stand behind)

- **N = 8:** all **118,812** configurations checked, zero false positives, zero false negatives.
- **N = 9:** ~**155,000** configurations, zero errors.
- **Sudoku:** 250 puzzles including the hardest known (inkala, escargot, 17-clue minimals),
  **100% agreement** with OR-Tools.

This is the careful, boring, honest work, and it is the part I am most confident about.

## 5. Benchmarks vs OR-Tools — read the caveat first

> **Caveat (stated by me, not hidden):** OR-Tools CP-SAT is a *general* constraint solver.
> Comparing it to a solver hand-specialized for one problem is apples to oranges. A specialized
> solver is *supposed* to win. Treat the numbers below as a reference point for "how much a
> general model costs here," **not** as a claim that I out-engineered Google.

Same machine, single thread:

| Problem | case | this solver | OR-Tools | ratio |
|---|---|---|---|---|
| N-Queens | N=200, k=40 | 0.82 ms | 7,644 ms | ~9,364× |
| Sudoku | 17-clue minimal | 0.055 ms | 26 ms | ~478× |
| Scheduling | n=20 | 0.017 ms | 4.8 ms | ~278× |

Two multiplicative factors: we explore ~12–24× fewer nodes *and* each node is ~52× cheaper
(an O(1) bitmask step vs. a general framework). Much of the advantage lives in the
*under-constrained* regime (see §6); near the hard boundary the gap shrinks.

## 6. Why it's usually fast (the phase-transition caveat)

There is a threshold `K_min(N)` (empirically ≈ 0.43·N for large N). For `k < K_min`, a
completion is essentially always possible and solutions are abundant, so dynamic-MRV with
restarts lands on one almost immediately — we measured **100% success, ~1.1 attempts, 0
fallbacks up to N = 2048** (N=2048 completes in ~13–22 ms). That is a statement about the
*easy regime*, which is where a normal user (placing < 43% of the board) lives. **It is not a
claim that every hard instance is fast.** Instances near `k ≈ K_min` can be genuinely hard;
that is consistent with the NP-completeness result, and I do not hide it.

## 7. Curiosities and open questions (not results)

These are things I *observed*, labeled honestly as empirical and unverified at scale — please
do not cite them as theorems:

- **Lovász ϑ false positive at N=12, k=3.** The SDP bound `ϑ(G_res)` equals `N−k = 9` for some
  UNSAT boards where `α = 8` (confirmed with an interior-point solver to ~1e-8). So the clean
  `⌊ϑ⌋ = α` lemma that holds for N=8,9 **fails** by N=12. Consequence: the honest classifier uses
  exact `α`-backtracking, not the SDP. I find this neat; I do not know why it happens there.
- **A spectral coincidence (weak evidence).** For the N=12 residuals I sampled (~600 graphs),
  the adjacency spectrum appeared to determine the isomorphism class. This is *not* true for
  graphs in general (cospectral non-isomorphic graphs are common), I only tested N=12, and I
  would bet it does not hold universally. Treat it as a question, not a finding.

## 8. Honest limitations

1. N-Queens completion is **NP-complete in general** (Gent et al. 2017). No polynomial guarantee
   for all cases; hard instances exist and are just rare for typical inputs.
2. The core reduction is **not novel** — it is the standard CSP ↔ independent-set equivalence.
3. The OR-Tools comparison is **specialized vs general** (see §5).
4. The IS encoding only handles **pairwise** constraints; global constraints are out of scope.
5. I make **no P vs NP claim** of any kind.

## 9. Why I did this

I am not a mathematician and not a career programmer. I had a hunch — that a lot of puzzles are
secretly the same problem — followed it, and built something that works and that I could verify.
Along the way I caught my own bugs (a restart heuristic that reported false UNSAT and inflated
early "exponential" timings — removed), and I learned where the idea stops working. That process,
more than any single number, is what this writeup is about.

## Reproducibility

- `03_nqueens_teoria/theta_gap_final.py` — N=8 exhaustive check
- `03_nqueens_teoria/generalize_main.py` — N=9 exhaustive check
- `04_auditoria/INFORME_AUDITORIA.md` — the audit (including the bug I found)
- `01_solver/alpha_general.c`, `01_solver/queens_complete.c` — the solvers
- `docs/` — the browser demo

## References

- I. P. Gent, C. Jefferson, P. Nightingale (2017). *Complexity of n-Queens Completion.* JAIR 59, 815–848.
- L. Lovász (1979). *On the Shannon capacity of a graph.* IEEE Trans. Inf. Theory 25(1), 1–7.
