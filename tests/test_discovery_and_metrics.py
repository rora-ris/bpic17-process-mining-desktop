"""Unit and integration tests for Tahap 2: Process Discovery, Petri Net Rendering, Soundness, and Quality Metrics."""

from __future__ import annotations

import os
import sys
from enum import Enum

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pandas as pd
import pm4py
import pytest
from PySide6.QtWidgets import QApplication, QMessageBox

from src.analyzer import (
    analyze_exercise_11_7,
    analyze_exercise_11_15,
    analyze_exercise_11_18,
    analyze_exercise_11_22,
    analyze_overview,
)
from src.core import load_and_validate_xes
from src.discovery import (
    build_metric_interpretation,
    evaluate_discovered_model,
    parse_soundness_result,
    prepare_discovery_dataframe,
    run_process_discovery,
)
from src.exporter import build_discovery_metrics_dataframe, export_discovery_metrics_csv
from src.gui import FullAnalysisBundle, MainWindow, _compute_case_category_tags
from src.petri_view import PetriNetGraphicsView, compute_petri_net_layout
from src.synthetic import generate_synthetic_xes_file


@pytest.fixture(scope="module")
def synthetic_ctx(tmp_path_factory):
    xes_path = str(tmp_path_factory.mktemp("syn") / "synthetic_edge_cases.xes")
    generate_synthetic_xes_file(xes_path)
    ctx, report = load_and_validate_xes(xes_path)
    assert report.is_valid and ctx is not None
    return ctx


def test_prepare_discovery_dataframe_full_and_subset(synthetic_ctx):
    df_full, meta_full = prepare_discovery_dataframe(synthetic_ctx)
    assert not meta_full["is_subset"]
    assert meta_full["evaluated_cases"] == 10
    assert meta_full["evaluated_events"] == 32
    assert list(df_full.columns) == ["case:concept:name", "concept:name", "time:timestamp"]

    df_sub1, meta_sub1 = prepare_discovery_dataframe(synthetic_ctx, max_cases=3)
    df_sub2, meta_sub2 = prepare_discovery_dataframe(synthetic_ctx, max_cases=3)
    assert meta_sub1["is_subset"]
    assert meta_sub1["evaluated_cases"] == 3
    assert "Subset 3 case" in meta_sub1["subset_label"]
    assert df_sub1.equals(df_sub2)


def test_parse_soundness_result_never_misreads_false_tuple():
    class _FakeOut(Enum):
        DIAGNOSTIC_MESSAGES = "diagnostic_messages"

    # Tuple (False, dict) MUST be parsed as Not Sound, never True
    out_not = parse_soundness_result((False, {_FakeOut.DIAGNOSTIC_MESSAGES: ["Input is ok.", "Petri Net is a not a worflow net."]}))
    assert out_not.status == "not_sound"
    assert out_not.is_sound is False
    assert out_not.display_label() == "Not Sound"
    assert any("not a worflow net" in msg for msg in out_not.diagnostics_summary)

    out_ok = parse_soundness_result((True, {"diagnostic_messages": ["All tasks are live."]}))
    assert out_ok.status == "sound"
    assert out_ok.is_sound is True
    assert out_ok.display_label() == "Sound"

    out_bool_false = parse_soundness_result(False)
    assert out_bool_false.status == "not_sound"
    assert out_bool_false.is_sound is False

    out_bad = parse_soundness_result("unexpected")
    assert out_bad.status == "na"
    assert out_bad.display_label() == "N/A"


