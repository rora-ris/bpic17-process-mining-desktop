"""Additional unit tests for analyzer edge cases, interleaved traces, and headless PySide6 GUI integration."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd
import pytest
from PySide6.QtCore import QDate, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from src.analyzer import (
    analyze_exercise_11_7,
    analyze_exercise_11_15,
    analyze_exercise_11_18,
    analyze_exercise_11_22,
    analyze_overview,
    build_filtered_context,
    build_filtered_event_context,
    compute_dfg_animation_tokens,
    compute_dfg_data,
    compute_resource_stats,
    compute_timeline_stats,
    compute_variants_data,
    evaluate_custom_filter,
)
from src.core import load_and_validate_xes
from src.discovery import run_process_discovery
from src.exporter import (
    export_all_to_directory,
    export_context_to_xes,
    get_export_target_dataframe,
)
from src.gui import (
    AboutDialog,
    ActivityListDialog,
    CaseDurationDialog,
    ExportDialog,
    FastSlowDialog,
    FullAnalysisBundle,
    MainWindow,
    _compute_case_category_tags,
)
from src.synthetic import generate_synthetic_xes_file


def _write_xes(path: str, xml_content: str) -> str:
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml_content.strip())
    return path


def test_11_15_and_11_18_with_empty_optional_columns(tmp_path):
    """When lifecycle:transition and org:resource columns exist but are 100% empty:
    - has_lifecycle is False -> all events are treated as complete in 11.15.
    - has_resource is False -> 11.18 returns 0 cases and populates cases_from_1115_excluded_diff_resource.
    """
    xes_path = _write_xes(
        str(tmp_path / "empty_opt_cols.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="C_EMPTY_OPTS"/>
    <event>
      <string key="concept:name" value="W_Assess potential fraud"/>
      <string key="lifecycle:transition" value=""/>
      <string key="org:resource" value=""/>
      <date key="time:timestamp" value="2026-01-01T08:00:00.000+00:00"/>
    </event>
    <event>
      <string key="concept:name" value="W_Assess potential fraud"/>
      <string key="lifecycle:transition" value="nan"/>
      <string key="org:resource" value="null"/>
      <date key="time:timestamp" value="2026-01-02T08:00:00.000+00:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx, rep = load_and_validate_xes(xes_path)
    assert rep.is_valid and ctx is not None
    assert not rep.has_lifecycle
    assert not rep.has_resource

    r15 = analyze_exercise_11_15(ctx)
    assert r15.matching_case_count == 1
    assert r15.case_summary_df.iloc[0]["case_id"] == "C_EMPTY_OPTS"

    r18 = analyze_exercise_11_18(ctx, res_1115=r15)
    assert r18.matching_case_count == 0
    assert r18.cases_from_1115_excluded_diff_resource == ["C_EMPTY_OPTS"]


def test_non_contiguous_traces_fallback_consistency(tmp_path):
    """Verifies that non-contiguous / interleaved trace rows fallback produces identical results."""
    xes_path = str(tmp_path / "syn.xes")
    generate_synthetic_xes_file(xes_path)
    ctx_contig, rep_contig = load_and_validate_xes(xes_path)
    assert rep_contig.is_valid and ctx_contig is not None

    # Interleave cases round-robin by _trace_pos while strictly preserving per-case event order
    df_interleaved = ctx_contig.df.sort_values(
        ["_trace_pos", "case:concept:name"], kind="mergesort"
    ).reset_index(drop=True)
    from src.core import EventLogContext

    ctx_interleaved = EventLogContext(df=df_interleaved, report=rep_contig)

    ov1 = analyze_overview(ctx_contig)
    ov2 = analyze_overview(ctx_interleaved)
    assert ov1.total_cases == ov2.total_cases == 10
    assert pytest.approx(ov1.mean_cycle_time_days, rel=1e-6) == ov2.mean_cycle_time_days

    r117_1 = analyze_exercise_11_7(ctx_contig)
    r117_2 = analyze_exercise_11_7(ctx_interleaved)
    assert r117_1.sub_c.case_count == r117_2.sub_c.case_count
    assert r117_1.sub_d.case_count == r117_2.sub_d.case_count
    assert r117_1.sub_e.case_count == r117_2.sub_e.case_count

    r1115_1 = analyze_exercise_11_15(ctx_contig)
    r1115_2 = analyze_exercise_11_15(ctx_interleaved)
    assert r1115_1.matching_case_count == r1115_2.matching_case_count

    r1118_1 = analyze_exercise_11_18(ctx_contig, res_1115=r1115_1)
    r1118_2 = analyze_exercise_11_18(ctx_interleaved, res_1115=r1115_2)
    assert r1118_1.matching_case_count == r1118_2.matching_case_count

    r1122_1 = analyze_exercise_11_22(ctx_contig)
    r1122_2 = analyze_exercise_11_22(ctx_interleaved)
    assert r1122_1.matching_case_count == r1122_2.matching_case_count
    assert r1122_1.reverse_only_count == r1122_2.reverse_only_count
    assert set(r1122_1.excluded_case_ids) == set(r1122_2.excluded_case_ids)

    ev1 = ctx_contig.get_case_events("CASE_08_CANCELLED_THEN_OTHER_THEN_ACCEPTED")
    ev2 = ctx_interleaved.get_case_events("CASE_08_CANCELLED_THEN_OTHER_THEN_ACCEPTED")
    assert ev1["concept:name"].tolist() == ev2["concept:name"].tolist()


def test_11_22_vectorized_details_and_excluded_ids(tmp_path):
    """Checks 11.22 vectorized output columns, gap counts, and excluded reverse-only IDs."""
    xes_path = str(tmp_path / "syn22.xes")
    generate_synthetic_xes_file(xes_path)
    ctx, rep = load_and_validate_xes(xes_path)
    assert rep.is_valid and ctx is not None

    r22 = analyze_exercise_11_22(ctx)
    assert r22.matching_case_count == 1
    assert r22.reverse_only_count == 1
    assert r22.excluded_case_ids == ["CASE_09_ACCEPTED_BEFORE_CANCELLED_NO_ACCEPTED_AFTER"]
    row = r22.case_summary_df.iloc[0]
    assert row["case_id"] == "CASE_08_CANCELLED_THEN_OTHER_THEN_ACCEPTED"
    assert int(row["cancelled_trace_pos"]) == 2
    assert int(row["accepted_trace_pos"]) == 4
    assert int(row["intervening_events_count"]) == 1
    assert pytest.approx(float(row["time_between_days"]), rel=1e-5) == 9.0
    assert r22.same_offer_id_matching_count == 0


def test_gui_mainwindow_integration_and_export(tmp_path):
    """Headless PySide6 integration test exercising all 5 Disco + Discovery tabs, dialogs, and exports."""
    app = QApplication.instance() or QApplication(sys.argv)
    xes_path = str(tmp_path / "synthetic_edge_cases.xes")
    generate_synthetic_xes_file(xes_path)
    ctx, rep = load_and_validate_xes(xes_path)
    assert rep.is_valid and ctx is not None

    ov = analyze_overview(ctx)
    r117 = analyze_exercise_11_7(ctx)
    r1115 = analyze_exercise_11_15(ctx)
    r1118 = analyze_exercise_11_18(ctx, res_1115=r1115)
    r1122 = analyze_exercise_11_22(ctx)
    dfg = compute_dfg_data(ctx)
    variants = compute_variants_data(ctx)
    res_stats = compute_resource_stats(ctx)
    tl_stats = compute_timeline_stats(ctx, variants_res=variants, resource_res=res_stats)
    anim_tl = compute_dfg_animation_tokens(ctx)
    tags = _compute_case_category_tags(ov, r117, r1115, r1118, r1122)

    bundle = FullAnalysisBundle(
        context=ctx,
        report=rep,
        overview=ov,
        ex117=r117,
        ex1115=r1115,
        ex1118=r1118,
        ex1122=r1122,
        dfg=dfg,
        variants=variants,
        resource_stats=res_stats,
        timeline_stats=tl_stats,
        anim_timeline=anim_tl,
        case_category_tags=tags,
    )

    win = MainWindow()
    try:
        win._on_analysis_finished(bundle)
        app.processEvents()

        # Verify 5 Disco + Process Discovery tabs (no per-exercise top tabs)
        assert [b.text() for b in win.tab_buttons] == ["Data", "Map", "Statistics", "Cases", "Discovery"]
        assert win.body_stack.count() == 5

        # Tab 0: Data assertions (preserved intact)
        assert win.card_cases.lbl_val.text() == "10"
        assert win.card_events.lbl_val.text() == "32"
        assert win.card_dur.lbl_val.text() == "6,90 hari"

        # Toggle units & precision
        win._set_f02_unit("jam")
        assert "jam" in win.card_dur.lbl_val.text()
        win._set_f02_unit("detik")
        assert "dtk" in win.card_dur.lbl_val.text()
        win._set_f02_unit("hari")
        win.cmb_prec.setCurrentIndex(1)
        assert "6,9000 hari" in win.card_dur.lbl_val.text()

        # Tab 1: Map (simple DFG sliders, Frekuensi vs Performa, secondary metrics, animation)
        win._set_active_tab(1)
        assert len(dfg.nodes) == 7
        assert "7 dari 7 aktivitas" in win.lbl_map_counts.text()
        win._set_map_metric("perf")
        assert win.map_metric_mode == "perf_mean"
        win.chk_map_secondary.setChecked(True)
        win.slider_map_acts.setValue(60)
        assert "60%" in win.lbl_map_acts_val.text()
        win.slider_map_acts.setValue(100)
        win._set_map_metric("freq")
        assert win.map_metric_mode == "freq_event"
        win.slider_map_anim.setValue(450)
        assert "%" in win.lbl_map_anim_time.text()

        # Tab 2: Statistics -> Ringkasan, Aktivitas, Resource, Filter & Kueri
        assert "Bab 11" not in win.stats_nav_buttons[3].text()
        win._set_active_tab(2)
        win._select_stats_view(0)
        assert win.lbl_gs_vals["cases"].text() == "10"
        assert win.table_stats_sub.model().rowCount() == 10
        assert win.table_stats_sub.isSortingEnabled()
        win.table_stats_sub.sortByColumn(1, Qt.DescendingOrder)
        assert int(win.table_stats_sub.model().get_cell_value(0, 1)) >= int(
            win.table_stats_sub.model().get_cell_value(9, 1)
        )
        win.table_stats_sub.sortByColumn(1, Qt.AscendingOrder)
        assert int(win.table_stats_sub.model().get_cell_value(0, 1)) <= int(
            win.table_stats_sub.model().get_cell_value(9, 1)
        )
        win._select_stats_sub_mode("variants")
        assert win.table_stats_sub.model().rowCount() == variants.total_variants
        win._select_stats_chart(3)
        assert len(win.stats_chart._values) > 0

        win._select_stats_view(1)  # Aktivitas
        assert win.table_stats_acts.model().rowCount() == 7
        assert win.table_stats_acts.isSortingEnabled()
        win.table_stats_acts.sortByColumn(1, Qt.AscendingOrder)
        assert int(win.table_stats_acts.model().get_cell_value(0, 1)) <= int(
            win.table_stats_acts.model().get_cell_value(6, 1)
        )

        win._select_stats_view(2)  # Resource
        assert win.table_stats_res.model().rowCount() == res_stats.total_valid_resources
        assert win.table_stats_res.isSortingEnabled()
        if win.table_stats_res.model().rowCount() > 1:
            win.table_stats_res.sortByColumn(1, Qt.AscendingOrder)
            assert int(win.table_stats_res.model().get_cell_value(0, 1)) <= int(
                win.table_stats_res.model().get_cell_value(win.table_stats_res.model().rowCount() - 1, 1)
            )

        # Statistics -> Filter & Kueri (Custom Filter workbench only; Bab 11 presets removed)
        win._select_stats_view(3)
        assert not hasattr(win, "btn_query_presets")
        assert not hasattr(win, "chk_show_excluded")
        assert not hasattr(win, "corong_1115")
        assert win.selected_query_code == "custom"
        assert win.custom_filter_bar.isVisible() or win.selected_query_code == "custom"

        # Custom Filter: Eventually Follows (O_Cancelled -> O_Accepted == 1 case)
        win.cmb_custom_rule.setCurrentIndex(4)  # Eventually Follows
        win.cmb_custom_act_a.setCurrentText("O_Cancelled")
        win.cmb_custom_act_b.setCurrentText("O_Accepted")
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 1
        assert "1 case" in win.lbl_q_answer.text()

        # Custom Filter: Endpoint Activity (O_Cancelled == 2 cases)
        win.cmb_custom_rule.setCurrentIndex(1)
        win.cmb_custom_act_a.setCurrentText("O_Cancelled")
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 2

        # Custom Filter: Repeated Activity (W_Assess potential fraud >= 2 complete == 3 cases)
        win.cmb_custom_rule.setCurrentIndex(2)
        win.cmb_custom_act_a.setCurrentText("W_Assess potential fraud")
        win.spn_custom_min.setValue(2)
        win.chk_custom_complete.setChecked(True)
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 3

        # Custom Filter: Same Resource (W_Assess potential fraud >= 2 == 1 case)
        win.cmb_custom_rule.setCurrentIndex(3)
        win.cmb_custom_act_a.setCurrentText("W_Assess potential fraud")
        win.spn_custom_min.setValue(2)
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 1

        # Custom Filter: Startpoint Activity (A_Create Application == all 10 cases)
        win.cmb_custom_rule.setCurrentIndex(win.cmb_custom_rule.findData("startpoint"))
        win.cmb_custom_act_a.setCurrentText("A_Create Application")
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 10

        # Custom Filter: Startpoint + Endpoint AND (A_Create Application -> O_Cancelled == 2 cases)
        win.cmb_custom_rule.setCurrentIndex(win.cmb_custom_rule.findData("start_end"))
        assert not win.lbl_startpoint.isHidden() and not win.lbl_endpoint.isHidden()
        win.cmb_custom_act_a.setCurrentText("A_Create Application")
        win.cmb_custom_act_b.setCurrentText("O_Cancelled")
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == 2
        assert "memuat" in win.lbl_activity_case_stats.text()

        # Custom Filter: Selected Variant
        win.cmb_custom_rule.setCurrentIndex(win.cmb_custom_rule.findData("selected_variants"))
        assert not win.cmb_custom_variant.isHidden()
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() >= 1

        # Custom Filter: Flexible timeframe filter uses local XES dates and reports later events
        win.cmb_custom_rule.setCurrentIndex(win.cmb_custom_rule.findData("time_range"))
        assert not win.date_custom_from.isHidden()
        assert not win.cmb_time_mode.isHidden()
        assert not win.cmb_time_month.isHidden()
        assert win.cmb_time_month.count() >= 2
        win.cmb_time_month.setCurrentIndex(1)
        assert win.cmb_time_month.currentData() is not None
        start_dates = list(ctx.case_start_local_dates.values())
        first_date = min(start_dates)
        last_date = max(start_dates)
        win.date_custom_from.setDate(QDate(first_date.year, first_date.month, first_date.day))
        win.date_custom_to.setDate(QDate(last_date.year, last_date.month, last_date.day))
        win._run_custom_filter()
        assert win.table_query_cases.model().rowCount() == ctx.report.total_cases
        assert not win.lbl_q_subnote.isHidden()
        assert "event setelah" in win.lbl_q_subnote.text()

        flt_res = evaluate_custom_filter(ctx, "endpoint", "O_Cancelled")
        assert flt_res.matching_case_count == 2
        flt_perf = evaluate_custom_filter(ctx, "performance", "", min_days=5.0, max_days=20.0)
        assert flt_perf.matching_case_count >= 1
        sub_ctx = build_filtered_context(ctx, flt_perf.case_summary_df["case_id"].tolist())
        assert len(sub_ctx.case_summary_df) == flt_perf.matching_case_count

        # Tab 3: Cases (3-pane Variants + Cases + Graph/Table Inspector)
        win._set_active_tab(3)
        assert win.table_variants.model().rowCount() == variants.total_variants + 1
        assert win.table_exp_cases.isSortingEnabled()
        win.table_exp_cases.sortByColumn(1, Qt.DescendingOrder)
        assert int(win.table_exp_cases.model().get_cell_value(0, 1)) >= int(
            win.table_exp_cases.model().get_cell_value(9, 1)
        )
        win.cmb_exp_group.setCurrentIndex(6)  # 11.22
        assert win.table_exp_cases.model().rowCount() == 1
        win._set_case_detail_mode("table")
        win.chk_exp_detail.setChecked(True)
        assert win.table_exp_events.model().columnCount() == 5
        win._set_case_detail_mode("graph")
        assert win.case_graph_layout.count() >= 1
        win.exp_search.setText("CASE_08")
        win._apply_explorer_filter()
        assert win.table_exp_cases.model().rowCount() == 1
        win._on_explorer_reset()
        assert win.table_exp_cases.model().rowCount() == 10
        assert win.cmb_disc_algo.minimumWidth() >= 215

        # Checklist feature removed; verify custom filter workbench & responsive sizing
        assert not hasattr(win, "btn_checklist_chip")
        assert not hasattr(win, "drawer")
        win._open_filter_workbench(activity_a="O_Accepted")
        assert win.body_stack.currentIndex() == 2
        assert win.stats_stack.currentIndex() == 3
        assert win.selected_query_code == "custom"
        assert win.minimumWidth() <= 960
        assert win.minimumHeight() <= 600
        from PySide6.QtWidgets import QScrollArea
        assert isinstance(win.tab_data, QScrollArea)
        win.resize(980, 640)
        app.processEvents()

        # Dialog instantiation checks
        dlg_dur = CaseDurationDialog(ov.case_table, win)
        assert dlg_dur.table.model().rowCount() == 10
        dlg_dur._on_search("CASE_06")
        assert dlg_dur.table.model().rowCount() == 1
        dlg_act = ActivityListDialog(ov.activity_table, win)
        assert dlg_act is not None
        dlg_fs = FastSlowDialog(ov, win)
        assert dlg_fs is not None
        dlg_ab = AboutDialog(win)
        assert dlg_ab is not None

        # Full directory export check
        out_dir = str(tmp_path / "exported")
        files = export_all_to_directory(out_dir, ctx, ov, r117, r1115, r1118, r1122)
        assert len(files) == 11
        for fp in files.values():
            assert os.path.exists(fp)
    finally:
        win.close()


def test_export_dialog_options_and_target_lookup(tmp_path):
    """Verifies ExportDialog option switching, target selection, and single-target CSV lookup."""
    app = QApplication.instance() or QApplication(sys.argv)
    dlg = ExportDialog()
    try:
        # Default selection is Option 1
        assert dlg.get_selected_option() == 1
        assert dlg.btn_save.text() == "Simpan CSV..."
        assert "&" not in dlg.r3.text()

        # Clicking option 2 row switches to Option 2 (bundle folder by default)
        QTest.mouseClick(dlg.row_2, Qt.LeftButton)
        app.processEvents()
        assert dlg.get_selected_option() == 2
        assert dlg.get_selected_case_target() == "all_bundle"
        assert dlg.btn_save.text() == "Pilih Folder..."

        # Selecting a specific CSV target updates button label to Simpan CSV...
        idx_1118 = dlg.cmb_case_target.findData("11_18_cases")
        assert idx_1118 > 0
        dlg.cmb_case_target.setCurrentIndex(idx_1118)
        app.processEvents()
        assert dlg.get_selected_case_target() == "11_18_cases"
        assert dlg.btn_save.text() == "Simpan CSV..."

        # Switching back to Option 1, then changing combobox auto-selects Option 2
        QTest.mouseClick(dlg.row_1, Qt.LeftButton)
        app.processEvents()
        assert dlg.get_selected_option() == 1
        assert dlg.btn_save.text() == "Simpan CSV..."

        idx_1122 = dlg.cmb_case_target.findData("11_22_cases")
        assert idx_1122 > 0
        dlg.cmb_case_target.setCurrentIndex(idx_1122)
        app.processEvents()
        assert dlg.get_selected_option() == 2
        assert dlg.get_selected_case_target() == "11_22_cases"

        # Clicking option 3 row switches to Option 3 (HTML)
        QTest.mouseClick(dlg.row_3, Qt.LeftButton)
        app.processEvents()
        assert dlg.get_selected_option() == 3
        assert dlg.btn_save.text() == "Simpan HTML..."

        # Clicking option 4 row switches to Option 4 (XES)
        QTest.mouseClick(dlg.row_4, Qt.LeftButton)
        app.processEvents()
        assert dlg.get_selected_option() == 4
        assert dlg.btn_save.text() == "Simpan XES..."
    finally:
        dlg.close()

    # Single-target CSV lookup verification across all 11 supported keys
    xes_path = str(tmp_path / "synthetic_export_targets.xes")
    generate_synthetic_xes_file(xes_path)
    ctx, rep = load_and_validate_xes(xes_path)
    assert rep.is_valid and ctx is not None

    ov = analyze_overview(ctx)
    r117 = analyze_exercise_11_7(ctx)
    r1115 = analyze_exercise_11_15(ctx)
    r1118 = analyze_exercise_11_18(ctx, res_1115=r1115)
    r1122 = analyze_exercise_11_22(ctx)

    expected_keys = [
        "summary",
        "overview_activities",
        "11_7_all",
        "11_7_c",
        "11_7_d",
        "11_7_e",
        "11_15_cases",
        "11_15_events",
        "11_18_cases",
        "11_18_events",
        "11_22_cases",
    ]
    for key in expected_keys:
        df, default_name, title = get_export_target_dataframe(
            key, ctx, ov, r117, r1115, r1118, r1122
        )
        assert isinstance(df, pd.DataFrame)
        assert default_name.endswith(".csv")
        assert len(title) > 0

    with pytest.raises(ValueError):
        get_export_target_dataframe("unknown_key", ctx, ov, r117, r1115, r1118, r1122)


def test_export_context_to_xes_roundtrip_and_gui_sublog(tmp_path, monkeypatch):
    """Verifies .xes / .xes.gz export round-trips cleanly and GUI Filter & Kueri sublog export works."""
    app = QApplication.instance() or QApplication(sys.argv)
    xes_src = str(tmp_path / "synthetic_src.xes")
    generate_synthetic_xes_file(xes_src)
    ctx, rep = load_and_validate_xes(xes_src)
    assert rep.is_valid and ctx is not None

    # Empty context should fail explicitly
    empty_ctx = build_filtered_context(ctx, [], label="Empty")
    with pytest.raises(ValueError):
        export_context_to_xes(str(tmp_path / "empty.xes"), empty_ctx)

    # Full context export without explicit extension appends .xes and reloads cleanly
    out_plain = export_context_to_xes(str(tmp_path / "full_plain"), ctx)
    assert out_plain.endswith(".xes") and os.path.exists(out_plain)
    re_plain, rep_plain = load_and_validate_xes(out_plain)
    assert rep_plain.is_valid and re_plain is not None
    assert rep_plain.total_cases == rep.total_cases
    assert rep_plain.total_events == rep.total_events

    # Compressed .xes.gz round-trip + process discovery compatibility
    out_gz = export_context_to_xes(str(tmp_path / "full_comp.xes.gz"), ctx)
    assert out_gz.endswith(".xes.gz") and os.path.exists(out_gz)
    re_gz, rep_gz = load_and_validate_xes(out_gz)
    assert rep_gz.is_valid and re_gz is not None
    assert rep_gz.total_cases == rep.total_cases
    disc_res = run_process_discovery(re_gz, algorithm="inductive")
    assert disc_res.num_places > 0 and disc_res.num_transitions > 0

    # GUI integration: event-level filter ("activity_pattern") -> Ekspor XES hasil ini
    from PySide6.QtWidgets import QFileDialog, QMessageBox

    ov = analyze_overview(ctx)
    r117 = analyze_exercise_11_7(ctx)
    r1115 = analyze_exercise_11_15(ctx)
    r1118 = analyze_exercise_11_18(ctx, res_1115=r1115)
    r1122 = analyze_exercise_11_22(ctx)
    dfg = compute_dfg_data(ctx)
    variants = compute_variants_data(ctx)
    res_stats = compute_resource_stats(ctx)
    tl_stats = compute_timeline_stats(ctx, variants_res=variants, resource_res=res_stats)
    anim_tl = compute_dfg_animation_tokens(ctx)
    tags = _compute_case_category_tags(ov, r117, r1115, r1118, r1122)

    bundle = FullAnalysisBundle(
        context=ctx,
        report=rep,
        overview=ov,
        ex117=r117,
        ex1115=r1115,
        ex1118=r1118,
        ex1122=r1122,
        dfg=dfg,
        variants=variants,
        resource_stats=res_stats,
        timeline_stats=tl_stats,
        anim_timeline=anim_tl,
        case_category_tags=tags,
    )

    win = MainWindow()
    try:
        win._on_analysis_finished(bundle)
        app.processEvents()
        assert hasattr(win, "btn_export_filter_xes")
        win._open_filter_workbench()

        idx_pat = win.cmb_custom_rule.findData("activity_pattern")
        assert idx_pat >= 0
        win.cmb_custom_rule.setCurrentIndex(idx_pat)
        win.txt_custom_act_pattern.setText("O_")
        idx_keep = win.cmb_filter_scope.findData("keep_events")
        assert idx_keep >= 0
        win.cmb_filter_scope.setCurrentIndex(idx_keep)
        win._run_custom_filter()

        sub_out = str(tmp_path / "sublog_O.xes")
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **kwargs: (sub_out, "XES Files (*.xes *.xes.gz)"))
        info_calls = []
        monkeypatch.setattr(QMessageBox, "information", lambda *args, **kwargs: info_calls.append(args))

        win._export_current_filter_xes()
        assert os.path.exists(sub_out)
        assert len(info_calls) == 1

        sub_ctx, sub_rep = load_and_validate_xes(sub_out)
        assert sub_rep.is_valid and sub_ctx is not None
        assert sub_rep.total_cases > 0 and sub_rep.total_events > 0
        assert all(str(act).startswith("O_") for act in sub_ctx.df["concept:name"])
    finally:
        win.close()
