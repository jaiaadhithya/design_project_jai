# Design Project - Speaker Script

Aim ~12-15 minutes. Prefer "RTL regression" / "ZedBoard sweep" wording. Do not say Icarus. Do not say Digilent.

---

### Slide 1 - Title
Good morning / afternoon. I am Jai Aadhithya Ramesh. This design project is an integrated edge neural accelerator with weight-driven live reconfiguration and verified neuron recruitment and recovery, implemented and studied on the ZedBoard. Supervisor: Dr Nilesh Goel.

### Slide 2 - Table of contents
I will frame the patent IDF, name the two inventions, then walk Idea 1, Idea 2 / V6, the ZedBoard reconfigurability study and policy engine, glyphs64 versus MNIST, the ASIC tapeout path on Compcarta, verification graphs, and close. Point to the QR: github.com/jaiaadhithya/design_project_jai has the RTL, study results, graphs, and references.

### Slide 3 - Opening question
Can a neural chip redesign itself after deployment, and undo a bad structural trial safely? That is the question both inventions answer.

### Slide 4 - From design project to patent IDF
This course is how the filing was built. Architecture, RTL, ZedBoard runs, and verification fed one consolidated Invention Disclosure Form that merges two linked inventions.

### Slide 5 - Two inventions and filing status
Invention 1: weight-driven live reconfiguration. Invention 2: verified recruitment and recovery. Filing status: IDF stage; consolidated disclosure goes back to counsel. Lawyer comments were reviewed and iterated into the current IDF before this resubmission.

### Slide 6 - Abstract
One pipeline: inference, on-chip learning, topology adaptation. V6 adds weight-authorised recruitment with journalled commit and verified recovery. All of this was brought up and concluded on the ZedBoard, XC7Z020.

### Slide 7 - Problem
Offline NAS, CPU rewiring, or partial reconfiguration leave no closed weight-to-structure loop and no safe undo. We need learn, measure, mutate, verify or recover on-chip.

### Slide 8 - Literature
Fixed arrays, Loihi-class CPU-orchestrated rewiring, and weight-guided edits still leave gaps we close with register-level edits plus verified reclaim.

### Slide 9 - Contributions
Weight-driven on-chip NAS; register-level live reconfig; unified packet pipeline; recruit plus verified recovery; in-band architecture telemetry.

### Slide 10 - Core idea
Synaptic plasticity plus structural plasticity equals on-chip co-adaptation.

### Slide 11 - Idea 1 pipeline
Per packet: receive, condition, adapt, infer, learn, telemetry. Changes stay inside pre-synthesised capacity.

### Slide 12 - Closed-loop figures
Weight snapshot drives topology registers; contrast with CPU-orchestrated platforms.

### Slide 13 - Hardware target
ZedBoard, XC7Z020. Dual Cortex-A9 plus PL sparse SNN, policy, and recovery. Everything in this talk was run on this board.

### Slide 14 - Method flow
M1-M15 method flowchart for the Idea 1 path.

### Slide 15 - Second question
What if a structural trial makes the network worse? Reclaim without corrupting connectivity.

### Slide 16 - Idea 2 overview
Authorise growth from a weight statistic, keep the physical slot ID, evaluate with learning held, REAP only when degrees are clear, then audit.

### Slide 17 - V6 three levels
L1 execution, L2 adaptation (policy), L3 transaction (journal, recovery).

### Slide 18 - Reconfigurability study on ZedBoard
We did not guess the policy. We swept many datasets and topologies on the ZedBoard: aligned, permuted, switched, noisy, random, distinct64, glyphs, and 3-layer variants. Learned and frozen passes. Accuracy, neurons, spikes, energy logged. That scorebook trains the policy.

### Slide 19 - Study result chart
Fixed versus reconfigurable accuracy and energy across the corpus. Reconfiguration helps when reset wiring is wrong; it should not be used when labels are noise.

### Slide 20 - Corpus accuracy
Per-case board measurements from the UART sweep.

### Slide 21 - Policy engine is the driver
Metaphor: the accelerator datapath is the vehicle; the policy engine is the driver that decides structural edits. Real car-and-driver photo on the left.

### Slide 22 - From corpus to live policy
Each corpus outcome is a training example: keep, hold, or undo. At runtime the engine proposes one edit, freezes learning for the trial, then keeps or undoes.

### Slide 23 - Policy flowchart
Corpus to scorebook to rules to live trial; keep or undo. Both outcome boxes are attached; nothing dangles.

### Slide 24 - Trial 1, empty
Baseline topology; no neuron claimed yet; policy already knows which regimes need growth.

### Slide 25 - Trial 2, +1 neuron
Policy proposes one physical slot from the multi-dataset scorebook; measure accuracy and energy on the trial window.

### Slide 26 - Trial 3, undo
If energy or accuracy is worse, undo via the journal and backtrack to the next corpus-backed case.

### Slide 27 - glyphs64 vs MNIST samples
Side by side: 8x8 glyphs64 study-ROM digit next to a 28x28 MNIST digit of the same class. Compact cases for the sweep ROM; full MNIST on the V6 / policy path.

### Slide 28 - MNIST on ZedBoard
With the live policy on ZedBoard: about 97% accuracy, and training-run energy about 39.86% of the baseline budget.

### Slide 29 - Next: ASIC tapeout (Compcarta)
Next plan is silicon. We are converting this to ASIC using Compcarta / Catalyzer to get a GDS2. RTLs are verified; current work is CDC checks and related signoff (Nangate45-class flow).

### Slide 30 - Combined apparatus
Claim refs 110-170, including the growth controller / policy block.

### Slide 31 - Verification highlights
Regression suites and batch checkpoint accept versus rollback.

### Slide 32 - Transaction safety (R1 / REAP)
R1 scenarios: COMP, FATAL, BIOVF, JOVF, COMP2. Pass rates and REAP cumulative pass rate. (See GRAPHS_EXPLAINED.pdf for label meanings.)

### Slide 33 - Arbitration, rejects, STDP
Arbiter load, illegal-commit reject codes, STDP weight-change pie.

### Slide 34 - Routing scale and R1 seed raster
Txn routing activity and per-seed R1 outcomes.

### Slide 35 - Limitations
Honest limits: label-free metric risk, rollback scope, compact corpus versus full MNIST path, hand-tuned stall knobs, ASIC CDC / GDS2 still in progress. Board work is done.

### Slide 36 - Roadmap
Compcarta ASIC / GDS2, silicon tapeout, widen MNIST / Audio MNIST energy study, publish full resource tables.

### Slide 37 - Conclusion
Weights decide structure; the policy decides whether to keep the change. ZedBoard study plus policy, MNIST about 97% at about 39.86% energy, ASIC tapeout next via Compcarta GDS2. IDF consolidated; FPGA path concluded; silicon path underway.

### Slides 38-39 - References
Available if asked.

### Slide 40 - Thank you
Questions welcome on the IDF path, the corpus study, the policy keep/undo loop, the MNIST energy result, or the Compcarta ASIC / CDC path.

---

## Timing cheat sheet

| Block | Focus | ~Time |
|-------|--------|-------|
| Open + IDF | Slides 1-5 | 2.5 min |
| Ideas 1-2 / V6 | Through V6 | 3.5 min |
| Policy study | Corpus through MNIST | 4.5 min |
| ASIC + verify + close | Rest | 3.5 min |

## Companion PDF
`GRAPHS_EXPLAINED.pdf` - side-by-side notes for COMP / FATAL / BIOVF / JOVF / COMP2 and the other verification graphs.
