# Measured results

Source log: `results\uart_log.txt`.
These numbers were parsed from the UART text the design transmits. The parser does not rerun the network.
A log from the testbench and a log from the programmed ZedBoard use the same lines.

| Case | Fixed | Reconfigurable | Neurons used (fixed) | Neurons used (reconfig) |
| --- | --- | --- | --- | --- |
| aligned_small | 4/4 | 4/4 | 8, 0, 0 | 8, 0, 0 |
| permuted_small | 0/4 | 3/4 | 8, 0, 0 | 8, 0, 0 |
| switched_small | 4/8 | 4/8 | 8, 0, 0 | 8, 0, 0 |
| noisy_small | 3/4 | 3/4 | 8, 0, 0 | 8, 0, 0 |
| random_small | 2/8 | 1/8 | 8, 0, 0 | 8, 0, 0 |
| distinct64 | 1/10 | 8/10 | 0, 0, 0 | 8, 0, 0 |
| distinct64_3layer | 1/10 | 8/10 | 0, 0, 0 | 8, 8, 8 |
| glyphs64 | 1/10 | 4/10 | 0, 0, 0 | 3, 0, 0 |
| glyphs64_noise | 2/10 | 0/10 | 8, 0, 0 | 8, 0, 0 |
| permuted_3layer | 0/4 | 4/4 | 8, 8, 8 | 8, 8, 8 |

## Case by case

### aligned_small

Four one-hot patterns. The label matches the reset wiring.

Fixed 4/4, reconfigurable 4/4. The two passes land in the same place. Reconfiguration does not buy accuracy here. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 60, hidden 120/0/0, outputs 40.
Spike totals, reconfigurable: inputs 60, hidden 120/0/0, outputs 40.

### permuted_small

Same four patterns. The label is rotated, so the reset wiring is wrong.

Fixed 0/4, reconfigurable 3/4. The reconfigurable pass is the one that fits this set. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 60, hidden 120/0/0, outputs 40.
Spike totals, reconfigurable: inputs 60, hidden 120/0/0, outputs 41.

### switched_small

Train the aligned labels, then train the rotated labels. Test both regimes.

Pooled score is 4/8 fixed and 4/8 reconfigurable. Split by regime, fixed scored 0/4 on the new labels and 4/4 on the old ones. Reconfigurable scored 4/4 on the new labels and 0/4 on the old ones. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 168, hidden 336/0/0, outputs 112.
Spike totals, reconfigurable: inputs 168, hidden 336/0/0, outputs 160.

### noisy_small

Aligned labels, plus one extra active input that is not the class.

Fixed 3/4, reconfigurable 3/4. The two passes land in the same place. Reconfiguration does not buy accuracy here. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 108, hidden 216/0/0, outputs 72.
Spike totals, reconfigurable: inputs 108, hidden 216/0/0, outputs 72.

### random_small

Random 4-bit patterns and random labels. There is no class structure.

Fixed 2/8, reconfigurable 1/8. The two passes land in the same place. Reconfiguration does not buy accuracy here. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 135, hidden 270/0/0, outputs 90.
Spike totals, reconfigurable: inputs 135, hidden 270/0/0, outputs 106.

### distinct64

Ten classes on 64 inputs. Each class owns three pixels and shares none. The pixels sit past the eight inputs a reset mux can see.

Fixed 1/10, reconfigurable 8/10. The reconfigurable pass is the one that fits this set. Fixed used 0/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 450, hidden 0/0/0, outputs 0.
Spike totals, reconfigurable: inputs 450, hidden 96/0/0, outputs 32.

### distinct64_3layer

The same disjoint classes through three mux layers. A recruited spike has to cross each layer.

Fixed 1/10, reconfigurable 8/10. The reconfigurable pass is the one that fits this set. Fixed used 0/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 8, 8.

Spike totals, fixed: inputs 630, hidden 0/0/0, outputs 0.
Spike totals, reconfigurable: inputs 630, hidden 144/96/96, outputs 64.

### glyphs64

Ten 8x8 digit drawings. Strokes overlap, so the earliest ink pixel is not private to one class.

Fixed 1/10, reconfigurable 4/10. The reconfigurable pass is the one that fits this set. Fixed used 0/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 3, 0, 0.

Spike totals, fixed: inputs 1785, hidden 0/0/0, outputs 0.
Spike totals, reconfigurable: inputs 1785, hidden 276/0/0, outputs 250.

### glyphs64_noise

Digit drawings plus three random pixels in addresses 0..15. Those addresses are exactly where a reset mux looks, and they change between samples.

Fixed 2/10, reconfigurable 0/10. The reconfigurable pass is worse. It attaches neurons to bits that are not stable from sample to sample. Fixed used 8/8 layer-0 neurons (0 and 0 in the deeper layers). Reconfigurable used 8, 0, 0.

Spike totals, fixed: inputs 2214, hidden 198/0/0, outputs 66.
Spike totals, reconfigurable: inputs 2214, hidden 189/0/0, outputs 51.

### permuted_3layer

Rotated labels again, with three hidden mux layers instead of one.

Fixed 0/4, reconfigurable 4/4. The reconfigurable pass is the one that fits this set. Fixed used 8/8 layer-0 neurons (8 and 8 in the deeper layers). Reconfigurable used 8, 8, 8.

Spike totals, fixed: inputs 84, hidden 168/112/112, outputs 56.
Spike totals, reconfigurable: inputs 84, hidden 168/112/112, outputs 74.

## Where reconfiguration helps

Better on: permuted_small, distinct64, distinct64_3layer, glyphs64, permuted_3layer.

No accuracy gain on: aligned_small, switched_small (pooled; the split is in the section above), noisy_small, random_small.

Worse on: glyphs64_noise.

The gain shows up when the reset mux is aimed at the wrong class, or when the class pixels sit outside the inputs that mux can see. Three layers still carry that gain on the disjoint patterns: every layer is used, and the score matches the one-layer run. Eight neurons cap the disjoint 10-class cases at 8/10. Overlapping digit strokes claim fewer neurons, because several classes share an earliest pixel, and the score drops. Noise in the addresses the reset mux already watches makes the reconfigurable pass worse: a claimed neuron follows a bit that is gone on the test sample. When the labels change halfway through, the pooled score hides the result. The fixed pass keeps the old regime, and the reconfigurable pass keeps the new one.

