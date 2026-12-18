import pandas as pd
import numpy as np

from pathlib import Path
from scipy.sparse import hstack, csr_matrix

from sklearn.preprocessing import StandardScaler

from sklearn.feature_extraction.text import (
    CountVectorizer,
    TfidfVectorizer
)

from sklearn.linear_model import (
    Perceptron,
    LogisticRegression
)

from sklearn.svm import LinearSVC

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

# Load previously extracted numerical features
train_numerical = pd.read_csv(
    RESULTS_DIR / "numerical_training_features.csv"
)

validation_numerical = pd.read_csv(
    RESULTS_DIR / "numerical_validation_features.csv"
)

# Verify that the number of rows matches
assert len(train_numerical) == len(train)

assert len(validation_numerical) == len(validation)

# Identify constant features using training data
constant_features = train_numerical.columns[
    train_numerical.nunique() <= 1
].tolist()

print("Removing constant features:")

print(constant_features)

# Remove constant features from both datasets
train_numerical = train_numerical.drop(
    columns=constant_features
)

validation_numerical = validation_numerical.drop(
    columns=constant_features
)

print("\nRemaining numerical features:")

print(train_numerical.columns.tolist())

# Standardize numerical features
scaler = StandardScaler()

# Learn scaling parameters from training data only
X_train_numerical = scaler.fit_transform(
    train_numerical
)

# Apply the same scaling to validation data
X_validation_numerical = scaler.transform(
    validation_numerical
)

# Convert numerical features to sparse matrices
X_train_numerical = csr_matrix(
    X_train_numerical
)

X_validation_numerical = csr_matrix(
    X_validation_numerical
)

# Define textual feature extraction techniques
vectorizers = {

    "Bag of Words": CountVectorizer(
        lowercase=True,
        max_features=5000
    ),

    "Word TF-IDF": TfidfVectorizer(
        lowercase=True,
        max_features=5000,
        ngram_range=(1, 2)
    ),

    "Character n-grams": TfidfVectorizer(
        analyzer="char",
        ngram_range=(3, 5),
        lowercase=True,
        max_features=5000
    )
}

# Store experimental results
results = []

# Repeat the experiment for each feature type
for feature_name, vectorizer in vectorizers.items():

    print("\n" + "=" * 60)

    print("Feature representation:", feature_name)

    # Extract textual features from training commands
    X_train_text = vectorizer.fit_transform(
        train["Commandline"]
    )

    # Convert validation commands using the same vocabulary
    X_validation_text = vectorizer.transform(
        validation["Commandline"]
    )

    # Combine textual and numerical features
    X_train_combined = hstack([
        X_train_text,
        X_train_numerical
    ], format="csr")

    X_validation_combined = hstack([
        X_validation_text,
        X_validation_numerical
    ], format="csr")

    # Display matrix dimensions
    print("Combined training matrix:",
          X_train_combined.shape)

    print("Combined validation matrix:",
          X_validation_combined.shape)

    # Define machine learning models
    models = {

        "Perceptron": Perceptron(
            max_iter=1000,
            random_state=42
        ),

        "Logistic Regression": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            random_state=42
        ),

        "Linear SVM": LinearSVC(
            C=1.0,
            class_weight="balanced",
            max_iter=5000,
            random_state=42
        )
    }

    # Train each machine learning model
    for model_name, model in models.items():

        model.fit(
            X_train_combined,
            y_train
        )

        # Predict validation labels
        predictions = model.predict(
            X_validation_combined
        )

        # Calculate confusion matrix values
        tn, fp, fn, tp = confusion_matrix(
            y_validation,
            predictions,
            labels=[0, 1]
        ).ravel()

        # Calculate performance metrics
        accuracy = accuracy_score(
            y_validation,
            predictions
        )

        precision = precision_score(
            y_validation,
            predictions,
            zero_division=0
        )

        recall = recall_score(
            y_validation,
            predictions,
            zero_division=0
        )

        f1 = f1_score(
            y_validation,
            predictions,
            zero_division=0
        )

        # Store experimental results
        results.append({

            "Model": model_name,

            "Features": feature_name + " + Numerical",

            "Accuracy": accuracy,

            "Precision": precision,

            "Recall": recall,

            "F1-score": f1,

            "TN": tn,

            "FP": fp,

            "FN": fn,

            "TP": tp
        })

        # Display current experiment result
        print(
            f"{model_name}: "
            f"F1-score = {f1:.4f}"
        )

# Convert results to a dataframe
results_df = pd.DataFrame(results)

# Sort according to F1-score
results_df = results_df.sort_values(
    by="F1-score",
    ascending=False
)

# Display all nine experiments
print("\nCombined Feature Results:\n")

print(
    results_df.round(4).to_string(index=False)
)

# Save combined feature results
results_df.to_csv(
    RESULTS_DIR / "combined_feature_results.csv",
    index=False
)

# Load previous baseline results
baseline = pd.read_csv(
    RESULTS_DIR / "baseline_reproduced.csv"
)

# Load numerical-only results
numerical = pd.read_csv(
    RESULTS_DIR / "numerical_feature_results.csv"
)

# Combine all results into one table
all_results = pd.concat([
    baseline,
    numerical,
    results_df
], ignore_index=True)

# Sort all experiments
all_results = all_results.sort_values(
    by="F1-score",
    ascending=False
)

# Display the best configurations
print("\nTop 10 Overall Experiments:\n")

print(
    all_results[
        [
            "Model",
            "Features",
            "Accuracy",
            "Precision",
            "Recall",
            "F1-score"
        ]
    ].head(10).round(4).to_string(index=False)
)

# Save overall results
all_results.to_csv(
    RESULTS_DIR / "all_feature_experiment_results.csv",
    index=False
)

# Calculate improvement over baseline
best_baseline = baseline["F1-score"].max()

best_combined = results_df["F1-score"].max()

improvement = (
    best_combined - best_baseline
) * 100

print("\nBest baseline F1:",
      round(best_baseline, 4))

print("Best combined F1:",
      round(best_combined, 4))

print(
    f"F1 improvement: "
    f"{improvement:.2f} percentage points"
)

print("\nResults saved successfully!")