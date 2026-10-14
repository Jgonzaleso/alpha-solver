/*
 * alpha_general.c — Maximum IS en grafo de conflictos, version general
 *
 * Cada nodo = (variable, valor).  Arista (vi,a)-(vj,b) = vi=a y vj=b no coexisten.
 * Resultado: maximo IS = mayor asignacion parcial consistente.
 *
 * Optimizaciones:
 *   [O1]  ConfEntry {short vj, short b}: sin division en hot loop
 *   [O2]  g_nv_stride = g_n_vals: footprint de cache menor
 *   [O3]  Wipeout detection
 *   [O4]  greedy_lb_general(): lower bound inicial
 *   [O5]  Undo por palabra (word-level undo + dedup por epoch)
 *   [O6]  Early-break wipeout
 *   [O7]  Dom-size cache (g_dom_size[vi])
 *   [O8]  Singleton propagation en bt_sat()
 *   [O9]  CBJ: el UndoEntry guarda el depth; find_conf_depth() escanea hacia
 *         atras para saltar niveles irrelevantes.
 *   [O10] Phase Saving + Restarts (secuencia de Luby, unidad=64 nodos)
 *   [O11] MAC incremental: AC-3 sesgado — solo revisa vecinos de variables
 *         cuyos dominios cambiaron en la propagacion actual.
 *   [O12] Nogood Recording: al agotar todos los valores de mrv_vi se extrae
 *         el conjunto de conflicto (CBJ conf_vars), se guarda como clausula
 *         {(vi,path[vi])}, y se comprueba al inicio de cada nodo.  Las
 *         clausulas persisten entre reinicios, cortocircuitando subtrees
 *         identicos en intentos posteriores.
 *
 * Build (MSVC):  cl /O2 /LD /Fe:alpha_general.dll alpha_general.c
 * Build (GCC):   gcc -O3 -static -shared -o alpha_general.dll alpha_general.c
 */

#include <stdint.h>
#include <string.h>

#ifdef _WIN32
#  define EXPORT __declspec(dllexport)
#else
#  define EXPORT __attribute__((visibility("default")))
#endif

#ifdef _MSC_VER
#  include <intrin.h>
static __inline int pop64(uint64_t x){ return (int)__popcnt64(x); }
static __inline int ctz64(uint64_t x){ unsigned long i; _BitScanForward64(&i,x); return (int)i; }
#else
static inline int pop64(uint64_t x){ return __builtin_popcountll(x); }
static inline int ctz64(uint64_t x){ return __builtin_ctzll(x); }
#endif

/* ── Limites estaticos ───────────────────────────────────────────────────── */
#define MAX_VARS      256
#define MAX_VALS     1024
#define VALS_NW        16
#define VARS_NW         4
#define MAX_CONFS  12000000
#define MAX_UNDO   200000

/* ── Bitmask helpers: dominios de valores ────────────────────────────────── */
static int g_vw;
static __inline int  vp(const uint64_t *v){ int c=0,k; for(k=0;k<g_vw;k++) c+=pop64(v[k]); return c; }
static __inline int  vc(const uint64_t *v){ int k; for(k=0;k<g_vw;k++) if(v[k]) return k*64+ctz64(v[k]); return -1; }
static __inline void vq(uint64_t *v,int b){ v[b>>6]&=~(1ULL<<(b&63)); }

/* ── Bitmask helpers: variables activas ──────────────────────────────────── */
static int g_aw;
typedef struct { uint64_t w[VARS_NW]; } VM;
static __inline int  am(VM m){ int k; for(k=0;k<g_aw;k++) if(m.w[k]) return 1; return 0; }
static __inline int  ap(VM m){ int c=0,k; for(k=0;k<g_aw;k++) c+=pop64(m.w[k]); return c; }
static __inline int  az(VM m){ int k; for(k=0;k<g_aw;k++) if(m.w[k]) return k*64+ctz64(m.w[k]); return -1; }
static __inline VM   ac(VM m,int i){ m.w[i>>6]&=~(1ULL<<(i&63)); return m; }
static __inline VM   af(int n){ VM m; int i; memset(&m,0,sizeof(m)); for(i=0;i<n;i++) m.w[i>>6]|=1ULL<<(i&63); return m; }
static __inline int  at(VM m,int i){ return (int)((m.w[i>>6]>>(i&63))&1); }
static __inline VM   vm_or(VM a,VM b){ int k; for(k=0;k<VARS_NW;k++) a.w[k]|=b.w[k]; return a; }
static __inline VM   vm_and(VM a,VM b){ int k; for(k=0;k<VARS_NW;k++) a.w[k]&=b.w[k]; return a; }

