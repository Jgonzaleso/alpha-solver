# Referencia: K_min(N) — Cotas para el Número Mínimo de Bloqueo

**Fuente:** Resultados de `C:/pvsp/queens-sat/` y `C:/pvsp/nqueens_blocking/`
**Autor:** José Armando Gonzales Oblitas  
**Advertencia:** Estos son **hallazgos empíricos/combinatorios**. No mezclar con el
enfoque SDP/Lovász theta de REYNAS. Sirven exclusivamente como **referencia de cotas**.

---

## Definición

**K_min(N)** = número mínimo de reinas que, colocadas en un tablero N×N, hacen que
no exista ninguna completación a N reinas no-atacantes (placement UNSAT irreparable).

- **Cota superior K_min ≤ K**: probada por un certificado específico — existe una
  configuración concreta de K reinas que se verificó UNSAT.
- **Cota inferior K_min ≥ K**: empírica — búsqueda extensiva con K-1 reinas encontró
  0 instancias UNSAT. **NO es prueba formal.**

---

## Tabla de cotas K_min(N) verificadas (N = 8..65)

| N  | K_min ≤ | K/N   | ⌊N/4⌋ | Formula ⌊N/4⌋? | Instancias cert. |
|:--:|:-------:|:-----:|:------:|:--------------:|:----------------:|
| 8  | **2**   | 0.250 | 2      | ✓ exacto       | 236 (censo total)|
| 9  | **2**   | 0.222 | 2      | ✓              | verificado       |
| 10 | **2**   | 0.200 | 2      | ✓              | verificado       |
| 12 | **3**   | 0.250 | 3      | ✓              | verificado       |
| 16 | **4**   | 0.250 | 4      | ✓              | 1000             |
| 20 | **5**   | 0.250 | 5      | ✓              | 500              |
| 21 | **5**   | 0.238 | 5      | ✓ (mejor)      | verificado       |
| 24 | **6**   | 0.250 | 6      | ✓              | 641              |
| 28 | **7**   | 0.250 | 7      | ✓              | verificado       |
| 29 | **8**   | 0.276 | 7      | **✗ FALLA**    | 248              |
| 30 | **8**   | 0.267 | 7      | **✗**          | verificado       |
| 31 | **8**   | 0.258 | 7      | **✗**          | verificado       |
| 32 | **9**   | 0.281 | 8      | **✗**          | 163              |
| 33 | **9**   | 0.273 | 8      | **✗**          | verificado       |
| 34 | **10**  | 0.294 | 8      | **✗**          | verificado       |
| 35 | **10**  | 0.286 | 8      | **✗**          | verificado       |
| 36 | **10**  | 0.278 | 9      | **✗**          | 10               |
| 37 | **11**  | 0.297 | 9      | **✗**          | verificado       |
| 38 | **12**  | 0.316 | 9      | **✗**          | verificado       |
| 39 | **12**  | 0.308 | 9      | **✗**          | verificado       |
| 40 | **12**  | 0.300 | 10     | **✗**          | 17               |
| 41 | **13**  | 0.317 | 10     | **✗**          | verificado       |
| 42 | **13**  | 0.310 | 10     | **✗**          | verificado       |
| 43 | **14**  | 0.326 | 10     | **✗**          | verificado       |
| 44 | **14**  | 0.318 | 11     | **✗**          | 21               |
| 45 | **15**  | 0.333 | 11     | **✗**          | verificado       |
| 46 | **15**  | 0.326 | 11     | **✗**          | verificado       |
| 47 | **15**  | 0.319 | 11     | **✗**          | verificado       |
| 48 | **16**  | 0.333 | 12     | **✗**          | verificado       |
| 49 | **16**  | 0.327 | 12     | **✗**          | verificado       |
| 50 | **17**  | 0.340 | 12     | **✗**          | verificado       |
| 51 | **17**  | 0.333 | 12     | **✗**          | verificado       |
| 52 | **18**  | 0.346 | 13     | **✗**          | verificado       |
| 53 | **18**  | 0.340 | 13     | **✗**          | verificado       |
| 54 | **19**  | 0.352 | 13     | **✗**          | verificado       |
| 55 | **18**  | 0.327 | 13     | **✗**          | verificado       |
| 56 | **19**  | 0.339 | 14     | **✗**          | 5                |
| 57 | **19**  | 0.333 | 14     | **✗**          | verificado       |
| 58 | **21**  | 0.362 | 14     | **✗**          | verificado       |
| 59 | **21**  | 0.356 | 14     | **✗**          | verificado       |
| 60 | **21**  | 0.350 | 15     | **✗**          | 1 (UNSAT 345ms)  |
| 61 | **22**  | 0.361 | 15     | **✗**          | verificado       |
| 62 | **22**  | 0.355 | 15     | **✗**          | verificado       |
| 63 | **23**  | 0.365 | 15     | **✗**          | verificado       |
| 64 | **23**  | 0.359 | 16     | **✗**          | verificado       |
| 65 | **24**  | 0.369 | 16     | **✗**          | verificado       |

