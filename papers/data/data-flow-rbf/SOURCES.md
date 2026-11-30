# External sources, indexed by pipeline stage

Bundle: `yubiOS_paper_sources_2026-11-29.zip` (README v5, 2026-11-30). 45 of 66 cited works are saved there (40 PDFs, 5 HTML snapshots). Text was extracted locally with `pdftotext`; the two scanned PDFs (Shoemake 1985, Efron 1975) have no text layer and were read from their citations only. The bundle stays private; this file carries keys and one-line roles in our own words.

Two items the request mentions are absent from the uploaded archive: there is **no `.tex` file** in it, and the companion `references-papers-I-V-2026-11-29.bib` that its README names is not included either. The five papers were read from `papers/` on `main` at `d77cc6b8`.

Stage letters refer to [DATAFLOW.md](DATAFLOW.md).

| Key | Papers | Stage | Role in the data flow |
|---|---|---|---|
| chen2024m3 | V | S1 | BGE-M3: the embedding model behind every Cloudflare bank (CLS pooling, 1024-D, unit normalized). |
| cloudflare2026bgem3 (html) | V | S1 | Workers AI model card for `@cf/baai/bge-m3`. |
| rahimi2007random | I | S6, R | Random Fourier features: sinusoids at frequencies drawn from a kernel's spectral measure approximate a shift-invariant kernel (Bochner). Paper I's learned-frequency Fourier design is this construction with fitted frequencies. |
| tancik2020fourier | I | S6, R | Fourier feature maps turn the effective kernel of a coordinate network into a stationary kernel with a tunable bandwidth; bandwidth sets which frequencies are learnable. |
| esteves2022generalized | I | S6, R | Fourier features generalized to manifolds through Laplace–Beltrami eigenfunctions (spherical harmonics on S^2). |
| sitzmann2020implicit, mildenhall2020nerf | I | S6 | Coordinate networks with periodic features; positional encoding as a frequency ladder. |
| cohen2018spherical | I | S5, S6 | Rotation-equivariant correlation on S^2 and SO(3) in the harmonic domain. |
| durastanti2026spectral | I | S6, R | Exact harmonic diagonalization of Gaussian-process regression on the sphere; isotropic kernels act through an angular power spectrum (Funk–Hecke). |
| nickel2017poincare | I | S9 | Hyperbolic embeddings for hierarchies; cited prior art for hierarchy that the pipeline does not yet use. |
| smith2026learning | I | — | Curved weight reparameterization; background for the "curved" framing only. |
| dlmf14_30 (html) | II | S5 | Spherical harmonics, normalization (the corrected Y_3^3 constant). |
| hohenberg2015introduction | II | S8 | Ginzburg–Landau background for the excluded critical-point reading. |
| jiang2011statistical | II, III | S8 | Hodge decomposition on the item graph (Hodge channel). |
| strona2014fast | II, III, V | S7 | Curveball sampler: the fixed-margin null used at every stage. |
| leonhardt2006optical, schmiele2010designing | III | S4 | Conformal optics: the Möbius chart and stereographic dilation as a lens with index |phi'|. |
| efron1975defining (scan) | III | S8 | Statistical curvature; motivates the null-standardized "curvature" readout. |
| lyu2024large | III | S7 | Spectrum of fixed-margin random matrices: the analytic medium of the null. |
| dasgupta2003elementary | III, IV | S3, R | Johnson–Lindenstrauss: random projection keeps pairwise distances, hence RBF Gram entries, within 1 ± eps. |
| zhang2005learning | III, IV | S3, R | Effective dimension tr(K(K+lambda I)^-1) of a kernel operator: the continuous dimension dial. |
| shoemake1985animating (scan) | III, V | S6 | Slerp, the geodesic interpolant. |
| white2016sampling | III | S6 | Slerp over lerp in high-dimensional latents (mass concentrates on a shell). |
| debortoli2022riemannian, huang2022riemannian, lou2023scaling | III | S6, R | Riemannian diffusion; exact heat kernels on spheres. |
| ambrosio2013user | III | S8 | Optimal transport background for the Schrödinger-bridge reading. |
| facco2017estimating, kegl2002intrinsic, levina2004maximum | IV | S3 | Intrinsic-dimension estimators (two-NN, packing, MLE). |
| falconer2020intermediate, falconer2023minkowski, fraser2018new, fraser2026invitation | IV | S3, S9 | Dimension as a profile over scales rather than a limit. |
| nist2019si, tong2012statistical | V | S8 | SI amount (mole) and canonical ensemble: amount separated from allocation. |
| greenwald_string, su_spherical (html) | V | S5 | Spherical Pythagorean theorem; curvature readout on the unit sphere. |
| zhang2021kernel | V | S8, R | Directional kernel density estimation and mean shift on the hypersphere; the von Mises kernel e^{-(1-x.y)/h^2}. |
| odonnell2014analysis | V | S8, R | Boolean Fourier (Walsh) analysis on the cube; the Hamming kernel's diagonalization. |
| atas2013distribution, montgomery1973pair | V | S7 | Spacing-ratio diagnostics and the pair-correlation analogy, used only behind a measured null. |
| phipson2010permutation | V | S7 | Permutation p-values that never reach zero: (1+b)/(B+1). |
| lean2026v4350, mathlib2026v4350 (html) | V | S10 | Pinned Lean 4.35.0 and mathlib for `OccupancyBounds.lean`. |

Not in the bundle (21): marchenko1967distribution, kolmogorov1959entropy, carstens2015proof, saff1997distributing, vogel1979better, brandstatter1974dynamic, shen1997fermat, camastra2016intrinsic, falconer1996projection, falconer1997packing, grassberger1983characterization, hentschel1983infinite, tricot1982two, rao1945information, ahlfors1979complex, docarmo1976differential, cencov1982statistical, falconer2014fractal, federer1969geometric, mattila1995geometry, robinson1966nonstandard. Where these bear on a stage (Kolmogorov entropy and packing at S9; Carstens' uniformity proof at S7; Vogel and Saff at S5) the claim relies on the citing paper and on the repository's own machine checks.

"R" marks sources that bear directly on the RBF construction in [RBF.md](RBF.md).