/* ── Estado del problema ─────────────────────────────────────────────────── */
static int g_n_vars, g_n_vals, g_nv_stride;
static uint64_t g_avail[MAX_VARS][VALS_NW];
static int      g_dom_size[MAX_VARS];

typedef struct { short vj; short b; } ConfEntry;
static int       g_chead[MAX_VARS * MAX_VALS + 1];
static ConfEntry g_clist[MAX_CONFS];
static int       g_clist_used;

static VM g_neighbors[MAX_VARS];   /* [O11] vars con conflicto con vi */

/* ── Solver state ────────────────────────────────────────────────────────── */
static int      g_best;
static int      g_path[MAX_VARS];
static int      g_sol [MAX_VARS];
static int      g_sol_found;
static uint64_t g_nodes;

typedef struct { int vi; int wi; uint64_t old; int depth; } UndoEntry;
static UndoEntry g_undo[MAX_UNDO];
static int       g_undo_top;

static int g_epoch[MAX_VARS * VALS_NW];
static int g_cur_epoch;

static int g_sq[MAX_VARS];         /* [O8] cola de singletons */

/* [O9] CBJ */
static int g_depth;
static int g_jump_target;
static int g_dec_var[MAX_VARS];    /* variable decidida en nivel d */

/* [O10] Phase + Restarts */
static int      g_phase[MAX_VARS];
static uint64_t g_restart_limit;
static int      g_do_restart;

/* [O11] MAC — buffers estaticos */
#define MAC_Q_CAP  512
#define MAC_Q_MASK (MAC_Q_CAP - 1)
static int      g_mac_q[MAC_Q_CAP];
static char     g_mac_inq[MAX_VARS];
static uint64_t g_mac_forb[MAX_VARS][VALS_NW];
static char     g_mac_touched[MAX_VARS];
static int      g_mac_tlist[MAX_VARS];

/* [O12] Nogood recording */
#define MAX_NOGOODS  2000
#define MAX_NG_SIZE    24

typedef struct { short n; short var[MAX_NG_SIZE]; short val[MAX_NG_SIZE]; } Nogood;
static Nogood g_nogoods[MAX_NOGOODS];
static int    g_n_nogoods;
static VM     g_conf_vars_ret;   /* conjunto conflicto devuelto por ultimo bt_sat fallido */

/* ── [O4] Greedy lower bound ─────────────────────────────────────────────── */
static int greedy_lb_general(void) {
    uint64_t saved[MAX_VARS][VALS_NW];
    memcpy(saved, g_avail, (size_t)g_n_vars * VALS_NW * sizeof(uint64_t));
    VM active = af(g_n_vars);
    int cnt = 0, local_path[MAX_VARS], vi;
    for (vi = 0; vi < g_n_vars; vi++) local_path[vi] = -1;
    while (am(active)) {
        int mrv_vi = -1, mrv_cnt = g_n_vals + 1;
        VM tmp = active;
        while (am(tmp)) {
            int v = az(tmp); tmp = ac(tmp, v);
            int av = vp(g_avail[v]);
            if (av > 0 && av < mrv_cnt) { mrv_cnt = av; mrv_vi = v; }
        }
        if (mrv_vi == -1) break;
        active = ac(active, mrv_vi);
        int a = vc(g_avail[mrv_vi]);
        if (a < 0 || a >= g_n_vals) continue;
        local_path[mrv_vi] = a; cnt++;
        int ci, end = g_chead[mrv_vi * g_nv_stride + a + 1];
        for (ci = g_chead[mrv_vi * g_nv_stride + a]; ci < end; ci++)
            vq(g_avail[g_clist[ci].vj], g_clist[ci].b);
    }
    memcpy(g_avail, saved, (size_t)g_n_vars * VALS_NW * sizeof(uint64_t));
    for (vi = 0; vi < g_n_vars; vi++) g_dom_size[vi] = vp(g_avail[vi]);
    if (cnt == g_n_vars) { g_sol_found = 1; memcpy(g_sol, local_path, g_n_vars * sizeof(int)); }
    return cnt;
}