**Notas de corrección:**
- N=48: versión anterior decía K≤15. Corrección confirmada: K_min≤16.
- N=55: versión anterior decía K≤19. Corrección confirmada: K_min≤18.
- N=56: versión anterior decía K≤20. Corrección: K_min≤19.
- N=52: versión anterior decía K≤17. Corrección: K_min≤18.
- N=60: confirmado K=21 es UNSAT (verificado explícitamente, 345ms).

---

## Hallazgo principal: ruptura de la fórmula ⌊N/4⌋

La fórmula **K_min(N) = ⌊N/4⌋** (conjeturada en la literatura para N pequeño):
- **Válida para N ≤ 28** (verificado exhaustivamente para N=8, empíricamente para el resto).
- **Falla para N ≥ 29**: K_min(N) > ⌊N/4⌋, y la diferencia crece con N.

La ratio K_min/N crece monótonamente:
- N ≤ 28: K_min/N = 0.250 exactamente
- N = 29..32: K_min/N ≈ 0.258..0.281
- N = 50..65: K_min/N ≈ 0.333..0.369

---

## Fórmula empírica (N ≥ 29)

```
K_min(N) ≈ round(0.431 × N − 4.92)
```

Máximo error = 1 sobre los valores N=29..62 verificados. Acierta en ≥85% de los casos.
**Atención:** es solo una regresión empírica, no una fórmula probada.

---

## Propiedades estructurales de las configuraciones de bloqueo mínimo

Observadas en análisis de 200–300 instancias verificadas por valor de N:

### Caja acotante compacta

Cada configuración K_min hallada tiene sus K reinas dentro de una caja de al
máximo (K+1) filas × (K+1) columnas. Para N ≤ 32 la cota es exacta: filas ≤ K+1
y columnas ≤ K+1.

| N  | K  | Span máx / K observado |
|:--:|:--:|:----------------------:|
| 16 | 4  | 1.25 = (K+1)/K         |
| 24 | 6  | 1.17 = (K+1)/K         |
| 32 | 9  | 1.11 = (K+1)/K         |
| 48 | 16 | ≤ 1.31 (cota 1.35)     |

### Centralidad

Todas las configuraciones K_min encontradas tienen distancia normalizada del
centroide al centro del tablero ≤ 0.19. Las reinas se concentran siempre en
la región central del tablero.

---

## Conjetura sobre límite asintótico

**Conjetura (no probada):** K_min(N)/N → c con c ∈ (1/4, 1/3) cuando N → ∞.

Los datos para N=29..65 muestran crecimiento de 0.258 a 0.369 sin convergencia clara.
No se puede descartar que c se acerque a 1/3.

**Cota inferior conocida:** K_min(N) ≥ 0.019N (Nielsen 2026, prueba formal).
Es mucho más débil que la evidencia empírica (~0.27N).

---

## Conexión con el proyecto REYNAS (Lovász theta)

El proyecto REYNAS estudia si θ(G_res) ≥ N-k clasifica SAT/UNSAT para N-queens completion.

**Relación directa:**
- Para k < K_min(N): **no existe ninguna configuración UNSAT** con k reinas → todos los
  casos son SAT → θ(G_res) = N-k siempre → el clasificador trivialmente correcto.
- Para k ≥ K_min(N): **existen configuraciones UNSAT** → la clasificación θ vs N-k
  es no-trivial y tiene contenido real.

**Zona de interés de REYNAS:** k ≥ K_min(N).

| N  | K_min | Rango no-trivial para REYNAS |
|:--:|:-----:|:----------------------------:|
| 8  | 2     | k = 2..7                     |
| 9  | 2     | k = 2..8                     |
| 10 | 2     | k = 2..9                     |
| 16 | 4     | k = 4..15                    |
| 24 | 6     | k = 6..23                    |
| 32 | 9     | k = 9..31                    |
| 48 | 16    | k = 16..47                   |
| 64 | 23    | k = 23..63                   |

**Observación crítica sobre el gap de REYNAS:**
Los datos de `generalize_main.py` muestran que el gap (N-k - θ_max_UNSAT) decrece
al disminuir k para N fijo, Y al aumentar N para k fijo (especialmente k=2).
Esto es consistente con que k=K_min(N) es el caso extremo donde el gap puede ser
mínimo — cerca de 0. Para N=9, k=2=K_min(9): gap=0.032 (vs 0.315 para N=8, k=2).
Esto sugiere que el gap podría colapsar para configuraciones con k=K_min(N) y N grande.

---

## Instancias certificadas de ejemplo

Configuración K_min(N)=2 para N=8 (primera UNSAT):
```
queens = ((3,4), (5,5))   →  n_residual=20, e=73, α=5, θ≈5.685 < 6=needed
```

Ejemplo N=16, K=4 (verificado UNSAT en 236μs):
```
queens = (6,8)(8,7)(15,15)(7,5)   →  UNSAT verificado
```

Para N=32, K=9: existen 163 instancias certificadas. Para N=48, K=16: ≥1 instancia.

---

## Estado de la cota inferior

**Probado:** K_min(N) ≥ N/3 − O(1) NO — solo se prueba K_min ≥ 0.019N formalmente.
**Empírico:** K_min/N ≈ 0.27..0.37 para N=8..65.
**Gap:** entre la cota formal (0.019N) y la empírica (~0.3N) hay un factor 15×.
Cerrar este gap es la pregunta abierta central del área.