def test_alpha_and_inductive_discovery_and_metrics_on_synthetic(synthetic_ctx, tmp_path):
    res_alpha = run_process_discovery(synthetic_ctx, algorithm="alpha")
    assert res_alpha.algorithm_key == "alpha"
    assert res_alpha.num_places > 0
    assert res_alpha.num_transitions > 0
    assert res_alpha.num_arcs > 0
    assert res_alpha.discovery_time_seconds >= 0.0

    evaluate_discovered_model(res_alpha)
    assert res_alpha.soundness.status in ("sound", "not_sound")
    for metric in (res_alpha.fitness, res_alpha.precision, res_alpha.generalization, res_alpha.simplicity):
        assert metric.status == "ok"
        assert metric.value is not None
        assert 0.0 <= metric.value <= 1.0

    res_im = run_process_discovery(synthetic_ctx, algorithm="inductive", noise_threshold=0.0)
    assert res_im.algorithm_key == "inductive"
    assert res_im.parameters == {"noise_threshold": 0.0}
    assert res_im.num_places > 0
    assert res_im.num_transitions > 0

    evaluate_discovered_model(res_im)
    assert res_im.soundness.status == "sound"
    assert res_im.fitness.status == "ok"
    assert pytest.approx(res_im.fitness.value, abs=1e-6) == 1.0
    assert res_im.precision.status == "ok"
    assert res_im.generalization.status == "ok"
    assert res_im.simplicity.status == "ok"

    interp = build_metric_interpretation(res_im)
    assert "Correctness" in interp and "Fitness" in interp and "Precision" in interp
    assert "visible transition" in interp and "silent transition" in interp

    # Heuristics Miner on synthetic dataset
    res_hm = run_process_discovery(synthetic_ctx, algorithm="heuristics", dependency_threshold=0.5)
    assert res_hm.algorithm_key == "heuristics"
    assert res_hm.algorithm_name == "Heuristics Miner"
    assert res_hm.parameters == {"dependency_threshold": 0.5}
    assert res_hm.num_places > 0
    assert res_hm.num_visible_transitions + res_hm.num_silent_transitions == res_hm.num_transitions
    assert res_hm.num_arcs > 0

    evaluate_discovered_model(res_hm)
    assert res_hm.soundness.status in ("sound", "not_sound")
    for metric in (res_hm.fitness, res_hm.precision, res_hm.generalization, res_hm.simplicity):
        assert metric.status == "ok"
        assert metric.value is not None
        assert 0.0 <= metric.value <= 1.0

    csv_path = str(tmp_path / "metrics.csv")
    export_discovery_metrics_csv(csv_path, res_im)
    assert os.path.exists(csv_path)
    df_csv = pd.read_csv(csv_path)
    assert df_csv.loc[0, "Algoritma"] == "Inductive Miner"
    assert df_csv.loc[0, "Soundness"] == "Sound"
    assert int(df_csv.loc[0, "Visible Transitions"]) == res_im.num_visible_transitions
    assert int(df_csv.loc[0, "Silent Transitions"]) == res_im.num_silent_transitions


def test_metric_and_soundness_failures_display_na_not_zero(synthetic_ctx, monkeypatch):
    res = run_process_discovery(synthetic_ctx, algorithm="alpha")

    def _boom_prec(*args, **kwargs):
        raise RuntimeError("simulasi gagal precision")

    def _boom_sound(*args, **kwargs):
        raise RuntimeError("simulasi gagal soundness")

    monkeypatch.setattr(pm4py, "precision_token_based_replay", _boom_prec)
    monkeypatch.setattr(pm4py, "check_soundness", _boom_sound)

    evaluate_discovered_model(res, soundness_timeout_seconds=None)

    assert res.soundness.status == "na"
    assert res.soundness.display_label() == "N/A"
    assert "simulasi gagal soundness" in (res.soundness.error or "")

    assert res.precision.status == "error"
    assert res.precision.value is None
    assert res.precision.display_value() == "N/A"
    assert "simulasi gagal precision" in (res.precision.error or "")

    # Other metrics still succeed independently
    assert res.fitness.status == "ok"
    assert res.generalization.status == "ok"
    assert res.simplicity.status == "ok"

    df_csv = build_discovery_metrics_dataframe(res)
    assert df_csv.loc[0, "Precision"] == "N/A"
    assert df_csv.loc[0, "Soundness"] == "N/A"


