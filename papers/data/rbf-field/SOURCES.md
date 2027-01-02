# External sources, indexed by stage

Bundle: `yubiOS_papers_I-V_sources_2026-11-29.zip` (README v5, 30 Nov 2026), uploaded for this work. It holds 45 of the 66 external works cited by Papers I–V (40 PDFs and 5 HTML snapshots) and the combined verified bibliography `references-papers-I-V-2026-11-29.{bib,tex,pdf}`. Its README says not to commit the bundle to this public repository, so this file carries bib keys and one-line roles in our own words. Text was extracted with `pdftotext`. Shoemake (1985) and Efron (1975) are scans without a text layer and were used through their citations only. Stage letters refer to [DATAFLOW.md](DATAFLOW.md); **R** marks sources that bear directly on [RBF.md](RBF.md).

| Key | Papers | Stage | Role |
|---|---|---|---|
| chen2024m3, cloudflare2026bgem3 | V | S1 | BGE-M3 and its Workers AI card: 1024-D CLS embeddings behind every live bank here. |
| rahimi2007random | I | S6, R | Random Fourier features: sinusoids at frequencies drawn from a kernel's spectral measure approximate a shift-invariant kernel. For the Gaussian kernel the curvature at zero is $2d\gamma$. Paper I's Fourier curve is this construction with fitted frequencies. |
| tancik2020fourier | I | S6, R | Fourier feature maps make a coordinate network's neural tangent kernel stationary with a tunable bandwidth. |
| esteves2022generalized | I | S6, R | Fourier features on manifolds through Laplace–Beltrami eigenfunctions (spherical harmonics on $S^2$). |
| durastanti2026spectral | I | S6, S9, R | Isotropic Gaussian-process regression on $S^d$ diagonalizes in spherical harmonics through the angular power spectrum. |
| sitzmann2020implicit, mildenhall2020nerf | I | S6 | Periodic coordinate networks; positional encoding as a frequency ladder. |
| cohen2018spherical | I | S5, S9 | Rotation-equivariant correlation on $S^2$ and SO(3) in the harmonic domain. |
| nickel2017poincare | I | S10 | Hyperbolic embeddings for hierarchies: prior art for hierarchy that the flow does not use. |
| smith2026learning | I | — | Curved weight reparameterization; background only. |
| dlmf14_30 | II | S9 | Spherical-harmonic normalization (the corrected $Y_3^3$ constant). |
| hohenberg2015introduction | II | S12 | Ginzburg–Landau background for the excluded critical-point reading. |
| jiang2011statistical | II, III | S8 | Hodge decomposition of pairwise data (the Hodge channel). |
| strona2014fast | II, III, V | S8 | The curveball sampler: fixed-margin null at every stage. |
| leonhardt2006optical, schmiele2010designing | III | S4 | Conformal optics: the Möbius chart and stereographic dilation as a lens. |
| efron1975defining | III | S8 | Statistical curvature (scan; used through citation). |
| lyu2024large | III | S8 | Spectrum of fixed-margin random matrices: the null's analytic medium. |
| dasgupta2003elementary | III, IV | S3, R | Johnson–Lindenstrauss: random projection keeps pairwise distances, and therefore RBF Gram entries, within $1\pm\epsilon$. |
| zhang2005learning | III, IV | S3, R | Effective dimension $\operatorname{tr}(K(K+\lambda I)^{-1})$ of a kernel operator. |
| shoemake1985animating | III, V | S6 | Slerp, the geodesic interpolant (scan; used through citation). |
| white2016sampling | III | S6 | Why spherical interpolation beats linear in high-dimensional latents. |
| debortoli2022riemannian, huang2022riemannian, lou2023scaling | III | S9, R | Riemannian diffusion; exact heat kernels on spheres. |
| ambrosio2013user | III | S8 | Optimal transport background for the Schrödinger-bridge reading. |
| facco2017estimating, kegl2002intrinsic, levina2004maximum | IV | S3 | Intrinsic-dimension estimators: two nearest neighbours, packing numbers, likelihood. |
| falconer2020intermediate, falconer2023minkowski, fraser2018new, fraser2026invitation | IV | S3, S10 | Dimension as a profile over scales rather than a limit. |
| nist2019si, tong2012statistical | V | S11 | SI amount and the canonical ensemble: amount kept separate from allocation. |
| greenwald_string, su_spherical | V | S5 | Spherical Pythagorean theorem; curvature on the unit sphere. |
| zhang2021kernel | V | S11, R | Directional kernel density estimation and mean shift on the hypersphere with the von Mises kernel $L\big((1-x^\top y)/h^2\big)$, $L(r)=e^{-r}$. This is the chordal RBF with $\gamma=1/(2h^2)$, and its mean shift is the proposed mode-hierarchy step. |
| odonnell2014analysis | V | S9, R | Boolean Fourier analysis: the Hamming kernel's Walsh diagonalization. |
| atas2013distribution, montgomery1973pair | V | S8 | Spacing-ratio diagnostics, used only behind a measured null. |
| phipson2010permutation | V | S8 | Permutation tails that never reach zero, $(1+b)/(B+1)$. |
| lean2026v4350, mathlib2026v4350 | V | S12 | Pinned Lean and mathlib for the proof modules. |

