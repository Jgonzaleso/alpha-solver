"""
verify_one_case.py — Verificación forense de UN caso específico.
Caso capturado: N=30, queens=[(5,1),(28,0),(8,2),(23,7),(2,19)], C dice UNSAT.
k=5 << K_min=8, así que DEBE ser SAT. Determinar: ¿bug o cap interno?
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import ctypes, os, time

REYNAS = r"C:\Users\PC\Desktop\REYNAS"
DLL_PATH = os.path.join(REYNAS, "VIRAL_LAUNCH", "01_solver", "alpha_general.dll")

_I  = ctypes.c_int
_IP = ctypes.POINTER(ctypes.c_int)
lib = ctypes.CDLL(DLL_PATH)
lib.alpha_build_general.argtypes = [_I, _I, _IP, _IP, _I]; lib.alpha_build_general.restype = _I
lib.alpha_solve_sat.argtypes     = [_I];                   lib.alpha_solve_sat.restype     = _I
lib.alpha_nodes_general.argtypes = [];                     lib.alpha_nodes_general.restype = ctypes.c_uint64
# ¿Existe alpha_solve_general (modo IS máximo)?
try:
    lib.alpha_solve_general.argtypes = []; lib.alpha_solve_general.restype = _I
    HAS_IS = True
except Exception:
    HAS_IS = False

def build_queens_graph(N, placed_queens):
    pr  = {r for r,c in placed_queens}; pc  = {c for r,c in placed_queens}
    pd1 = {r-c for r,c in placed_queens}; pd2 = {r+c for r,c in placed_queens}
    free_rows = [r for r in range(N) if r not in pr]
    n_vars, n_vals = len(free_rows), N
    domains = [0]*(n_vars*n_vals)
    for vi, r in enumerate(free_rows):
        for a in range(N):
            if a not in pc and (r-a) not in pd1 and (r+a) not in pd2:
                domains[vi*n_vals+a] = 1
    confs = []
    for vi in range(n_vars):
        ri = free_rows[vi]
        for vj in range(vi+1, n_vars):
            rj = free_rows[vj]; dr = abs(ri-rj)
            for a in range(N):
                if not domains[vi*n_vals+a]: continue
                for b in [a, a-dr, a+dr]:
                    if 0 <= b < N and domains[vj*n_vals+b]:
                        confs.append((vi, a, vj, b))
    return n_vars, n_vals, domains, confs, free_rows

def python_bt_direct(N, queens, timeout_ms=60000):
    placed_rows = {r for r,c in queens}
    used_cols = {c for r,c in queens}; used_d1 = {r-c for r,c in queens}; used_d2 = {r+c for r,c in queens}
    free_rows = [r for r in range(N) if r not in placed_rows]
    calls=[0]; t0=time.perf_counter()
    def bt(idx, cc, cd1, cd2):
        calls[0]+=1
        if (time.perf_counter()-t0)*1000>timeout_ms: raise TimeoutError
        if idx==len(free_rows): return True
        r=free_rows[idx]
        for c in range(N):
            if c in cc or (r-c) in cd1 or (r+c) in cd2: continue
            cc.add(c); cd1.add(r-c); cd2.add(r+c)
            if bt(idx+1,cc,cd1,cd2): return True
            cc.discard(c); cd1.discard(r-c); cd2.discard(r+c)
        return False
    try:
        res=bt(0,set(used_cols),set(used_d1),set(used_d2))
        return res, calls[0], (time.perf_counter()-t0)*1000, False
    except TimeoutError:
        return None, calls[0], (time.perf_counter()-t0)*1000, True

def mrv_bt_direct(N, queens, timeout_ms=60000):
    """BT con MRV: elige la fila libre con MENOS columnas disponibles. Rapidísimo."""
    placed_rows={r for r,c in queens}
    cols={c for r,c in queens}; d1={r-c for r,c in queens}; d2={r+c for r,c in queens}
    free=[r for r in range(N) if r not in placed_rows]
    calls=[0]; t0=time.perf_counter()
    def avail(r,cc,cd1,cd2): return [c for c in range(N) if c not in cc and (r-c) not in cd1 and (r+c) not in cd2]
    def bt(remaining, cc, cd1, cd2):
        calls[0]+=1
        if (time.perf_counter()-t0)*1000>timeout_ms: raise TimeoutError
        if not remaining: return True
        # MRV: fila con menos opciones
        best=None; best_av=None
        for r in remaining:
            av=avail(r,cc,cd1,cd2)
            if best_av is None or len(av)<len(best_av):
                best=r; best_av=av
                if len(av)==0: break
        if not best_av: return False
        rest=[r for r in remaining if r!=best]
        for c in best_av:
            cc.add(c); cd1.add(best-c); cd2.add(best+c)
            if bt(rest,cc,cd1,cd2): return True
            cc.discard(c); cd1.discard(best-c); cd2.discard(best+c)
        return False
    try:
        res=bt(free,set(cols),set(d1),set(d2))
        return res, calls[0], (time.perf_counter()-t0)*1000, False
    except TimeoutError:
        return None, calls[0], (time.perf_counter()-t0)*1000, True

def solve_c_sat(N, queens):
    n_vars,n_vals,domains,confs,free_rows=build_queens_graph(N,queens)
    dom_arr=(ctypes.c_int*len(domains))(*domains)
    conf_arr=(ctypes.c_int*(len(confs)*4))()
    for i,(vi,a,vj,b) in enumerate(confs):
        conf_arr[4*i]=vi;conf_arr[4*i+1]=a;conf_arr[4*i+2]=vj;conf_arr[4*i+3]=b
    lib.alpha_build_general(n_vars,n_vals,dom_arr,conf_arr,len(confs))
    t0=time.perf_counter()
    sat=bool(lib.alpha_solve_sat(n_vars))
    ms=(time.perf_counter()-t0)*1000
    return sat, lib.alpha_nodes_general(), ms, n_vars, len(confs)

def solve_c_is(N, queens):
    """Modo IS máximo: alpha_solve_general() devuelve el tamaño del IS máximo."""
    if not HAS_IS: return None
    n_vars,n_vals,domains,confs,free_rows=build_queens_graph(N,queens)
    dom_arr=(ctypes.c_int*len(domains))(*domains)
    conf_arr=(ctypes.c_int*(len(confs)*4))()
    for i,(vi,a,vj,b) in enumerate(confs):
        conf_arr[4*i]=vi;conf_arr[4*i+1]=a;conf_arr[4*i+2]=vj;conf_arr[4*i+3]=b
    lib.alpha_build_general(n_vars,n_vals,dom_arr,conf_arr,len(confs))
    t0=time.perf_counter()
    alpha=lib.alpha_solve_general()
    ms=(time.perf_counter()-t0)*1000
    return alpha, lib.alpha_nodes_general(), ms, n_vars

CASES = [
    (30, [(5,1),(28,0),(8,2),(23,7),(2,19)]),
]

for N, queens in CASES:
    print("="*80)
    print(f"CASO: N={N} queens={queens}  (k={len(queens)})")
    print("="*80)
    n_vars,n_vals,domains,confs,free_rows=build_queens_graph(N,queens)
    print(f"IS encoding: n_vars(filas libres)={n_vars}, n_vals={n_vals}, confs={len(confs)}")
    doms=[sum(domains[vi*n_vals+a] for a in range(n_vals)) for vi in range(n_vars)]
    print(f"Dominios: min={min(doms)} max={max(doms)} (vacíos={doms.count(0)})")

    print("\n--- C SAT (alpha_solve_sat) ---")
    sat,nodes,ms,nv,nc=solve_c_sat(N,queens)
    print(f"  resultado: {'SAT' if sat else 'UNSAT'}  nodes={nodes}  ms={ms:.1f}")

    if HAS_IS:
        print("\n--- C IS max (alpha_solve_general) ---")
        alpha,nodes_is,ms_is,nv2=solve_c_is(N,queens)
        print(f"  alpha(IS max)={alpha}  (necesita={nv2})  {'SAT' if alpha>=nv2 else 'UNSAT'}  nodes={nodes_is}  ms={ms_is:.1f}")

    print("\n--- Python BT con MRV (independiente, timeout 60s) ---")
    r,calls,msp,to=mrv_bt_direct(N,queens,timeout_ms=60000)
    print(f"  resultado: {'TIMEOUT' if to else ('SAT' if r else 'UNSAT')}  calls={calls}  ms={msp:.1f}")

    print("\n>>> VEREDICTO:")
    if to:
        print("    Python MRV timeout — caso genuinamente difícil")
    elif r and not sat:
        print("    ❌❌❌ BUG CONFIRMADO: C dice UNSAT pero Python encuentra SAT")
        print("    El solver C tiene un FALSE NEGATIVE. Crítico para el demo.")
    elif r and sat:
        print("    OK: ambos SAT (el UNSAT del audit fue por otra causa / semilla distinta)")
    elif not r and not sat:
        print("    Ambos UNSAT → K_min sobreestimado (hallazgo)")
