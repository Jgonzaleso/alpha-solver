# Animaciones del video (manim)

Generadas con código (manim 0.22). Sin LaTeX. Los números son los reales medidos.

## Archivos finales (1080p60)
`media/videos/animations/1080p60/`
| Escena | Dur. | Parte del guion | Qué muestra |
|---|---|---|---|
| `PvsNP.mp4` | 12.8s | Parte 2 | Verificar (fácil) vs Resolver (difícil) → "P vs NP" + el premio |
| `QueensToGraph.mp4` | 15.9s | Parte 3 | Tablero → celdas libres → grafo → conjunto independiente → α=N−k |
| `AllPuzzles.mp4` | 9.3s | Parte 4 | Sudoku/Horarios/N-Reinas → el mismo grafo → "resuelve uno, los resuelves todos" |
| `SpeedRace.mp4` | 17.9s | Parte 5 | OR-Tools 15s vs Alpha 0.1ms → 14 104× → N=2048 → ≈1 000 000× |

## Re-renderizar
```bash
# preview rápido (480p15)
manim -ql animations.py SpeedRace
# final (1080p60) — una o varias escenas
manim -qh --fps 60 animations.py SpeedRace QueensToGraph PvsNP AllPuzzles
```

## Números usados (todos medidos/verificados, ver 04_auditoria/INFORME_AUDITORIA.md)
- OR-Tools: N=100 → 15.4s, N=140 → 35s, cruza 1h en N≈915, N=2048 ≈ 7h (y 6.3M restricciones).
- Alpha (queens_complete, WASM): N=2048 ≈ 23ms, 100% resuelto, ~1.2 intentos.
- Benchmark IS vs OR-Tools: 1566–14104× (N≤100), coincidencia 100%.

## Pendiente para el montaje (CapCut/DaVinci)
1. Grabar narración (OBS/Audacity) siguiendo `07_papers/guion_video.md`.
2. Grabar el demo en vivo (`06_web_demo/public/`, servido en local o ya publicado).
3. Intercalar estas 4 animaciones en sus partes + subtítulos ES/EN.
