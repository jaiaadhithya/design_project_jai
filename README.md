# design_project_jai

Technical materials for **Jai Aadhithya Ramesh** (2024ACPS0416U) Design Project, BITS Pilani Dubai Campus.

**Topic:** Integrated edge neural accelerator with weight-driven live reconfiguration and verified neuron recruitment & recovery (ZedBoard study + policy engine; ASIC / Compcarta path next).

**https://github.com/jaiaadhithya/design_project_jai**

---

## Contents

| Folder | What it is |
|--------|------------|
| [`architecture/`](architecture/) | Reconfigurable SNN RTL (arch manager, core, crossbars, mesh), constraints, architecture diagrams |
| [`zedboard_snn/`](zedboard_snn/) | ZedBoard-oriented RTL + board notes |
| [`reconfig_study/`](reconfig_study/) | ZedBoard corpus sweep RTL, policy, measured results |
| [`policy_engine/`](policy_engine/) | Standalone keep / hold / undo policy engine |
| [`figures/`](figures/) | Verification plots and study figures |
| [`asic/`](asic/) | CDC constraint sketch for Compcarta / GDS2 path |
| [`references/`](references/) | Bibliography with DOIs / patent links |

Formal Invention Disclosure Form (IDF) documents stay with counsel and are **not** published here. This repository does not include the presentation deck or speaker notes.

---

## Quick start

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
