
import pandas as pd
from pathlib import Path


DATA_FILE = Path(__file__).resolve().parent.parent / "records.csv"

def load_records():
    """Load engineering records from CSV."""
    if not DATA_FILE.exists():
        raise FileNotFoundError("Engineering dataset not found!")

    df = pd.read_csv(DATA_FILE).fillna("")
    return df


def get_linked_records(df, record_id, record_type):
    """Find records linked to a particular ID."""

    normalized_types = (
        df["record_type"]
        .astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"[\s-]+", "_", regex=True)
    )

    expected_type = (
        record_type.strip()
        .lower()
        .replace(" ", "_")
        .replace("-", "_")
    )

    results = df[normalized_types == expected_type]

    return results[
        results["related_ids"].apply(
            lambda ids: record_id in [
                item.strip()
                for item in str(ids).split(",")
            ]
        )
    ]


def analyze_traceability(df):
    df = df.fillna("")
    normalized_types = (
    df["record_type"]
    .astype(str)
    .str.strip()
    .str.lower()
    .str.replace(r"[\s-]+", "_", regex=True)
)

    requirements = df[normalized_types == "requirement"]

    report = []

    for _, req in requirements.iterrows():
        req_id = req["record_id"]

        designs = get_linked_records(df, req_id, "design")
        tests = get_linked_records(df, req_id, "test_case")

        issues = []

        if designs.empty:
            issues.append("Missing design")

        if tests.empty:
            issues.append("Missing test case")

        test_results = []

        for _, test in tests.iterrows():
            linked_results = get_linked_records(
                df, test["record_id"], "test_result"
            )

            if not linked_results.empty:
                test_results.extend(
                    linked_results["record_id"].tolist()
                )

        if tests.empty or len(test_results) < len(tests):
            issues.append("Missing test result")

        design_ids = designs["record_id"].tolist() if "record_id" in designs.columns else []
        test_ids = tests["record_id"].tolist() if "record_id" in tests.columns else []
        report.append({
            "Requirement": req_id,
            "Description": req["content"],
            "Design": ", ".join(design_ids) or "Missing",
            "Test Cases": ", ".join(test_ids) or "Missing",
            "Test Results": ", ".join(test_results) or "Missing",
            "Status": "COMPLETE" if not issues else "GAP DETECTED",
            "Issues": ", ".join(issues) or "None"
        })

    return pd.DataFrame(report)


if __name__ == "__main__":
    result = analyze_traceability(load_records())
    print("\nTECHSPHERE AI - TRACEABILITY REPORT")
    print("=" * 60)
    print(result.to_string(index=False))
