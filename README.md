# design_project_jai

Companion materials for **Jai Aadhithya Ramesh** (2024ACPS0416U) Design Project, BITS Pilani Dubai Campus.

**Topic:** Integrated edge neural accelerator with weight-driven live reconfiguration and verified neuron recruitment & recovery (ZedBoard study + policy engine; ASIC / Compcarta path next).

Scan the QR code on the early slides of the deck, or open this repository:

**https://github.com/jaiaadhithya/design_project_jai**

---

## What’s in here

| Folder | What it is | Slide link |
|--------|------------|------------|
| [`presentation/`](presentation/) | Deck (PPTX + PDF), speaker script, graphs-explained PDF, figures | All slides |
| [`architecture/`](architecture/) | Reconfigurable SNN RTL (arch manager, core, crossbars, mesh) | Idea 1 / apparatus |
| [`zedboard_snn/`](zedboard_snn/) | ZedBoard-oriented RTL + board notes | Hardware target |
| [`reconfig_study/`](reconfig_study/) | ZedBoard corpus sweep RTL, policy, measured results | Reconfig study / policy |
| [`policy_engine/`](policy_engine/) | Standalone keep / hold / undo policy engine | Policy slides |
| [`asic/`](asic/) | CDC constraint sketch for Compcarta / GDS2 path | ASIC tapeout slide |
| [`references/`](references/) | Bibliography matching the deck | References |

Formal Invention Disclosure Form (IDF) documents stay with counsel and are **not** published here.

---

## Quick start

### Read the talk materials
- Deck PDF: [`presentation/JAI_RAMESH_2024ACPS0416U_DESIGNPROJECT.pdf`](presentation/JAI_RAMESH_2024ACPS0416U_DESIGNPROJECT.pdf)
- Speaker notes: [`presentation/PRESENTATION_SCRIPT.md`](presentation/PRESENTATION_SCRIPT.md)
- Graph label cheat sheet (COMP / FATAL / BIOVF / JOVF / …): [`presentation/GRAPHS_EXPLAINED.pdf`](presentation/GRAPHS_EXPLAINED.pdf)

### Architecture RTL
See [`architecture/README.md`](architecture/README.md). Verilog under `architecture/rtl/`.

### ZedBoard reconfigurability study
See [`reconfig_study/README.md`](reconfig_study/README.md) and [`reconfig_study/results/STUDY_RESULTS.md`](reconfig_study/results/STUDY_RESULTS.md).

### Policy engine (Python)
```bash
cd policy_engine
pip install -r requirements.txt
python run_demo.py
```

---

## Author

**Jai Aadhithya Ramesh** · 2024ACPS0416U  
Supervisor: Dr Nilesh Goel, EEE, BITS Pilani Dubai Campus

---

## Licence

Code and figures in this repository are provided for academic / educational use unless a file states otherwise. Third-party papers and patents listed under `references/` remain with their respective rights holders; only citation metadata is reproduced here.
