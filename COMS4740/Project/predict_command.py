import pandas as pd
import numpy as np
import joblib

from pathlib import Path
from scipy.sparse import hstack, csr_matrix

# Locate the saved model
BASE_DIR = Path(__file__).resolve().parent

MODEL_PATH = (
    BASE_DIR / "models" /
    "final_malicious_command_model.joblib"
)

# Load our trained model and preprocessing tools
package = joblib.load(MODEL_PATH)

model = package["model"]

word_vectorizer = package["word_vectorizer"]

char_vectorizer = package["char_vectorizer"]

scaler = package["scaler"]

numerical_columns = package["numerical_columns"]

numerical_weight = package["numerical_weight"]

threshold = package["threshold"]


# Extract the same numerical features
# used during model training
def extract_features(command):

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


# Function to classify a command
def predict_command(command):

    # Extract word-level features
    X_word = word_vectorizer.transform(
        [command]
    )

    # Extract character-level features
    X_char = char_vectorizer.transform(
        [command]
    )

    # Extract numerical features
    numerical = pd.DataFrame([
        extract_features(command)
    ])

    # Keep only the features used during training
    numerical = numerical[numerical_columns]

    # Apply the saved scaler
    X_num = csr_matrix(
        scaler.transform(numerical)
    )

    # Combine all three feature representations
    X_combined = hstack([

        X_word,

        X_char,

        numerical_weight * X_num

    ], format="csr")

    # Obtain the malicious-class probability score
    probability = model.predict_proba(
        X_combined
    )[0, 1]

    # Apply our selected decision threshold
    if probability >= threshold:

        prediction = "MALICIOUS"

    else:

        prediction = "BENIGN"

    return prediction, probability


# Display program information
print("=" * 60)

print("MALICIOUS COMMAND DETECTION SYSTEM")

print("COM S 4740 Final Project")

print("=" * 60)

print("Model: Logistic Regression")

print("Features: Word + Character + Numerical")

print("Decision threshold:", threshold)

print("Enter 'exit' to close the program.")

print("Commands are analyzed as text only.")

print("Predictions are not security guarantees.")


# Allow users to enter multiple commands
while True:

    command = input("\nEnter a Windows command: ")

    if command.strip().lower() == "exit":

        print("Program terminated.")

        break

    if not command.strip():

        print("Please enter a valid command.")

        continue

    prediction, probability = predict_command(
        command
    )

    print("\n" + "-" * 50)

    print("Command:", command)

    print("Prediction:", prediction)

    print(
        f"Malicious probability score: "
        f"{probability * 100:.2f}%"
    )

    print(
        f"Decision threshold: "
        f"{threshold * 100:.0f}%"
    )

    print("-" * 50)