/* ── Backtracking IS (modo maximizacion, sin O8-O12) ─────────────────────── */
static void bt(VM active, int cnt) {
    g_nodes++;
    if (cnt + ap(active) <= g_best) return;
    if (!am(active)) {
        if (cnt > g_best) { g_best = cnt; memcpy(g_sol, g_path, g_n_vars * sizeof(int)); g_sol_found = 1; }
        return;
    }
    int mrv_vi = -1, mrv_cnt = g_n_vals + 1, factibles = 0;
    { VM tmp = active; while (am(tmp)) { int vi = az(tmp); tmp = ac(tmp, vi); int av = g_dom_size[vi];
      if (av > 0) { factibles++; if (av < mrv_cnt) { mrv_cnt = av; mrv_vi = vi; } } } }
    if (cnt + factibles <= g_best) return;
    if (mrv_vi == -1) { if (cnt > g_best) { g_best = cnt; memcpy(g_sol, g_path, g_n_vars * sizeof(int)); g_sol_found = 1; } return; }
    VM new_active = ac(active, mrv_vi);
    int k;
    for (k = 0; k < g_vw; k++) {
        uint64_t w = g_avail[mrv_vi][k];
        while (w) {
            int bi = ctz64(w); w &= w-1;
            int a = k*64+bi;
            if (a >= g_n_vals) goto done_bt;
            { int undo_start = g_undo_top, wipeout = 0; g_cur_epoch++;
              int ci, end = g_chead[mrv_vi*g_nv_stride+a+1];
              for (ci = g_chead[mrv_vi*g_nv_stride+a]; ci < end; ci++) {
                  int vj = g_clist[ci].vj, b = g_clist[ci].b, wi = b>>6;
                  if (!((g_avail[vj][wi]>>(b&63))&1)) continue;
                  int ei = vj*VALS_NW+wi;
                  if (g_epoch[ei]!=g_cur_epoch) { g_epoch[ei]=g_cur_epoch; g_undo[g_undo_top].vi=vj; g_undo[g_undo_top].wi=wi; g_undo[g_undo_top].old=g_avail[vj][wi]; g_undo[g_undo_top].depth=g_dom_size[vj]; g_undo_top++; }
                  g_avail[vj][wi]&=~(1ULL<<(b&63)); g_dom_size[vj]--;
                  if (g_dom_size[vj]==0 && at(new_active,vj)) { wipeout=1; break; } }
              g_path[mrv_vi]=a; if (!wipeout) bt(new_active,cnt+1); g_path[mrv_vi]=-1;
              while (g_undo_top>undo_start) { g_undo_top--; g_dom_size[g_undo[g_undo_top].vi]=g_undo[g_undo_top].depth; g_avail[g_undo[g_undo_top].vi][g_undo[g_undo_top].wi]=g_undo[g_undo_top].old; } }
        }
    }
    done_bt:;
    bt(new_active, cnt);
}

/* ── bt_fast: bt() para n_vars <= 64 usando uint64_t en lugar de VM ─────── */
static void bt_fast(uint64_t active, int cnt) {
    g_nodes++;
    if (cnt + pop64(active) <= g_best) return;
    if (!active) {
        if (cnt > g_best) { g_best = cnt; memcpy(g_sol, g_path, g_n_vars * sizeof(int)); g_sol_found = 1; }
        return;
    }
    int mrv_vi = -1, mrv_cnt = g_n_vals + 1, factibles = 0;
    { uint64_t tmp = active;
      while (tmp) { int vi = ctz64(tmp); tmp &= tmp-1;
          int av = g_dom_size[vi];
          if (av > 0) { factibles++; if (av < mrv_cnt) { mrv_cnt = av; mrv_vi = vi; } } } }
    if (cnt + factibles <= g_best) return;
    if (mrv_vi == -1) {
        if (cnt > g_best) { g_best = cnt; memcpy(g_sol, g_path, g_n_vars * sizeof(int)); g_sol_found = 1; }
        return;
    }
    uint64_t new_active = active & ~(1ULL << mrv_vi);
    int k;
    for (k = 0; k < g_vw; k++) {
        uint64_t w = g_avail[mrv_vi][k];
        while (w) {
            int bi = ctz64(w); w &= w-1;
            int a = k*64+bi;
            if (a >= g_n_vals) goto done_fast;
            { int undo_start = g_undo_top, wipeout = 0; g_cur_epoch++;
              int ci, end = g_chead[mrv_vi*g_nv_stride+a+1];
              for (ci = g_chead[mrv_vi*g_nv_stride+a]; ci < end; ci++) {
                  int vj = g_clist[ci].vj, b = g_clist[ci].b, wi = b>>6;
                  if (!((g_avail[vj][wi]>>(b&63))&1)) continue;
                  int ei = vj*VALS_NW+wi;
                  if (g_epoch[ei]!=g_cur_epoch) { g_epoch[ei]=g_cur_epoch; g_undo[g_undo_top].vi=vj; g_undo[g_undo_top].wi=wi; g_undo[g_undo_top].old=g_avail[vj][wi]; g_undo[g_undo_top].depth=g_dom_size[vj]; g_undo_top++; }
                  g_avail[vj][wi]&=~(1ULL<<(b&63)); g_dom_size[vj]--;
                  if (g_dom_size[vj]==0 && ((new_active>>vj)&1)) { wipeout=1; break; } }
              g_path[mrv_vi]=a; if (!wipeout) bt_fast(new_active, cnt+1); g_path[mrv_vi]=-1;
              while (g_undo_top>undo_start) { g_undo_top--; g_dom_size[g_undo[g_undo_top].vi]=g_undo[g_undo_top].depth; g_avail[g_undo[g_undo_top].vi][g_undo[g_undo_top].wi]=g_undo[g_undo_top].old; } }
        }
    }
    done_fast:;
    bt_fast(new_active, cnt);
}

