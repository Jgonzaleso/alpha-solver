import sys, ctypes, os, numpy as np
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
_INT_P = ctypes.POINTER(ctypes.c_int)
lib = ctypes.CDLL(r'C:\Users\PC\Desktop\REYNAS\alpha_v4.dll')
lib.alpha_build_v4.argtypes=[ctypes.c_int,ctypes.c_int,_INT_P,_INT_P]
lib.alpha_build_v4.restype=ctypes.c_int
lib.alpha_solve_v4.argtypes=[]; lib.alpha_solve_v4.restype=ctypes.c_int
lib.alpha_solution_v4.argtypes=[_INT_P,_INT_P]; lib.alpha_solution_v4.restype=ctypes.c_int

def check(N, q, label):
    k = len(q)
    qr = np.array([r for r,c in q], dtype=np.int32)
    qc = np.array([c for r,c in q], dtype=np.int32)
    lib.alpha_build_v4(N, k, qr.ctypes.data_as(_INT_P), qc.ctypes.data_as(_INT_P))
    alpha = lib.alpha_solve_v4()
    nr = N - k
    br = np.zeros(nr, dtype=np.int32)
    bc = np.zeros(nr, dtype=np.int32)
    n = lib.alpha_solution_v4(br.ctypes.data_as(_INT_P), bc.ctypes.data_as(_INT_P))
    verdict = "SAT" if alpha == nr else "UNSAT"
    valid = None
    if n == nr and nr > 0:
        sol = list(zip(br.tolist(), bc.tolist()))
        full = list(q) + sol
        rows = [r for r,c in full]; cols = [c for r,c in full]
        d1   = [r-c for r,c in full]; d2   = [r+c for r,c in full]
        valid = (len(set(rows))==N and len(set(cols))==N and
                 len(set(d1))==N   and len(set(d2))==N)
    sol_ok = (n == nr if verdict == "SAT" else n == 0)
    ok = (verdict == label and sol_ok and (valid is None or valid))
    print(f"N={N} k={k} {verdict} sol_n={n} valid={valid}  {'OK' if ok else 'ERROR'}  (expected {label})")

check(8,  [(0,1)],                                       "SAT")
check(8,  [(0,0),(1,2)],                                 "UNSAT")
check(12, [(0,3)],                                       "SAT")
check(20, [(0,5),(3,10),(6,15),(9,1),(12,18)],           "SAT")
