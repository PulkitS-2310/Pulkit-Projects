# Malicious PowerShell and Command-Line Detection

COM S 4740/5740 — Introduction to Machine Learning, Iowa State University

**Team:** Maxim Duncan, Pulkit Saxena, Madhava Nallamilli

A text-only classification research project comparing Perceptron, Logistic Regression and linear SVM on Windows commands from LOTLDetector. The final model combines word-level TF-IDF, character-level TF-IDF and weighted numerical features. Commands are analyzed as text and are never executed.

## Report

[Final project report (PDF)](docs/COMS4740_Final_Report.pdf) — editable LaTeX source and figures are in [docs/latex/](docs/latex/).

- [Final project presentation (PowerPoint)](docs/COMS4740_Final_Presentation.pptx)
- [Original project proposal (PDF)](docs/Project_Proposal.pdf)

## Results

Recorded results from the completed course project (not new runs):

| Configuration | Validation F1 | Reserved test F1 |
|---|---:|---:|
| Reproduced linear SVM + Bag of Words | 69.17% | 70.18% |
| Tuned hybrid Logistic Regression, threshold 0.50 | 76.40% | 82.29% |
| Final Logistic Regression, threshold 0.35 | 77.40% | 83.04% |
| Alternative high-recall threshold 0.20 | 75.18% | 82.05% |

The final model achieved 97.62% test accuracy, 82.83% precision and 83.25% recall. False alarms fell from 123 to 34, while missed malicious examples increased from 24 to 33. The reserved test partition was drawn from a previously explored data pool, not an independent external dataset; these are single-split results. The classifier is a research prototype, not a security guarantee.

## Setup (Python 3.12 or 3.13)

Clone or extract the repository, open it in VS Code, and open a terminal in its root.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

If activation is unavailable on Windows, use `.\.venv\Scripts\python.exe` in place of `python` in the commands below. Requirements are pinned to the versions recorded in the original project virtual environment. The archived Colab export is historical reference only and depends on Colab; it is not part of the local workflow.

## Dataset

Follow [data/README.md](data/README.md) to place the three original Excel files into `data/`. Raw data and command-level generated artifacts are not included in this GitHub-oriented package. The original project ZIP remains your source copy.

## Reproduce experiments

Run the commands in order:

```bash
python setup_check.py
python preprocessing.py
python baseline.py
python near_duplicate_analysis.py
python near_duplicate_experiment.py
python numerical_features.py
python combined_features.py
python hyperparameter_tuning.py
python threshold_tuning.py
python final_evaluation.py
python generate_interactive_graphs.py
```

Hyperparameter tuning runs 256 configurations and may take time. The final-evaluation script reconstructs the frozen configuration selected in the original experiments; it is not an automatic selector for a different dataset or a changed tuning winner. Keep the reserved test set out of tuning. Results can differ slightly across environments. Expected split sizes: 13,127 training, 2,813 validation, 2,813 testing.

## Demo and graphs

After final evaluation, run:

```bash
python predict_command.py
```

Enter command text and type `exit` to quit. Load only model files you generated or trust.

Open `results/interactive_dashboard.html` in a browser for interactive plots. To export individual HTML charts and PNG views:

```bash
python generate_interactive_graphs_export.py
```

PNG export additionally requires a working Chrome/Chromium installation accessible to Kaleido. Generated files go into `results/interactive_graphs/` and `results/report_figures/`.

## Project structure

- `preprocessing.py`, `setup_check.py`: dataset preparation and setup verification.
- `baseline.py`, `near_duplicate_*.py`: baseline and similarity diagnostics.
- `numerical_features.py`, `combined_features.py`: feature experiments.
- `hyperparameter_tuning.py`, `threshold_tuning.py`: validation-based tuning.
- `final_evaluation.py`, `predict_command.py`: frozen-model evaluation and interactive demo.
- `generate_interactive_graphs*.py`: visualization and export.
- `docs/`: final report PDF, editable LaTeX source with figures, final presentation, and project proposal.
- `archive/`: original Colab export (private notebook link removed), for historical reference.
- `reference_results/`: aggregate CSV results preserved from the completed project; no individual command strings.
- `data/`, `processed_data/`, `models/`, `results/`: local data and outputs (generated or supplied locally; ignored by Git).

## Dataset attribution

Zhu et al., *LOTLDetector: Living off the land attacks detection system based on feature fusion*, Cybersecurity, DOI: https://doi.org/10.1186/s42400-025-00531-w.

No dataset license or project-code license is asserted here. Confirm the source terms, course policy and team permission before publishing publicly.
