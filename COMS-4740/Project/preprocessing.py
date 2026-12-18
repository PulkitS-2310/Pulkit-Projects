from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
PROCESSED = ROOT / 'processed_data'

def clean_binary(data):
    data = data.copy()
    data['Commandline'] = data['Commandline'].astype('string').str.strip()
    data = data.dropna(subset=['Commandline'])
    data = data[data['Commandline'] != '']
    data = data[data['Label'].isin([0, 2])].copy()
    data['Label'] = data['Label'].map({0: 0, 2: 1}).astype(int)
    return data

def prepare():
    development = pd.concat([clean_binary(pd.read_excel(DATA / f'windows_{part}.xlsx')) for part in ['train', 'dev']], ignore_index=True)
    # Remove conflicting labels before deduplicating.
    conflicts = development.groupby('Commandline')['Label'].nunique()
    combined = development[~development['Commandline'].isin(conflicts[conflicts > 1].index)].drop_duplicates('Commandline').reset_index(drop=True)
    # Preserve original notebook row ordering for reproducibility.
    train_old, dev_old = train_test_split(combined, test_size=.2, random_state=42, stratify=combined['Label'])
    ordered = pd.concat([train_old, dev_old], ignore_index=True)
    train, remaining = train_test_split(ordered, test_size=.3, random_state=123, stratify=ordered['Label'])
    val, test = train_test_split(remaining, test_size=.5, random_state=123, stratify=remaining['Label'])
    PROCESSED.mkdir(exist_ok=True)
    for name, part in [('train_70', train), ('validation_15', val), ('test_15', test)]:
        part.to_csv(PROCESSED / f'{name}.csv', index=False)
        print(name, len(part), part['Label'].value_counts().sort_index().to_dict())
    assert not set(train.Commandline) & set(val.Commandline)
    assert not set(train.Commandline) & set(test.Commandline)
    assert not set(val.Commandline) & set(test.Commandline)
    print('Exact overlap: zero')
    # Audit original test data; do not use it for model selection.
    original_test = clean_binary(pd.read_excel(DATA / 'windows_test.xlsx'))
    counts = original_test.groupby('Commandline')['Label'].nunique()
    bad = counts[counts > 1].index
    unseen = original_test[~original_test.Commandline.isin(bad) & ~original_test.Commandline.isin(development.Commandline)].drop_duplicates('Commandline')
    print('Original test conflicting commands:', len(bad))
    print('Original test unique unseen label counts:', unseen.Label.value_counts().sort_index().to_dict())

if __name__ == '__main__':
    prepare()
