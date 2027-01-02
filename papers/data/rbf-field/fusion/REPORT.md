# Q30 · Does spherical fusion help decide when to ask?

**Keep Q29 one-step as the baseline.** Spherical fusion helped uncover individual recoveries. It did not clear either planned superiority test. On 430 titles it finished with 307 correct, tying one-step while spending 1,552 more answers. With **705 checks each**, it reached 308 versus 309 for one-step and 306 for arithmetic averaging.

[Plan](PLAN.md) · [Derivation](../MATH.md#conditional-fusion) · [Run the reader](../../../../tools/rbf-field/FUSION.md) · [Scores](results.json) · [Original](original.json) · [Reverse](reverse.json) · [Data terms](../reachability/LICENSE.md)

## What the three papers contributed

The [source register](../SOURCES.md#hyperspherical-fusion) distinguishes the methods. Chen et al. motivate keeping views separate before combining them. We keep missing ratings unknown. Sheth et al. motivate testing a geometric average against a flat one. Lv et al. motivate testing whether complementary inputs beat each input alone. We implemented a simpler operation suited to a Boolean question. For each class, the two vectors are square roots of predicted no and yes probabilities. Their normalized sum gives a midpoint on a circle. Squaring returns a forecast.

One view uses Q29's disjoint pairs of correlated fields. The other reweights complete reference profiles after each verified answer. They draw on the same records, so agreement supplies no independent replication. None of the three published architectures was run on O*NET. The 1,024-dimensional title embedding stays fixed. No lens advantage is implied.

## Decisions at price .005 per check

All policies start from the same frozen native kernel vote. Ask the best of 76 remaining single fields when it pays. Otherwise the four combination policies consider contingent plans of depth up to three on the eight fields with highest mutual information. Follow verified branches until a leaf, then reconsider the remaining fields. Stop when there is no profitable offer or 22 fields have been purchased. A plan can end after one answer.

| Original policy | Correct / 430 | Checks | Repairs | Harms | Wrong to wrong | Lost repairs | Utility |
|---|---:|---:|---:|---:|---:|---:|---:|
| Title only | 279 | 0 | 0 | 0 | 0 | 0 | 279.000 |
| Q29 one-step | 307 | 603 | 42 | 14 | 30 | 5 | 303.985 |
| Spherical one-step | 307 | 855 | 42 | 14 | 34 | 6 | 302.725 |
| Paired, combinations | 305 | 1,806 | 48 | 22 | 43 | 13 | 295.970 |
| Profiles, combinations | 302 | 2,551 | 50 | 27 | 45 | 16 | 289.245 |
| Arithmetic, combinations | 306 | 2,088 | 48 | 21 | 43 | 14 | 295.560 |
| **Spherical, combinations** | **307** | **2,155** | **49** | **21** | **42** | **13** | **296.225** |

Utility is correct minus .005 times checks. Compared with Q29 one-step, seven additional repairs were offset by seven additional harms. A lost repair starts wrong, visits the right group, then ends wrong. It is already excluded from final repairs. In contrast, a harm starts correct.

The original primary utility contrasts were **−7.760** against Q29 one-step (95% interval −18.068 to +2.415) and **+0.665** against arithmetic (−2.628 to +4.201). Both lower bounds had to exceed zero. Paired percentile intervals resampled whole five-digit groups 9,999 times, scaled to split size, with 211 groups original and 220 reversed. They condition on each fitted model. Titles were held out from fitting but known from earlier work.

## Equal spend and reversal

| Policy | Original at 705 | Reverse at 705 | Reverse priced correct / 442 | Reverse checks | Reverse repairs / harms | Reverse utility |
|---|---:|---:|---:|---:|---:|---:|
| Q29 one-step | 309 | 265 | 265 | 660 | 31 / 13 | 261.700 |
| Spherical one-step | 306 | 262 | 262 | 901 | 32 / 17 | 257.495 |
| Paired, combinations | 304 | 259 | 270 | 2,207 | 44 / 21 | 258.965 |
| Profiles, combinations | 304 | 260 | 270 | 2,905 | 46 / 23 | 255.475 |
| Arithmetic, combinations | 306 | 263 | 271 | 2,422 | 44 / 20 | 258.890 |
| **Spherical, combinations** | **308** | **263** | **271** | **2,419** | **44 / 20** | **258.905** |

The shared pool uses zero price and ranks current plans by expected gain per expected check. All six queues reached 705 on each split. The cap can interrupt a branch. The original spherical difference against Q29 one-step was −1 correct (−6.764 to +5.059). Against arithmetic it was +2 (0 to +5.193). Earlier [Q29 pool controls](../adaptive/REPORT.md#controls-and-sensitivity) at 705 reached 306 with two-step and 309 with long search. Their reversed common cost was 773, outside this comparison.

Reversing the same corpus began at 247/442 correct. Spherical planning gained six final correct classifications over Q29 one-step at 1,759 additional checks. Utility differed by −2.795 (−15.809 to +10.369) against Q29 and +0.015 (−6.490 to +6.735) against arithmetic. Reversal tests sensitivity on familiar data.

## When a combination mattered

The spherical rule started by stopping on 117 titles, asking a single question on 254 and selecting a depth-three plan on 59. Across all decisions it opened 1,180 single, four depth-two and 599 depth-three plans. Another 372 answers followed existing branches. Of 160 titles with zero immediate gain for **every** question, it intervened on 43, repaired one and harmed two. On the reverse split it intervened on 59 of 160, repaired two and harmed none.

- **Shoe and Leather Workers and Repairers** (row 236) started in group 49. The modeled net benefit of the first plan was .01368 with 1.335 expected checks through its leaf. A below-threshold mechanical maintenance rating kept 49. A below-threshold vehicle operation rating then selected the correct 51. The policy finished in 51 after 11 total answers.
- **Cooks, Private Household** (row 305) started correctly in 35 with zero immediate gains. The tenth answer, Thinking Creatively at or above 3, moved it to 27. The policy stopped wrong after 16 checks. Passenger Attendants was the other harm.

A [post-plan diagnostic](diagnostic.json) verified that the spherical one-step path was a prefix of the spherical combination path for every title. Continuing gained 11 correct and lost 11 on the original split for 1,300 additional answers. It gained 20 and lost 11 on reversal. These are paired changes relative to one-step, separate from repairs against the initial title.

On the same 603 questions chosen by Q29 one-step, the next-bit Brier loss was .14845 for pairs, .14649 for spherical and .14655 for arithmetic (lower is better). On the reverse 660 questions it was .14482, .14431 and .14426. On the spherical policy's own paths, arithmetic had slightly lower loss on both splits. These descriptive comparisons hold the disclosed sequence fixed and weight answers equally. They show no consistent forecasting advantage for the geometry.

## Hindsight is a separate question

The [earlier paired audit](../reachability/PAIRED.md) used the recorded target and all responses to find a best subset. It reached **419/430 at 22 answers per title**, or 421 with no cap. Those are retrospective limits for the paired update. The fused conditional rule can depend on answer order. We did not solve an oracle for that rule. The 705-answer pool is a different constraint again.

On the 14 original Q28 mixed-only cases, priced spherical planning bought 120 answers and never visited the recorded group. The profile-only rule visited one and lost it. No tested arm finished correct on those 14. More search by itself did not solve this problem.

## Replay record

[Plan commit](https://github.com/yubi-OS/yubiOS/commit/51513cae2f9273cb561d1eaa6053541234bc19de) · [Policy](https://github.com/yubi-OS/yubiOS/commit/876b6df5d49236c019c7a03ca126f4b22aacc793) · [Decision and scorer lock](https://github.com/yubi-OS/yubiOS/commit/86843ebfb8316a3d7228921b30804c0a7e0bc366) · [Diagnostic code](../../../../tools/rbf-field/fusion-diagnostic.mjs)

The simulator revealed one selected bit at a time. Replacing all held-out bits with zero left fitted profiles, paired rates and priors unchanged. The reader rejects labels and unsolicited history. The tests compare the restricted recursion with exhaustive small trees, including an example where all pairs fail and a triple pays. Use the archived vectors for exact comparisons. No production service or live inference is needed.