def test_petri_net_view_render_zoom_and_png_svg_export(synthetic_ctx, tmp_path):
    app = QApplication.instance() or QApplication(sys.argv)
    res_im = run_process_discovery(synthetic_ctx, algorithm="inductive", noise_threshold=0.0)
    layout = compute_petri_net_layout(res_im.net, res_im.initial_marking, res_im.final_marking)
    assert len(layout.nodes) == res_im.num_places + res_im.num_transitions
    assert len(layout.arcs) == res_im.num_arcs

    view = PetriNetGraphicsView()
    try:
        assert not view.has_model()
        view.render_petri_net(res_im.net, res_im.initial_marking, res_im.final_marking)
        app.processEvents()
        assert view.has_model()

        z0 = view.current_zoom_percent()
        view.zoom_in()
        assert view.current_zoom_percent() >= z0
        view.zoom_out()
        view.fit_to_view()
        view.reset_zoom()
        assert view.current_zoom_percent() == 100

        png_path = str(tmp_path / "petri_im.png")
        svg_path = str(tmp_path / "petri_im.svg")
        view.export_png(png_path)
        view.export_svg(svg_path)

        assert os.path.exists(png_path) and os.path.getsize(png_path) > 100
        with open(png_path, "rb") as f:
            assert f.read(8) == b"\x89PNG\r\n\x1a\n"

        assert os.path.exists(svg_path) and os.path.getsize(svg_path) > 100
        with open(svg_path, "r", encoding="utf-8") as f:
            svg_txt = f.read()
        assert "<svg" in svg_txt

        view.clear_canvas()
        assert not view.has_model()
    finally:
        view.close()


def test_gui_process_discovery_tab_and_stale_reset(synthetic_ctx, monkeypatch):
    app = QApplication.instance() or QApplication(sys.argv)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args, **kwargs: QMessageBox.Ok)
    ov = analyze_overview(synthetic_ctx)
    r117 = analyze_exercise_11_7(synthetic_ctx)
    r1115 = analyze_exercise_11_15(synthetic_ctx)
    r1118 = analyze_exercise_11_18(synthetic_ctx, res_1115=r1115)
    r1122 = analyze_exercise_11_22(synthetic_ctx)
    tags = _compute_case_category_tags(ov, r117, r1115, r1118, r1122)

    bundle = FullAnalysisBundle(
        context=synthetic_ctx,
        report=synthetic_ctx.report,
        overview=ov,
        ex117=r117,
        ex1115=r1115,
        ex1118=r1118,
        ex1122=r1122,
        case_category_tags=tags,
    )

    win = MainWindow()
    try:
        win._on_analysis_finished(bundle)
        app.processEvents()
        assert win.windowTitle() == "Process Mining Desktop Analyzer"

        assert win.cmb_disc_algo.count() == 3
        algos = [win.cmb_disc_algo.itemData(i) for i in range(win.cmb_disc_algo.count())]
        assert algos == ["alpha", "inductive", "heuristics"]
        win.cmb_disc_algo.setCurrentIndex(2)
        assert win.lbl_disc_thresh.text() == "Dependency threshold:"
        assert win.spn_disc_dep.isEnabled()

        for algo_key in ("alpha", "inductive", "heuristics"):
            res = run_process_discovery(synthetic_ctx, algorithm=algo_key, noise_threshold=0.0, dependency_threshold=0.5)
            evaluate_discovered_model(res)
            win._on_discovery_finished(res)
            app.processEvents()

            assert win.petri_view.has_model()
            assert f"Place: {res.num_places}" == win.lbl_pn_places.text()
            assert f"Visible transition: {res.num_visible_transitions}" == win.lbl_pn_visible.text()
            assert f"Silent transition (tau): {res.num_silent_transitions}" == win.lbl_pn_silent.text()
            assert f"Arc: {res.num_arcs}" == win.lbl_pn_arcs.text()

        assert win.card_disc_soundness.lbl_val.text() in ("Sound", "Not Sound")
        assert win.btn_disc_eval.isEnabled()
        assert win.btn_disc_export_png.isEnabled()
        assert win.btn_disc_export_svg.isEnabled()
        assert win.btn_disc_export_csv.isEnabled()

        # Error handler MUST clear stale discovery results
        win._on_discovery_failed("Simulated discovery failure")
        app.processEvents()
        assert win.discovery_result is None
        assert not win.petri_view.has_model()
        assert win.lbl_pn_places.text() == "Place: —"
        assert win.lbl_pn_visible.text() == "Visible transition: —"
        assert win.lbl_pn_silent.text() == "Silent transition (tau): —"
        assert win.lbl_pn_arcs.text() == "Arc: —"
        assert win.card_disc_soundness.lbl_val.text() == "—"
        assert win.card_disc_fitness.lbl_val.text() == "—"
        assert not win.box_disc_error.isHidden()
        assert "Simulated discovery failure" in win.lbl_disc_err.text()

        # Re-populate then simulate loading a new log -> stale discovery state resets
        win._on_discovery_finished(res)
        assert win.petri_view.has_model()
        win._on_analysis_finished(bundle)
        assert win.discovery_result is None
        assert not win.petri_view.has_model()
        assert win.card_disc_soundness.lbl_val.text() == "—"
    finally:
        win.close()


