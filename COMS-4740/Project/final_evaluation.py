import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import joblib

from pathlib import Path
from scipy.sparse import hstack, csr_matrix

from sklearn.preprocessing import StandardScaler

from sklearn.feature_extraction.text import (
    CountVectorizer,
    TfidfVectorizer
)

from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    ConfusionMatrixDisplay
)

# Locate project folders
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "processed_data"
RESULTS_DIR = BASE_DIR / "results"
MODELS_DIR = BASE_DIR / "models"

RESULTS_DIR.mkdir(exist_ok=True)
MODELS_DIR.mkdir(exist_ok=True)

# Load training and final testing datasets
train = pd.read_csv(DATA_DIR / "train_70.csv")

test = pd.read_csv(DATA_DIR / "test_15.csv")

# Store correct labels
y_train = train["Label"]
y_test = test["Label"]

print("Training commands:", len(train))
print("Testing commands:", len(test))

print("\nTesting label counts:")
print(y_test.value_counts().sort_index())

# Verify that training and testing commands
# do not contain exact duplicates
overlap = set(train["Commandline"]).intersection(
    set(test["Commandline"])
)

print("\nTraining/test exact overlap:", len(overlap))

assert len(overlap) == 0

# -------------------------------------------------
# STEP 1: Extract numerical features
# -------------------------------------------------

def extract_features(command):

    command = str(command)

    words = command.split()

    length = len(command)

    digits = sum(c.isdigit() for c in command)

    letters = sum(c.isalpha() for c in command)

    uppercase = sum(c.isupper() for c in command)

    lowercase = sum(c.islower() for c in command)

    spaces = sum(c.isspace() for c in command)

    special = sum(
        not c.isalnum() and not c.isspace()
        for c in command
    )

    unique_chars = len(set(command))

    avg_word_length = (
        np.mean([len(word) for word in words])
        if words else 0
    )

    return {

        "Command Length": length,

        "Word Count": len(words),

        "Digit Count": digits,

        "Letter Count": letters,

        "Uppercase Count": uppercase,

        "Lowercase Count": lowercase,

        "Space Count": spaces,

        "Special Character Count": special,

        "Unique Characters": unique_chars,

        "Average Word Length": avg_word_length,

        "Digit Ratio": digits / max(length, 1),

        "Letter Ratio": letters / max(length, 1),

        "Uppercase Ratio":
            uppercase / max(length, 1),

        "Special Character Ratio":
            special / max(length, 1),

        "Unique Character Ratio":
            unique_chars / max(length, 1)
    }


# Extract training numerical features
train_num = pd.DataFrame(
    train["Commandline"]
    .apply(extract_features)
    .tolist()
)

# Extract testing numerical features
test_num = pd.DataFrame(
    test["Commandline"]
    .apply(extract_features)
    .tolist()
)

# Identify constant features using training data
constant_features = train_num.columns[
    train_num.nunique() <= 1
].tolist()

# Remove the same features from both datasets
train_num = train_num.drop(
    columns=constant_features
)

test_num = test_num.drop(
    columns=constant_features
)

numerical_columns = train_num.columns.tolist()

# Standardize numerical features
scaler = StandardScaler()

X_train_num = csr_matrix(
    scaler.fit_transform(train_num)
)

X_test_num = csr_matrix(
    scaler.transform(test_num)
)

# -------------------------------------------------
# STEP 2: Recreate the original baseline
# -------------------------------------------------

bow_vectorizer = CountVectorizer(
    lowercase=True,
    max_features=5000
)

# Learn vocabulary from training data
X_train_bow = bow_vectorizer.fit_transform(
    train["Commandline"]
)

# Transform testing commands
X_test_bow = bow_vectorizer.transform(
    test["Commandline"]
)

# Recreate baseline SVM
baseline_model = LinearSVC(
    C=1.0,
    class_weight="balanced",
    max_iter=5000,
    random_state=42
)

# Train baseline
baseline_model.fit(
    X_train_bow,
    y_train
)

# Predict test labels
baseline_predictions = baseline_model.predict(
    X_test_bow
)

# -------------------------------------------------
# STEP 3: Extract word TF-IDF features
# -------------------------------------------------

word_vectorizer = TfidfVectorizer(
    lowercase=True,
    max_features=5000,
    ngram_range=(1, 2)
)

X_train_word = word_vectorizer.fit_transform(
    train["Commandline"]
)

X_test_word = word_vectorizer.transform(
    test["Commandline"]
)

# -------------------------------------------------
# STEP 4: Extract character n-gram features
# -------------------------------------------------

char_vectorizer = TfidfVectorizer(
    analyzer="char",
    lowercase=True,
    max_features=5000,
    ngram_range=(3, 5)
)

X_train_char = char_vectorizer.fit_transform(
    train["Commandline"]
)

X_test_char = char_vectorizer.transform(
    test["Commandline"]
)

# -------------------------------------------------
# STEP 5: Combine all feature representations
# -------------------------------------------------

numerical_weight = 0.5

X_train = hstack([

    X_train_word,

    X_train_char,

    numerical_weight * X_train_num

], format="csr")

X_test = hstack([

    X_test_word,

    X_test_char,

    numerical_weight * X_test_num

], format="csr")

print("\nFinal training matrix:", X_train.shape)

print("Final testing matrix:", X_test.shape)

