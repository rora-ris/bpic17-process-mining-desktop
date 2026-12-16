"""Unit, dataset, and GUI tests for Case Attribute Filtering (Requirement #3)."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from src.analyzer import (
    analyze_exercise_11_7,
    analyze_exercise_11_15,
    analyze_exercise_11_18,
    analyze_exercise_11_22,
    analyze_overview,
    build_filtered_context,
    compute_activity_case_stats,
    compute_dfg_data,
    compute_resource_stats,
    compute_timeline_stats,
    compute_variants_data,
    evaluate_custom_filter,
    inspect_case_attributes,
)
from src.core import load_and_validate_xes
from src.gui import FullAnalysisBundle, MainWindow, _compute_case_category_tags


SAMPLE_XES = """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0" xes.features="nested-attributes" xmlns="http://www.xes-standard.org/">
  <trace>
    <string key="concept:name" value="C1"/>
    <string key="AMOUNT_REQ" value="5000"/>
    <float key="SCORE" value="1.5"/>
    <string key="LOAN_GOAL" value="Car"/>
    <date key="REG_DATE" value="2011-10-01T08:00:00.000+02:00"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-01T08:00:00.000+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_DECLINED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-01T09:00:00.000+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C2"/>
    <string key="AMOUNT_REQ" value="10000"/>
    <float key="SCORE" value="2.5"/>
    <string key="LOAN_GOAL" value="Home improvement"/>
    <date key="REG_DATE" value="2011-10-02T08:00:00.000+02:00"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-02T08:00:00.000+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_APPROVED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-02T10:00:00.000+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C3"/>
    <string key="AMOUNT_REQ" value="15000"/>
    <float key="SCORE" value="3.5"/>
    <string key="LOAN_GOAL" value="Car"/>
    <date key="REG_DATE" value="2011-10-03T08:00:00.000+02:00"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-03T08:00:00.000+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_PARTLYSUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-03T08:05:00.000+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_DECLINED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-03T09:00:00.000+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C4"/>
    <string key="AMOUNT_REQ" value="20000"/>
    <float key="SCORE" value="4.5"/>
    <string key="LOAN_GOAL" value="Existing loan takeover"/>
    <date key="REG_DATE" value="2011-10-04T08:00:00.000+02:00"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-04T08:00:00.000+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="A_APPROVED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-04T11:00:00.000+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C5"/>
    <string key="AMOUNT_REQ" value="25000"/>
    <float key="SCORE" value="5.0"/>
    <string key="LOAN_GOAL" value="car"/>
    <date key="REG_DATE" value="2011-10-05T08:00:00.000+02:00"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-05T08:00:00.000+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C6"/>
    <string key="LOAN_GOAL" value="Other"/>
    <event>
      <string key="concept:name" value="A_SUBMITTED"/>
      <string key="lifecycle:transition" value="COMPLETE"/>
      <date key="time:timestamp" value="2011-10-06T08:00:00.000+02:00"/>
    </event>
  </trace>
