import pandas as pd

from pathlib import Path
from itertools import product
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
    confusion_matrix
)

# Locate project folders
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "processed_data"
RESULTS_DIR = BASE_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)

# Load training and validation datasets
train = pd.read_csv(DATA_DIR / "train_70.csv")

validation = pd.read_csv(
    DATA_DIR / "validation_15.csv"
)

# Store correct labels
y_train = train["Label"]
y_validation = validation["Label"]

# Load previously extracted numerical features
train_num = pd.read_csv(
    RESULTS_DIR / "numerical_training_features.csv"
)

validation_num = pd.read_csv(
    RESULTS_DIR / "numerical_validation_features.csv"
)

# Verify dataset sizes
assert len(train_num) == len(train)
assert len(validation_num) == len(validation)

# Identify constant numerical features
constant_features = train_num.columns[
    train_num.nunique() <= 1
].tolist()

# Remove constant features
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

# Define textual feature representations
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

# Store extracted textual features
text_features = {}

# Extract textual features
for name, vectorizer in vectorizers.items():

    print("Extracting:", name)

    # Learn vocabulary using training data only
    X_train_text = vectorizer.fit_transform(
        train["Commandline"]
    )

    # Transform validation data
    X_validation_text = vectorizer.transform(
        validation["Commandline"]
    )

    text_features[name] = (
        X_train_text,
        X_validation_text
    )

# Combine word TF-IDF and character n-grams
X_train_hybrid = hstack([

    text_features["Word TF-IDF"][0],

    text_features["Character n-grams"][0]

], format="csr")

X_validation_hybrid = hstack([

    text_features["Word TF-IDF"][1],

    text_features["Character n-grams"][1]

], format="csr")

# Store the new hybrid representation
text_features["Word + Character"] = (
    X_train_hybrid,
    X_validation_hybrid
)

# Define hyperparameter values
C_values = [0.01, 0.1, 1.0, 10.0]

numerical_weights = [0.0, 0.1, 0.5, 1.0]

class_weights = [None, "balanced"]

model_names = [
    "Logistic Regression",
    "Linear SVM"
]

# Calculate total number of experiments
total_experiments = (
    len(text_features)
    * len(C_values)
    * len(numerical_weights)
    * len(class_weights)
    * len(model_names)
)

print("\nTotal experiments:", total_experiments)

# Store experimental results
results = []

experiment_number = 0

# Repeat experiments for each feature representation
for feature_name, matrices in text_features.items():

    X_train_text, X_validation_text = matrices

    # Experiment with numerical feature weights
    for weight in numerical_weights:

        # Weight zero means textual features only
        if weight == 0:

            X_train = X_train_text
            X_validation = X_validation_text

        else:

            # Combine weighted numerical features
            X_train = hstack([
                X_train_text,
                weight * X_train_num
            ], format="csr")

            X_validation = hstack([
                X_validation_text,
                weight * X_validation_num
            ], format="csr")

        # Try every parameter combination
        for model_name, C, class_weight in product(
            model_names,
            C_values,
            class_weights
        ):

            experiment_number += 1

            # Create Logistic Regression model
            if model_name == "Logistic Regression":

                model = LogisticRegression(
                    C=C,
                    max_iter=1000,
                    class_weight=class_weight,
                    random_state=42
                )

            # Create Linear SVM model
            else:

                model = LinearSVC(
                    C=C,
                    max_iter=5000,
                    class_weight=class_weight,
                    random_state=42
                )

            # Train the model
            model.fit(X_train, y_train)

            # Predict validation commands
            predictions = model.predict(
                X_validation
            )

            # Calculate performance metrics
            accuracy = accuracy_score(
                y_validation, predictions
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

            # Calculate confusion matrix
            tn, fp, fn, tp = confusion_matrix(
                y_validation,
                predictions,
                labels=[0, 1]
            ).ravel()

            # Store current experimental results
            results.append({

                "Model": model_name,

                "Features": feature_name,

                "C": C,

                "Numerical Weight": weight,

                "Class Weight": (
                    "None"
                    if class_weight is None
                    else class_weight
                ),

                "Accuracy": accuracy,

                "Precision": precision,

                "Recall": recall,

                "F1-score": f1,

                "TN": tn,

                "FP": fp,

                "FN": fn,

                "TP": tp

            })

            # Display current experiment progress
            print(
                f"[{experiment_number}/"
                f"{total_experiments}] "
                f"{model_name} | "
                f"{feature_name} | "
                f"C={C} | "
                f"Weight={weight} | "
                f"Class={class_weight} | "
                f"F1={f1:.4f}",
                flush=True
            )

        # Save intermediate results
        pd.DataFrame(results).to_csv(
            RESULTS_DIR / "tuning_progress.csv",
            index=False
        )

# Convert experimental results into a dataframe
results_df = pd.DataFrame(results)

# Sort according to F1-score
results_df = results_df.sort_values(
    by=["F1-score", "Recall"],
    ascending=False
)

# Save all tuning results
results_df.to_csv(
    RESULTS_DIR / "hyperparameter_tuning_results.csv",
    index=False
)

# Display top 10 configurations
print("\nTop 10 Tuned Configurations:\n")

print(
    results_df.head(10)
    .round(4)
    .to_string(index=False)
)

# Identify the best configuration
best_model = results_df.iloc[0]

print("\nBest Tuned Configuration:\n")

print(best_model.to_string())

# Save the best configuration
results_df.head(1).to_csv(
    RESULTS_DIR / "best_tuned_configuration.csv",
    index=False
)

# Load original baseline results
baseline = pd.read_csv(
    RESULTS_DIR / "baseline_reproduced.csv"
)

best_baseline = baseline["F1-score"].max()

best_tuned = best_model["F1-score"]

# Calculate improvement over baseline
improvement = (
    best_tuned - best_baseline
) * 100

print("\nBest baseline F1:",
      round(best_baseline, 4))

print("Best tuned F1:",
      round(best_tuned, 4))

print(
    f"F1 improvement: "
    f"{improvement:.2f} percentage points"
)

print("\nTotal completed experiments:",
      len(results_df))

print("\nResults saved successfully!")