import pandas as pd
import re

from pathlib import Path

# Locate the project folder
BASE_DIR = Path(__file__).resolve().parent

# Locate the processed datasets
DATA_DIR = BASE_DIR / "processed_data"

# Load training and validation datasets
train = pd.read_csv(DATA_DIR / "train_70.csv")
validation = pd.read_csv(DATA_DIR / "validation_15.csv")

# Function to normalize commands
def normalize_command(command):

    # Convert the command to lowercase
    command = str(command).lower()

    # Replace numerical sequences with a common placeholder
    command = re.sub(r"\d+", "<NUM>", command)

    # Replace multiple spaces with a single space
    command = re.sub(r"\s+", " ", command)

    # Remove unnecessary spaces
    return command.strip()


# Normalize training commands
train["Normalized"] = train["Commandline"].apply(
    normalize_command
)

# Normalize validation commands
validation["Normalized"] = validation["Commandline"].apply(
    normalize_command
)

# Store unique normalized training commands
train_patterns = set(train["Normalized"])

# Store unique normalized validation commands
validation_patterns = set(validation["Normalized"])

# Find patterns shared between both datasets
overlap = train_patterns.intersection(validation_patterns)

# Find validation commands with matching training patterns
near_duplicates = validation[
    validation["Normalized"].isin(train_patterns)
].copy()

# Display results
print("Training commands:", len(train))

print("Validation commands:", len(validation))

print("Unique training patterns:", len(train_patterns))

print("Unique validation patterns:", len(validation_patterns))

print("Shared normalized patterns:", len(overlap))

print("Potential near-duplicate validation commands:",
      len(near_duplicates))

# Calculate the percentage of affected validation commands
percentage = len(near_duplicates) / len(validation) * 100

print(f"Potential near-duplicate percentage: {percentage:.2f}%")

# Examine affected commands by class
print("\nNear-duplicates by label:")

print(near_duplicates["Label"].value_counts().sort_index())

# Save results
RESULTS_DIR = BASE_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)

near_duplicates.to_csv(
    RESULTS_DIR / "near_duplicate_analysis.csv",
    index=False
)

print("\nResults saved successfully!")