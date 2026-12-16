"""Unit and GUI integration tests for custom Activity Pattern and Lifecycle filtering."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from src.analyzer import (
    analyze_exercise_11_7,
    analyze_exercise_11_15,
    analyze_exercise_11_18,
    analyze_exercise_11_22,
    analyze_overview,
    build_filtered_event_context,
    compute_dfg_data,
    compute_resource_stats,
    compute_timeline_stats,
    compute_variants_data,
    evaluate_custom_filter,
)
from src.core import load_and_validate_xes
from src.discovery import run_process_discovery
from src.gui import FullAnalysisBundle, MainWindow, _compute_case_category_tags
from src.synthetic import generate_synthetic_xes_file


def _write_xes(path: str, xml_content: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml_content.strip())
    return path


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
def synthetic_ctx(tmp_path_factory):
    xes_path = str(tmp_path_factory.mktemp("flt_syn") / "synthetic_edge_cases.xes")
    generate_synthetic_xes_file(xes_path)
    ctx, report = load_and_validate_xes(xes_path)
    assert report.is_valid and ctx is not None
    return ctx


def test_activity_pattern_starts_with_and_multi_prefix(synthetic_ctx):
    res_a = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="A_",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_a.filter_level == "event"
    assert res_a.matching_case_count == 10
    assert res_a.matching_event_count == 10
    assert res_a.total_events_denominator == 32
    assert res_a.matched_activities == ["A_Create Application"]
    assert res_a.event_mask is not None and int(res_a.event_mask.sum()) == 10

    res_o = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="O_",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_o.matched_activities == ["O_Accepted", "O_Cancelled", "O_Refused"]
    assert res_o.matching_case_count == 6
    assert res_o.matching_event_count == 10

    res_ao = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="A_, O_",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_ao.matching_event_count == 20
    assert res_ao.matching_case_count == 10


def test_activity_pattern_modes_case_sensitivity_and_scopes(synthetic_ctx):
    # contains (case-insensitive vs case-sensitive)
    res_ci = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="FRAUD",
        activity_match_mode="contains",
        case_sensitive=False,
        filter_scope="keep_events",
    )
    assert res_ci.matched_activities == ["W_Assess potential fraud"]
    assert res_ci.matching_event_count == 10

    res_cs = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="FRAUD",
        activity_match_mode="contains",
        case_sensitive=True,
        filter_scope="keep_events",
    )
    assert res_cs.matched_activities == []
    assert res_cs.matching_event_count == 0
    assert res_cs.matching_case_count == 0

    # ends_with (case-insensitive matches both Application and application; case-sensitive matches only Application)
    res_end = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="Application",
        activity_match_mode="ends_with",
        filter_scope="keep_events",
    )
    assert res_end.matched_activities == ["A_Create Application", "W_Validate application"]
    assert res_end.matching_event_count == 11

    res_end_cs = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="Application",
        activity_match_mode="ends_with",
        case_sensitive=True,
        filter_scope="keep_events",
    )
    assert res_end_cs.matched_activities == ["A_Create Application"]
    assert res_end_cs.matching_event_count == 10

    # exact
    res_exact = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="O_Cancelled",
        activity_match_mode="exact",
        filter_scope="keep_events",
    )
    assert res_exact.matched_activities == ["O_Cancelled"]
    assert res_exact.matching_event_count == 4

    # regex valid & invalid
    res_rx = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern=r"^(A_|O_)",
        activity_match_mode="regex",
        filter_scope="keep_events",
    )
    assert res_rx.matching_event_count == 20

    res_bad_rx = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="[unclosed",
        activity_match_mode="regex",
        filter_scope="keep_events",
    )
    assert res_bad_rx.matching_event_count == 0
    assert "tidak valid" in res_bad_rx.rule_description.lower()

    # exclude_events
    res_excl = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="A_",
        activity_match_mode="starts_with",
        filter_scope="exclude_events",
    )
    assert res_excl.filter_level == "event"
    assert res_excl.matching_event_count == 22
    assert res_excl.matching_case_count == 10

    # keep_cases
    res_cases = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="W_",
        activity_match_mode="starts_with",
        filter_scope="keep_cases",
    )
    assert res_cases.filter_level == "case"
    assert res_cases.event_mask is None
    assert res_cases.matching_case_count == 6
    assert res_cases.matching_event_count == 21  # full traces of those 6 cases

    # empty pattern
    res_empty = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="   ",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_empty.matching_case_count == 0
    assert res_empty.matching_event_count == 0


def test_lifecycle_filtering_synthetic_and_custom_dataset(synthetic_ctx, tmp_path):
    # complete only
    res_comp = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["complete"],
        filter_scope="keep_events",
    )
    assert res_comp.filter_level == "event"
    assert res_comp.matching_event_count == 29
    assert res_comp.matching_case_count == 10

    # schedule only
    res_sched = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["schedule"],
        filter_scope="keep_events",
    )
    assert res_sched.matching_event_count == 2
    assert res_sched.matching_case_count == 1
    assert res_sched.case_summary_df.iloc[0]["case_id"] == "CASE_04_FRAUD_SCHEDULED_TWICE_COMPLETE_ONCE"

    # start only
    res_start = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["start"],
        filter_scope="keep_events",
    )
    assert res_start.matching_event_count == 1
    assert res_start.matching_case_count == 1

    # multiple lifecycles (schedule + start)
    res_multi = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["schedule", "start"],
        filter_scope="keep_events",
    )
    assert res_multi.matching_event_count == 3
    assert res_multi.matching_case_count == 1

    # exclude_events
    res_excl = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["schedule", "start"],
        filter_scope="exclude_events",
    )
    assert res_excl.matching_event_count == 29
    assert res_excl.matching_case_count == 10

    # keep_cases
    res_cases = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["schedule"],
        filter_scope="keep_cases",
    )
    assert res_cases.filter_level == "case"
    assert res_cases.event_mask is None
    assert res_cases.matching_case_count == 1
    assert res_cases.matching_event_count == 5

    # case-insensitive matching
    res_upper = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["COMPLETE"],
        filter_scope="keep_events",
    )
    assert res_upper.matching_event_count == 29

    # Dataset without lifecycle:transition column
    no_lc_path = _write_xes(
        str(tmp_path / "no_lc.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="C1"/>
    <event>
      <string key="concept:name" value="A_Start"/>
      <date key="time:timestamp" value="2026-01-01T08:00:00.000+00:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx_nolc, rep_nolc = load_and_validate_xes(no_lc_path)
    assert rep_nolc.is_valid and ctx_nolc is not None and not rep_nolc.has_lifecycle
    res_nolc = evaluate_custom_filter(ctx_nolc, "lifecycle", lifecycle_values=["complete"])
    assert res_nolc.matching_event_count == 0
    assert "tidak tersedia" in res_nolc.rule_description.lower()

    # Dataset with custom lifecycle values (assign, suspend, resume, withdraw, ate_abort)
    custom_lc_path = _write_xes(
        str(tmp_path / "custom_lc.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="C1"/>
    <event>
      <string key="concept:name" value="Task_1"/>
      <string key="lifecycle:transition" value="assign"/>
      <date key="time:timestamp" value="2026-01-01T08:00:00.000+00:00"/>
    </event>
    <event>
      <string key="concept:name" value="Task_1"/>
      <string key="lifecycle:transition" value="suspend"/>
      <date key="time:timestamp" value="2026-01-01T09:00:00.000+00:00"/>
    </event>
    <event>
      <string key="concept:name" value="Task_1"/>
      <string key="lifecycle:transition" value="resume"/>
      <date key="time:timestamp" value="2026-01-01T10:00:00.000+00:00"/>
    </event>
    <event>
      <string key="concept:name" value="Task_2"/>
      <string key="lifecycle:transition" value="withdraw"/>
      <date key="time:timestamp" value="2026-01-01T11:00:00.000+00:00"/>
    </event>
    <event>
      <string key="concept:name" value="Task_2"/>
      <string key="lifecycle:transition" value="ate_abort"/>
      <date key="time:timestamp" value="2026-01-01T12:00:00.000+00:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx_cust, rep_cust = load_and_validate_xes(custom_lc_path)
    assert rep_cust.is_valid and ctx_cust is not None
    assert set(rep_cust.lifecycle_values) == {"assign", "suspend", "resume", "withdraw", "ate_abort"}

    for lc in rep_cust.lifecycle_values:
        r_single = evaluate_custom_filter(ctx_cust, "lifecycle", lifecycle_values=[lc])
        assert r_single.matching_event_count == 1
        assert r_single.matching_case_count == 1

    r_combo = evaluate_custom_filter(ctx_cust, "lifecycle", lifecycle_values=["suspend", "resume", "ate_abort"])
    assert r_combo.matching_event_count == 3


def test_event_level_context_building_and_stacking(synthetic_ctx):
    res_a = evaluate_custom_filter(
        synthetic_ctx,
        "activity_pattern",
        activity_pattern="A_",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_a.event_mask is not None
    sub_ctx = build_filtered_event_context(synthetic_ctx, res_a.event_mask)
    assert sub_ctx.report.total_cases == 10
    assert sub_ctx.report.total_events == 10
    assert (sub_ctx.df["_trace_pos"] == 1).all()

    ov = analyze_overview(sub_ctx)
    assert ov.unique_activities == 1
    dfg = compute_dfg_data(sub_ctx)
    assert [n["activity"] for n in dfg.nodes] == ["A_Create Application"]

    disc = run_process_discovery(sub_ctx, algorithm="inductive")
    assert disc.evaluated_cases == 10
    assert disc.evaluated_events == 10

    # Stackable event filtering: complete-only -> then W_ prefix
    res_comp = evaluate_custom_filter(
        synthetic_ctx,
        "lifecycle",
        lifecycle_values=["complete"],
        filter_scope="keep_events",
    )
    ctx_comp = build_filtered_event_context(synthetic_ctx, res_comp.event_mask)
    assert ctx_comp.report.lifecycle_values == ["complete"]
    assert ctx_comp.report.total_events == 29

    res_w = evaluate_custom_filter(
        ctx_comp,
        "activity_pattern",
        activity_pattern="W_",
        activity_match_mode="starts_with",
        filter_scope="keep_events",
    )
    assert res_w.matching_event_count == 9  # 12 W_ events minus 3 non-complete (2 schedule, 1 start)
    ctx_w_comp = build_filtered_event_context(ctx_comp, res_w.event_mask)
    assert ctx_w_comp.report.total_events == 9
    assert ctx_w_comp.report.total_cases == 6


def test_gui_activity_pattern_and_lifecycle_filtering_integration(synthetic_ctx, tmp_path):
    app = QApplication.instance() or QApplication(sys.argv)
    bundle = _make_bundle(synthetic_ctx)
    win = MainWindow()
    try:
        win._on_analysis_finished(bundle)
        app.processEvents()

        assert win.cmb_custom_rule.count() == 14
        win._set_active_tab(2)
        win._select_stats_view(3)

        # Activity Pattern Filter: starts_with "A_"
        win.cmb_custom_rule.setCurrentIndex(7)
        assert not win.txt_custom_act_pattern.isHidden()
        assert not win.cmb_act_match_mode.isHidden()
        assert not win.cmb_filter_scope.isHidden()
        assert win.lifecycle_selector_box.isHidden()

        win.cmb_act_match_mode.setCurrentIndex(0)  # starts_with
        win.cmb_filter_scope.setCurrentIndex(0)  # keep_events
        win.txt_custom_act_pattern.setText("A_")
        win._run_custom_filter()
        assert "10 event" in win.lbl_q_answer.text()
        assert "A_Create Application" in win.lbl_q_subnote.text()
        assert win.table_query_cases.model().rowCount() == 10

        # Lifecycle Filter: dynamic checkboxes from dataset
        win.cmb_custom_rule.setCurrentIndex(8)
        assert not win.lifecycle_selector_box.isHidden()
        assert win.txt_custom_act_pattern.isHidden()
        assert set(win.lifecycle_checkboxes.keys()) == {"complete", "schedule", "start"}
        for cb in win.lifecycle_checkboxes.values():
            assert cb.cursor().shape() == Qt.PointingHandCursor
            assert not cb.grab().isNull()

        win.btn_lc_clear_all.click()
        assert all(not cb.isChecked() for cb in win.lifecycle_checkboxes.values())
        assert not win.lifecycle_checkboxes["schedule"].grab().isNull()
        win.lifecycle_checkboxes["schedule"].setChecked(True)
        assert not win.lifecycle_checkboxes["schedule"].grab().isNull()
        win._run_custom_filter()
        assert "2 event" in win.lbl_q_answer.text()
        assert win.table_query_cases.model().rowCount() == 1

        win.btn_lc_select_all.click()
        assert all(cb.isChecked() for cb in win.lifecycle_checkboxes.values())
        win._run_custom_filter()
        assert "32 event" in win.lbl_q_answer.text()

        # Simulate applying an event-level filter and resetting to full log
        win.btn_lc_clear_all.click()
        win.lifecycle_checkboxes["schedule"].setChecked(True)
        win._run_custom_filter()
        flt = win._custom_filter_result
        assert flt is not None and flt.event_mask is not None
        filtered_ctx = build_filtered_event_context(synthetic_ctx, flt.event_mask, label=flt.rule_description)
        win._active_filter_steps = [flt.rule_description]
        win._is_filtered_run = True
        win.active_filter_desc = flt.rule_description
        win._on_analysis_finished(_make_bundle(filtered_ctx))
        app.processEvents()

        assert not win.filter_banner.isHidden()
        assert "1/10 case" in win.lbl_filter_banner.text()
        assert "2/32 event" in win.lbl_filter_banner.text()
        assert set(win.lifecycle_checkboxes.keys()) == {"schedule"}

        win._reset_active_log_filter()
        app.processEvents()
        assert win.filter_banner.isHidden()
        assert win.bundle.overview.total_events == 32
        assert set(win.lifecycle_checkboxes.keys()) == {"complete", "schedule", "start"}

        # Dataset without lifecycle attribute does not crash
        no_lc_path = _write_xes(
            str(tmp_path / "gui_no_lc.xes"),
            """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="C1"/>
    <event>
      <string key="concept:name" value="A_Only"/>
      <date key="time:timestamp" value="2026-01-01T08:00:00.000+00:00"/>
    </event>
  </trace>
</log>""",
        )
        ctx_nolc, rep_nolc = load_and_validate_xes(no_lc_path)
        assert rep_nolc.is_valid and ctx_nolc is not None
        win._is_filtered_run = False
        win._on_analysis_finished(_make_bundle(ctx_nolc))
        app.processEvents()
        assert win.lifecycle_checkboxes == {}
        assert not win.lbl_lc_empty.isHidden()
    finally:
        win.close()