/* ── [O9] CBJ helper ─────────────────────────────────────────────────────── */
static int find_conf_depth(int vj, int undo_start) {
    int ui;
    for (ui = undo_start-1; ui >= 0; ui--)
        if (g_undo[ui].vi == vj) return g_undo[ui].depth;
    return -1;
}

/* Actualiza conf_vars y local_max_conf cuando dom(vj) llega a 0 */
static __inline void cbj_wipeout(int vj, int undo_start,
                                  int *lmc, VM *conf_vars) {
    int cd = find_conf_depth(vj, undo_start);
    if (cd > *lmc) *lmc = cd;
    if (cd >= 0 && cd < MAX_VARS) {
        int rv = g_dec_var[cd];
        if (rv >= 0 && rv < MAX_VARS)
            conf_vars->w[rv>>6] |= 1ULL << (rv&63);
    }
}

/* ── [O12] Nogood helpers ────────────────────────────────────────────────── */
static int check_nogoods(void) {
    int i;
    for (i = 0; i < g_n_nogoods; i++) {
        const Nogood *ng = &g_nogoods[i];
        int all = 1, j;
        for (j = 0; j < ng->n && all; j++)
            if (g_path[(int)ng->var[j]] != (int)ng->val[j]) all = 0;
        if (all) return 1;
    }
    return 0;
}

static void record_nogood(VM conf_vars) {
    if (!am(conf_vars) || g_n_nogoods >= MAX_NOGOODS) return;
    Nogood ng; ng.n = 0;
    VM tmp = conf_vars;
    while (am(tmp) && ng.n < MAX_NG_SIZE) {
        int v = az(tmp); tmp = ac(tmp, v);
        if (g_path[v] >= 0) {
            ng.var[ng.n] = (short)v;
            ng.val[ng.n] = (short)g_path[v];
            ng.n++;
        }
    }
    if (ng.n >= 2) g_nogoods[g_n_nogoods++] = ng;
}

/* ── [O11] MAC incremental ───────────────────────────────────────────────── */
static VM build_mac_seed(VM s_active, int undo_start) {
    VM seed; int kk; memset(&seed, 0, sizeof(VM));
    int ui;
    for (ui = undo_start; ui < g_undo_top; ui++) {
        int vj = g_undo[ui].vi;
        for (kk = 0; kk < g_aw; kk++)
            seed.w[kk] |= g_neighbors[vj].w[kk] & s_active.w[kk];
    }
    return seed;
}

