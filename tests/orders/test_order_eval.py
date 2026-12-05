"""Evaluation test suite running 10+ sample orders and verifying expected flags."""

import json
from pathlib import Path

import pytest

from orderlens.orders.engine import OrderCheckEngine


@pytest.mark.asyncio
async def test_order_evaluation_suite(test_engine: OrderCheckEngine) -> None:
    orders_dir = Path(__file__).parent
    order_files = sorted(orders_dir.glob("*.json"))

    assert len(order_files) >= 10, f"Expected at least 10 sample orders, found {len(order_files)}"

    summary_rows: list[dict[str, str]] = []
    failures: list[str] = []

    for fpath in order_files:
        with open(fpath, encoding="utf-8") as f:
            data = json.load(f)

        order_id = data.get("id", fpath.stem)
        name = data.get("name", fpath.stem)
        description = data["description"]
        expected_overall = data.get("expected_overall_status", "ok")
        expected_checks = data.get("expected_checks", {})

        # Run order pre-check
        result = await test_engine.run_precheck(description, order_id=order_id)
        actual_overall = result["overall_status"]

        passed = True
        error_notes = []

        if actual_overall != expected_overall:
            passed = False
            error_notes.append(
                f"Overall status: expected '{expected_overall}', got '{actual_overall}'"
            )

        actual_checks_map = {c["check_type"]: c["status"] for c in result["checks"]}
        for chk_name, exp_status in expected_checks.items():
            act_status = actual_checks_map.get(chk_name)
            if act_status != exp_status:
                passed = False
                error_notes.append(
                    f"Check '{chk_name}': expected '{exp_status}', got '{act_status}'"
                )

        # Extra assertions specifically for the screenshot combo order (order-11)
        if order_id == "order-11":
            if result["confidence"] not in ("medium", "low"):
                passed = False
                error_notes.append(
                    f"Confidence should be <= medium when material is missing, got '{result['confidence']}'"
                )
            if result["engineer_view"]["recommendation"] != "Hold":
                passed = False
                error_notes.append(
                    f"Recommendation should be 'Hold', got '{result['engineer_view']['recommendation']}'"
                )
            top_fixes = result["customer_view"]["top_fixes"]
            fix_texts = [tf["what_to_do"].strip().lower() for tf in top_fixes]
            if len(fix_texts) != len(set(fix_texts)):
                passed = False
                error_notes.append("Duplicate fixes found in customer_view.top_fixes")
            if len(top_fixes) != 3:
                passed = False
                error_notes.append(f"Expected 3 top fixes for order-11, got {len(top_fixes)}")

        status_label = "PASS" if passed else "FAIL"
        summary_rows.append(
            {
                "id": order_id,
                "name": name[:40],
                "expected": expected_overall,
                "actual": actual_overall,
                "result": status_label,
            }
        )

        if not passed:
            failures.append(f"Order [{order_id}] {name}: " + "; ".join(error_notes))

    print("\n" + "=" * 86)
    print("ORDERLENS EVALUATION SUITE: SAMPLE ORDERS BENCHMARK")
    print("-" * 86)
    print(f"{'ID':<10} {'ORDER NAME':<42} {'EXPECTED':<10} {'ACTUAL':<10} {'RESULT':<6}")
    print("-" * 86)
    for r in summary_rows:
        print(
            f"{r['id']:<10} {r['name']:<42} {r['expected']:<10} {r['actual']:<10} {r['result']:<6}"
        )
    print("=" * 86)
    total = len(summary_rows)
    passed_count = sum(1 for r in summary_rows if r["result"] == "PASS")
    failed_count = total - passed_count
    print(f"Total: {total} | Passed: {passed_count} | Failed: {failed_count}")
    print("=" * 86 + "\n")

    assert not failures, f"{failed_count} order(s) failed evaluation:\n" + "\n".join(failures)