</log>
"""


def _make_bundle(ctx) -> FullAnalysisBundle:
    ov = analyze_overview(ctx)
    r117 = analyze_exercise_11_7(ctx)
    r1115 = analyze_exercise_11_15(ctx)
    r1118 = analyze_exercise_11_18(ctx, res_1115=r1115)
    r1122 = analyze_exercise_11_22(ctx)
    dfg = compute_dfg_data(ctx)
    variants = compute_variants_data(ctx)
    res_stats = compute_resource_stats(ctx)
    tl_stats = compute_timeline_stats(ctx, variants_res=variants, resource_res=res_stats)
    tags = _compute_case_category_tags(ov, r117, r1115, r1118, r1122)
    return FullAnalysisBundle(
        context=ctx,
        report=ctx.report,
        overview=ov,
        ex117=r117,
        ex1115=r1115,
        ex1118=r1118,
        ex1122=r1122,
        dfg=dfg,
        variants=variants,
        resource_stats=res_stats,
        timeline_stats=tl_stats,
        case_category_tags=tags,
    )


@pytest.fixture(scope="module")
def sample_ctx(tmp_path_factory):
    xes_path = tmp_path_factory.mktemp("case_attr") / "sample.xes"
    xes_path.write_text(SAMPLE_XES, encoding="utf-8")
    ctx, report = load_and_validate_xes(str(xes_path))
    assert report.is_valid and ctx is not None
    return ctx


def test_inspect_case_attributes_detects_numeric_only(sample_ctx):
    infos = {i.display_name: i for i in inspect_case_attributes(sample_ctx)}
    # Non-numeric attributes (LOAN_GOAL, REG_DATE) are excluded
    assert set(infos.keys()) == {"AMOUNT_REQ", "SCORE"}

    # String-encoded numeric attribute (BPIC 2012 style) must be detected with bounds
    assert infos["AMOUNT_REQ"].min_value == 5000.0
    assert infos["AMOUNT_REQ"].max_value == 25000.0
    assert infos["AMOUNT_REQ"].non_null_cases == 5

    # Native float attribute
    assert infos["SCORE"].min_value == 1.5
    assert infos["SCORE"].max_value == 5.0


def test_case_attribute_numeric_between_exact_and_comparisons(sample_ctx):
    # Inclusive range 10000..20000 -> C2, C3, C4 (C6 missing AMOUNT_REQ excluded)
    res_between = evaluate_custom_filter(
        sample_ctx,
        "case_attribute",
        case_attr_name="AMOUNT_REQ",
        case_attr_mode="between",
        case_attr_min=10000,
        case_attr_max=20000,
    )
    assert res_between.filter_level == "case"
    assert res_between.matching_case_count == 3
    assert set(res_between.case_summary_df["case_id"]) == {"C2", "C3", "C4"}
    # All events of C2(2) + C3(3) + C4(2) = 7 events preserved
    assert res_between.matching_event_count == 7

    sub_ctx = build_filtered_context(sample_ctx, res_between.case_summary_df["case_id"].tolist())
    assert len(sub_ctx.df) == 7
    stats = compute_activity_case_stats(sub_ctx, "A_APPROVED")
    assert stats.matching_cases == 2
    assert stats.total_cases == 3
    assert stats.percentage == pytest.approx(66.666666, rel=1e-4)

    # Exact numeric value == 10000 -> C2 only
    res_exact = evaluate_custom_filter(
        sample_ctx,
        "case_attribute",
        case_attr_name="case:AMOUNT_REQ",
        case_attr_mode="exact",
        case_attr_value=10000,
    )
    assert res_exact.case_summary_df["case_id"].tolist() == ["C2"]

    # Comparison operators
    assert set(
        evaluate_custom_filter(sample_ctx, "case_attribute", case_attr_name="AMOUNT_REQ", case_attr_mode="gte", case_attr_value=20000)
        .case_summary_df["case_id"]
    ) == {"C4", "C5"}
    assert set(
        evaluate_custom_filter(sample_ctx, "case_attribute", case_attr_name="AMOUNT_REQ", case_attr_mode="gt", case_attr_value=20000)
        .case_summary_df["case_id"]
    ) == {"C5"}
    assert set(
        evaluate_custom_filter(sample_ctx, "case_attribute", case_attr_name="AMOUNT_REQ", case_attr_mode="lte", case_attr_value=10000)
        .case_summary_df["case_id"]
    ) == {"C1", "C2"}
    assert set(
        evaluate_custom_filter(sample_ctx, "case_attribute", case_attr_name="AMOUNT_REQ", case_attr_mode="lt", case_attr_value=10000)
        .case_summary_df["case_id"]
    ) == {"C1"}


def test_case_attribute_validation_errors(sample_ctx):
    with pytest.raises(ValueError, match="maksimum"):
        evaluate_custom_filter(
            sample_ctx,
            "case_attribute",
            case_attr_name="AMOUNT_REQ",
            case_attr_mode="between",
            case_attr_min=20000,
            case_attr_max=10000,
        )

    with pytest.raises(ValueError, match="tidak ditemukan"):
        evaluate_custom_filter(
            sample_ctx,
            "case_attribute",
            case_attr_name="NON_EXISTENT",
            case_attr_mode="between",
            case_attr_min=0,
            case_attr_max=10,
        )

    with pytest.raises(ValueError, match="bertipe tanggal"):
        evaluate_custom_filter(
            sample_ctx,
            "case_attribute",
            case_attr_name="REG_DATE",
            case_attr_mode="between",
            case_attr_min=0,
            case_attr_max=10,
        )

    with pytest.raises(ValueError, match="tidak memiliki nilai numerik"):
        evaluate_custom_filter(
            sample_ctx,
            "case_attribute",
            case_attr_name="LOAN_GOAL",
            case_attr_mode="between",
            case_attr_min=0,
            case_attr_max=10,
        )


def test_bpic_2012_amount_req_requirement():
    bpic12_path = os.path.join("data", "BPI_Challenge_2012.xes.gz")
    if not os.path.exists(bpic12_path):
        pytest.skip("data/BPI_Challenge_2012.xes.gz not present")

    ctx, report = load_and_validate_xes(bpic12_path)
    assert report.is_valid and ctx is not None

    res_range = evaluate_custom_filter(
        ctx,
        "case_attribute",
        case_attr_name="AMOUNT_REQ",
        case_attr_mode="between",
        case_attr_min=10000,
        case_attr_max=20000,
    )
    assert res_range.matching_case_count == 4370
    assert res_range.matching_event_count == 97740

    sub_ctx = build_filtered_context(ctx, res_range.case_summary_df["case_id"].tolist())
    approved_stats = compute_activity_case_stats(sub_ctx, "A_APPROVED")
    assert approved_stats.matching_cases == 925
    assert approved_stats.total_cases == 4370
    assert approved_stats.percentage == pytest.approx(21.167048, rel=1e-4)

    res_exact = evaluate_custom_filter(
        ctx,
        "case_attribute",
        case_attr_name="AMOUNT_REQ",
        case_attr_mode="exact",
        case_attr_value=10000,
    )
    assert res_exact.matching_case_count > 0
    matched_vals = (
        ctx.df[ctx.df["case:concept:name"].isin(res_exact.case_summary_df["case_id"])]
        .groupby("case:concept:name")["case:AMOUNT_REQ"]
        .first()
        .astype(float)
    )
    assert (matched_vals == 10000.0).all()


def test_gui_case_attribute_filter_flow(sample_ctx):
    app = QApplication.instance() or QApplication(sys.argv)
    win = MainWindow()
    try:
        win._on_analysis_finished(_make_bundle(sample_ctx))

        idx_rule = win.cmb_custom_rule.findData("case_attribute")
        assert idx_rule >= 0
        win.cmb_custom_rule.setCurrentIndex(idx_rule)

        # Select AMOUNT_REQ (numeric) -> between 10000..20000; non-numeric excluded
        assert win.cmb_case_attr.findData("case:REG_DATE") == -1
        assert win.cmb_case_attr.findData("case:LOAN_GOAL") == -1
        idx_attr = win.cmb_case_attr.findData("case:AMOUNT_REQ")
        assert idx_attr >= 0
        win.cmb_case_attr.setCurrentIndex(idx_attr)
        assert not win.spn_case_attr_min.isHidden()
        assert not win.spn_case_attr_max.isHidden()

        win.spn_case_attr_min.setValue(10000.0)
        win.spn_case_attr_max.setValue(20000.0)
        win._run_custom_filter()

        assert "3 case" in win.lbl_q_answer.text()
        assert "Statistik AMOUNT_REQ" in win.lbl_q_subnote.text()

        # Check A_APPROVED percentage in Activity Case Stats dropdown
        idx_app = win.cmb_activity_stats.findText("A_APPROVED")
        assert idx_app >= 0
        win.cmb_activity_stats.setCurrentIndex(idx_app)
        assert "2 dari 3 case" in win.lbl_activity_case_stats.text()

        # Switch numeric mode to exact -> max spinbox hidden
        idx_exact = win.cmb_case_attr_mode.findData("exact")
        win.cmb_case_attr_mode.setCurrentIndex(idx_exact)
        assert win.spn_case_attr_max.isHidden()
        win.spn_case_attr_min.setValue(10000.0)
        win._run_custom_filter()
        assert "1 case" in win.lbl_q_answer.text()
    finally:
        win.close()
        app.processEvents()
