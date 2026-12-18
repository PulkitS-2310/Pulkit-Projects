import pandas as pd
import re

from pathlib import Path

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
    f1_score
)

# Locate the project folders
BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "processed_data"
RESULTS_DIR = BASE_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)

# Load training and validation datasets
train = pd.read_csv(DATA_DIR / "train_70.csv")

validation = pd.read_csv(
    DATA_DIR / "validation_15.csv"
)

# Normalize the commands
def normalize_command(command):

    command = str(command).lower()

    # Replace numerical sequences
    command = re.sub(r"\d+", "<NUM>", command)

    # Remove unnecessary spaces
    command = re.sub(r"\s+", " ", command)

    return command.strip()


# Get normalized training patterns
train_patterns = set(
    train["Commandline"].apply(normalize_command)
)

# Normalize validation commands
validation["Normalized"] = (
    validation["Commandline"].apply(normalize_command)
)

# Remove validation commands with matching patterns
filtered_validation = validation[
    ~validation["Normalized"].isin(train_patterns)
].copy()

# Display dataset information
print("Original validation size:", len(validation))

print("Filtered validation size:",
      len(filtered_validation))

print("Commands removed:",
      len(validation) - len(filtered_validation))

print("\nFiltered validation label counts:")

print(
    filtered_validation["Label"]
    .value_counts()
    .sort_index()
)

# Define the three feature extraction techniques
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

# Store all experimental results
results = []

# Repeat the experiment for each feature type
for feature_name, vectorizer in vectorizers.items():

    # Learn features from training commands only
    X_train = vectorizer.fit_transform(
        train["Commandline"]
    )

    # Convert the original validation dataset
    X_original = vectorizer.transform(
        validation["Commandline"]
    )

    # Convert the filtered validation dataset
    X_filtered = vectorizer.transform(
        filtered_validation["Commandline"]
    )

    # Store the correct labels
    y_train = train["Label"]

    y_original = validation["Label"]

    y_filtered = filtered_validation["Label"]

    # Define the machine learning models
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

    # Train and evaluate each model
    for model_name, model in models.items():

        # Train the model only once
        model.fit(X_train, y_train)

        # Predict original validation commands
        original_predictions = model.predict(
            X_original
        )

        # Predict filtered validation commands
        filtered_predictions = model.predict(
            X_filtered
        )

        # Calculate F1-scores
        original_f1 = f1_score(
            y_original,
            original_predictions
        )

        filtered_f1 = f1_score(
            y_filtered,
            filtered_predictions
        )

        # Store the evaluation results
        results.append({

            "Model": model_name,

            "Features": feature_name,

            "Original Accuracy": accuracy_score(
                y_original,
                original_predictions
            ),

            "Filtered Accuracy": accuracy_score(
                y_filtered,
                filtered_predictions
            ),

            "Original Precision": precision_score(
                y_original,
                original_predictions,
                zero_division=0
            ),

            "Filtered Precision": precision_score(
                y_filtered,
                filtered_predictions,
                zero_division=0
            ),

            "Original Recall": recall_score(
                y_original,
                original_predictions
            ),

            "Filtered Recall": recall_score(
                y_filtered,
                filtered_predictions
            ),

            "Original F1": original_f1,

            "Filtered F1": filtered_f1,

            "F1 Change": filtered_f1 - original_f1
        })

        # Display the F1-score comparison
        print(
            f"{model_name} | {feature_name} | "
            f"Original: {original_f1:.4f} | "
            f"Filtered: {filtered_f1:.4f}"
        )

# Convert results into a dataframe
results_df = pd.DataFrame(results)

# Sort using the filtered F1-score
results_df = results_df.sort_values(
    by="Filtered F1",
    ascending=False
)

# Display the final comparison
print("\nFinal Results:\n")

print(
    results_df[
        [
            "Model",
            "Features",
            "Original F1",
            "Filtered F1",
            "F1 Change"
        ]
    ].round(4).to_string(index=False)
)

# Save the experimental results
results_df.to_csv(
    RESULTS_DIR / "near_duplicate_experiment.csv",
    index=False
)

print("\nResults saved successfully!")