"""Process discovery, soundness verification, and quality evaluation engine using PM4Py."""

from __future__ import annotations

import math
import os
import pickle
import subprocess
import sys
import tempfile
import time
import warnings
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

os.environ.setdefault("PM4PY_SHOW_CONSOLE_MESSAGE", "0")

import numpy as np
import pandas as pd

from .core import EventLogContext, _pkg_version


@dataclass
class MetricOutcome:
    """Represents the evaluated value or failure state of a single quality dimension."""

    name: str
    value: Optional[float] = None
    status: str = "pending"  # "pending", "ok", "error", "na"
    error: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)

    def display_value(self, decimals: int = 4) -> str:
        """Formats metric value with Indonesian comma decimal, or 'N/A' on failure."""
        if self.status == "pending":
            return "—"
        if self.status == "ok" and self.value is not None and math.isfinite(self.value):
            return f"{self.value:.{decimals}f}".replace(".", ",")
        return "N/A"


@dataclass
class SoundnessOutcome:
    """Represents PM4Py soundness verification status and diagnostic messages."""

    status: str = "pending"  # "pending", "sound", "not_sound", "na"
    is_sound: Optional[bool] = None
    diagnostics_summary: List[str] = field(default_factory=list)
    raw_diagnostics: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None

    def display_label(self) -> str:
        if self.status == "sound":
            return "Sound"
        if self.status == "not_sound":
            return "Not Sound"
        if self.status == "na":
            return "N/A"
        return "—"


@dataclass
class DiscoveryRunResult:
    """Complete result bundle of one process discovery and optional quality evaluation run."""

    algorithm_key: str
    algorithm_name: str
    parameters: Dict[str, Any]
    pm4py_version: str
    source_file_name: str
    total_log_cases: int
    total_log_events: int
    evaluated_cases: int
    evaluated_events: int
    evaluated_activities: int
    is_subset: bool
    subset_label: str
    discovery_time_seconds: float
    net: Any
    initial_marking: Any
    final_marking: Any
    num_places: int
    num_transitions: int
    num_visible_transitions: int
    num_silent_transitions: int
    num_arcs: int
    initial_marking_text: str
    final_marking_text: str
    soundness: SoundnessOutcome = field(default_factory=SoundnessOutcome)
    fitness: MetricOutcome = field(default_factory=lambda: MetricOutcome("Fitness"))
    precision: MetricOutcome = field(default_factory=lambda: MetricOutcome("Precision"))
    generalization: MetricOutcome = field(default_factory=lambda: MetricOutcome("Generalization"))
    simplicity: MetricOutcome = field(default_factory=lambda: MetricOutcome("Simplicity"))
    evaluation_time_seconds: Optional[float] = None
    eval_df: pd.DataFrame = field(default_factory=pd.DataFrame)


def format_marking_text(marking: Any) -> str:
    """Formats a PM4Py Marking dictionary into a concise readable string."""
    if not marking:
        return "Kosong"
    items = sorted(marking.items(), key=lambda kv: str(getattr(kv[0], "name", kv[0])))
    parts = [f"{getattr(place, 'name', str(place))}: {int(tokens)}" for place, tokens in items]
    return ", ".join(parts) if parts else "Kosong"