def test_sepsis_real_dataset_alpha_and_inductive():
    sepsis_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "Sepsis Cases - Event Log.xes.gz",
    )
    if not os.path.exists(sepsis_path):
        pytest.skip("Sepsis Cases - Event Log.xes.gz not present in data/")

    ctx, report = load_and_validate_xes(sepsis_path)
    assert report.is_valid and ctx is not None
    assert report.total_cases == 1050
    assert report.total_events == 15214
    assert report.has_org_group
    assert "Diagnose" in report.detected_event_attributes

    res_a = run_process_discovery(ctx, algorithm="alpha")
    evaluate_discovered_model(res_a)
    assert res_a.soundness.status == "not_sound"
    assert res_a.fitness.status == "ok" and res_a.fitness.value is not None
    assert res_a.precision.status == "ok" and res_a.precision.value is not None
    assert res_a.generalization.status == "ok" and res_a.generalization.value is not None
    assert res_a.simplicity.status == "ok" and res_a.simplicity.value is not None

    res_i = run_process_discovery(ctx, algorithm="inductive", noise_threshold=0.0)
    evaluate_discovered_model(res_i, soundness_timeout_seconds=10.0)
    assert res_i.soundness.status == "sound"
    assert res_i.fitness.status == "ok" and pytest.approx(res_i.fitness.value, abs=1e-6) == 1.0
    assert res_i.precision.status == "ok" and res_i.precision.value is not None
    assert res_i.generalization.status == "ok" and res_i.generalization.value is not None
    assert res_i.simplicity.status == "ok" and res_i.simplicity.value is not None

    res_h = run_process_discovery(ctx, algorithm="heuristics", dependency_threshold=0.5)
    assert res_h.num_places > 0
    assert res_h.num_visible_transitions > 0
    assert res_h.num_silent_transitions >= 0
    assert res_h.num_visible_transitions + res_h.num_silent_transitions == res_h.num_transitions
    assert res_h.num_arcs > 0
    evaluate_discovered_model(res_h, soundness_timeout_seconds=10.0)
    assert res_h.fitness.status == "ok" and res_h.fitness.value is not None
    assert res_h.precision.status == "ok" and res_h.precision.value is not None
    assert res_h.generalization.status == "ok" and res_h.generalization.value is not None
    assert res_h.simplicity.status == "ok" and res_h.simplicity.value is not None
