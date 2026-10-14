/*
 * queens_complete.c — Solver de COMPLETACIÓN N-Queens para tableros grandes.
 *
 * Método: backtracking con MRV dinámico (elegir la fila libre con menos columnas
 * disponibles) + REINICIOS ALEATORIOS (si un intento supera un presupuesto de
 * backtracks, reinicia con orden de valores aleatorio distinto). En zona k<K_min
 * (SAT-densa) casi siempre resuelve al primer intento.
 *
 * SIN grafo de conflictos, SIN tablas precomputadas, SIN el DLL de IS.
 * place/unplace O(#libres) usando contadores de ocupación (sin lista de undo).
 *
 * Portable: DLL (Windows), .so (Linux) o WASM (emscripten).
 *   DLL:  gcc -O3 -shared -o queens_complete.dll queens_complete.c
 *   WASM: emcc -O3 queens_complete.c -o queens_complete.js \
 *          -sEXPORTED_FUNCTIONS=_qc_solve,_qc_get_solution,_qc_last_attempts,_qc_last_backtracks,_qc_set_limits,_malloc,_free \
 *          -sEXPORTED_RUNTIME_METHODS=ccall,cwrap -sALLOW_MEMORY_GROWTH=1
 *
 * API:
 *   int qc_solve(N,k,rows,cols,seed,budget,max_restarts)
 *       -> 1 = resuelto (SAT) ; 0 = agotó reinicios (probable duro/UNSAT)
 *   void qc_get_solution(int* out_cols)   // out_cols[r] = columna de la fila r (0..N-1)
 *   int  qc_last_attempts(void)
 *   long qc_last_backtracks(void)
 */
#include <stdint.h>
#include <string.h>

#ifdef __EMSCRIPTEN__
  #include <emscripten.h>
  #define EXPORT EMSCRIPTEN_KEEPALIVE
#elif defined(_WIN32)
  #define EXPORT __declspec(dllexport)
#else
  #define EXPORT
#endif

#define MAXN   4096
#define WORDS  ((MAXN + 63) / 64)

#if defined(_MSC_VER)
  #include <intrin.h>
  static __inline int pc64(uint64_t x){ return (int)__popcnt64(x); }
  static __inline int tz64(uint64_t x){ unsigned long i; _BitScanForward64(&i,x); return (int)i; }
#else
  static inline int pc64(uint64_t x){ return __builtin_popcountll(x); }
  static inline int tz64(uint64_t x){ return __builtin_ctzll(x); }
#endif

static int      g_N, g_W;
static uint64_t g_full[WORDS];
static uint64_t g_base[MAXN][WORDS];     /* cols permitidas por fila libre (bloqueadas solo por FIJAS) */
static uint64_t g_mask[MAXN][WORDS];     /* cols disponibles ACTUALES por fila libre */
static int      g_pc[MAXN];              /* popcount de g_mask[r] */
static int      g_isfree[MAXN];
static int      g_assigned[MAXN];        /* columna asignada por fila libre, -1 si ninguna */
static int      g_sol[MAXN];
static int      g_free[MAXN], g_nfree;

/* contadores de ocupación de las reinas LIBRES ya colocadas (las fijas van en g_base) */
static int      g_col[MAXN];
static int      g_d1[2*MAXN];            /* índice r-c + N  (diagonal '\') */
static int      g_d2[2*MAXN];            /* índice r+c      (diagonal '/') */

/* pila de backtracking */
static int      g_lv_row[MAXN];
static uint64_t g_lv_tried[MAXN][WORDS]; /* valores ya probados en la fila de ese nivel */

static uint64_t g_rng;
static int      g_budget_default   = 200;
static int      g_restarts_default = 40;
static int      g_last_attempts;
static long     g_last_backtracks;

static inline uint64_t xrand(void){
    uint64_t x=g_rng; x^=x<<13; x^=x>>7; x^=x<<17; g_rng=x; return x;
}