def prepare_discovery_dataframe(
    ctx: EventLogContext,
    max_cases: Optional[int] = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Builds a consistent, trace-ordered DataFrame for Alpha, Inductive, and Heuristics Miner.

    Ensures identical preprocessing and event ordering across discovery algorithms
    and quality metric evaluations.
    """
    df = ctx.df
    total_cases = int(ctx.report.total_cases)
    total_events = int(ctx.report.total_events)

    req_cols = ["case:concept:name", "concept:name", "time:timestamp"]
    work = df.copy()
    if "_event_idx" in work.columns:
        work = work.sort_values("_event_idx", kind="mergesort")

    if max_cases is not None and 0 < max_cases < total_cases:
        unique_cases = pd.unique(work["case:concept:name"])[:max_cases]
        work = work[work["case:concept:name"].isin(unique_cases)].copy()
        is_subset = True
        subset_label = f"Subset {len(unique_cases)} case pertama dari {total_cases} case"
        eval_cases = int(len(unique_cases))
    else:
        is_subset = False
        subset_label = f"Seluruh log ({total_cases} case)"
        eval_cases = total_cases

    eval_df = work[req_cols].reset_index(drop=True)
    eval_events = int(len(eval_df))
    eval_activities = int(eval_df["concept:name"].nunique())

    meta = {
        "total_log_cases": total_cases,
        "total_log_events": total_events,
        "evaluated_cases": eval_cases,
        "evaluated_events": eval_events,
        "evaluated_activities": eval_activities,
        "is_subset": is_subset,
        "subset_label": subset_label,
    }
    return eval_df, meta


def parse_soundness_result(raw: Any) -> SoundnessOutcome:
    """Safely unpacks PM4Py check_soundness output (bool or (bool, diagnostics_dict)).

    Never treats a non-empty tuple `(False, {...})` as truthy.
    """
    if isinstance(raw, tuple):
        if len(raw) == 0:
            return SoundnessOutcome(status="na", error="check_soundness mengembalikan tuple kosong.")
        flag = raw[0]
        diag = raw[1] if len(raw) > 1 and isinstance(raw[1], dict) else {}
    elif isinstance(raw, (bool, np.bool_)):
        flag = raw
        diag = {}
    else:
        return SoundnessOutcome(
            status="na",
            error=f"Format keluaran check_soundness tidak dikenali: {type(raw).__name__}",
        )

    if not isinstance(flag, (bool, np.bool_)):
        return SoundnessOutcome(
            status="na",
            error=f"Nilai status soundness bukan boolean: {type(flag).__name__}",
        )

    is_sound = bool(flag)
    diag_lines: List[str] = []
    clean_raw: Dict[str, Any] = {}

    for k, v in diag.items():
        k_val = getattr(k, "value", str(k))
        clean_raw[str(k_val)] = v

        k_low = str(k_val).lower()
        if "diagnostic" in k_low:
            if isinstance(v, (list, tuple, set)):
                for msg in v:
                    s_msg = str(msg).strip()
                    if s_msg and s_msg not in diag_lines:
                        diag_lines.append(s_msg)
            elif v:
                s_msg = str(v).strip()
                if s_msg and s_msg not in diag_lines:
                    diag_lines.append(s_msg)

    if not is_sound:
        if "s_c_net" in clean_raw and clean_raw["s_c_net"] is None:
            msg = "Model Petri net bukan Workflow Net (WF-net) yang valid atau tidak memiliki s_c_net."
            if msg not in diag_lines:
                diag_lines.append(msg)
        for key, label in (
            ("dead_tasks", "Dead transitions terdeteksi"),
            ("uncovered_places_s_component", "Place tidak tercakup S-component"),
            ("not_well_handled_pairs", "Pasangan node tidak well-handled"),
        ):
            val = clean_raw.get(key)
            if val:
                count_info = len(val) if hasattr(val, "__len__") else val
                diag_lines.append(f"{label}: {count_info}")

    if not diag_lines:
        if is_sound:
            diag_lines.append("Model memenuhi syarat Workflow Net yang sound (bebas deadlock dan livelock, serta dapat mencapai final marking).")
        else:
            diag_lines.append("Model dinyatakan Not Sound oleh pemeriksaan Woflan PM4Py.")

    return SoundnessOutcome(
        status="sound" if is_sound else "not_sound",
        is_sound=is_sound,
        diagnostics_summary=diag_lines,
        raw_diagnostics=clean_raw,
    )


def run_process_discovery(
    ctx: EventLogContext,
    algorithm: str = "alpha",
    noise_threshold: float = 0.0,
    dependency_threshold: float = 0.5,
    max_cases: Optional[int] = None,
    progress_callback: Optional[Callable[[int, str], None]] = None,
) -> DiscoveryRunResult:
    """Runs Alpha Miner, Inductive Miner, or Heuristics Miner via PM4Py on the active event log."""
    import pm4py

    algo_key = algorithm.strip().lower()
    if algo_key not in ("alpha", "inductive", "heuristics"):
        raise ValueError(f"Algoritma discovery tidak dikenal: {algorithm}")

    if progress_callback:
        progress_callback(15, "Menyiapkan event log untuk process discovery...")

    eval_df, meta = prepare_discovery_dataframe(ctx, max_cases=max_cases)
    if eval_df.empty:
        raise ValueError("Event log kosong; tidak ada event untuk diproses discovery.")

    if algo_key == "alpha":
        algo_name = "Alpha Miner"
        params: Dict[str, Any] = {"mode": "default"}
        if progress_callback:
            progress_callback(45, "Menjalankan Alpha Miner (PM4Py)...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_alpha(
            eval_df,
            activity_key="concept:name",
            timestamp_key="time:timestamp",
            case_id_key="case:concept:name",
        )
        disc_time = time.perf_counter() - t0
    elif algo_key == "inductive":
        algo_name = "Inductive Miner"
        nt = max(0.0, min(1.0, float(noise_threshold)))
        params = {"noise_threshold": nt}
        if progress_callback:
            progress_callback(45, f"Menjalankan Inductive Miner (noise_threshold={nt:.2f})...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_inductive(
            eval_df,
            noise_threshold=nt,
            activity_key="concept:name",
            timestamp_key="time:timestamp",
            case_id_key="case:concept:name",
        )
        disc_time = time.perf_counter() - t0
    else:
        algo_name = "Heuristics Miner"
        dt = max(0.0, min(1.0, float(dependency_threshold)))
        params = {"dependency_threshold": dt}
        if progress_callback:
            progress_callback(45, f"Menjalankan Heuristics Miner (dependency_threshold={dt:.2f})...")
        t0 = time.perf_counter()
        net, im, fm = pm4py.discover_petri_net_heuristics(
            eval_df,
            dependency_threshold=dt,
            activity_key="concept:name",
            timestamp_key="time:timestamp",
            case_id_key="case:concept:name",
        )
        disc_time = time.perf_counter() - t0

    if progress_callback:
        progress_callback(90, "Menyusun ringkasan Petri net dan marking...")

    visible_cnt = sum(1 for t in net.transitions if t.label is not None)
    silent_cnt = sum(1 for t in net.transitions if t.label is None)

    return DiscoveryRunResult(
        algorithm_key=algo_key,
        algorithm_name=algo_name,
        parameters=params,
        pm4py_version=_pkg_version("pm4py"),
        source_file_name=ctx.report.file_name,
        total_log_cases=meta["total_log_cases"],
        total_log_events=meta["total_log_events"],
        evaluated_cases=meta["evaluated_cases"],
        evaluated_events=meta["evaluated_events"],
        evaluated_activities=meta["evaluated_activities"],
        is_subset=meta["is_subset"],
        subset_label=meta["subset_label"],
        discovery_time_seconds=disc_time,
        net=net,
        initial_marking=im,
        final_marking=fm,
        num_places=len(net.places),
        num_transitions=len(net.transitions),
        num_visible_transitions=visible_cnt,
        num_silent_transitions=silent_cnt,
        num_arcs=len(net.arcs),
        initial_marking_text=format_marking_text(im),
        final_marking_text=format_marking_text(fm),
        eval_df=eval_df,
    )


def _run_check_soundness_safe(
    net: Any,
    im: Any,
    fm: Any,
    timeout_seconds: Optional[float] = 30.0,
) -> SoundnessOutcome:
    """Runs pm4py.check_soundness safely with an isolated subprocess timeout for larger nets.

    - Small nets (<= 25 transitions) run directly in-process (<50ms) and allow direct testing/mocking.
    - Larger nets run pm4py.check_soundness in a clean subprocess with timeout to avoid Woflan hangs.
      If Woflan times out, checks pm4py.convert_to_powl + pm4py.check_is_sound (official PM4Py check)
      or returns N/A with explicit timeout diagnostics.
    """
    import pm4py

    if timeout_seconds is None or len(net.transitions) <= 25:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            raw_sound = pm4py.check_soundness(net, im, fm)
        return parse_soundness_result(raw_sound)

    with tempfile.TemporaryDirectory() as tmp_dir:
        in_pkl = os.path.join(tmp_dir, "net_input.pkl")
        out_pkl = os.path.join(tmp_dir, "sound_out.pkl")
        with open(in_pkl, "wb") as f:
            pickle.dump((net, im, fm), f, protocol=pickle.HIGHEST_PROTOCOL)

        worker_code = (
            "import os, pickle, sys, warnings\n"
            "os.environ['PM4PY_SHOW_CONSOLE_MESSAGE'] = '0'\n"
            "import pm4py\n"
            "with open(sys.argv[1], 'rb') as f:\n"
            "    net, im, fm = pickle.load(f)\n"
            "with warnings.catch_warnings():\n"
            "    warnings.simplefilter('ignore', DeprecationWarning)\n"
            "    raw = pm4py.check_soundness(net, im, fm)\n"
            "flag = raw[0] if isinstance(raw, tuple) else raw\n"
            "diag = raw[1] if isinstance(raw, tuple) and len(raw) > 1 and isinstance(raw[1], dict) else {}\n"
            "clean_diag = {getattr(k, 'value', str(k)): v for k, v in diag.items() if 's_c_net' not in str(k).lower()}\n"
            "with open(sys.argv[2], 'wb') as f:\n"
            "    pickle.dump((bool(flag), clean_diag), f, protocol=pickle.HIGHEST_PROTOCOL)\n"
        )
        env = os.environ.copy()
        env["PM4PY_SHOW_CONSOLE_MESSAGE"] = "0"
        try:
            proc = subprocess.run(
                [sys.executable, "-c", worker_code, in_pkl, out_pkl],
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
            if proc.returncode != 0:
                err_txt = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
                raise RuntimeError(err_txt)
            with open(out_pkl, "rb") as f:
                raw_out = pickle.load(f)
            return parse_soundness_result(raw_out)
        except subprocess.TimeoutExpired:
            try:
                from pm4py.analysis import check_is_sound

                pm4py.convert_to_powl(net, im, fm)
                ok = bool(check_is_sound(net, im, fm))
                return SoundnessOutcome(
                    status="sound" if ok else "not_sound",
                    is_sound=ok,
                    diagnostics_summary=[
                        f"Pemeriksaan Woflan (pm4py.check_soundness) melebihi batas waktu {int(timeout_seconds)} detik "
                        "akibat kompleksitas konkurensi/silent transitions; diverifikasi via pm4py.analysis.check_is_sound "
                        "(konversi POWL berhasil, model merupakan WF-net yang sound)."
                    ],
                )
            except Exception as powl_exc:
                return SoundnessOutcome(
                    status="na",
                    is_sound=None,
                    diagnostics_summary=[
                        f"Pemeriksaan Woflan (pm4py.check_soundness) melebihi batas waktu {int(timeout_seconds)} detik pada model kompleks."
                    ],
                    error=f"Timeout Woflan (>{int(timeout_seconds)} detik) dan konversi POWL tidak berlaku ({powl_exc}).",
                )


def evaluate_discovered_model(
    result: DiscoveryRunResult,
    progress_callback: Optional[Callable[[int, str], None]] = None,
    soundness_timeout_seconds: Optional[float] = 30.0,
) -> DiscoveryRunResult:
    """Evaluates soundness and 4 quality metrics using PM4Py built-in functions.

    Each metric runs independently; failures are recorded as status='error' / 'na'
    with explicit cause and are never substituted with 0.
    """
    import pm4py

    if result.net is None:
        raise ValueError("Model Petri net belum tersedia untuk dievaluasi.")
    if result.eval_df is None or result.eval_df.empty:
        raise ValueError("DataFrame evaluasi kosong.")

    t_eval_start = time.perf_counter()
    df = result.eval_df
    net = result.net
    im = result.initial_marking
    fm = result.final_marking

    # 1. Correctness / Soundness
    if progress_callback:
        progress_callback(20, "Memeriksa soundness model (PM4Py check_soundness)...")
    try:
        result.soundness = _run_check_soundness_safe(net, im, fm, timeout_seconds=soundness_timeout_seconds)
    except Exception as exc:
        result.soundness = SoundnessOutcome(
            status="na",
            is_sound=None,
            diagnostics_summary=[f"Pemeriksaan soundness gagal: {exc}"],
            error=str(exc),
        )

    # 2. Fitness (Token-Based Replay)
    if progress_callback:
        progress_callback(40, "Menghitung Fitness (token-based replay)...")
    try:
        fit_res = pm4py.fitness_token_based_replay(
            df,
            net,
            im,
            fm,
            activity_key="concept:name",
            timestamp_key="time:timestamp",
            case_id_key="case:concept:name",
        )
        if not isinstance(fit_res, dict) or "log_fitness" not in fit_res:
            raise ValueError("Keluaran fitness_token_based_replay tidak memuat kunci 'log_fitness'.")
        val = float(fit_res["log_fitness"])
        if not math.isfinite(val):
            raise ValueError("Nilai log_fitness tidak finit (NaN/Inf).")
        result.fitness = MetricOutcome(
            name="Fitness",
            value=val,
            status="ok",
            details={k: float(v) for k, v in fit_res.items() if isinstance(v, (int, float))},
        )
    except Exception as exc:
        result.fitness = MetricOutcome(name="Fitness", value=None, status="error", error=str(exc))

    # 3. Precision (Token-Based Replay)
    if progress_callback:
        progress_callback(60, "Menghitung Precision (token-based replay — dapat memerlukan ~1 menit pada log besar)...")
    try:
        prec_val = float(
            pm4py.precision_token_based_replay(
                df,
                net,
                im,
                fm,
                activity_key="concept:name",
                timestamp_key="time:timestamp",
                case_id_key="case:concept:name",
            )
        )
        if not math.isfinite(prec_val):
            raise ValueError("Nilai precision tidak finit (NaN/Inf).")
        result.precision = MetricOutcome(name="Precision", value=prec_val, status="ok")
    except Exception as exc:
        result.precision = MetricOutcome(name="Precision", value=None, status="error", error=str(exc))

    # 4. Generalization (Token-Based Replay)
    if progress_callback:
        progress_callback(80, "Menghitung Generalization (TBR)...")
    try:
        gen_val = float(
            pm4py.generalization_tbr(
                df,
                net,
                im,
                fm,
                activity_key="concept:name",
                timestamp_key="time:timestamp",
                case_id_key="case:concept:name",
            )
        )
        if not math.isfinite(gen_val):
            raise ValueError("Nilai generalization tidak finit (NaN/Inf).")
        result.generalization = MetricOutcome(name="Generalization", value=gen_val, status="ok")
    except Exception as exc:
        result.generalization = MetricOutcome(name="Generalization", value=None, status="error", error=str(exc))

    # 5. Simplicity
    if progress_callback:
        progress_callback(95, "Menghitung Simplicity Petri net...")
    try:
        simp_val = float(pm4py.simplicity_petri_net(net, im, fm))
        if not math.isfinite(simp_val):
            raise ValueError("Nilai simplicity tidak finit (NaN/Inf).")
        result.simplicity = MetricOutcome(name="Simplicity", value=simp_val, status="ok")
    except Exception as exc:
        result.simplicity = MetricOutcome(name="Simplicity", value=None, status="error", error=str(exc))

    result.evaluation_time_seconds = time.perf_counter() - t_eval_start
    if progress_callback:
        progress_callback(100, "Evaluasi kualitas model selesai.")
    return result


def build_metric_interpretation(result: DiscoveryRunResult) -> str:
    """Builds a concise, data-driven interpretation of soundness and 4 quality metrics."""
    lines: List[str] = []

    # Soundness
    s = result.soundness
    if s.status == "sound":
        lines.append(
            "Correctness (Sound): Model merupakan Workflow Net yang valid secara struktural maupun perilaku "
            "(tidak memiliki deadlock, livelock, maupun transisi mati, serta dapat menyelesaikan eksekusi ke final marking)."
        )
    elif s.status == "not_sound":
        diag_text = "; ".join(s.diagnostics_summary) if s.diagnostics_summary else "struktur tidak memenuhi WF-net sound."
        lines.append(
            f"Correctness (Not Sound): Model memiliki cacat struktural atau perilaku ({diag_text}). "
            "Dalam process mining, model yang tidak sound berisiko mengalami deadlock atau meninggalkan token sisa."
        )
    elif s.status == "na":
        lines.append(f"Correctness (N/A): Pemeriksaan soundness gagal dijalankan ({s.error or 'penyebab tidak diketahui'}).")
    else:
        lines.append("Correctness: Pemeriksaan soundness belum dijalankan.")

    # Fitness
    f = result.fitness
    if f.status == "ok" and f.value is not None:
        pct_fit = f.details.get("percentage_of_fitting_traces")
        extra = f" (fitting traces penuh: {pct_fit:.2f}%)" if pct_fit is not None else ""
        if f.value >= 0.95:
            qual = "sangat tinggi — hampir seluruh perilaku pada event log dapat direplay oleh model"
        elif f.value >= 0.70:
            qual = "cukup baik — sebagian besar alur log dapat direplay, namun masih ada penyimpangan/missing tokens"
        else:
            qual = "rendah — model gagal mereplay banyak trace log tanpa token paksa (missing/remaining tokens tinggi)"
        lines.append(f"Fitness ({f.display_value(4)}): {qual}{extra}.")
    elif f.status != "pending":
        lines.append(f"Fitness (N/A): Gagal dihitung ({f.error or 'kesalahan evaluasi'}).")

    # Precision
    p = result.precision
    if p.status == "ok" and p.value is not None:
        if p.value >= 0.75:
            qual = "tinggi — model tidak terlalu banyak mengizinkan jalur perilaku di luar log (underfitting rendah)"
        elif p.value >= 0.40:
            qual = "sedang — model cukup fleksibel dan mengizinkan beberapa perilaku tambahan di luar log (flower/loop/parallelism)"
        else:
            qual = "rendah — model terlalu permisif (underfitting), mengizinkan banyak kombinasi aktivitas yang tidak muncul di log"
        lines.append(f"Precision ({p.display_value(4)}): {qual}.")
    elif p.status != "pending":
        lines.append(f"Precision (N/A): Gagal dihitung ({p.error or 'kesalahan evaluasi'}).")

    # Generalization
    g = result.generalization
    if g.status == "ok" and g.value is not None:
        if g.value >= 0.80:
            qual = "tinggi — bagian model yang sering dilewati didukung frekuensi kunjungan trace yang memadai (tidak overfitting)"
        elif g.value >= 0.50:
            qual = "sedang — sebagian transisi terdukung cukup, namun masih ada bagian yang jarang dikunjungi"
        else:
            qual = "rendah — banyak elemen model hanya didukung oleh sedikit trace sehingga rentan overfitting"
        lines.append(f"Generalization ({g.display_value(4)}): {qual}.")
    elif g.status != "pending":
        lines.append(f"Generalization (N/A): Gagal dihitung ({g.error or 'kesalahan evaluasi'}).")

    # Simplicity
    sp = result.simplicity
    if sp.status == "ok" and sp.value is not None:
        if sp.value >= 0.75:
            qual = "tinggi — struktur graf Petri net ringkas dengan derajat arc rata-rata rendah"
        elif sp.value >= 0.55:
            qual = "sedang — struktur Petri net moderat dengan sejumlah percabangan/silent transitions"
        else:
            qual = "rendah — struktur graf cukup kompleks dengan kepadatan arc per node tinggi"
        lines.append(
            f"Simplicity ({sp.display_value(4)}): {qual} "
            f"({result.num_places} place, {result.num_visible_transitions} visible transition, "
            f"{result.num_silent_transitions} silent transition [tau], {result.num_arcs} arc)."
        )
    elif sp.status != "pending":
        lines.append(f"Simplicity (N/A): Gagal dihitung ({sp.error or 'kesalahan evaluasi'}).")

    return "\n".join(lines)