static int run_mac(VM active, int *sq_tail_ptr, VM seed) {
    int q_h = 0, q_t = 0;
    memset(g_mac_inq, 0, (size_t)g_n_vars);
    { VM tmp = seed;
      while (am(tmp)) {
          int v = az(tmp); tmp = ac(tmp, v);
          if (!at(active, v)) continue;
          g_mac_q[q_t & MAC_Q_MASK] = v; q_t++; g_mac_inq[v] = 1; } }
    int wipeout = 0;
    while (q_h < q_t && !wipeout) {
        int vj = g_mac_q[q_h & MAC_Q_MASK]; q_h++;
        g_mac_inq[vj] = 0;
        if (!at(active, vj) || g_dom_size[vj] == 0) continue;
        int kw;
        for (kw = 0; kw < g_vw && !wipeout; kw++) {
            uint64_t bword = g_avail[vj][kw];
            while (bword && !wipeout) {
                int bi = ctz64(bword); bword &= bword-1;
                int b = kw*64+bi;
                if (b >= g_n_vals) break;
                int n_t = 0;
                { int ci, end = g_chead[vj*g_nv_stride+b+1];
                  for (ci = g_chead[vj*g_nv_stride+b]; ci < end; ci++) {
                      int vk = (int)g_clist[ci].vj, c = (int)g_clist[ci].b;
                      if (!at(active, vk)) continue;
                      if (!g_mac_touched[vk]) { memset(g_mac_forb[vk],0,(size_t)g_vw*sizeof(uint64_t)); g_mac_tlist[n_t++]=vk; g_mac_touched[vk]=1; }
                      g_mac_forb[vk][c>>6] |= 1ULL<<(c&63); } }
                int no_sup = 0;
                { int ti; for (ti = 0; ti < n_t && !no_sup; ti++) {
                      int vk = g_mac_tlist[ti]; int kk, sup = 0;
                      for (kk = 0; kk < g_vw; kk++) if (g_avail[vk][kk] & ~g_mac_forb[vk][kk]) { sup=1; break; }
                      if (!sup) no_sup = 1; }
                  for (int ti2 = 0; ti2 < n_t; ti2++) g_mac_touched[g_mac_tlist[ti2]] = 0; }
                if (!no_sup) continue;
                { int wi = b>>6, ei = vj*VALS_NW+wi;
                  if (g_epoch[ei]!=g_cur_epoch) { g_epoch[ei]=g_cur_epoch; g_undo[g_undo_top].vi=vj; g_undo[g_undo_top].wi=wi; g_undo[g_undo_top].old=g_avail[vj][wi]; g_undo[g_undo_top].depth=g_depth; g_undo_top++; }
                  g_avail[vj][wi]&=~(1ULL<<(b&63)); g_dom_size[vj]--; }
                if (g_dom_size[vj]==0) { wipeout=1; break; }
                { VM nvm = g_neighbors[vj];
                  while (am(nvm)) { int nv=az(nvm); nvm=ac(nvm,nv);
                      if (at(active,nv) && !g_mac_inq[nv]) { g_mac_q[q_t&MAC_Q_MASK]=nv; q_t++; g_mac_inq[nv]=1; } } }
                if (g_dom_size[vj]==1) g_sq[(*sq_tail_ptr)++] = vj;
            }
        }
    }
    return wipeout;
}

/* ── Macro: propaga (src_vi, src_a) sobre 'act', actualiza undo/dom/O8/CBJ ──
 * Escribe en: wipeout, lmc, cv (conf_vars), sq_tail.
 * undo_start debe estar en scope.
 */
#define PROPAGATE_FC(src_vi, src_a, act)                                       \
do {                                                                            \
    int _ci, _end = g_chead[(src_vi)*g_nv_stride+(src_a)+1];                  \
    for (_ci = g_chead[(src_vi)*g_nv_stride+(src_a)]; _ci < _end; _ci++) {   \
        int _vj=(int)g_clist[_ci].vj, _b=(int)g_clist[_ci].b, _wi=_b>>6;    \
        if (!((g_avail[_vj][_wi]>>(_b&63))&1)) continue;                      \
        int _ei = _vj*VALS_NW+_wi;                                             \
        if (g_epoch[_ei]!=g_cur_epoch) { g_epoch[_ei]=g_cur_epoch;            \
            g_undo[g_undo_top].vi=_vj; g_undo[g_undo_top].wi=_wi;             \
            g_undo[g_undo_top].old=g_avail[_vj][_wi];                         \
            g_undo[g_undo_top].depth=my_depth; g_undo_top++; }                \
        g_avail[_vj][_wi]&=~(1ULL<<(_b&63)); g_dom_size[_vj]--;              \
        if (at((act),_vj)) {                                                   \
            if (g_dom_size[_vj]==0) {                                          \
                cbj_wipeout(_vj,undo_start,&lmc,&cv);                         \
                wipeout=1; break; }                                            \
            if (g_dom_size[_vj]==1) g_sq[sq_tail++]=_vj; } }                 \
} while(0)

