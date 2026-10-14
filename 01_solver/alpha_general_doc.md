# alpha_general.c — Documentación Técnica

**Archivo:** `c:\Users\PC\Desktop\REYNAS\alpha_general.c`  
**Build:** `gcc -O3 -Wall -shared -static -o alpha_general.dll alpha_general.c`  
**Última revisión:** 2026-10-09

---

## Índice

1. [Propósito](#1-propósito)
2. [Modelo del problema](#2-modelo-del-problema)
3. [API exportada](#3-api-exportada)
4. [Inicialización — alpha_build_general](#4-inicialización--alpha_build_general)
5. [Modo IS — alpha_solve_general](#5-modo-is--alpha_solve_general)
6. [Modo SAT — alpha_solve_sat](#6-modo-sat--alpha_solve_sat)
7. [Recuperar la solución](#7-recuperar-la-solución)
8. [Ejemplo completo: N-Queens](#8-ejemplo-completo-n-queens)
9. [Optimizaciones O1–O12](#9-optimizaciones-o1o12)
10. [Funciones internas](#10-funciones-internas)
11. [Parámetros de rendimiento](#11-parámetros-de-rendimiento)
12. [Benchmarks](#12-benchmarks)
13. [Límites estáticos](#13-límites-estáticos)

---

## 1. Propósito

`alpha_general` resuelve dos problemas relacionados sobre un grafo de conflictos:

| Modo | Función | Pregunta |
|------|---------|----------|
| **IS** | `alpha_solve_general()` | ¿Cuál es el **máximo conjunto independiente** (asignación parcial de máximo tamaño sin conflictos)? |
| **SAT** | `alpha_solve_sat(n_target)` | ¿Existe una asignación **completa** de exactamente `n_target` variables sin conflictos? |

El modo IS es maximización; el modo SAT es satisfacción (devuelve 1/0).

Internamente el problema se modela como un grafo bipartito implícito donde:
- Los **nodos** son pares `(variable, valor)`.
- Las **aristas** representan conflictos: asignar `(vi, a)` y `(vj, b)` simultáneamente no está permitido.

---

## 2. Modelo del problema

```
variables:   vi ∈ [0, n_vars)
valores:     a  ∈ [0, n_vals)
dominio(vi): subconjunto de [0, n_vals) disponible inicialmente
conflicto:   (vi, a, vj, b)  →  vi=a y vj=b no pueden coexistir
```

Una **asignación válida** es un subconjunto de pares `{(vi, ai)}` tal que:
- Cada vi aparece como máximo una vez.
- Ningún par de asignaciones está en conflicto.

El modo IS busca la asignación válida de máximo tamaño.  
El modo SAT verifica si existe una asignación válida de exactamente `n_target` variables.

---

## 3. API exportada

```c
// Construye el problema. Debe llamarse antes de cualquier solve.
int  alpha_build_general(int n_vars, int n_vals,
                          const int *domains,    // flat array n_vars × n_vals
                          const int *confs,      // flat array n_confs × 4
                          int n_confs);

// Modo IS: devuelve el tamaño del máximo conjunto independiente encontrado.
int  alpha_solve_general(void);

// Modo SAT: devuelve 1 si existe asignación de n_target variables, 0 si no.
int  alpha_solve_sat(int n_target);

// Recupera la solución del último solve. Devuelve el número de pares escritos.
int  alpha_solution_general(int *out_vars, int *out_vals);

// Devuelve el contador de nodos del último solve.
uint64_t alpha_nodes_general(void);

// Helpers de diagnóstico (raramente necesarios desde Python).
int  alpha_n_vars(void);
int  alpha_n_vals(void);
```

---

## 4. Inicialización — alpha_build_general

```c
int alpha_build_general(int n_vars, int n_vals,
                         const int *domains, const int *confs, int n_confs);
```

### Parámetros

| Parámetro | Tipo | Descripción |
|-----------|------|-------------|
| `n_vars` | int | Número de variables (≤ 256) |
| `n_vals` | int | Número de valores posibles por variable (≤ 256) |
| `domains` | int[] | Array plano `n_vars × n_vals`. `domains[vi*n_vals + a] = 1` si el valor `a` está disponible para `vi`, 0 si no. |
| `confs` | int[] | Array plano `n_confs × 4`. Cada conflicto es `[vi, a, vj, b]` con `vi < vj`. |
| `n_confs` | int | Número de conflictos (≤ 500 000) |

### Retorno

| Valor | Significado |
|-------|-------------|
| 0 | OK |
| -1 | `n_vars > MAX_VARS` o `n_vals > MAX_VALS` |
| -2 | `n_confs * 2 > MAX_CONFS` (la lista bidireccional excede el límite) |

### Qué hace internamente

1. Inicializa `g_avail[vi]` — bitmasks de dominios (VALS_NW palabras de 64 bits por variable).
2. Calcula `g_dom_size[vi]` — tamaño actual del dominio de cada variable.
3. Construye `g_chead[]` y `g_clist[]` — lista de adyacencia de conflictos (CSR bidireccional).
4. Construye `g_neighbors[vi]` — bitmask VM de variables con conflicto con `vi` (usado por MAC).
5. **Ordena cada grupo (vi, a) de g_clist por variable destino vj** — necesario para bt_fast.

### Ejemplo Python

```python
import ctypes, os
_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)

lib = ctypes.CDLL('alpha_general.dll')
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]
lib.alpha_build_general.restype  = _I

n_vars, n_vals = 5, 8
domains = (ctypes.c_int * (n_vars * n_vals))()
# ... llenar domains ...
confs_list = [(0,3,1,3), (0,3,2,3), ...]   # (vi, a, vj, b)
n_confs = len(confs_list)
confs = (ctypes.c_int * (n_confs * 4))()
for i, (vi,a,vj,b) in enumerate(confs_list):
    confs[4*i]=vi; confs[4*i+1]=a; confs[4*i+2]=vj; confs[4*i+3]=b

rc = lib.alpha_build_general(n_vars, n_vals, domains, confs, n_confs)
assert rc == 0
```

---

## 5. Modo IS — alpha_solve_general

```c
int alpha_solve_general(void);
```

Calcula el **máximo conjunto independiente** por backtracking.

### Flujo interno

```
alpha_solve_general()
  ├─ Reset: nodes=0, undo_top=0, epoch=0, path=[-1,...], best=0
  ├─ greedy_lb_general()        → asignación greedy rápida; si cubre todas las vars → listo
  └─ bt() o bt_fast()           → backtracking exacto
       ├─ n_vars ≤ 64  → bt_fast()  (uint64_t active set — más rápido)
       └─ n_vars > 64  → bt()       (VM struct, 4 palabras de 64 bits)
```

### Retorno

El **tamaño** de la mayor asignación válida encontrada (= número de variables asignadas). Para saber la solución completa usar `alpha_solution_general()`.

### Invariante

`alpha_solve_general()` es **exacto**: explora todo el árbol si es necesario. El resultado es el verdadero α(G).

---

## 6. Modo SAT — alpha_solve_sat  🔴 PROHIBIDO

> **🔴🔴🔴 NO USAR. Esta función viene de la línea RSA y da FALSE-UNSAT.**
> Verificado: N=30, queens=[(5,1),(28,0),(8,2),(23,7),(2,19)] (SAT real) →
> `alpha_solve_sat` devuelve UNSAT en 7860 ms (thrashing), mientras
> `alpha_solve_general` devuelve α=25=N−k (SAT) en 0.6 ms.
> El bug está en la lógica de reinicios Luby: al agotar el límite de nodos sin
> `g_do_restart`, concluye "UNSAT definitivo" prematuramente.
>
> **Para N-Queens/demo/benchmarks usar SIEMPRE `alpha_solve_general` (sección 5):**
> `SAT ⟺ alpha_solve_general() == n_vars`.
> Ver `VIRAL_LAUNCH/PROHIBIDO_LINEA_RSA.md`.

```c
int alpha_solve_sat(int n_target);   /* 🔴 PROHIBIDO — ver aviso arriba */
```

Busca una asignación **completa** de exactamente `n_target` variables.

### Flujo interno

```
alpha_solve_sat(n_target)
  ├─ Reset global de fases (g_phase[vi] = -1)
  ├─ greedy_lb_general()        → si encuentra n_target variables → retorna 1
  └─ Bucle de reinicios Luby
       ├─ Reinicio i: límite de nodos = luby_v × 64
       ├─ bt_sat(active, 0, n_target)
       │    ├─ [O12] check_nogoods()  → poda subtrees repetidos
       │    ├─ [O10] check restart    → si nodes ≥ restart_limit → g_do_restart=1
       │    ├─ MRV + ronda de valores (phase saving primero)
       │    ├─ [O8]  PROPAGATE_FC + DRAIN_O8  → singleton chain
       │    ├─ [O11] run_mac()        → AC-3 incremental
       │    ├─ [O9]  CBJ              → salto al nivel conflictivo
       │    └─ [O12] record_nogood()  → guarda cláusula si falla
       └─ Si g_do_restart=1 → siguiente iteración Luby; si =0 → UNSAT definitivo
```

### Parámetros de la secuencia de Luby

| Parámetro | Valor | Descripción |
|-----------|-------|-------------|
| `luby_unit` | 64 nodos | Unidad base de la secuencia |
| `max_restarts` | 2048 | Máximo número de reinicios antes de rendirse |
| Límite reinicio i | `luby_v × 64` | `luby_v` sigue la secuencia: 1,1,2,1,1,2,4,1,1,2,... |

### Retorno

| Valor | Significado |
|-------|-------------|
| 1 | SAT — existe asignación completa; solución en `g_sol[]` |
| 0 | UNSAT definitivo o límite de reinicios agotado |

### Phase saving

`g_phase[vi]` guarda el último valor probado para `vi`. En cada restart, el solver prueba primero ese valor antes de iterar el resto del dominio. Esto permite "recordar" asignaciones parciales buenas entre reinicios.

### Nogoods

Los nogoods se acumulan **entre reinicios** (no se limpian). Cada nogood es una cláusula de la forma `{(vi, g_path[vi])}` que representa un subárbol que se sabe UNSAT. Al inicio de cada nodo de bt_sat se verifican todos los nogoods; si alguno está completamente satisfecho → poda inmediata.

---

## 7. Recuperar la solución

```c
int alpha_solution_general(int *out_vars, int *out_vals);
```

Escribe en `out_vars[i]` y `out_vals[i]` los pares de la solución. Retorna el número de pares.

```python
lib.alpha_solution_general.argtypes = [_IP, _IP]
lib.alpha_solution_general.restype  = _I

out_vars = (ctypes.c_int * n_vars)()
out_vals = (ctypes.c_int * n_vars)()
n_sol = lib.alpha_solution_general(out_vars, out_vals)
sol = [(out_vars[i], out_vals[i]) for i in range(n_sol)]
```

---

## 8. Ejemplo completo: N-Queens

```python
import ctypes, os

SCRIPT_DIR = r'C:\Users\PC\Desktop\REYNAS'
_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)

lib = ctypes.CDLL(os.path.join(SCRIPT_DIR, 'alpha_general.dll'))
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]; lib.alpha_build_general.restype = _I
lib.alpha_solve_general.argtypes = [];   lib.alpha_solve_general.restype  = _I
lib.alpha_solve_sat.argtypes     = [_I]; lib.alpha_solve_sat.restype      = _I
lib.alpha_solution_general.argtypes = [_IP, _IP]; lib.alpha_solution_general.restype = _I
lib.alpha_nodes_general.argtypes = [];  lib.alpha_nodes_general.restype   = ctypes.c_uint64

def queens_to_general(N, placed_queens):
    """
    Convierte k reinas pre-colocadas en N-Queens al formato alpha_general.
    Retorna (n_vars, n_vals, domains_flat, confs_list).
    """
    pr = {r for r,c in placed_queens}
    pc = {c for r,c in placed_queens}
    pd1 = {r-c for r,c in placed_queens}
    pd2 = {r+c for r,c in placed_queens}

    free_rows = [r for r in range(N) if r not in pr]
    n_vars = len(free_rows)
    n_vals = N

    domains = [0] * (n_vars * n_vals)
    for vi, r in enumerate(free_rows):
        for a in range(N):
            if a not in pc and (r-a) not in pd1 and (r+a) not in pd2:
                domains[vi * n_vals + a] = 1

    confs = []
    for vi in range(n_vars):
        ri = free_rows[vi]
        for vj in range(vi+1, n_vars):
            rj = free_rows[vj]
            dr = abs(ri - rj)
            for a in range(N):
                if not domains[vi*n_vals + a]: continue
                for b in [a, a-dr, a+dr]:
                    if 0 <= b < N and domains[vj*n_vals + b]:
                        confs.append((vi, a, vj, b))
    return n_vars, n_vals, domains, confs

# --- Uso modo IS ---
N = 20
placed = [(0,1),(4,7),(8,14),(16,19)]   # 4 reinas pre-colocadas

n_vars, n_vals, domains, confs = queens_to_general(N, placed)
dom_arr  = (ctypes.c_int * len(domains))(*domains)
conf_arr = (ctypes.c_int * (len(confs)*4))()
for i,(vi,a,vj,b) in enumerate(confs):
    conf_arr[4*i]=vi; conf_arr[4*i+1]=a; conf_arr[4*i+2]=vj; conf_arr[4*i+3]=b

lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
alpha = lib.alpha_solve_general()       # máximo IS
nodes = lib.alpha_nodes_general()
print(f"alpha = {alpha}  (SAT si alpha == {n_vars})  nodos = {nodes}")

# --- Uso modo SAT ---
lib.alpha_build_general(n_vars, n_vals, dom_arr, conf_arr, len(confs))
sat = lib.alpha_solve_sat(n_vars)       # ¿existe asignación completa?
print(f"SAT = {bool(sat)}  nodos = {lib.alpha_nodes_general()}")

if sat:
    ov = (ctypes.c_int * n_vars)(); vv = (ctypes.c_int * n_vars)()
    n_sol = lib.alpha_solution_general(ov, vv)
    for i in range(n_sol):
        print(f"  var {ov[i]} = {vv[i]}")
```

---

## 9. Optimizaciones O1–O12

### Estructura de datos base

```
g_avail[vi][wi]   uint64_t  — bitmask de valores disponibles (VALS_NW=4 palabras)
g_dom_size[vi]    int       — tamaño del dominio (caché de popcount)
g_chead[vi*N+a]   int       — índice inicio de conflictos de (vi,a) en g_clist
g_clist[i]        {short vj, short b}  — par de conflicto destino
g_undo[]          {int vi, wi; uint64_t old; int depth}  — pila de undo
g_epoch[]         int       — dedup para undo (evita push duplicado por (vj,wi))
```

### O1 — ConfEntry compacta

`ConfEntry = {short vj; short b}` — 4 bytes. Evita división en el hot loop de propagación vs usar enteros de 32 bits separados.

### O2 — g_nv_stride = g_n_vals

El índice de `g_chead[vi * stride + a]` usa stride = n_vals (no MAX_VALS), reduciendo el footprint de cache.

### O3 — Wipeout detection

Durante la propagación, si `g_dom_size[vj] == 0` para alguna variable activa `vj`, se detecta wipeout inmediatamente sin continuar propagando.

### O4 — greedy_lb_general()

Cota inferior greedy al inicio de cada solve: asigna variables por MRV sin backtracking. Si la greedy encuentra la solución completa, el solve termina sin backtracking. También inicializa `g_best` para podar mejor el árbol IS.

### O5 — Undo por palabra con dedup de epoch

Cada entrada de undo guarda la **palabra completa** `g_avail[vj][wi]` antes de modificarla (no bit a bit). El sistema de epochs (`g_epoch[vj*VALS_NW+wi]`) evita guardar la misma palabra múltiples veces en un mismo paso de propagación — se guarda solo la primera vez que se modifica `(vj, wi)` en la época actual.

**Restore:** `g_dom_size[vj] = undo.depth; g_avail[vj][wi] = undo.old;` — asignación directa, sin popcount.

> **Nota:** El campo `depth` en UndoEntry tiene **doble uso**:
> - En **bt() y bt_fast()**: almacena `g_dom_size[vj]` en el momento del push → permite restore directo sin pop64.
> - En **bt_sat()**: almacena el nivel de decisión para CBJ [O9].

### O6 — Early-break wipeout

Al detectar wipeout, el loop de propagación hace `break` inmediatamente sin continuar procesando el resto de los conflictos.

### O7 — Dom-size cache

`g_dom_size[vi]` se mantiene en sincronía con `g_avail[vi]` — evita llamar `popcount` sobre las VALS_NW palabras para saber el tamaño del dominio.

### O8 — Singleton propagation (solo bt_sat)

Cuando forward checking reduce `g_dom_size[vj] == 1` para una variable activa, `vj` se añade a una cola `g_sq`. La macro `DRAIN_O8` drena la cola: asigna cada singleton sin crear un punto de elección (n_forced++), propagando transitivamente. Esto colapsa cadenas de variables forzadas en un solo nivel del árbol.

### O9 — CBJ: Conflict-Directed Backjumping (solo bt_sat)

Cuando ocurre un wipeout por `vj`, se escanea `g_undo` hacia atrás para encontrar el nivel más profundo que modificó el dominio de `vj`. El solver salta directamente a ese nivel en lugar de retroceder paso a paso.

```c
static int find_conf_depth(int vj, int undo_start);
// Escanea g_undo[0..undo_start-1] hacia atrás buscando vi==vj.
// Retorna g_undo[ui].depth del primer match (nivel responsable).
```

`g_jump_target` propaga el salto hacia arriba por el stack de llamadas recursivas.

### O10 — Phase Saving + Restarts Luby (solo bt_sat)

- **Phase saving:** `g_phase[vi]` guarda el último valor asignado a `vi`. En cada nodo de bt_sat se prueba primero `g_phase[vi]` (si sigue disponible) antes de iterar el resto del dominio.
- **Reinicios Luby:** secuencia 1,1,2,1,1,2,4,1,1,2,1,1,2,4,8,... multiplicada por `luby_unit=64`. Al agotar el límite: `g_do_restart=1`, que se propaga hacia arriba hasta `alpha_solve_sat`, donde se reinicia el solve con los dominios originales pero manteniendo `g_phase[]` y `g_nogoods[]`.

```c
// Paso de la secuencia de Luby:
static void luby_step(int *u, int *v) {
    if ((*u & -*u) == *v) { (*u)++; *v = 1; } else *v <<= 1;
}
```

### O11 — MAC incremental (solo bt_sat)

Después de O8, se ejecuta un paso de AC-3 (arc consistency). En lugar de inicializar la cola con todas las variables activas, se inicializa solo con los **vecinos** de las variables cuyos dominios cambiaron en esta propagación (`build_mac_seed`). Esto reduce el trabajo de O(n_active² × N) a O(undo_entries × grado × N) por nodo.

```c
static VM build_mac_seed(VM s_active, int undo_start);
// Une g_neighbors[vj] para cada vj que aparece en g_undo[undo_start..undo_top-1].
```

### O12 — Nogood Recording (solo bt_sat)

Al agotar todos los valores de `mrv_vi` sin encontrar solución:
1. Se extrae el **conjunto de conflicto** `conf_vars` (bitmask VM de variables responsables, acumulado durante la búsqueda mediante CBJ).
2. Se construye una cláusula `{(vi, g_path[vi]) : vi ∈ conf_vars}` y se guarda en `g_nogoods[]`.
3. Al inicio de cada nodo de bt_sat, `check_nogoods()` verifica si algún nogood está activo (todas sus variables tienen el valor registrado en `g_path`). Si es así, poda el subárbol.

Los nogoods **persisten entre reinicios** — permiten a restarts posteriores evitar subtrees ya probados.

```
MAX_NOGOODS = 2000
MAX_NG_SIZE = 24  (max variables por cláusula)
```

---

## 10. Funciones internas

| Función | Modo | Descripción |
|---------|------|-------------|
| `bt(VM active, int cnt)` | IS | Backtracking IS para n_vars > 64. Usa VM (struct de 4 × uint64_t) para el conjunto activo. |
| `bt_fast(uint64_t active, int cnt)` | IS | Backtracking IS para n_vars ≤ 64. Usa uint64_t directamente — menor overhead de copia y MRV scan con `ctz64 + x&=x-1`. |
| `bt_sat(VM active, int cnt, int n_target)` | SAT | Backtracking SAT con O8–O12. |
| `greedy_lb_general()` | ambos | Asignación greedy por MRV. Cota inferior para bt()/bt_fast(). |
| `run_mac(VM active, int *sq_tail, VM seed)` | SAT | AC-3 incremental [O11]. |
| `build_mac_seed(VM active, int undo_start)` | SAT | Calcula vecinos de variables modificadas [O11]. |
| `check_nogoods()` | SAT | Comprueba si algún nogood está activo [O12]. |
| `record_nogood(VM conf_vars)` | SAT | Guarda cláusula de conflicto [O12]. |
| `find_conf_depth(int vj, int undo_start)` | SAT | Escanea undo stack para CBJ [O9]. |
| `cbj_wipeout(int vj, int undo_start, ...)` | SAT | Actualiza lmc y conf_vars en wipeout [O9]. |

### bt_fast vs bt

`bt_fast()` es la ruta optimizada para el caso más común (n_vars ≤ 64, que cubre N-Queens hasta N≈200 con k ≈ N/5):

| Aspecto | bt() (VM) | bt_fast() (uint64_t) |
|---------|-----------|----------------------|
| Active set | VM struct 32 bytes | uint64_t 8 bytes |
| Copia por llamada recursiva | 32 bytes | 8 bytes |
| MRV scan | loop con am/az/ac sobre VM | `while(tmp) { ctz64; tmp&=tmp-1; }` |
| Wipeout check | `at(new_active, vj)` | `(new_active >> vj) & 1` |
| Overhead restore | directo (depth = dom_size saved) | directo (mismo) |

---

## 11. Parámetros de rendimiento

### Representación de dominios

Los dominios usan **VALS_NW = 4 palabras de 64 bits** → soporta hasta 256 valores por variable. Para N-Queens con N ≤ 256, g_vw = ceil(N/64) ∈ {1, 2, 3, 4}.

La variable `g_vw` (calculada en `alpha_build_general`) es el número real de palabras activas. Todos los loops sobre palabras usan `g_vw` (runtime), no VALS_NW (compilación).

### Representación del conjunto activo

**VM struct** = `uint64_t w[VARS_NW]` con VARS_NW = 4 → soporta hasta 256 variables. La variable `g_aw = ceil(n_vars/64)` es el número real de palabras activas.

Para N-Queens con N ≤ 256 y k ≈ N/5: n_vars = N−k ≤ 204, g_aw ≤ 4 (siempre ≤ VARS_NW=4). Para n_vars ≤ 64: g_aw = 1 y se usa `bt_fast()` con `uint64_t` directamente.

### Undo stack

El stack es por-problema (no por-nivel). Se limpia con `g_undo_top=0` al inicio de cada solve o restart. El máximo real es profundidad × entradas por nivel ≤ n_vars × n_vals ≤ 256 × 256 = 65 536 << MAX_UNDO = 200 000.

### Memoria estática total

| Estructura | Tamaño |
|-----------|--------|
| `g_avail[256][4]` | 8 KB |
| `g_undo[200000]` | ~4.8 MB |
| `g_chead[256*256+1]` | 256 KB |
| `g_clist[500000]` | 2 MB |
| `g_epoch[256*4]` | 4 KB |
| `g_mac_forb[256][4]` | 8 KB |
| `g_nogoods[2000]` | ~200 KB |

---

## 12. Benchmarks

### IS mode: alpha_general vs alpha_v4 (N-Queens, 2026-10-09)

`alpha_v4` es el solver especializado para N-Queens (bitmask implícito, O(1) por nodo).

```
   N   k  reps |    V4_ms   GEN_ms  t-ratio |  V4_nodes GEN_nodes n-ratio | ns/node
---------------------------------------------------------------------------------------
   8   3    30 |    0.002    0.001     0.5x |         9         8    0.9x | v4:165 g:95
  10   3    20 |    0.004    0.002     0.5x |        40        34    0.9x | v4:111 g:63
  12   4    15 |    0.006    0.003     0.5x |        59        52    0.9x | v4:109 g:57
  14   5    10 |    0.006    0.003     0.5x |        53        47    0.9x | v4:117 g:65
  20   7     5 |    0.014    0.010     0.7x |       124       110    0.9x | v4:115 g:91
  25   8     5 |    0.021    0.014     0.7x |       155       141    0.9x | v4:133 g:103
  30   8     3 |    0.029    0.027     0.9x |       214       201    0.9x | v4:137 g:135
  40  10     5 |    0.026    0.036     1.4x |       161       157    1.0x | v4:163 g:231
  50  12     5 |    0.044    0.076     1.7x |       288       277    1.0x | v4:151 g:273
  60  14     5 |  3660.0  2695.7      0.7x | 21431921  18705835    0.9x | v4:171 g:144
  75  18     5 |    0.145    0.260     1.8x |       984       908    0.9x | v4:147 g:286
```

**Conclusiones:**
- Para N ≤ 30: alpha_general es **más rápido** que alpha_v4 (usa ~10% menos nodos + overhead competitivo).
- Para N > 30: alpha_v4 gana en ns/nodo porque usa bitmask implícito O(1) vs lista explícita O(N).
- El overhead del solver general crece con N porque propagar un valor requiere iterar ~2×n_active conflictos (O(N)), mientras alpha_v4 hace OR de bitmask en O(1).
- N=60 hard (UNSAT): alpha_general **gana** en tiempo total (2695ms vs 3660ms) porque resuelve en menos nodos.

### SAT mode: exponent empírico (N-Queens Completion, k=N/5 pre-colocadas)

```
    N    k  n_vars |  IS_nodes  SAT_nodes | ratio | exp_IS  exp_SAT
-----------------------------------------------------------------------
   20    4      16 |       375         32 |  11.6x |    —       —
   30    6      24 |       277         28 |   9.8x |  -0.75  -0.34
   40    8      32 |       618         42 |  14.8x |   2.79   1.37
   50   10      40 |       288         24 |  11.8x |  -3.42  -2.41
   60   12      48 |       697         46 |  15.3x |   4.84   3.44
   75   15      60 |       731         46 |  16.0x |   0.22   0.00
  100   20      80 |      2047         89 |  22.9x |   3.58   2.33
  150   30     120 |      3858        114 |  33.8x |   1.56   0.60

Ajuste global: nodos ~ N^e
  IS  solver (bt,  sin O8): e = 1.24  (R²=0.749)
  SAT solver (bt_sat +O8): e = 0.69  (R²=0.692)
  Reducción de exponent: 1.24 → 0.69  (delta=0.55)
```

---

## 13. Límites estáticos

```c
#define MAX_VARS      256   // máx variables
#define MAX_VALS      256   // máx valores por variable
#define VALS_NW         4   // palabras de 64 bits por dominio  (soporta hasta 256 valores)
#define VARS_NW         4   // palabras de 64 bits por VM bitmask (soporta hasta 256 vars)
#define MAX_CONFS  500000   // entradas en g_clist (bidireccional: n_confs × 2)
#define MAX_UNDO   200000   // entradas en el undo stack
#define MAX_NOGOODS  2000   // cláusulas nogood
#define MAX_NG_SIZE    24   // variables por cláusula nogood
#define MAC_Q_CAP     512   // capacidad de la cola circular de MAC (O11)
```

Para problemas con n_vars > 64 el dispatch automático usa bt() (VM struct) en lugar de bt_fast() — los límites son los mismos, solo el overhead por nodo es mayor.

Para usar con N > 200 en N-Queens: verificar que n_vars = N − k ≤ 256 y N ≤ 256 (n_vals = N).
