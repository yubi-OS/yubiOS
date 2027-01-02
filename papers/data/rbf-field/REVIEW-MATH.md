# PR 342 · Nine mathematical checks through Q66c

[Derivations](MATH.md) · [Data flow](DATAFLOW.md) · [Kernel reference](RBF.md) · [Prospective checks](q66c/HOLDOUT.md)

These checks separate exact identities, numerical approximations and recorded reader decisions. The first five and seventh use new deterministic inputs below. The sixth, eighth and ninth use repository tests and archived results. The public checks require no new embedding calls. No default or historical acceptance decision changes.

## Findings and evidence

1. **Stereographic lens.** [RBF §2](RBF.md#2-the-lensed-sphere-stage-s4) and [Q48](MATH.md#q48) agree. On four points of the 1,023-sphere at scale 2, the maximum absolute error across unit norm, inverse lift, squared chord, endpoint factors and a four-point ratio was below 9e−16. Exact squared chords for chart pairs (0,1) and (1,2) went from 2 to 16/5 and from 2/5 to 16/85. A product of endpoint factors cancels in a ratio using each endpoint once above and below. The ratio requires nonzero denominator chords. Composing a Gaussian feature map with this lens preserves positive semidefiniteness. It can still change nearest neighbors.

2. **Spherical spectrum.** [RBF §§1 and 3](RBF.md#1-the-ambient-sphere-stages-s1s2) and the [Schema.org measurement](live-schema-2026-11-30.json) distinguish the uniform-sphere kernel spectrum from empirical data. For degrees 1–3 at concentrations 0.46722, 1, 8, 20 and 200, SciPy spherical Bessel ratios agreed with 60-digit ordinary Bessel ratios to within 8e−16 absolute. At 0.46722 the exact degree-two multiplier is 8.76216 times the heat approximation. Only 8, 20 and 200 in this grid have less than 4% relative heat error at every tested degree. The ambient degree-one ratio at concentration 1 is 0.000976561570494635. High precision avoids dividing two underflowed values.

3. **Harmonic and Walsh kernels.** [Q12](MATH.md#generation) and [Q20](MATH.md#acquisition) use different domains. Symbolic integration gives unit squared norm and the negative spherical Laplacian returns 12 times the real degree-three function, including its zeros by continuity. Azimuthal orders above three are custom probes. All 256 possible products of two eight-bit sign vectors give the stated normalized degree-one through degree-three kernels exactly. The full Hamming expansion at base 1/2 also gave zero residual.

4. **Repair, harm and class odds.** [Q24](MATH.md#recovery), [Q26](MATH.md#calibration) and [Q28](MATH.md#reachability) agree. For the four-answer test below, repair mass minus harm mass equaled the increase in winning mass within 7e−17. This equals gain per check at unit cost. Divide by cost for other prices. With positive likelihoods and priors, twice the log ratio of normalized square roots reproduced updated log odds within 1.8e−15 bits. The coordinate change supplies no independent evidence of calibration.

5. **Mention order.** [Q48 validation](MATH.md#q48-validation--which-part-of-a-role-contrast-changes-with-mention-order) and [Q49](MATH.md#q49) preserve the distinction between dot-product sign and alignment magnitude. With the review's normalization, the even and odd contrasts in Q48 are twice R and O. The dot product of the first and last contrasts is four times their energy difference in R and O coordinates. Residual was 3.91e−13 on two unnormalized 1,024-vectors. Dominant order energy implies an obtuse angle for nonzero contrasts. It alone cannot imply exact reversal or [corpus accuracy](order/results.json).

6. **Joint identity.** [Q58 validation](MATH.md#q58-validation), [Q59](MATH.md#q59) and the [enumerated witnesses](q58v/followup.json) use three slots, North morning, South morning and North afternoon. A morning report can use either morning slot. A North report can use either North slot. Four mentions have 15 partitions, of which 14 satisfy the three-group cap. Requiring each group to occupy a distinct slot compatible with all its members leaves exactly 11 partitions for MMMN and 12 for MMNN. Every pair is ambiguous in both cases. The [test](../../../tools/rbf-field/test_q58v_followup.py) checks both directions of disagreement and independently checks slot assignment. Pair labels and a global count lose joint information.

7. **Incidence and precision.** [G1–G4](MATH.md#constants) uses the two-column incidence Gram matrix with off-diagonal z. A reduced graph Laplacian convention would give −z, with the same determinant xy + z(x+y). The integer Cassini numerator alternates exactly through index 64. For direct subtraction, [G4](MATH.md#g4--fibonacci-recurrence-spectral-phase-and-constrained-information) and the [regression test](../../../tools/rbf-field/test_ssm_recurrence.py) distinguish first value loss from first sign loss. Float32 loses both at 18. Float64 produces −2 instead of −1 at 39, then zero instead of +1 at 40. The order of operations matters.

8. **Exact empirical bootstrap.** The [Q65d convolution](../../../tools/rbf-field/q65d_precision.py) reproduced [four archived panels](q65d/precision.json). For all 16 [Q65e preservation comparisons](q65e/precision.json), the [recount](../../../tools/rbf-field/q66_holdout.py) verified integer mass 16^16 = 2^64, both archived percentile endpoints and the first moment. For a bootstrap sum the mean equals the sum of the observed 16 differences. Divide by 16 for a mean per dyad. Many ordered draws share a total. Exact convolution removes Monte Carlo variation while uncertainty from sampling only 16 dyads remains. These intervals are separate from [prospective paired bounds](q66c/HOLDOUT.md).

9. **Count ridge, switch and menu width.** In [Q66c](MATH.md#q66c) the same design and penalty multiply each target column separately. The count coefficients therefore cannot change algebraically when incidental-number targets are added. The [archived full and fold audit](q66c/switch-audit.json) records a maximum absolute difference of 2.00e−15, below the [implementation tolerance](../../../tools/rbf-field/q66c_switch_audit.py) of 1e−10. Public tests check synthetic coefficients and archived decisions. Repeating the historical fits requires the authorized inputs listed in the [switch audit](q66c/SWITCH.md).

   The [fit receipt](q66c/trial/event-fit.json) counts one double miss, 2,178 new-count wins and 125 old-count wins among routed disagreements. Removing five nuisance features **and refitting the switch** gave nine repairs and seven harms, moving returned facts from 3,947 to 3,949. The [width audit](q66c/WIDTH.md) separates candidate availability from delivery. Nine offers returned 4,027 of 5,120 compared with 3,947 at 29. Narrowing repaired 131 and harmed 51, including 126 repairs and 46 harms affecting the verb alone. The paired lower endpoint was negative. [Q66b shows the opposite width ordering](q66c/width-audit.json). These results concern the whole trained selector on [exposed examples](q66c/OVERLAP.md). They do not isolate cosine as the cause or establish a universal width policy.

## Replay from repository root

Use the [research environment](../../../.github/lean/requirements-research.txt). The standalone arithmetic below used NumPy 2.3.5, SciPy 1.17.0, SymPy 1.14.0 and mpmath 1.3.0. The repository tests below passed on this revision. They use exact equality for discrete counts. The arithmetic uses absolute tolerance 1e−12 unless indicated, 1e−10 for the unnormalized dot product, exact symbolic or rational comparisons where available and a separate relative test for the heat approximation. Last-bit residuals can vary by numerical library.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
t=tools/rbf-field
python -B -m pytest -q -p no:cacheprovider "$t"/test_{q58v_followup,ssm_recurrence,q65d_precision,q66_holdout,q66_width_audit,q66c_switch_audit}.py
python -B "$t/q65d_precision.py"
python -B "$t/q66_holdout.py" --q65e-precision
```

Run this second block in the same shell.

```bash
python -B - <<'PY'
from fractions import Fraction
from itertools import combinations, product
from math import comb
import mpmath as mp
import numpy as np
import sympy as sp
from scipy.special import spherical_in

rng = np.random.default_rng(342)
def near(x, y, tol=1e-12):
    error = np.max(np.abs(x-y))
    assert error <= tol, error
    return float(error)

# 1. Use the last coordinate as pole. Keep finite chart vectors.
def lift(u):
    r = (u*u).sum(axis=1, keepdims=True)
    return np.hstack((2*u, 1-r))/(1+r)

def chart(x):
    return x[:, :-1]/(1+x[:, -1:])

def ratio(g):
    return g[0,1]*g[2,3]/(g[0,2]*g[1,3])

u = rng.normal(size=(4,1023))/32
x, y = lift(u), lift(2*u)
r = (u*u).sum(axis=1)
d = ((u[:,None,:]-u)**2).sum(axis=2)
c = 2*(1+r)/(1+4*r)
g, h = 1-x@x.T, 1-y@y.T
print("lens", near(np.linalg.norm(y,axis=1),1), near(lift(chart(y)/2),x),
      near(2*h,16*d/np.outer(1+4*r,1+4*r)), near(h,g*np.outer(c,c)),
      near(ratio(h),ratio(g)))
def chord(a,b,s):
    return Fraction(4*s*s*(a-b)**2,(1+s*s*a*a)*(1+s*s*b*b))
assert [chord(a,a+1,s) for a in (0,1) for s in (1,2)] == [
    2, Fraction(16,5), Fraction(2,5), Fraction(16,85)]

# 2. Check against independent high-precision ordinary Bessel ratios.
mp.mp.dps = 60
degrees = np.arange(1,4)
for k in (.46722,1,8,20,200):
    exact = spherical_in(degrees,k)/spherical_in(0,k)
    ref = [float(mp.besseli(l+.5,k)/mp.besseli(.5,k)) for l in (1,2,3)]
    heat = np.exp(-degrees*(degrees+1)/(2*k))
    print("spectrum", k, near(exact,ref), exact[1]/heat[1])
    if k >= 8:
        assert np.max(abs(heat/exact-1)) < .04
print("ambient",mp.nstr(mp.besseli(512,1)/mp.besseli(511,1),15))

# 3. Compare the eigen-equation without dividing by a nodal zero.
t,p = sp.symbols("t p", real=True)
s = sp.sin(t)
Y = sp.sqrt(70/(64*sp.pi))*s**3*sp.cos(3*p)
assert sp.integrate(Y**2*s,(p,0,2*sp.pi),(t,0,sp.pi)) == 1
assert sp.trigsimp(sp.diff(s*sp.diff(Y,t),t)/s+sp.diff(Y,p,2)/s**2+12*Y) == 0
# All products b*b' are represented by these 256 rows.
z = np.array(list(product([-1,1],repeat=8)))
T = z.sum(axis=1)
K = [T/8,(T*T-8)/56,(T**3-22*T)/336]
rho = .5
expansion = np.zeros(len(z))
for j in range(9):
    total = sum(z[:,cols].prod(axis=1) for cols in combinations(range(8),j))
    if 1 <= j <= 3:
        near(total/comb(8,j),K[j-1],0)
    expansion += total*((1+rho)/2)**(8-j)*((1-rho)/2)**j
print("Hamming",near(expansion,rho**((8-T)//2)))

# 4. One four-valued question on 22 classes, with strictly positive masses.
prior = rng.dirichlet(np.ones(22))
L = rng.dirichlet(np.ones(4),size=22)
m = prior[:,None]*L
a, b = prior.argmax(), m.argmax(axis=0)
turn = b != a
wins = m[b,np.arange(4)]
gain = wins[turn].sum()-m[a,turn].sum()
amp = np.sqrt(m/m.sum(axis=0))
rhs = np.log2(prior/prior[0])[:,None]+np.log2(L/L[0])
print("decision",near(gain,wins.sum()-prior[a]),near(2*np.log2(amp/amp[0]),rhs))

# 5. Q48's e and o are twice the components used in this formulation.
R,O = rng.normal(size=(2,1024))
f,last = 2*(R+O),2*(R-O)
print("order",near(f@last,4*(R@R-O@O),1e-10))

# 7. Exact incidence determinant and direct floating-point subtraction.
x,y,z = sp.symbols("x y z")
assert sp.expand(sp.Matrix([[x+z,z],[z,y+z]]).det()-x*y-z*(x+y)) == 0
for dtype, expected in [(np.float32,(18,18)),(np.float64,(39,40))]:
    a,b = 1,0
    exact = sign = None
    for n in range(1,65):
        a,b = a+b,a
        truth = (-1)**n
        assert a*a-a*b-b*b == truth
        u,v = dtype(a),dtype(b)
        q = (u*u-u*v)-v*v
        if exact is None and q != truth:
            exact = n
        if sign is None and q*truth <= 0:
            sign = n
    assert (exact,sign) == expected
    print(dtype.__name__,exact,sign)
PY
```