**Not in the bundle (21):** marchenko1967distribution, kolmogorov1959entropy, carstens2015proof, saff1997distributing, vogel1979better, brandstatter1974dynamic, shen1997fermat, camastra2016intrinsic, falconer1996projection, falconer1997packing, grassberger1983characterization, hentschel1983infinite, tricot1982two, rao1945information, ahlfors1979complex, docarmo1976differential, cencov1982statistical, falconer2014fractal, federer1969geometric, mattila1995geometry, robinson1966nonstandard. Where these bear on a stage, the claim rests on the citing paper and the repository's own machine checks.

**Corrections the combined bibliography records** (historical source discrepancies): Paper III's "Kalaba & Ueno 1974" is J. J. Brandstatter at that location; Paper III's "Tyc 1997" is Shen, Zhang, Wang and Zhu; Paper III's optimal-transport guide is Ambrosio and Gigli (2013), without Savaré; Paper I's NeRF title reads "Neural Radiance Fields"; Paper I's anonymous ICLR submission is Esteves, Lu, Suhail, Chen and Makadia. Both Paper III source versions and the papers index now use the corrected optics and transport references. The original bibliography notes describe the pre-correction state.

## Works used here that the papers do not cite

- Feragen, Lauze & Hauberg, "Geodesic Exponential Kernels: When Curvature and Linearity Conflict", CVPR 2015 ([arXiv:1411.0296](https://arxiv.org/abs/1411.0296)). The geodesic Gaussian is positive definite for all bandwidths only on flat spaces; the geodesic Laplacian stays positive definite on spheres.
- Gretton, Borgwardt, Rasch, Schölkopf & Smola, "A Kernel Two-Sample Test", JMLR 13 (2012). MMD with characteristic kernels.
- Sejdinovic, Sriperumbudur, Gretton & Fukumizu, "Equivalence of Distance-Based and RKHS-Based Statistics in Hypothesis Testing", Ann. Statist. 41:2263–2291 (2013), [doi:10.1214/13-AOS1140](https://doi.org/10.1214/13-AOS1140). Energy distance as MMD with a distance-induced kernel.
- Schrab et al., "MMD Aggregated Two-Sample Test", JMLR (2023). Testing over a bandwidth grid with aggregation.
- [NVIDIA/auto-ontology](https://github.com/NVIDIA/auto-ontology) at `db106c3b` (Apache-2.0), in particular `auto_ontology/conversations/semantic/consolidate.py` and `auto_ontology/vdb/postgres.py`.
- [drC's Onto-Explorer](https://onto-explorer.codesupreme.ai/), retrieved live through Cloudflare Browser Rendering on 30 Nov 2026.

## Geometric background for the lens and reciprocal probe

- **Sphere to plane (S4).** Ahlfors gives the classical stereographic construction and the chord-distance formula on the Riemann sphere. Paper V defines the reference-centered dilation on the embedding sphere. Section 2 of the PR derivation computes how the dilation changes each pair’s chord and hence its Gaussian RBF weight. [Ahlfors, *Complex Analysis*, 3rd ed., pp. 19–20](https://mccuan.math.gatech.edu/courses/6321/lars-ahlfors-complex-analysis-third-edition-mcgraw-hill-science_engineering_math-1979.pdf#page=34) · [Paper V](../../conserved-occupancy-2026-11-25.tex) · [Lensed RBF derivation](RBF.md#2-the-lensed-sphere-stage-s4)
- **Reciprocal orientation (Q15).** In projective coordinates the swap $[A:B] \mapsto [B:A]$ exchanges zero and infinity and fixes both unit signs. For $A,B>0$, $q=B/A$ therefore inverts, and its signed log changes sign. This supplies the workbook ground truth. Evidence about the embeddings and decoder comes from the paired and single-query measurements. [Coxeter, *Projective Geometry*, 2nd ed., §2.5](https://link.springer.com/book/9780387406237) · [Goldman, *Geometric Structures on Manifolds*, §2.5](https://www.math.tau.ac.il/~barakw/translation_surfaces/goldman_geometric_structures.pdf#page=88) · [Q15 protocol and results](reciprocal/REPORT.md)

## Hyperspherical fusion

These three works extend the [Papers I–V bibliography](../../citations/README.md) for the [Q28 comparison](MATH.md#fusion-on-the-class-sphere). They combine learned representations in different geometries. Q28 combines verified answers through a likelihood on classes.

| Work | What is combined | Where the geometry enters |
|---|---|---|
| Jiazhen Chen, Xiuqin Liang, Sichao Fu, Zheng Ma and Weihua Ou (2025). [Towards Multiple Missing Values-resistant Unsupervised Graph Anomaly Detection](https://arxiv.org/html/2511.09917v1#S2.SS4), §2.4, Eq. 4. | A graph convolution uses reconstructed node features and adjacency. | Sinkhorn divergence matches the latent distribution to a truncated Gaussian **inside a ball**. Individual vectors can have different radii. |
| Farhan Sheth, Girish, Mohd Mujtaba Akhtar and Muskaan Singh (2025). [Curved Worlds, Clear Boundaries: Generalizing Speech Deepfake Detection using Hyperbolic and Spherical Geometry Spaces](https://aclanthology.org/2025.ijcnlp-long.104/), IJCNLP–AACL, pp. 1923–1932, [Eqs. 7–9](https://aclanthology.org/2025.ijcnlp-long.104.pdf#page=5). | RHYME combines spherical and hyperbolic speech representations. | The spherical branch is mapped into the Poincaré ball. Equation 8 combines log maps at the origin and applies the exponential map there. |
| Guohua Lv, Zhengyang Zhang, Guangxiao Ma, Yongbiao Gao, Jihao Jin and Qian Xu (2026). [HPHF-MMDet: Heterogeneous Perception and Hyperspherical Fusion for Multimodal Object Detection](https://doi.org/10.1109/TCSVT.2026.3701598), IEEE TCSVT 36(9), pp. 13535–13550. [Authors' code](https://github.com/zzyadad/HPHF-MMDet) | Separate visible and infrared branches supply complementary features. | The authors describe bidirectional hyperspherical alignment in their CM-CHF module. This comparison is limited to the abstract and publication record. |

The shared term identifies a family of ideas. None of these studies tests the Q28 occupation panels, the powered lens or the Q29 stopping policy.

## Mechanistic interpretability and acquisition

Q32 asks which **reader operations** carry the decision. The stored BGE-M3 vectors expose the encoder's output. We have no attention-head, residual-stream or feed-forward activations from that run. The following work informs the [tests](retention/REPORT.md#what-the-interventions-identify) and sets limits on their interpretation.

| Research | Testable implication for this instrument |
|---|---|
| [Wang et al., Interpretability in the Wild](https://arxiv.org/abs/2211.00593) | Their circuit study examines faithfulness, completeness and minimality. Here, replay the class from its retained fields, remove one field at a time and let alternate routes compete. A short witness can explain the final voter while omitting the evidence that selected it. |
| [Zhang and Nanda, Towards Best Practices of Activation Patching](https://arxiv.org/abs/2309.16042) and [Miller, Chughtai and Saunders, Transformer Circuit Faithfulness Metrics are not Robust](https://arxiv.org/abs/2407.08734) | Corruption, ablation rules and evaluation metrics affect attribution. Q32 deletes from the final vote and from the full paid ledger separately. Report both class changes and correctness changes. The shuffled experiment instead reruns acquisition. |
| [Geiger et al., Inducing Causal Structure for Interpretable Neural Networks](https://proceedings.mlr.press/v162/geiger22a.html) | Interchange interventions give a way to test a proposed intermediate variable. We cross question schedules and selectors. A stronger follow-up would swap matched histories with the same current winner and different reachable rivals, then test a predicted change of question. Q32 does not train a neural causal abstraction. |
| [Makelov, Lange and Nanda, An Interpretability Illusion for Subspace Activation Patching](https://arxiv.org/abs/2311.17030) | An intervention can create a successful alternative path. The hindsight subset and a natural path through the reader answer different questions. Require ordinary use, removal and restoration before treating a direction as the mechanism. |
| [Anthropic, Circuit Tracing](https://transformer-circuits.pub/2025/attribution-graphs/methods.html) | Attribution graphs trace an interpretable approximation that requires validation. Here we can replay the actual small downstream program, avoiding a surrogate for that portion. A causal account of the encoder would require additional instrumentation. |
| [Mueller et al., MIB](https://proceedings.mlr.press/v267/mueller25a.html) and [Chanin et al., A is for Absorption](https://arxiv.org/abs/2409.14507) | Finding useful components and recovering causal variables are separate tasks. Sparse features can split or absorb hierarchical concepts. Test groups of correlated ratings and compare any future dictionary against raw fields and matched-size controls before assigning semantic labels. |
| [Covert et al., Learning to Maximize Mutual Information for Dynamic Feature Selection](https://proceedings.mlr.press/v202/covert23a.html) | Information can prioritize an adaptive shortlist. Q32 separately measures whether fields bought with that shortlist made the target attainable and whether the reader actually selected it. |

These references motivate the experimental design. None measured this corpus or supplies a performance estimate for the reader.

## Integrated revision reading guide

- [Extrinsic Jensen–Shannon divergence](https://arxiv.org/abs/1307.0067), [pairwise coupling](https://www.jmlr.org/papers/v5/wu04a.html) and [conformal risk control](https://arxiv.org/abs/2208.02814) inform acquisition, stationary balance and thresholding. The cycle blend and shared budget are local variants.
- [Whitening](https://arxiv.org/abs/2103.15316), [entailment cones](https://proceedings.mlr.press/v80/ganea18a.html), [TaxoExpan](https://arxiv.org/abs/2001.09522) and [hierarchical selective classification](https://arxiv.org/abs/2405.11533) motivate the geometry comparisons. The RKHS cap uses chordal kernels.
- [Vec2Text](https://aclanthology.org/2023.emnlp-main.765/), [ALGEN](https://arxiv.org/abs/2502.11308) and [Zero2Text](https://arxiv.org/abs/2602.01757) motivate iterative readback and adapter controls. The frozen [FLAN-T5-small](https://huggingface.co/google/flan-t5-small) pilot uses public definitions.
- [Turing](https://doi.org/10.1098/rstb.1952.0012), [Ambrogioni](https://arxiv.org/abs/2603.20092), [Zhang et al.](https://arxiv.org/abs/2605.04830) and [Tinaz et al.](https://arxiv.org/abs/2504.15473) motivate separate dispersion, critical-time and sparse feature tests. None supplies a decoder stability certificate.

### Additional comparisons for the integrated revision

| Prior work | What to compare |
|---|---|
| [Chernoff, Sequential Design of Experiments](https://doi.org/10.1214/aoms/1177706205) and [Naghshvar and Javidi, Active Sequential Hypothesis Testing](https://doi.org/10.1214/13-AOS1144) | Sequential information gain and cost. The shared finite budget and the separate verifier in this PR need their own empirical evaluation. |
| [STEAM](https://arxiv.org/abs/2006.10217) and [TMN](https://arxiv.org/abs/2101.01896) | Context around the proposed parent and the distinction between attaching a leaf and splitting an edge. Our ranking features do not implement either neural model. |
| [Box lattice measures](https://arxiv.org/abs/1805.06627) and [BoxTaxo](https://www.ijcai.org/proceedings/2024/934) | Asymmetric inclusion and overlap. These are alternatives to the evaluated directional caps. |
| [Mu and Viswanath](https://arxiv.org/abs/1702.01417) and [negated probes](https://aclanthology.org/2020.acl-main.698/) | Distinguish removing a common direction from correcting an observed source offset. Challenge the resulting representation with counterfactuals. |
| [GEIA](https://aclanthology.org/2023.findings-acl.881/) and [BGE-M3](https://arxiv.org/abs/2402.03216) | Separate LM conditioning from encoder head availability. Only dense CLS outputs are observed in the Workers AI runs. |
| [Kamb and Ganguli](https://proceedings.mlr.press/v267/kamb25a.html), [Ambrogioni on symmetry breaking](https://arxiv.org/abs/2310.17467) and [hierarchical transitions](https://arxiv.org/abs/2402.16991) | Test spatial equivariance and distinguish the first crossing from eventual amplification. The four decoder positions are a diagnostic axis. |

The external pilots use [WordNet](https://wordnet.princeton.edu/license-and-commercial-use), [UD English EWT](https://github.com/UniversalDependencies/UD_English-EWT/tree/r2.16) and [Onto-Explorer](https://onto-explorer.codesupreme.ai/). Keep their respective terms and attribution when regenerating inputs. The EWT comparison replaces subject and object spans, tests reversed assignments and retains source sentence IDs. The paired voice control is synthetic and separate from those adapted frames.
