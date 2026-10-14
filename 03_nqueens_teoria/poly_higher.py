"""
Búsqueda de polinomio mínimo de grado >= 3 para theta_max_UNSAT k=2,3 (N=8).

Valores confirmados de sesiones anteriores:
  k=3: theta = 4.548315044   (SCS eps=1e-10, convergencia ~3e-8)
  k=2: theta = 5.684817042   (SCS eps=1e-10, convergencia ~3e-8)

Las cuadráticas están DESCARTADAS (diff 4.6e-5 y 1.5e-5 >> precisión 3e-8).

Este script busca grado 3 y 4 con la técnica de "fijar coef libres, redondear último".
Para grado d con coefs a_0,...,a_{d-1}:
  a_d = round(-(theta^d + a_0*theta^{d-1} + ... + a_{d-1}*theta))

Límites del método con precisión 3e-8:
  Grado 3, |coefs| <= 30:  |p'(theta)| <= 380, drift = 380*3e-8 ≈ 1.1e-5
    Umbral para identificación confiable: |val| < 5e-6
    Tasa false alarms por candidato: 5e-6 → con 60^2 = 3600 cands: 0.018
  Grado 4, |coefs| <= 15:  |p'(theta)| <= 2000, drift = 2000*3e-8 ≈ 6e-5
    Umbral: |val| < 3e-5 → tasa 3e-5, con 30^3 = 27000 cands: 0.81 false alarms

Notas:
  - Para grado 3 con |coef| > 30: demasiados false alarms sin mayor precisión.
  - Para grado >= 4: necesitamos al menos 12+ dígitos significativos.
  - Solución alternativa: usar theta_complement = n/theta como constraint adicional.
"""
import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import math
import numpy as np

# ─── Valores de theta con múltiples precisiones ──────────────────────────────
# De algebraic_fast.py (eps=1e-10, max_iters=500000)
THETA = {
    3: 4.548315044,    # eps=1e-10
    2: 5.684817042,
}

# Datos del grafo residual extremal (de verify_k23_extremos.py)
GRAPH = {
    3: {'n': 13, 'e': 33, 'degrees': [3,4,4,5,5,5,5,5,6,6,6,6,6], 'alpha': 4},
    2: {'n': 20, 'e': 73, 'degrees': [5,5,5,5,5,7,7,7,7,7,7,8,8,8,8,8,8,8,8,9], 'alpha': 5},
}

# Precisión SCS (gap entre eps=1e-7 y eps=1e-10 medido en sesión anterior)
SCS_PREC = 3e-8

def eval_poly(coeffs, x):
    """Evalúa poly con coeficientes [leading, ..., constant] en x (Horner)."""
    val = 0.0
    for c in coeffs:
        val = val * x + c
    return val

def deriv_poly(coeffs, x):
    """Evalúa la derivada del poly."""
    d = len(coeffs) - 1
    val = 0.0
    for i, c in enumerate(coeffs[:-1]):
        val = val * x + c * (d - i)
    return val

def search_deg3(theta, a_range=30, b_range=200, verbose=True):
    """
    Busca x^3 + a*x^2 + b*x + c = 0 cerca de theta.
    Para cada (a,b): c = round(-(theta^3 + a*theta^2 + b*theta))
    Registra todos con |val| < umbral adaptativo.
    """
    th2 = theta**2; th3 = theta**3
    candidates = []

    for a in range(-a_range, a_range+1):
        for b in range(-b_range, b_range+1):
            c_exact = -(th3 + a*th2 + b*theta)
            c = round(c_exact)
            val = th3 + a*th2 + b*theta + c

            # Umbral adaptativo: |p'(theta)| * SCS_PREC * safety_factor
            dprime = abs(3*th2 + 2*a*theta + b)
            threshold = max(dprime * SCS_PREC * 5, 1e-7)

            if abs(val) < threshold:
                candidates.append((abs(val), a, b, c, val, threshold))

    candidates.sort()

    if verbose:
        print(f"\n  Grado 3 (|a|≤{a_range}, |b|≤{b_range}):")
        if not candidates:
            print(f"    Sin candidatos (umbral adaptativo < ~{a_range*th2*SCS_PREC*5:.1e})")
        for abs_val, a, b, c, val, thr in candidates[:10]:
            print(f"    x^3 + {a}x^2 + {b}x + {c} = 0  |val|={abs_val:.2e}  thr={thr:.2e}")
            # Compute roots
            roots = np.roots([1, a, b, c])
            real_roots = sorted([r.real for r in roots if abs(r.imag) < 0.01])
            complex_roots = [r for r in roots if abs(r.imag) >= 0.01]
            print(f"      Raíces reales: {[round(r,6) for r in real_roots]}")
            print(f"      Raíces complejas: {[f'{r.real:.4f}±{abs(r.imag):.4f}i' for r in complex_roots[:1]]}")
            disc = 18*a*b*c - 4*a**3*c + a**2*b**2 - 4*b**3 - 27*c**2
            print(f"      Discriminante: {disc}")
            print(f"      Raíz cercana: {real_roots[0] if real_roots else 'ninguna':.6f}  diff={abs(real_roots[0]-theta):.2e}" if real_roots else "")

    return candidates

