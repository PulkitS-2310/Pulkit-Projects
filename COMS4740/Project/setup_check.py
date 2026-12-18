import sys
from pathlib import Path
import pandas as pd
import numpy as np
import sklearn
print('Python:', sys.version)
print('Pandas:', pd.__version__)
print('NumPy:', np.__version__)
print('scikit-learn:', sklearn.__version__)
for part in ['train', 'dev', 'test']:
    path = Path(__file__).resolve().parent / 'data' / f'windows_{part}.xlsx'
    df = pd.read_excel(path)
    print(path.name, df.shape, df.columns.tolist())
    print(df.Label.value_counts().sort_index())
print('Setup check passed.')
