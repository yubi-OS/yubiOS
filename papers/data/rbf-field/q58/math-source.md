# Equations from Q50–Q57

[Return to the full derivations](../MATH.md#q50) · [Read the TeX in the raw file](math-source.md?plain=1)

The sections below retain the equations in reading order. Each link leads back to the corresponding argument and results. The [rendering check](../../../../tools/rbf-field/q58_math.py) verifies this text against the inline expressions and local diagrams.

<a id="q50"></a>

## Q50 · Can relative signs recover who acted?

[Derivation and results](../MATH.md#q50)

$`Y`$ · $`V`$ · $`P`$ · $`YP`$

```math
\begin{aligned}
c&=\tfrac18\sum_g k_g,& h_g&=(x-c)^\top(k_g-c),\\
s_A&=\tfrac18\sum_g h_g\chi_A(g),&
\chi_A(g)&=\prod_{i\in A}g_i,\\
E&=\sum_{A\ne\varnothing}s_A^2=\tfrac18\sum_g h_g^2.
\end{aligned}
```

```math
(P,YP),\qquad(V,YV),\qquad(PV,YPV).
```

$`a=s_i`$ · $`b=s_j`$ · $`L=a^2+b^2`$

```math
\begin{gathered}
U=\frac{a^2-b^2}{L},\qquad
V_{ij}=\frac{2ab}{L},\qquad
U^2+V_{ij}^2=1,\\
D_{ij}=\frac{L}{E}V_{ij}=2\left(\frac{ss^\top}{E}\right)_{ij}.
\end{gathered}
```

$`Y s_Y`$ · $`s_A+Y s_{YA}`$ · $`A\in\{P,V,PV\}`$

```math
\begin{aligned}
\mathrm{Var}(h\mid Y=y)&=\sum_A(s_A+y s_{YA})^2,\\
\sum_A 2s_A s_{YA}&=\frac{\mathrm{Var}(h\mid Y=1)-\mathrm{Var}(h\mid Y=-1)}{2},\\
\sum_A D_{A,YA}&=\frac{\mathrm{Var}(h\mid Y=1)-\mathrm{Var}(h\mid Y=-1)}{2E}.
\end{aligned}
```

$`e`$ · $`f`$ · $`t_f`$

```math
\begin{gathered}
\pi_f=\frac{\exp(120t_f)}{\sum_j\exp(120t_j)},\\
M=\sum_f\pi_f\sum_A(w_A^\top z_f)D^{(f)}_{A,YA}.
\end{gathered}
```

```math
p(e,+)=p(e)\frac{1}{1+\exp(-M_e)},\qquad
p(e,-)=p(e)-p(e,+).
```

```math
\mathrm{accuracy}=\frac{2B+C}{2N}=\frac12+\frac{B-S}{2N}.
```

```math
A^\top B+0.1 I=U\Sigma V^\top,\qquad R=UV^\top.
```

<a id="coverage"></a>

## Q50 validation · How many distinct directions survive verification?

[Derivation and results](../MATH.md#coverage)

$`S`$ · $`y_j`$ · $`a_j`$ · $`t`$ · $`R_t`$

```math
\begin{aligned}
c_t &= R_t\sum_{j\in S}\mathbf{1}\{a_j=y_j=t\},\\
H &= \sum_t c_t,\qquad D=\sum_t\mathbf{1}\{c_t>0\},\\
H-D &= \sum_t\max(c_t-1,0).
\end{aligned}
```

$`F_{ab}`$

```math
\begin{aligned}
C &= \tfrac12[(F_{01}-F_{00})+(F_{11}-F_{10})],\\
S_* &= \tfrac12[(F_{10}-F_{00})+(F_{11}-F_{01})],\\
C+S_* &= F_{11}-F_{00},\\
I &= F_{11}-F_{10}-F_{01}+F_{00}.
\end{aligned}
```

```math
\begin{aligned}
\Pr_{\mathrm{coin}}(c_t>0)&=1-2^{-n},&
\mathbb E_{\mathrm{coin}}c_t&=n/2,\\
\Pr_{\mathrm{shuffle}}(c_t>0)&=1-\frac{\binom{m-k}{n}}{\binom{m}{n}},&
\mathbb E_{\mathrm{shuffle}}c_t&=nk/m.
\end{aligned}
```

```math
\mathbb E D_r=\sum_t\left(1-\frac{\binom{8-c_t}{r}}{\binom{8}{r}}\right),
\qquad \mathbb E D_1=H/8,\qquad D_8=D.
```

```math
D=A+B,\qquad \Delta D=\Delta A+\Delta B.
```

<a id="readback"></a>

## Q50 validation · What does 274/275 measure?

[Derivation and results](../MATH.md#readback)

```math
\begin{aligned}
D &= |V\cap R|,\\
|E|-D &= (|E|-|V|)+|V\setminus R|,\\
|E|-D &= (|E|-|R|)+|R\setminus V|.
\end{aligned}
```

```math
\begin{aligned}
m &= \max(a,b)-\max(c,d)\\
  &= (b-d)+[a-b]_+-[c-d]_+,\\
[z]_+&=\max(z,0).
\end{aligned}
```

$`10^{-10}`$ · $`m_1,m_2`$ · $`m_1,-m_2`$

```math
B=\frac{m_1-m_2}{2},\qquad S=\frac{m_1+m_2}{2}.
```

$`S>|B|`$ · $`S<-|B|`$ · $`|B|>|S|`$ · $`r_t`$ · $`v_t(k)`$

```math
\begin{aligned}
\mathbb E D(k)&=\sum_{t\in E}v_t(k)r_t,\\
\mathbb E L_{\mathrm{before}}(k)&=\sum_{t\in E}(1-v_t(k)),\\
\mathbb E L_{\mathrm{after}}(k)&=\sum_{t\in E}v_t(k)(1-r_t).
\end{aligned}
```

$`y_1,y_2`$ · $`k_1,k_2`$ · $`d=k_1-k_2`$

```math
\begin{aligned}
m_1&=y_1^\top d, & m_2&=-y_2^\top d,\\
S&=\tfrac12(y_1-y_2)^\top d,&
B&=\tfrac12(y_1+y_2)^\top d.
\end{aligned}
```

$`(y-h)^\top d`$

```math
\tfrac12(k_1+k_2)^\top(k_1-k_2)
=\tfrac12(\|k_1\|^2-\|k_2\|^2)=0.
```

<a id="q51"></a>

## Q51 · Can a single observation reveal common directional bias?

[Derivation and results](../MATH.md#q51)

$`+`$ · $`-`$ · $`m`$

```math
\begin{aligned}
B&=(m_++m_-)/2,& S&=(m_+-m_-)/2,\\
m_+&=B+S,&m_-&=B-S.
\end{aligned}
```

$`B`$ · $`S`$ · $`b`$ · $`S>|B-b|+\epsilon`$ · $`\epsilon=10^{-10}`$ · $`S\leq0`$ · $`B+t`$ · $`S-t`$ · $`B`$ · $`S`$ · $`m'(x)=m(x)-\hat b(x,R)`$

```math
\begin{aligned}
B'&=B-(\hat b_++\hat b_-)/2,\\
S'&=S-(\hat b_+-\hat b_-)/2,\\
\min(m'_+,-m'_-)&=S'-|B'|.
\end{aligned}
```

$`B'`$ · $`\hat b=m`$ · $`(B',S)`$ · $`(B,S')`$ · $`x^\top d`$ · $`d`$ · $`d`$ · $`(k_++k_-)^\top(k_+-k_-)=0`$ · $`c_j`$ · $`h_j=c_j^\top d`$

```math
\begin{aligned}
x_\perp &= x-d\,\frac{x^\top d}{\max(d^\top d,\epsilon)},\\
w_j &= \frac{\exp(120\,x_\perp^\top c_j)}
{\sum_l\exp(120\,x_\perp^\top c_l)},\\
f_t &= \sum_j w_j h_{j\mathbin{\oplus}t},
\qquad t\in\{0,1,2,4\}.
\end{aligned}
```

$`d`$ · $`d`$ · $`d`$ · $`\rho=\min(1,\max(0,2(\max_j w_j-1/8)))`$ · $`f`$ · $`\Delta f_i=f_{i+}-f_{i-}`$ · $`X`$

```math
\begin{aligned}
&\sum_i\sum_{a\in\{+,-\}}(f_{ia}^{\top}\theta-B_i)^2\\
&\quad +2\sum_i(\Delta f_i^\top\theta)^2\\
&\quad +\left(0.01\,\frac{\mathrm{tr}(X^\top X)}{p}+10^{-16}\right)\|\theta\|^2 .
\end{aligned}
```

$`p`$ · $`p_e`$ · $`p_e\,\mathrm{sigmoid}(32m')`$ · $`p_e`$ · $`i`$ · $`\mu_i=r_i k_i`$ · $`k_i`$ · $`k_i-k_j`$

```math
\begin{aligned}
B^R_{ij}&=(r_i-r_j)(1-k_i^\top k_j)/2,\\
S^R_{ij}&=(r_i+r_j)(1-k_i^\top k_j)/2 .
\end{aligned}
```

$`\phi_i-\phi_j`$ · $`\sum_i\phi_i=0`$ · $`\phi_i=C^{-1}\sum_j B^R_{ij}`$ · $`\phi_i`$ · $`S`$ · $`-1.44\times10^{-4}`$ · $`-3.54\times10^{-4}`$ · $`6.01\times10^{-5}`$ · $`(B,S)`$ · $`(B',S)`$ · $`(B,S')`$ · $`(B',S')`$

<a id="q51b"></a>

## Q51b · Estimating the offset on a grammatical axis

[Derivation and results](../MATH.md#q51b)

```math
\begin{aligned}
c_i&=\frac{x_{i+}+x_{i-}}2,& d_i&=\frac{x_{i+}-x_{i-}}2,\\
\mu&=\frac1n\sum_i c_i,& d&=\frac1n\sum_i d_i .
\end{aligned}
```

$`w_0=d/(d^\top d)`$ · $`d\ne0`$ · $`b^\top(x-\mu)`$ · $`b^\top d=0`$ · $`w=w_0-b`$

```math
\begin{gathered}
C=\sum_i (c_i-\mu)(c_i-\mu)^\top +\sum_i(d_i-d)(d_i-d)^\top + 0.01 I,\\
\min_{w^\top d=1} w^\top C w .
\end{gathered}
```

$`Cw=\lambda d`$

```math
\begin{gathered}
\boxed{w=\frac{C^{-1}d}{d^\top C^{-1}d}},\\
\widehat B(x)=(w_0-w)^\top(x-\mu),\\
m'(x)=w^\top(x-\mu).
\end{gathered}
```

$`C-0.01I`$ · $`n dd^\top`$ · $`o`$ · $`v`$ · $`t_0,t`$

```math
\begin{aligned}
m_0&=o\,\mathrm{sign}(v)\,t_0,\\
m_1&=o\,\mathrm{sign}(v)\,t,\\
m_0-m_1&=o\,\mathrm{sign}(v)\,\widehat B_{\mathrm{subject}}(x).
\end{aligned}
```

$`o`$ · $`h_\pm=m_{0,\pm}-m_{1,\pm}`$

```math
\begin{aligned}
B_1&=B_0-\frac{h_++h_-}{2},\\
S_1&=S_0-\frac{h_+-h_-}{2},\\
\text{both correct}&\iff S_1>|B_1|+\epsilon .
\end{aligned}
```

$`\epsilon=10^{-10}`$ · $`S`$ · $`S`$ · $`(B_0,S_0)`$ · $`(B_1,S_0)`$ · $`(B_0,S_1)`$ · $`(B_1,S_1)`$

<a id="q52"></a>

## Q52 · A single-observation choice between two signed readers

[Derivation and results](../MATH.md#q52)

$`x`$ · $`e`$ · $`e`$ · $`+`$ · $`-`$ · $`K_{e,+},K_{e,-}`$

```math
m_N(x)=\max_{k\in K_{e,+}} x^\top k-\max_{k\in K_{e,-}} x^\top k .
```

$`c_+`$ · $`c_-`$

```math
z=x-\frac{c_++c_-}{2},\qquad o=x^\top(c_+-c_-).
```

$`z`$ · $`v`$ · $`t`$ · $`g`$ · $`a`$ · $`V=1`$ · $`L=1`$ · $`1-2V`$ · $`1-2(L\oplus V)`$

```math
\begin{aligned}
u&=\mathrm{sign}(o)\,\mathrm{sign}(v)\,t,\\
h&=(|t|, |v|, |o|, m_N\,\mathrm{sign}(u), |m_N|,g).
\end{aligned}
```

$`p`$ · $`h`$ · $`\epsilon=10^{-10}`$

```math
\begin{aligned}
T &= \mathbf{1}\{g\ge 0.45,\ |v|>0.12,\ |o|>\epsilon,\ |u|>\epsilon\},\\
I &= T\,\mathbf{1}\{p\ge 0.55,\ m_N u<0\},\\
m_* &= (1-I)m_N+Iu.
\end{aligned}
```

$`|m_*|\le\epsilon`$ · $`o,m_N,u,m_*`$ · $`z,h,p,T,I`$ · $`T=1`$ · $`c=p`$ · $`u`$ · $`m_*`$ · $`c=1-p`$ · $`c=\sigma(\min(350|m_N|,2))`$ · $`\sigma`$ · $`c\,\sigma(4a)`$ · $`D_{ijk}`$ · $`i`$ · $`j`$ · $`k`$

```math
\begin{aligned}
D_{0,:,:}^{\mathrm{primary}}&=\begin{pmatrix}198&208\\243&258\end{pmatrix},\\
D_{1,:,:}^{\mathrm{primary}}&=\begin{pmatrix}242&255\\314&330\end{pmatrix},\\
D_{0,:,:}^{\mathrm{replication}}&=\begin{pmatrix}219&237\\215&234\end{pmatrix},\\
D_{1,:,:}^{\mathrm{replication}}&=\begin{pmatrix}221&242\\223&243\end{pmatrix}.
\end{aligned}
```

```math
\begin{aligned}
D_{111}-D_{000}&=(D_{001}-D_{000})\\
&\quad +(D_{011}-D_{001})\\
&\quad +(D_{111}-D_{011}).
\end{aligned}
```

$`132=10+50+72`$ · $`24=18-3+9`$ · $`D_{111}-D_{110}`$ · $`D_{001}`$

```math
B=\frac{m_++m_-}{2},\qquad S=\frac{m_+-m_-}{2}.
```

$`b_+,b_-`$

```math
S-\frac{b_+-b_-}{2}>
\left|B-\frac{b_++b_-}{2}\right|+\epsilon.
```

$`2.6\times10^{-15}`$ · $`3.6\times10^{-15}`$ · $`M_e`$ · $`M_e(\sigma(32m_*),1-\sigma(32m_*))`$ · $`1.2\times10^{-16}`$

<a id="q53"></a>

## Q53 · Signed inference from a passage and a claim

[Derivation and results](../MATH.md#q53)

$`x`$ · $`y`$

```math
c=x^\top y,\qquad d=y-x,\qquad r=\lVert d\rVert_2=\sqrt{2-2c}.
```

$`c,r`$ · $`t_j`$

```math
\begin{aligned}
\phi_j(c)&=\exp\left[-\left(\frac{c-t_j}{0.072}\right)^2\right],\\
z(x,y)&=\left(\frac{d}{\max(r,10^{-6})},\ |d|,\ x\odot y\right).
\end{aligned}
```

$`z`$ · $`y`$ · $`k`$ · $`s`$ · $`\ell`$ · $`a`$

```math
\begin{aligned}
L&=-\ell_k+\log\sum_j e^{\ell_j}+0.28\left(a-(s-3)\right)^2,\\
p_j&=\frac{\exp(\ell_j/T)}{\sum_i\exp(\ell_i/T)},\\
\widehat s&=\min(5,\max(1,a+3)).
\end{aligned}
```

$`T`$ · $`2.5\times10^{-6}`$

```math
\mathrm{ECE}_{10}=\frac{1}{n}\sum_b
\left|\sum_{i\in b}
 \left(\max_k p_{ik}-\mathbf{1}\{\widehat k_i=k_i\}\right)\right|.
```

$`u`$ · $`h_j`$ · $`k`$ · $`b_i`$ · $`b_{ik}`$

```math
\begin{aligned}
j^*&=\arg\max_j u^\top h_j,\\
v_k&=\sum_i(b_{ik}-b_i),\\
k^*&=\arg\max_k (u-h_{j^*})^\top\frac{v_k}{\lVert v_k\rVert_2}.
\end{aligned}
```

$`A`$ · $`W`$

```math
\sum_i\left(\log\sum_j e^{(AW)_{ij}}-(AW)_{i,k_i}\right)
 +12\lVert W\rVert_F^2.
```

$`q_k`$ · $`1-q_k`$ · $`\lceil0.90(24+1)\rceil=23`$

```math
C(x)=\{k:1-q_k(x)\le s_{k,(23)}\}.
```

<a id="q54"></a>

## Q54 · Contradiction requires exclusion

[Derivation and results](../MATH.md#q54)

$`x_i`$ · $`i`$ · $`s`$

```math
m_{ij}(x)=s_i(x)-s_j(x),\qquad
\Delta_{ij}=m_{ij}(x_i)-m_{ij}(x_j).
```

$`w_g`$

```math
\begin{aligned}
L&=\sum_g w_g\bigl[
\sum_i -\log p_i(x_{gi})\\
&\quad +\rho\sum_{i<j}\log(1+\exp(-\Delta_{gij}))
\bigr]\\
&\quad +\frac{\lambda}{2}\lVert W\rVert_F^2 .
\end{aligned}
```

$`\rho=0.5`$ · $`\lambda=150`$ · $`(91-76)/216=6.94`$ · $`\Omega`$ · $`H`$

```math
\begin{aligned}
\text{Support}&\iff \Omega\subseteq H,\\
\text{Contradiction}&\iff \Omega\cap H=\varnothing,\\
\text{Unknown}&\iff \Omega\cap H\ne\varnothing
\quad\text{and}\quad \Omega\setminus H\ne\varnothing .
\end{aligned}
```

$`E(t)`$ · $`F`$

```math
F^{-1}(F(t,x))=(t,x).
```

$`t`$ · $`E(t)`$ · $`a=\max_i |x_i|>0`$

```math
\begin{aligned}
q_i&=\mathrm{round}(32767x_i/a),\\
\widetilde x_i&=aq_i/32767,\\
|x_i-\widetilde x_i|&\leq a/65534 .
\end{aligned}
```

<a id="q54-feedback"></a>

### Q54 feedback · Exact recovery and semantic retention

[Derivation and results](../MATH.md#q54-feedback)

$`x=E(t)`$ · $`C(x)`$

```math
s_x(c)=\frac{x^\top E(c)}{\lVert x\rVert_2\lVert E(c)\rVert_2},
\qquad
\hat t(x)=\underset{c\in C(x)}{\mathrm{argmax}}\ s_x(c).
```

```math
\begin{aligned}
A &= \Pr[t\in C(x)],\\
R &= \Pr[\hat t(x)=t]\le A,\\
A-R &= \Pr[t\in C(x),\ \hat t(x)\ne t].
\end{aligned}
```

$`R=A=52/128`$ · $`n_w`$ · $`|t|`$

```math
F_1(t,c)=\frac{2\sum_w\min\{n_w(t),n_w(c)\}}{|t|+|c|}.
```

$`b_i`$ · $`i`$ · $`r_i`$ · $`y_i`$

```math
\begin{aligned}
P(r)&=\frac{1}{N}\sum_i [r_i=b_i],\\
G(r)&=\frac{1}{N}\sum_i [r_i=y_i],\\
N\bigl(G(r)-G(b)\bigr)
&=\sum_i[b_i\ne y_i,\ r_i=y_i]\\
&\quad -\sum_i[b_i=y_i,\ r_i\ne y_i].
\end{aligned}
```

$`57-93=-36`$ · $`41-42=-1`$ · $`3-7=-4`$ · $`5-3=2`$

<a id="q55"></a>

## Q55 · Directed events from one vector

[Derivation and results](../MATH.md#q55)

$`x`$ · $`X`$ · $`Y`$ · $`Z`$

```math
\begin{aligned}
Z&=X-\mathbf 1\bar x^\top,\\
W_\lambda&=(Z^\top Z+\lambda I)^{-1} Z^\top(Y-\mathbf 1\bar y^\top),\\
s(x)&=\bar y+W_\lambda^\top(x-\bar x).
\end{aligned}
```

$`\lambda=0.5`$ · $`\lambda=0.08`$ · $`a,b`$ · $`s_{\mathrm{actor},j}+s_{\mathrm{recipient},j}`$ · $`j`$ · $`\mu_j`$ · $`Z_j`$ · $`h_{ij}=+1`$ · $`-1`$

```math
\begin{aligned}
w_j &= Z_j^\top (Z_j Z_j^\top+0.18 I)^{-1}(h_j-\bar h_j\mathbf 1),\\
r_j(x) &= \bar h_j + w_j^\top(x-\mu_j),\\
d_{ab}(x) &= r_a(x)-r_b(x)=-d_{ba}(x).
\end{aligned}
```

$`a`$ · $`d_{ab}\geq 0`$ · $`C(x)=(c_1,\ldots,c_m)`$ · $`1\le m\le9`$ · $`E`$ · $`F`$

```math
j_*=\min\arg\max_{1\le j\le m}
\frac{x^\top E(c_j)}{\lVert E(c_j)\rVert_2}.
```

$`f`$ · $`A`$ · $`f`$ · $`H`$ · $`H\le A`$

```math
1-H=(1-A)+(A-H).
```

$`80-59=(80-75)+(75-59)=5+16`$ · $`k=(a,b,v,t)`$ · $`N_k`$ · $`N_k=n`$ · $`n`$ · $`P_k`$ · $`D_k`$

```math
L_k=(\mathbb Z_{\ge 0}\setminus D_k)
\cap\bigcap_{n\in P_k}\{n\},\qquad
\Omega=\prod_k L_k .
```

$`q`$ · $`\{q(N):N\in\Omega\}`$ · $`\pi(a,b,v,t)=(b,a,v,t)`$ · $`N'_{\pi(k)}=N_k`$ · $`i`$ · $`\delta_i=H_i^{\mathrm{new}}-H_i^{\mathrm{base}}`$ · $`g_1,\ldots,g_G`$

```math
\widehat\Delta^*=
\frac{\sum_{j=1}^{G}\sum_{i\in g_j}\delta_i}
     {\sum_{j=1}^{G}|g_j|}.
```

<a id="q56"></a>

## Q56 · Ranking directed facts on a fixed list

[Derivation and results](../MATH.md#q56)

$`x_i`$ · $`i`$ · $`z_i=x_i-\bar x`$ · $`Z`$ · $`y_i=e_{a_i}-e_{b_i}`$ · $`a_i`$ · $`b_i`$ · $`h_i`$ · $`+1/2`$ · $`-1/2`$

```math
\begin{aligned}
u &= (Z^\top Z+0.2I)^{-1} Z^\top(h-\bar h\mathbf 1),\\
\widehat h(x)&=\bar h+u^\top(x-\bar x).
\end{aligned}
```

```math
\phi_i=\begin{bmatrix}z_i\\h_i z_i\end{bmatrix},
\qquad
\phi(x)=\begin{bmatrix}z\\\widehat h(x)z\end{bmatrix},
\qquad z=x-\bar x .
```

$`(i,j)`$ · $`y_j=-y_i`$ · $`\Phi,Y`$ · $`D,T`$

```math
D_{p,:}=\tfrac12(\phi_i-\phi_j)^\top,
\qquad
T_{p,:}=\tfrac12(y_i-y_j)^\top=y_i^\top .
```

$`W`$ · $`2048\times16`$

```math
\begin{aligned}
L(W)={}&\lVert\Phi W-Y\rVert_F^2\\
       &+2\lVert DW-T\rVert_F^2+0.05\lVert W\rVert_F^2 .
\end{aligned}
```

```math
\begin{aligned}
A&=\Phi^\top\Phi+2D^\top D+0.05I,\\
AW&=\Phi^\top Y+2D^\top T.
\end{aligned}
```

$`r=W^\top\phi(x)`$ · $`r`$ · $`c`$ · $`k_c`$ · $`a_c,b_c`$ · $`s_c=x^\top k_c`$ · $`\max_c s_c\ge 0.9995`$

```math
\begin{aligned}
d_c &= r_{a_c}-r_{b_c},\\
J_c &= s_c+0.025\,d_c .
\end{aligned}
```

$`J_c`$ · $`s_c`$ · $`m_{ab}`$ · $`a`$ · $`b`$

```math
\begin{aligned}
\Delta J
&=(m_{ab}-m_{ba})+0.05(r_a-r_b).
\end{aligned}
```

$`d_c`$ · $`|d_c|`$

<a id="q56-validation"></a>

## Q56 validation · Direction, grammatical construction and mutual exclusion

[Derivation and results](../MATH.md#q56-validation)

$`R_i`$ · $`F_i`$ · $`\delta_i`$ · $`n_g`$ · $`w_g`$ · $`g`$

```math
\widehat{\Delta}^{*}=
\frac{\sum_g w_g\sum_{i\in g}\delta_i}
     {\sum_g w_g n_g}.
```

$`v`$

```math
C_v=\bar\delta_{v,\mathrm{recipient\ first}}
    -\bar\delta_{v,\mathrm{actor\ first}}.
```

```math
\begin{aligned}
C_{\mathrm{active}} &= (8-0)/64 = 0.125,\\
C_{\mathrm{passive}} &= (2-13)/64 = -0.171875.
\end{aligned}
```

$`d\in\{+,-\}`$

```math
M_i^d=\max_{c:\,d(c)=d}J_i(c),\qquad
m_i=M_i^+-M_i^-,\qquad
g_i=|m_i|.
```

$`g_i<\tau`$ · $`\tau\approx0.03496`$

```math
\begin{aligned}
\Pr_{\mathrm{sample}}(R=1\mid g\ge\tau)&=70/72,\\
\Pr_{\mathrm{sample}}(R=1,\ g\ge\tau)&=70/96.
\end{aligned}
```

```math
S_{+-}=M_1^+ + M_2^-,
\qquad
S_{-+}=M_1^- + M_2^+ .
```

$`m_1-m_2`$ · $`++`$ · $`--`$ · $`m_1+m_2`$ · $`s`$

```math
N_{s,a,b}\,N_{s,b,a}=0 .
```

$`\{0,1,3\}`$ · $`3^4`$ · $`153\times3\times16=7344`$

<a id="q57"></a>

## Q57 · Inferred events, selective gain and conditional exclusion

[Derivation and results](../MATH.md#q57)

$`i,j`$ · $`I_{ij}`$ · $`R_{ij}=d_i d_j`$ · $`U_s`$ · $`M_i^\pm`$ · $`m_i=M_i^+-M_i^-`$ · $`b_i=(M_i^++M_i^-)/2`$ · $`r`$

```math
S_r=b_i+b_j+\tfrac12|m_i+r m_j|,
\qquad r\in\{-1,+1\}.
```

```math
S_{+1}-S_{-1}=\mathrm{sign}(m_i m_j)\min(|m_i|,|m_j|).
```

$`p_{ij}`$ · $`\tau`$ · $`\mathcal P`$

```math
\begin{aligned}
w_{ij}&=\log\frac{p_{ij}}{1-p_{ij}}-\log\frac{\tau}{1-\tau},\\
F(\mathcal P)&=\sum_{C\in\mathcal P}\sum_{i<j,\ i,j\in C} w_{ij}.
\end{aligned}
```

$`10^{-12}`$ · $`\tau=0.8`$ · $`1.6\times10^{-15}`$ · $`4.5\times10^{-16}`$ · $`L_i`$ · $`a_{ij}`$ · $`z`$ · $`h`$ · $`\ell`$

```math
\begin{aligned}
\delta_{ij}&=\ell_{\mathrm{aug}}(z,h)-\ell_{\mathrm{local}}(z),\\
\kappa_{ij}&=\rho\,a_{ij}\tanh(\delta_{ij}/2),\\
\psi_{ij}(d_i,d_j)&=1+\kappa_{ij}d_i d_j .
\end{aligned}
```

$`\rho=0.5`$ · $`\exp(L_jd_j/2)`$ · $`d_j`$

```math
\begin{aligned}
\Delta L_i&=\log\frac{1+\kappa_{ij}\tanh(L_j/2)}
                         {1-\kappa_{ij}\tanh(L_j/2)},\\
\left.\frac{\partial\Delta L_i}{\partial L_j}\right|_{L_j=0}
 &=\kappa_{ij},\\
|\Delta L_i|&\le\min\left(|L_j|,\log\frac{1+|\kappa_{ij}|}{1-|\kappa_{ij}|}\right)
 \le\log 3 .
\end{aligned}
```

$`L_i+\Delta L_i`$ · $`\prod R_{ij}=+1`$ · $`F_i^a`$ · $`a`$

```math
\widehat{\Delta}=
\frac{1}{N}\sum_i(F_i^{57}-F_i^{56})
=\frac{n_{\mathrm{repaired}}-n_{\mathrm{harmed}}}{N}.
```

$`s`$ · $`N_{s,a,b}`$

```math
U_s=1\ \Longrightarrow\ N_{s,a,b}N_{s,b,a}=0 .
```

$`N_{s,a,b}\ne3`$ · $`b`$ · $`q`$ · $`1-0.05^{1/300}\approx0.994\%`$