/* Macro: drena la cola O8 mientras !wipeout */
#define DRAIN_O8(s_act)                                                        \
do {                                                                            \
    while (sq_head < sq_tail && !wipeout) {                                    \
        int _sv = g_sq[sq_head++];                                             \
        if (!at((s_act),_sv)) continue;                                        \
        int _sb = vc(g_avail[_sv]);                                            \
        if (_sb < 0) { wipeout=1; break; }                                     \
        s_act = ac((s_act),_sv);                                               \
        g_path[_sv]=_sb; forced[n_forced++]=_sv;                               \
        int _ci2, _end2 = g_chead[_sv*g_nv_stride+_sb+1];                    \
        for (_ci2 = g_chead[_sv*g_nv_stride+_sb]; _ci2 < _end2; _ci2++) {   \
            int _vk=(int)g_clist[_ci2].vj,_bk=(int)g_clist[_ci2].b,_wk=_bk>>6; \
            if (!((g_avail[_vk][_wk]>>(_bk&63))&1)) continue;                 \
            int _ek=_vk*VALS_NW+_wk;                                           \
            if (g_epoch[_ek]!=g_cur_epoch) { g_epoch[_ek]=g_cur_epoch;        \
                g_undo[g_undo_top].vi=_vk; g_undo[g_undo_top].wi=_wk;         \
                g_undo[g_undo_top].old=g_avail[_vk][_wk];                     \
                g_undo[g_undo_top].depth=my_depth; g_undo_top++; }            \
            g_avail[_vk][_wk]&=~(1ULL<<(_bk&63)); g_dom_size[_vk]--;        \
            if (at((s_act),_vk)) {                                             \
                if (g_dom_size[_vk]==0) {                                      \
                    cbj_wipeout(_vk,undo_start,&lmc,&cv);                     \
                    wipeout=1; break; }                                        \
                if (g_dom_size[_vk]==1) g_sq[sq_tail++]=_vk; } }             \
    }                                                                          \
} while(0)

/* ── bt_sat: SAT-mode BT + O8-O12 ──────────────────────────────────────────
 * Retorna 1 si SAT, 0 si UNSAT/reinicio/salto.
 * Al retornar 0: g_do_restart, g_jump_target, g_conf_vars_ret pueden estar activos.
 */
static int bt_sat(VM active, int cnt, int n_target) {
    g_nodes++;

    /* [O12] Comprobar nogoods antes de cualquier trabajo */
    if (check_nogoods()) {
        memset(&g_conf_vars_ret, 0, sizeof(VM));
        return 0;
    }

    /* [O10] Reinicio antes de incrementar depth */
    if (g_restart_limit > 0 && g_nodes >= g_restart_limit) {
        g_do_restart = 1;
        return 0;
    }

    int my_depth = g_depth++;
    int lmc = (my_depth > 0) ? my_depth-1 : 0;   /* [O9] local_max_conf */
    VM  cv;  memset(&cv, 0, sizeof(VM));           /* [O12] conf_vars local */

    /* Registrar variable de decision (se actualiza tras MRV) */
    g_dec_var[my_depth] = -1;

    if (!am(active)) {
        if (cnt == n_target) {
            g_sol_found = 1;
            memcpy(g_sol, g_path, g_n_vars * sizeof(int));
            return 1;
        }
        goto end_fail;
    }

    /* MRV */
    {
        int mrv_vi = -1, mrv_cnt = g_n_vals+1;
        { VM tmp = active; while (am(tmp)) {
              int vi = az(tmp); tmp = ac(tmp, vi);
              int av = g_dom_size[vi];
              if (av == 0) goto end_fail;
              if (av < mrv_cnt) { mrv_cnt=av; mrv_vi=vi; } } }
        if (mrv_vi == -1) goto end_fail;

        g_dec_var[my_depth] = mrv_vi;   /* [O9] */
        VM new_active = ac(active, mrv_vi);

        /* ── Iteracion sobre valores de mrv_vi ─────────────────────────── */
        /* Ronda 0 (solo si phase_valid): prueba phase_val primero.
         * Ronda 1: prueba todos los demas valores (o todos si !phase_valid). */
        int phase_val  = g_phase[mrv_vi];
        int phase_valid = (phase_val >= 0 && phase_val < g_n_vals &&
                           ((g_avail[mrv_vi][phase_val>>6] >> (phase_val&63)) & 1));

        int round, a;
        for (round = (phase_valid ? 0 : 1); round < 2; round++) {
            int k;
            for (k = 0; k < g_vw; k++) {
                uint64_t w = g_avail[mrv_vi][k];
                while (w) {
                    int bi = ctz64(w); w &= w-1;
                    a = k*64+bi;
                    if (a >= g_n_vals) goto done_vals;

                    /* Filtro de ronda */
                    if (round == 0 && a != phase_val) continue;
                    if (round == 1 && phase_valid && a == phase_val) continue;

                    /* ── Intento de valor a ─────────────────────────── */
                    {
                        int undo_start = g_undo_top;
                        int wipeout = 0;
                        int sq_head = 0, sq_tail = 0;
                        g_cur_epoch++;

                        /* Paso 1: forward checking */
                        PROPAGATE_FC(mrv_vi, a, new_active);

                        /* Paso 2: O8 singleton chain */
                        VM s_active = new_active;
                        int forced[MAX_VARS], n_forced = 0;
                        if (!wipeout) DRAIN_O8(s_active);

                        /* Paso 2b: O11 MAC incremental */
                        if (!wipeout) {
                            wipeout = run_mac(s_active, &sq_tail,
                                              build_mac_seed(s_active, undo_start));
                            if (!wipeout) DRAIN_O8(s_active);
                        }

                        /* [O10] Registrar fase */
                        g_phase[mrv_vi] = a;

                        /* Paso 3: recursar */
                        g_path[mrv_vi] = a;
                        int found = 0;
                        if (!wipeout)
                            found = bt_sat(s_active, cnt+1+n_forced, n_target);
                        g_path[mrv_vi] = -1;
                        { int _i; for (_i = 0; _i < n_forced; _i++) g_path[forced[_i]] = -1; }

                        /* Undo */
                        while (g_undo_top > undo_start) {
                            g_undo_top--;
                            int vi2=g_undo[g_undo_top].vi, wi2=g_undo[g_undo_top].wi;
                            uint64_t o=g_undo[g_undo_top].old;
                            g_dom_size[vi2]+=pop64(o)-pop64(g_avail[vi2][wi2]);
                            g_avail[vi2][wi2]=o;
                        }

                        if (found) { g_depth--; return 1; }
                        if (g_do_restart) goto end_fail;

                        /* [O12] Merge conf_vars del hijo */
                        { int kk; for (kk=0; kk<VARS_NW; kk++) cv.w[kk]|=g_conf_vars_ret.w[kk]; }

                        /* [O9] CBJ */
                        if (g_jump_target >= 0) {
                            if (g_jump_target > lmc) lmc = g_jump_target;
                            { int kk; for (kk=0; kk<VARS_NW; kk++) cv.w[kk]|=g_conf_vars_ret.w[kk]; }
                            if (g_jump_target < my_depth) {
                                g_jump_target = lmc;
                                goto end_fail;
                            }
                            g_jump_target = -1;
                        }
                    }
                }
            }
        }
        done_vals:;
    }

end_fail:
    /* [O12] Registrar nogood */
    record_nogood(cv);
    g_conf_vars_ret = cv;

    /* [O9] CBJ: activar salto si util */
    if (!g_do_restart && g_jump_target < 0 && lmc < my_depth-1 && my_depth > 0)
        g_jump_target = lmc;

    g_depth--;
    return 0;
}

