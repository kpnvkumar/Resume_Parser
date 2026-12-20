import os
import pandas as pd


def calculate_accuracy(skill_resumes, skills, dataset_path="resume_dataset.csv"):
    """Return a simple match percentage based on the loaded dataset size.

    The original project called this "accuracy". It compares how many uploaded
    resumes matched the requested skills against the total rows in the dataset.
    """
    if not os.path.exists(dataset_path):
        print(f"Dataset not found at {dataset_path}; skipping accuracy calculation.")
        return 0.0

    data = pd.read_csv(dataset_path)
    total_resumes = len(data)

    matched_files = set()
    for resumes in (skill_resumes or {}).values():
        for name in resumes or []:
            matched_files.add(name)

    matching_resumes = len(matched_files)
    if total_resumes == 0:
        return 0.0
    return (matching_resumes / total_resumes) * 100