EXPORT void qc_set_limits(int budget, int max_restarts){
    if(budget>0)       g_budget_default   = budget;
    if(max_restarts>0) g_restarts_default = max_restarts;
}
EXPORT int  qc_last_attempts(void){ return g_last_attempts; }
EXPORT long qc_last_backtracks(void){ return g_last_backtracks; }

static int pick_random_bit(const uint64_t *m, int pcount){
    int j=(int)(xrand() % (uint64_t)pcount);
    for(int w=0; w<g_W; w++){
        uint64_t x=m[w]; int c=pc64(x);
        if(j<c){ while(j--) x&=x-1; return w*64 + tz64(x); }
        j-=c;
    }
    return -1;
}

/* coloca reina libre en (row,col): sube contadores y quita esas cols/diag de las
 * demás filas libres no asignadas. */
static void place(int row, int col){
    g_col[col]++; g_d1[row-col+g_N]++; g_d2[row+col]++;
    for(int i=0;i<g_nfree;i++){
        int rr=g_free[i];
        if(rr==row || g_assigned[rr]>=0) continue;
        int drow=rr-row;
        int cand[3]; int nc=0;
        cand[nc++]=col;
        { int c2=col+drow; if(c2>=0&&c2<g_N) cand[nc++]=c2; }
        { int c3=col-drow; if(c3>=0&&c3<g_N) cand[nc++]=c3; }
        for(int t=0;t<nc;t++){
            int cc=cand[t]; int w=cc>>6; uint64_t b=1ULL<<(cc&63);
            if(g_mask[rr][w]&b){ g_mask[rr][w]&=~b; g_pc[rr]--; }
        }
    }
}

/* deshace la colocación de (row,col): baja contadores y restaura cols/diag en las
 * demás filas libres no asignadas, solo si ya no están atacadas por otra reina libre
 * y están permitidas por g_base (fijas). */
static void unplace(int row, int col){
    g_col[col]--; g_d1[row-col+g_N]--; g_d2[row+col]--;
    for(int i=0;i<g_nfree;i++){
        int rr=g_free[i];
        if(rr==row || g_assigned[rr]>=0) continue;
        int drow=rr-row;
        int cand[3]; int nc=0;
        cand[nc++]=col;
        { int c2=col+drow; if(c2>=0&&c2<g_N) cand[nc++]=c2; }
        { int c3=col-drow; if(c3>=0&&c3<g_N) cand[nc++]=c3; }
        for(int t=0;t<nc;t++){
            int cc=cand[t]; int w=cc>>6; uint64_t b=1ULL<<(cc&63);
            if( (g_base[rr][w]&b) && !(g_mask[rr][w]&b)
                && g_col[cc]==0 && g_d1[rr-cc+g_N]==0 && g_d2[rr+cc]==0 ){
                g_mask[rr][w]|=b; g_pc[rr]++;
            }
        }
    }
}