/* ── API exportada ───────────────────────────────────────────────────────── */

EXPORT int alpha_build_general(int n_vars, int n_vals,
                                const int *domains,
                                const int *confs, int n_confs) {
    if (n_vars > MAX_VARS || n_vals > MAX_VALS) return -1;
    if (n_confs * 2 > MAX_CONFS)               return -2;

    g_n_vars    = n_vars;
    g_n_vals    = n_vals;
    g_nv_stride = n_vals;
    g_vw = (n_vals+63)/64;
    g_aw = (n_vars+63)/64;

    int vi, a;
    for (vi = 0; vi < n_vars; vi++) {
        memset(g_avail[vi], 0, VALS_NW*sizeof(uint64_t));
        for (a = 0; a < n_vals; a++)
            if (domains[vi*n_vals+a]) g_avail[vi][a>>6] |= 1ULL<<(a&63);
        g_dom_size[vi] = vp(g_avail[vi]);
    }

    for (vi = 0; vi < n_vars; vi++) memset(&g_neighbors[vi], 0, sizeof(VM));

    int total = n_vars*n_vals;
    memset(g_chead, 0, (total+1)*sizeof(int));
    int i;
    for (i = 0; i < n_confs; i++) {
        int vi2=confs[4*i+0], a2=confs[4*i+1];
        int vj =confs[4*i+2], b =confs[4*i+3];
        g_chead[vi2*g_nv_stride+a2+1]++;
        g_chead[vj *g_nv_stride+b +1]++;
        g_neighbors[vi2].w[vj >>6] |= 1ULL<<(vj &63);
        g_neighbors[vj ].w[vi2>>6] |= 1ULL<<(vi2&63);
    }
    for (i = 1; i <= total; i++) g_chead[i] += g_chead[i-1];
    g_clist_used = g_chead[total];

    static int pos[MAX_VARS*MAX_VALS];
    memcpy(pos, g_chead, total*sizeof(int));
    for (i = 0; i < n_confs; i++) {
        int vi2=confs[4*i+0], a2=confs[4*i+1];
        int vj =confs[4*i+2], b =confs[4*i+3];
        int p1=pos[vi2*g_nv_stride+a2]++; g_clist[p1].vj=(short)vj;  g_clist[p1].b=(short)b;
        int p2=pos[vj *g_nv_stride+b ]++; g_clist[p2].vj=(short)vi2; g_clist[p2].b=(short)a2;
    }

    memset(g_mac_touched, 0, (size_t)n_vars);

    /* Sort each (vi,a) conflict group by vj so bt_fast can group by variable */
    { int gi;
      for (gi = 0; gi < n_vars * n_vals; gi++) {
          int from = g_chead[gi], to = g_chead[gi+1], j2;
          for (j2 = from+1; j2 < to; j2++) {
              ConfEntry key = g_clist[j2]; int j3 = j2-1;
              while (j3 >= from && (g_clist[j3].vj > key.vj ||
                     (g_clist[j3].vj == key.vj && (int)g_clist[j3].b > (int)key.b)))
                  { g_clist[j3+1] = g_clist[j3]; j3--; }
              g_clist[j3+1] = key;
          }
      }
    }
    return 0;
}

