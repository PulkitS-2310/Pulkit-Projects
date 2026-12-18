import pandas as pd
import numpy as np

from pathlib import Path

from sklearn.preprocessing import StandardScaler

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

# Function to extract numerical features
def extract_features(command):

    command = str(command)

    # Divide the command into individual words
    words = command.split()

    # Calculate the total command length
    length = len(command)

    # Count numerical characters
    digits = sum(c.isdigit() for c in command)

    # Count alphabetical characters
    letters = sum(c.isalpha() for c in command)

    # Count uppercase characters
    uppercase = sum(c.isupper() for c in command)

    # Count lowercase characters
    lowercase = sum(c.islower() for c in command)

    # Count whitespace characters
    spaces = sum(c.isspace() for c in command)

    # Count special characters
    special = sum(
        not c.isalnum() and not c.isspace()
        for c in command
    )

    # Count the number of unique characters
    unique_chars = len(set(command))

    # Calculate average word length
    avg_word_length = (
        np.mean([len(word) for word in words])
        if words else 0
    )

    # Return all numerical features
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

        "Uppercase Ratio": uppercase / max(length, 1),

        "Special Character Ratio":
            special / max(length, 1),

        "Unique Character Ratio":
            unique_chars / max(length, 1)
    }

# Extract numerical features from training commands
X_train = pd.DataFrame(
    train["Commandline"]
    .apply(extract_features)
    .tolist()
)

# Extract numerical features from validation commands
X_validation = pd.DataFrame(
    validation["Commandline"]
    .apply(extract_features)
    .tolist()
)

# Store correct labels
y_train = train["Label"]
y_validation = validation["Label"]

# Display feature information
print("Training feature matrix:", X_train.shape)

print("Validation feature matrix:",
      X_validation.shape)

print("\nExtracted features:")

print(X_train.columns.tolist())

# Identify features that have no variation
constant_features = X_train.columns[
    X_train.nunique() <= 1
].tolist()

print("\nConstant features:")
print(constant_features)

# Save the extracted features
X_train.to_csv(
    RESULTS_DIR / "numerical_training_features.csv",
    index=False
)

X_validation.to_csv(
    RESULTS_DIR / "numerical_validation_features.csv",
    index=False
)

# Standardize the numerical features
scaler = StandardScaler()

# Learn scaling parameters from training data only
X_train_scaled = scaler.fit_transform(X_train)

# Apply the same scaling to validation data
X_validation_scaled = scaler.transform(
    X_validation
)

# Define the three machine learning models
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

# Store experimental results
results = []

# Train and evaluate each model
for model_name, model in models.items():

    # Train the model
    model.fit(X_train_scaled, y_train)

    # Predict validation labels
    predictions = model.predict(
        X_validation_scaled
    )

    # Calculate performance metrics
    results.append({

        "Model": model_name,

        "Features": "Numerical Features",

        "Accuracy": accuracy_score(
            y_validation,
            predictions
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
        )
    })

# Convert results into a dataframe
results_df = pd.DataFrame(results)

# Sort according to F1-score
results_df = results_df.sort_values(
    by="F1-score",
    ascending=False
)

# Display results
print("\nNumerical Feature Results:\n")

print(
    results_df.round(4).to_string(index=False)
)

# Save results
results_df.to_csv(
    RESULTS_DIR / "numerical_feature_results.csv",
    index=False
)

print("\nResults saved successfully!")