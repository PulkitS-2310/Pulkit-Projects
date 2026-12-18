import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from scipy.sparse import hstack, csr_matrix

from sklearn.preprocessing import StandardScaler
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix
)

# Locate project folders
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "processed_data"
RESULTS_DIR = BASE_DIR / "results"

# Load training and validation datasets
train = pd.read_csv(DATA_DIR / "train_70.csv")

validation = pd.read_csv(
    DATA_DIR / "validation_15.csv"
)

# Store correct labels
y_train = train["Label"]
y_validation = validation["Label"]

# Load numerical features
train_num = pd.read_csv(
    RESULTS_DIR / "numerical_training_features.csv"
)

validation_num = pd.read_csv(
    RESULTS_DIR / "numerical_validation_features.csv"
)

# Verify dataset sizes
assert len(train_num) == len(train)
assert len(validation_num) == len(validation)

# Identify and remove constant features
constant_features = train_num.columns[
    train_num.nunique() <= 1
].tolist()

train_num = train_num.drop(
    columns=constant_features
)

validation_num = validation_num.drop(
    columns=constant_features
)

# Standardize numerical features
scaler = StandardScaler()

X_train_num = csr_matrix(
    scaler.fit_transform(train_num)
)

X_validation_num = csr_matrix(
    scaler.transform(validation_num)
)

# Create word-level TF-IDF features
word_vectorizer = TfidfVectorizer(
    lowercase=True,
    max_features=5000,
    ngram_range=(1, 2)
)

X_train_word = word_vectorizer.fit_transform(
    train["Commandline"]
)

X_validation_word = word_vectorizer.transform(
    validation["Commandline"]
)

# Create character-level TF-IDF features
char_vectorizer = TfidfVectorizer(
    analyzer="char",
    lowercase=True,
    max_features=5000,
    ngram_range=(3, 5)
)

X_train_char = char_vectorizer.fit_transform(
    train["Commandline"]
)

X_validation_char = char_vectorizer.transform(
    validation["Commandline"]
)

# Use the best numerical feature weight
numerical_weight = 0.5

# Combine all three feature representations
X_train = hstack([
    X_train_word,
    X_train_char,
    numerical_weight * X_train_num
], format="csr")

X_validation = hstack([
    X_validation_word,
    X_validation_char,
    numerical_weight * X_validation_num
], format="csr")

print("Training matrix:", X_train.shape)
print("Validation matrix:", X_validation.shape)

# Recreate our best tuned model
model = LogisticRegression(
    C=10.0,
    class_weight=None,
    max_iter=1000,
    random_state=42
)

# Train the model
model.fit(X_train, y_train)

# Calculate malicious-class probabilities
probabilities = model.predict_proba(
    X_validation
)[:, 1]

# Verify original performance
original_predictions = model.predict(X_validation)

print("\nOriginal F1-score:",
      round(f1_score(
          y_validation,
          original_predictions
      ), 4))

# Define decision thresholds from 0.05 to 0.95
thresholds = np.round(
    np.arange(0.05, 0.96, 0.05),
    2
)

# Store experimental results
results = []

# Evaluate each threshold
for threshold in thresholds:

    # Convert probabilities into binary labels
    predictions = (
        probabilities >= threshold
    ).astype(int)

    # Calculate confusion matrix
    tn, fp, fn, tp = confusion_matrix(
        y_validation,
        predictions,
        labels=[0, 1]
    ).ravel()

    # Store evaluation metrics
    results.append({

        "Threshold": threshold,

        "Accuracy": accuracy_score(
            y_validation, predictions
        ),

        "Precision": precision_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "Recall": recall_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "F1-score": f1_score(
            y_validation,
            predictions,
            zero_division=0
        ),

        "TN": tn,
        "FP": fp,
        "FN": fn,
        "TP": tp

    })

# Convert results into a dataframe
results_df = pd.DataFrame(results)

# Display all threshold results
print("\nThreshold Tuning Results:\n")

print(
    results_df.round(4).to_string(index=False)
)

# Identify the threshold with the highest F1
best_result = results_df.sort_values(
    by=["F1-score", "Recall"],
    ascending=False
).iloc[0]

print("\nBest Threshold by F1-score:\n")

print(best_result.to_string())

# Find the best threshold that achieves
# at least 80 percent recall
high_recall = results_df[
    results_df["Recall"] >= 0.80
]

if not high_recall.empty:

    best_high_recall = high_recall.sort_values(
        by=["F1-score", "Recall"],
        ascending=False
    ).iloc[0]

    print("\nBest Threshold with Recall >= 80%:\n")

    print(best_high_recall.to_string())

    best_high_recall.to_frame().T.to_csv(
        RESULTS_DIR / "high_recall_threshold.csv",
        index=False
    )

# Save all threshold results
results_df.to_csv(
    RESULTS_DIR / "threshold_tuning_results.csv",
    index=False
)

# Save the best-F1 threshold
best_result.to_frame().T.to_csv(
    RESULTS_DIR / "best_threshold.csv",
    index=False
)

# Create a threshold comparison graph
plt.figure(figsize=(10, 6))

plt.plot(
    results_df["Threshold"],
    results_df["Precision"],
    marker="o",
    label="Precision"
)

plt.plot(
    results_df["Threshold"],
    results_df["Recall"],
    marker="s",
    label="Recall"
)

plt.plot(
    results_df["Threshold"],
    results_df["F1-score"],
    marker="^",
    label="F1-score"
)

# Mark the original threshold
plt.axvline(
    0.5,
    linestyle="--",
    label="Default Threshold"
)

# Mark the best threshold
plt.axvline(
    best_result["Threshold"],
    linestyle=":",
    label="Best F1 Threshold"
)

plt.xlabel("Decision Threshold")
plt.ylabel("Performance Score")
plt.title("Effect of Decision Threshold on Model Performance")

plt.legend()
plt.grid(alpha=0.3)
plt.ylim(0, 1)
plt.tight_layout()

# Save the graph
plt.savefig(
    RESULTS_DIR / "threshold_comparison.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()

print("\nTotal thresholds evaluated:",
      len(results_df))

print("Results and graph saved successfully!")