EXPORT int alpha_solve_general(void) {
    g_nodes=0; g_sol_found=0; g_undo_top=0; g_cur_epoch=0;
    memset(g_epoch,0,(size_t)g_n_vars*VALS_NW*sizeof(int));
    g_best=0;
    int vi; for (vi=0;vi<g_n_vars;vi++){g_path[vi]=-1;g_sol[vi]=-1;}
    g_best = greedy_lb_general();
    if (!g_sol_found) {
        if (g_n_vars <= 64)
            bt_fast((g_n_vars < 64) ? ((uint64_t)1 << g_n_vars)-1 : ~(uint64_t)0, 0);
        else
            bt(af(g_n_vars), 0);
    }
    return g_best;
}

static void luby_step(int *u, int *v) {
    if ((*u & -*u)==*v) { (*u)++; *v=1; } else *v<<=1;
}

EXPORT int alpha_solve_sat(int n_target) {
    g_sol_found   = 0;
    g_depth       = 0;
    g_jump_target = -1;
    g_do_restart  = 0;
    memset(&g_conf_vars_ret, 0, sizeof(VM));
    memset(g_mac_touched, 0, (size_t)g_n_vars);

    /* [O12] Nogoods persisten entre reinicios — NO limpiar g_nogoods aqui */
    /* Solo resetear en alpha_build_general o explicitamente */
    g_n_nogoods = 0;   /* limpiar al inicio de cada problema nuevo */

    int vi;
    for (vi = 0; vi < g_n_vars; vi++) g_phase[vi] = -1;

    /* greedy rapido */
    { g_nodes=0; g_undo_top=0; g_cur_epoch=0;
      memset(g_epoch,0,(size_t)g_n_vars*VALS_NW*sizeof(int));
      for (vi=0;vi<g_n_vars;vi++){g_path[vi]=-1;g_sol[vi]=-1;}
      int lb = greedy_lb_general();
      if (lb == n_target) return 1; }

    /* Bucle de reinicios Luby */
    int luby_u=1, luby_v=1;
    const uint64_t luby_unit = 64;
    const int max_restarts = 2048;
    int restart_count = 0;

    for (;;) {
        g_nodes=0; g_undo_top=0; g_cur_epoch=0; g_depth=0;
        g_jump_target=-1; g_do_restart=0;
        memset(g_epoch,0,(size_t)g_n_vars*VALS_NW*sizeof(int));
        for (vi=0;vi<g_n_vars;vi++){g_path[vi]=-1;g_sol[vi]=-1;}
        for (vi=0;vi<g_n_vars;vi++) g_dom_size[vi]=vp(g_avail[vi]);
        /* [O12] Nogoods se MANTIENEN entre reinicios */

        g_restart_limit = (uint64_t)luby_v * luby_unit;

        int found = bt_sat(af(g_n_vars), 0, n_target);
        if (found) return 1;
        if (!g_do_restart) return 0;   /* UNSAT definitivo */

        restart_count++;
        if (restart_count >= max_restarts) return 0;
        luby_step(&luby_u, &luby_v);
    }
}

EXPORT int alpha_solution_general(int *out_vars, int *out_vals) {
    if (!g_sol_found) return 0;
    int cnt=0, vi;
    for (vi=0;vi<g_n_vars;vi++) if (g_sol[vi]>=0) { out_vars[cnt]=vi; out_vals[cnt]=g_sol[vi]; cnt++; }
    return cnt;
}

EXPORT uint64_t alpha_nodes_general(void) { return g_nodes; }
EXPORT int      alpha_n_vars(void)        { return g_n_vars; }
EXPORT int      alpha_n_vals(void)        { return g_n_vals; }
