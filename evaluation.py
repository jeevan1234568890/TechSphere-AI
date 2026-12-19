
import pandas as pd
import random
import time
from itertools import product

random.seed(42)


def generate_scenarios():
    scenarios = []

    combinations = list(product([0, 1], repeat=3))

    for i in range(40):
        missing_design, missing_test, missing_result = (
            combinations[i % len(combinations)]
        )

        actual_gap = int(
            missing_design or missing_test or missing_result
        )

        scenarios.append({
            "scenario_id": f"SC-{i+1:03d}",
            "missing_design": missing_design,
            "missing_test": missing_test,
            "missing_result": missing_result,
            "expected_gap": actual_gap
        })

    random.shuffle(scenarios)
    return pd.DataFrame(scenarios)


def proposed_method(row):
    return int(
        row["missing_design"]
        or row["missing_test"]
        or row["missing_result"]
    )


def baseline_method(row):
    return int(row["missing_test"])


def calculate_metrics(actual, predicted):
    tp = sum(
        a == 1 and p == 1
        for a, p in zip(actual, predicted)
    )

    tn = sum(
        a == 0 and p == 0
        for a, p in zip(actual, predicted)
    )

    fp = sum(
        a == 0 and p == 1
        for a, p in zip(actual, predicted)
    )

    fn = sum(
        a == 1 and p == 0
        for a, p in zip(actual, predicted)
    )

    accuracy = (tp + tn) / len(actual)
    precision = tp / (tp + fp) if tp + fp else 0
    recall = tp / (tp + fn) if tp + fn else 0

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    return {
        "Accuracy": round(accuracy * 100, 2),
        "Precision": round(precision * 100, 2),
        "Recall": round(recall * 100, 2),
        "F1 Score": round(f1 * 100, 2),
        "TP": tp,
        "TN": tn,
        "FP": fp,
        "FN": fn
    }


def main():
    data = generate_scenarios()

    development = data.iloc[:30].copy()
    testing = data.iloc[30:].copy()

    actual = testing["expected_gap"].tolist()

    start = time.perf_counter()

    baseline_predictions = [
        baseline_method(row)
        for _, row in testing.iterrows()
    ]

    baseline_time = (
        time.perf_counter() - start
    ) / len(testing) * 1000

    start = time.perf_counter()

    proposed_predictions = [
        proposed_method(row)
        for _, row in testing.iterrows()
    ]

    proposed_time = (
        time.perf_counter() - start
    ) / len(testing) * 1000

    baseline = calculate_metrics(
        actual, baseline_predictions
    )

    proposed = calculate_metrics(
        actual, proposed_predictions
    )

    testing["predicted_gap"] = proposed_predictions
    testing["correct"] = (
        testing["expected_gap"]
        == testing["predicted_gap"]
    )

    data.to_csv(
        "reports/test_scenarios.csv",
        index=False
    )

    testing.to_csv(
        "reports/held_out_results.csv",
        index=False
    )

    results = pd.DataFrame(
        [baseline, proposed],
        index=["Baseline", "Proposed Method"]
    )

    print("\nTECHSPHERE AI - EVALUATION REPORT")
    print("=" * 55)

    print(f"Total scenarios: {len(data)}")
    print(f"Development scenarios: {len(development)}")
    print(f"Held-out test scenarios: {len(testing)}")

    print("\nPERFORMANCE COMPARISON")
    print(results.to_string())

    print("\nAVERAGE RESPONSE TIME")
    print(f"Baseline: {baseline_time:.4f} ms")
    print(f"Proposed: {proposed_time:.4f} ms")

    print("\nHELD-OUT TEST ACCURACY")
    print(
        f"{testing['correct'].mean() * 100:.2f}%"
    )

    print("\nFiles saved in reports/")

    print("Evaluation completed!")


if __name__ == "__main__":
    main()