def search_deg4(theta, a_range=15, b_range=60, c_range=200, verbose=True):
    """
    Busca x^4 + a*x^3 + b*x^2 + c*x + d = 0 cerca de theta.
    Para cada (a,b,c): d = round(-(theta^4 + a*theta^3 + b*theta^2 + c*theta))
    """
    th2 = theta**2; th3 = theta**3; th4 = theta**4
    candidates = []

    for a in range(-a_range, a_range+1):
        for b in range(-b_range, b_range+1):
            for c in range(-c_range, c_range+1):
                d_exact = -(th4 + a*th3 + b*th2 + c*theta)
                d = round(d_exact)
                val = th4 + a*th3 + b*th2 + c*theta + d

                dprime = abs(4*th3 + 3*a*th2 + 2*b*theta + c)
                threshold = max(dprime * SCS_PREC * 5, 1e-7)

                if abs(val) < threshold:
                    candidates.append((abs(val), a, b, c, d, val))

    candidates.sort()

    if verbose:
        print(f"\n  Grado 4 (|a|≤{a_range}, |b|≤{b_range}, |c|≤{c_range}):")
        if not candidates:
            print(f"    Sin candidatos con umbral adaptativo")
        for abs_val, a, b, c, d, val in candidates[:10]:
            print(f"    x^4+{a}x^3+{b}x^2+{c}x+{d}=0  |val|={abs_val:.2e}")
            roots = np.roots([1, a, b, c, d])
            real_roots = sorted([r.real for r in roots if abs(r.imag) < 0.01])
            print(f"      Raíces reales: {[round(r,6) for r in real_roots]}")

    return candidates

def analyze_complement_theta(theta, n, title=""):
    """
    Analiza el cociente n/theta y lo compara con theta(G_bar).
    Para grafos vertex-transitivos: theta(G) * theta(G_bar) = n.
    Para generales: theta(G) * theta(G_bar) >= n.
    """
    complement_lower = n / theta
    print(f"\n{title}:")
    print(f"  theta(G) = {theta:.8f}")
    print(f"  n = {n}")
    print(f"  n/theta = {complement_lower:.8f}  (lower bound for theta(G_bar))")

    # Buscar cuadrática para complement_lower
    # Si theta(G)*theta(G_bar) = n y theta satisface x^2+bx+c=0:
    # Entonces theta(G_bar) = n/theta = n * (−theta − b) / c (usando x*(−x−b) = c)
    # Y theta(G_bar) satisface c*y^2 + nc*y/theta + ... no trivial

    # Check: if theta satisfies x^2 + bx + c = 0, then n/theta = -n*theta/c - n*b/c
    print(f"  Verificando si n/theta tiene forma algebraica simple...")
    for p, q in [(n, 1), (n, 2), (n, 3)]:  # rational multiples of 1/theta
        clt = p / (q * theta)
        frac = abs(clt - round(clt))
        if frac < 0.01:
            print(f"    {p}/{q}/theta ≈ integer: {clt:.4f}")

def check_lovasz_bound(theta, n, alpha, N, k):
    """
    Verifica propiedades del theta value.
    """
    needed = N - k
    print(f"\n  Propiedades SDP:")
    print(f"    alpha = {alpha}, theta = {theta:.6f}, needed = {needed}, n = {n}")
    print(f"    alpha <= theta: {alpha <= theta + 1e-6}  ({alpha} <= {theta:.4f})")
    print(f"    theta < needed: {theta < needed - 1e-6}  ({theta:.4f} < {needed})")
    print(f"    gap = needed - theta = {needed - theta:.6f}")
    print(f"    floor(theta) = {math.floor(theta)}, alpha = {alpha} → Lema: {math.floor(theta) == alpha}")

# ─── Análisis principal ───────────────────────────────────────────────────────