# -------------------------------------------------
# STEP 6: Train our frozen final model
# -------------------------------------------------

final_model = LogisticRegression(
    C=10.0,
    class_weight=None,
    max_iter=1000,
    random_state=42
)

final_model.fit(
    X_train,
    y_train
)

# Calculate malicious-class probabilities
test_probabilities = final_model.predict_proba(
    X_test
)[:, 1]

# Use thresholds selected during validation
default_predictions = (
    test_probabilities >= 0.50
).astype(int)

final_predictions = (
    test_probabilities >= 0.35
).astype(int)

high_recall_predictions = (
    test_probabilities >= 0.20
).astype(int)

# -------------------------------------------------
# STEP 7: Evaluate all four configurations
# -------------------------------------------------

predictions = {

    "Baseline SVM + BoW":
        baseline_predictions,

    "Tuned LR (Threshold 0.50)":
        default_predictions,

    "Final LR (Threshold 0.35)":
        final_predictions,

    "High Recall LR (Threshold 0.20)":
        high_recall_predictions
}

results = []

for model_name, prediction in predictions.items():

    # Calculate confusion matrix values
    tn, fp, fn, tp = confusion_matrix(
        y_test,
        prediction,
        labels=[0, 1]
    ).ravel()

    # Calculate performance metrics
    results.append({

        "Model": model_name,

        "Accuracy": accuracy_score(
            y_test, prediction
        ),

        "Precision": precision_score(
            y_test,
            prediction,
            zero_division=0
        ),

        "Recall": recall_score(
            y_test,
            prediction,
            zero_division=0
        ),

        "F1-score": f1_score(
            y_test,
            prediction,
            zero_division=0
        ),

        "TN": tn,

        "FP": fp,

        "FN": fn,

        "TP": tp
    })

# Convert results into a dataframe
results_df = pd.DataFrame(results)

# Display all final testing results
print("\nFINAL TEST RESULTS:\n")

print(
    results_df.round(4).to_string(index=False)
)

# Save results
results_df.to_csv(
    RESULTS_DIR / "final_test_results.csv",
    index=False
)

# -------------------------------------------------
# STEP 8: Compare baseline and final model
# -------------------------------------------------

baseline_f1 = results_df.loc[
    results_df["Model"] == "Baseline SVM + BoW",
    "F1-score"
].iloc[0]

final_f1 = results_df.loc[
    results_df["Model"] == "Final LR (Threshold 0.35)",
    "F1-score"
].iloc[0]

improvement = (
    final_f1 - baseline_f1
) * 100

print("\nBaseline Test F1:", round(baseline_f1, 4))

print("Final Model Test F1:", round(final_f1, 4))

print(
    f"Test F1 improvement: "
    f"{improvement:.2f} percentage points"
)

# -------------------------------------------------
# STEP 9: Generate confusion matrices
# -------------------------------------------------

for index, (model_name, prediction) in enumerate(
    predictions.items()
):

    fig, ax = plt.subplots(figsize=(6, 5))

    ConfusionMatrixDisplay.from_predictions(

        y_test,

        prediction,

        display_labels=[
            "Benign",
            "Malicious"
        ],

        cmap="Blues",

        colorbar=False,

        ax=ax,

        values_format="d"
    )

    plt.title(model_name)

    plt.tight_layout()

    plt.savefig(

        RESULTS_DIR /
        f"final_confusion_matrix_{index + 1}.png",

        dpi=300,

        bbox_inches="tight"
    )

    plt.close()

# -------------------------------------------------
# STEP 10: Generate final performance comparison
# -------------------------------------------------

metrics = [
    "Accuracy",
    "Precision",
    "Recall",
    "F1-score"
]

ax = results_df.set_index("Model")[
    metrics
].plot(

    kind="bar",

    figsize=(13, 7),

    rot=15
)

ax.set_ylabel("Performance Score")

ax.set_title(
    "Final Test Set Model Comparison"
)

ax.set_ylim(0, 1.05)

ax.grid(
    axis="y",
    alpha=0.3
)

plt.tight_layout()

plt.savefig(

    RESULTS_DIR / "final_model_comparison.png",

    dpi=300,

    bbox_inches="tight"
)

plt.close()

# -------------------------------------------------
# STEP 11: Save individual testing predictions
# -------------------------------------------------

prediction_df = test[
    ["Commandline", "Label"]
].copy()

prediction_df["Malicious Probability"] = (
    test_probabilities
)

prediction_df["Baseline Prediction"] = (
    baseline_predictions
)

prediction_df["Final Prediction"] = (
    final_predictions
)

prediction_df["High Recall Prediction"] = (
    high_recall_predictions
)

prediction_df.to_csv(

    RESULTS_DIR / "final_test_predictions.csv",

    index=False
)

# -------------------------------------------------
# STEP 12: Save the trained model and preprocessing
# -------------------------------------------------

model_package = {

    "model": final_model,

    "word_vectorizer": word_vectorizer,

    "char_vectorizer": char_vectorizer,

    "scaler": scaler,

    "numerical_columns": numerical_columns,

    "constant_features": constant_features,

    "numerical_weight": 0.5,

    "threshold": 0.35,

    "high_recall_threshold": 0.20
}

joblib.dump(

    model_package,

    MODELS_DIR / "final_malicious_command_model.joblib"
)

print("\nFinal model saved successfully!")

print("All test results and graphs saved!")