static int attempt(int budget, long *bt_out){
    for(int i=0;i<g_nfree;i++){
        int r=g_free[i];
        memcpy(g_mask[r], g_base[r], sizeof(uint64_t)*g_W);
        int p=0; for(int w=0;w<g_W;w++) p+=pc64(g_mask[r][w]);
        g_pc[r]=p; g_assigned[r]=-1;
    }
    memset(g_col,0,sizeof(int)*g_N);
    memset(g_d1,0,sizeof(int)*(2*g_N));
    memset(g_d2,0,sizeof(int)*(2*g_N));
    long bt=0; int depth=0;
    for(;;){
        if(depth==g_nfree){ *bt_out=bt; return 1; }
        int best=-1, bestpc=0x7fffffff;
        for(int i=0;i<g_nfree;i++){
            int r=g_free[i];
            if(g_assigned[r]>=0) continue;
            if(g_pc[r]<bestpc){ bestpc=g_pc[r]; best=r; if(bestpc<=1) break; }
        }
        if(bestpc==0){
            if(bt>=budget){ *bt_out=bt; return 0; }
            int found=0;
            while(depth>0){
                depth--;
                int r=g_lv_row[depth];
                int c=g_assigned[r];
                unplace(r,c); g_assigned[r]=-1;
                uint64_t avail[WORDS]; int av=0;
                for(int w=0;w<g_W;w++){ avail[w]=g_mask[r][w] & ~g_lv_tried[r][w]; av+=pc64(avail[w]); }
                if(av>0){
                    bt++;
                    int nc=pick_random_bit(avail,av);
                    g_lv_tried[r][nc>>6]|=(1ULL<<(nc&63));
                    g_assigned[r]=nc; g_lv_row[depth]=r;
                    place(r,nc);
                    depth++; found=1; break;
                } else {
                    for(int w=0;w<g_W;w++) g_lv_tried[r][w]=0; /* liberar r para futuros niveles */
                }
            }
            if(!found){ *bt_out=bt; return -1; }
            continue;
        }
        int r=best;
        int c=pick_random_bit(g_mask[r], g_pc[r]);
        for(int w=0;w<g_W;w++) g_lv_tried[r][w]=0;
        g_lv_tried[r][c>>6]|=(1ULL<<(c&63));
        g_assigned[r]=c; g_lv_row[depth]=r;
        place(r,c);
        depth++;
    }
}

EXPORT int qc_solve(int N, int k, const int* rows, const int* cols,
                    uint32_t seed, int budget, int max_restarts){
    if(N>MAXN) return -2;
    g_N=N; g_W=(N+63)/64;
    /* expandir semilla de 32 a 64 bits (evita BigInt en JS/WASM) */
    g_rng = seed ? (0x9e3779b97f4a7c15ULL ^ ((uint64_t)seed * 0xff51afd7ed558ccdULL))
                 : 0x9e3779b97f4a7c15ULL;
    if(budget<=0) budget=g_budget_default;
    if(max_restarts<=0) max_restarts=g_restarts_default;

    for(int w=0;w<g_W;w++) g_full[w]=~0ULL;
    int rem=N&63; if(rem) g_full[g_W-1]=(1ULL<<rem)-1;

    for(int r=0;r<N;r++){ g_isfree[r]=1; g_sol[r]=-1; }
    for(int i=0;i<k;i++){ g_isfree[rows[i]]=0; g_sol[rows[i]]=cols[i]; }

    g_nfree=0;
    for(int r=0;r<N;r++){
        if(!g_isfree[r]) continue;
        g_free[g_nfree++]=r;
        for(int w=0;w<g_W;w++) g_base[r][w]=g_full[w];
        for(int i=0;i<k;i++){
            int fr=rows[i], fc=cols[i];
            { int cc=fc;            g_base[r][cc>>6]&=~(1ULL<<(cc&63)); }
            { int cc=fc+(r-fr); if(cc>=0&&cc<N) g_base[r][cc>>6]&=~(1ULL<<(cc&63)); }
            { int cc=fc-(r-fr); if(cc>=0&&cc<N) g_base[r][cc>>6]&=~(1ULL<<(cc&63)); }
        }
    }

    long bt_total=0, bt;
    for(int a=1;a<=max_restarts;a++){
        int res=attempt(budget,&bt);
        bt_total+=bt;
        if(res==1){
            for(int i=0;i<g_nfree;i++){ int r=g_free[i]; g_sol[r]=g_assigned[r]; }
            g_last_attempts=a; g_last_backtracks=bt_total; return 1;
        }
        if(res==-1){ g_last_attempts=a; g_last_backtracks=bt_total; return 0; }
        g_rng ^= (g_rng<<7) ^ ((uint64_t)a*0x100000001b3ULL);
    }
    g_last_attempts=max_restarts; g_last_backtracks=bt_total; return 0;
}

EXPORT void qc_get_solution(int* out_cols){
    for(int r=0;r<g_N;r++) out_cols[r]=g_sol[r];
}