for k in [3, 2]:
    theta = THETA[k]
    G = GRAPH[k]
    N = 8

    print(f"\n{'='*65}")
    print(f"k = {k}   theta = {theta:.10f}")
    print(f"{'='*65}")

    check_lovasz_bound(theta, G['n'], G['alpha'], N, k)
    analyze_complement_theta(theta, G['n'], f"Análisis n/theta(G{G['n']})")

    # Búsqueda de grado 3
    c3 = search_deg3(theta, a_range=30, b_range=200, verbose=True)

    # Búsqueda de grado 4 con rango más pequeño para velocidad
    c4 = search_deg4(theta, a_range=12, b_range=50, c_range=150, verbose=True)

    # Patrón especial: ¿theta es de la forma a + sqrt(b) con a,b racionales?
    print(f"\n  Búsqueda (a + sqrt(b)) con a,b racionales pequeños:")
    found = False
    for num_a in range(-20, 20):
        for den_a in range(1, 5):
            a = num_a / den_a
            b_approx = (theta - a)**2
            if b_approx < 0: continue
            b_round = round(b_approx * 4)  # try b = p/4
            for b_num in [b_round - 1, b_round, b_round + 1]:
                b = b_num / 4.0
                if b <= 0: continue
                val = a + math.sqrt(b)
                if abs(val - theta) < 5e-6:
                    print(f"    theta ≈ {num_a}/{den_a} + sqrt({b_num}/4) = {val:.8f}  diff={abs(val-theta):.2e}")
                    found = True

    # Patrón: ¿theta = (a + sqrt(D)) / q para pequeños a, D, q?
    print(f"\n  Búsqueda (a + sqrt(D)) / q con D sqfree <= 1000:")
    for q in range(1, 4):
        for a in range(1, 30):
            D_approx = (q*theta - a)**2
            D = round(D_approx)
            for dd in [D-1, D, D+1]:
                if dd <= 0: continue
                # Check squarefree
                val = (a + math.sqrt(dd)) / q
                if abs(val - theta) < 3e-6:
                    print(f"    theta ≈ ({a}+sqrt({dd}))/{q} = {val:.8f}  diff={abs(val-theta):.2e}")
            val2 = (a - math.sqrt(D)) / q if D >= 0 else 0
            if D > 0 and abs(val2 - theta) < 3e-6:
                print(f"    theta ≈ ({a}-sqrt({D}))/{q} = {val2:.8f}  diff={abs(val2-theta):.2e}")

    print()

# ─── Comparación entre k=2 y k=3 ─────────────────────────────────────────────
print(f"\n{'='*65}")
print(f"RELACIONES ENTRE theta_k3 y theta_k2:")
print(f"{'='*65}")
th3, th2 = THETA[3], THETA[2]
n3, n2 = GRAPH[3]['n'], GRAPH[2]['n']

print(f"  theta_k3 = {th3:.10f}")
print(f"  theta_k2 = {th2:.10f}")
print(f"  suma   = {th3+th2:.8f}  (= 8? = N?  8 - {8-(th3+th2):.6f})")
print(f"  producto = {th3*th2:.8f}")
print(f"  theta_k2 - theta_k3 = {th2-th3:.8f}  (= 1? gap = {abs(1-(th2-th3)):.6f})")
print(f"  theta_k2 / theta_k3 = {th2/th3:.8f}")
print(f"  n2/n3 = {n2/n3:.8f}  (= {n2}/{n3})")
print(f"  (n2/n3) * th3 = {(n2/n3)*th3:.8f}  vs th2 = {th2:.8f}")

# ¿Es theta_k3 + theta_k2 cercano a sqrt(something)?
s = th3 + th2
print(f"\n  theta_k3 + theta_k2 = {s:.8f}")
for x in [x*0.5 for x in range(18, 26)]:
    if abs(x - s) < 0.005:
        print(f"    ≈ {x}")

# ¿Es theta_k2 * theta_k3 cercano a entero o sqrt?
p = th3 * th2
print(f"  theta_k3 × theta_k2 = {p:.8f}")
print(f"    ¿Entero? diff con {round(p)}: {abs(p - round(p)):.6f}")
sq = math.sqrt(round(p*4)/4)
print(f"    ¿sqrt de algo? sqrt({round(p**2)}) = {math.sqrt(round(p**2)):.6f}")

print(f"\n  Lovász sandwich check:")
print(f"    alpha_k3=4 <= theta_k3={th3:.4f}: OK")
print(f"    alpha_k2=5 <= theta_k2={th2:.4f}: OK")
print(f"    theta_k3 < 5 (needed_k3): {th3:.4f} < 5: OK ({th3 < 5})")
print(f"    theta_k2 < 6 (needed_k2): {th2:.4f} < 6: OK ({th2 < 6})")

print(f"\n  Relación con N=8:")
print(f"    N - theta_k3 = {8-th3:.8f}")
print(f"    N - theta_k2 = {8-th2:.8f}")
print(f"    (N-theta_k3) + (N-theta_k2) = {(8-th3)+(8-th2):.8f}")
print(f"    gap_k3/gap_k2 = {(8-5-th3+4)/(8-6-th2+5):.6f}  ≈ {(5-th3)/(6-th2):.6f}")
