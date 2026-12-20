
import pandas as pd
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "records.csv"

def load_records():
    """Load the default engineering dataset."""
    if not DATA_FILE.exists():
        raise FileNotFoundError("Engineering dataset not found!")

    return pd.read_csv(DATA_FILE).fillna("")


def get_linked_records(df, record_id, record_type):
    """Find records linked to a particular ID."""
    results = df[df["record_type"] == record_type]

    return results[
        results["related_ids"].apply(
            lambda ids: record_id in [
                item.strip() for item in str(ids).split(",")
            ]
        )
    ]


def analyze_traceability(df=None):
    """Analyse either uploaded records or the default dataset."""

    if df is None:
        df = load_records()

    df = df.fillna("").copy()

    required_columns = [
        "record_id",
        "record_type",
        "related_ids",
        "content"
    ]

    missing = [
        col for col in required_columns if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(missing)}"
        )

    requirements = df[
        df["record_type"].astype(str).str.lower() == "requirement"
    ]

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
            test_results.extend(
                linked_results["record_id"].tolist()
            )

        if tests.empty or len(test_results) < len(tests):
            issues.append("Missing test result")

        report.append({
            "Requirement": req_id,
            "Description": req["content"],
            "Design": ", ".join(designs["record_id"].tolist()) or "Missing",
            "Test Cases": ", ".join(tests["record_id"].tolist()) or "Missing",
            "Test Results": ", ".join(test_results) or "Missing",
            "Status": "COMPLETE" if not issues else "GAP DETECTED",
            "Issues": ", ".join(issues) or "None"
        })

    return pd.DataFrame(report)


if __name__ == "__main__":
    result = analyze_traceability()
    print("\nTECHSPHERE AI - TRACEABILITY REPORT")
    print("=" * 60)
    print(result.to_string(index=False))

