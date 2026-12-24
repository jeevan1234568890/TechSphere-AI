import pandas as pd
from pathlib import Path

from modules.knowledge_store import get_test_executions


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
    """Build requirement traceability, including executions linked to test cases.

    Execution history is displayed separately from formal test_result artifacts.
    This deliberately does not change COMPLETE/GAP DETECTED logic; that is the
    next checklist task.
    """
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
        execution_results = []

        for _, test in tests.iterrows():
            test_case_id = str(test["record_id"]).strip()

            linked_results = get_linked_records(
                df, test_case_id, "test_result"
            )
            if not linked_results.empty:
                test_results.extend(
                    linked_results["record_id"].astype(str).tolist()
                )

            # Each execution is retrieved by its exact test_case_id.
            for execution in get_test_executions(test_case_id):
                execution_id, linked_test_case, status, actual_result, executed_at = execution
                execution_results.append(
                    f"{linked_test_case}: {status} "
                    f"(Execution #{execution_id}; {executed_at}) — {actual_result}"
                )

        # Preserve existing formal-evidence rules for this task.
        if tests.empty or len(test_results) < len(tests):
            issues.append("Missing test result")

        design_ids = (
            designs["record_id"].tolist()
            if "record_id" in designs.columns else []
        )
        test_ids = (
            tests["record_id"].tolist()
            if "record_id" in tests.columns else []
        )

        report.append({
            "Requirement": req_id,
            "Description": req["content"],
            "Design": ", ".join(design_ids) or "Missing",
            "Test Cases": ", ".join(test_ids) or "Missing",
            "Test Results": ", ".join(test_results) or "Missing",
            "Execution Results": " | ".join(execution_results) or "No executions recorded",
            "Status": "COMPLETE" if not issues else "GAP DETECTED",
            "Issues": ", ".join(issues) or "None",
        })

    return pd.DataFrame(report)


if __name__ == "__main__":
    result = analyze_traceability(load_records())
    print("\nTECHSPHERE AI - TRACEABILITY REPORT")
    print("=" * 60)
    print(result.to_string(index=False))
