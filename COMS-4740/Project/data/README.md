# Dataset setup

This repository does not redistribute the LOTLDetector dataset. Obtain the Windows dataset from the upstream LOTLDetector project (paper: https://doi.org/10.1186/s42400-025-00531-w), respecting the source terms, or copy the original files from your course project archive into this folder:

- `windows_train.xlsx`
- `windows_dev.xlsx`
- `windows_test.xlsx`

Each file must contain `Commandline` and `Label` columns using the original labels 0 (benign), 1 (suspicious), 2 (malicious). Do not substitute already remapped labels. Run `python setup_check.py` and `python preprocessing.py` from the project root. Dataset files are ignored by Git. Commands are treated strictly as text.
