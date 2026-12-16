"""Analysis engine implementing F02 through F07 and optional enrichment features."""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .core import (
    INVALID_RESOURCE_STRINGS,
    EventLogContext,
    ValidationReport,
    _ensure_stripped_str,
    is_valid_activity,
    is_valid_resource,
)


def format_duration_human(days: float) -> str:
    """Formats duration in days into an adaptive human-readable string with units."""
    if pd.isna(days) or days < 0:
        return "0.0000 hari (0.0 dtk)"
    sec = days * 86400.0
    if sec < 60.0:
        return f"{sec:.2f} detik ({days:.6f} hari)"
    if sec < 3600.0:
        mins = sec / 60.0
        return f"{mins:.2f} menit ({days:.5f} hari)"
    if sec < 86400.0:
        hrs = sec / 3600.0
        return f"{hrs:.2f} jam ({days:.4f} hari)"
    hrs = sec / 3600.0
    return f"{days:.2f} hari ({days:.4f} hari / {hrs:.1f} jam)"


@dataclass
class OverviewResult:
    """F02 — Event Log Overview and descriptive statistics."""
    total_cases: int
    total_events: int
    unique_activities: int
    unique_resources: int
    log_start_time: str
    log_end_time: str
    mean_cycle_time_days: float
    mean_cycle_time_hours: float
    mean_cycle_time_seconds: float
    median_cycle_time_days: float
    min_cycle_time_days: float
    max_cycle_time_days: float
    std_cycle_time_days: float
    fast_cases_count: int
    fast_cases_pct: float
    fast_cases_mean_days: float
    slow_cases_count: int
    slow_cases_pct: float
    slow_cases_mean_days: float
    activity_table: pd.DataFrame
    case_table: pd.DataFrame
    lifecycle_counts: Dict[str, int] = field(default_factory=dict)


@dataclass
class SubQuestion117:
    """Stores result for a single sub-question (A, B, C, D, or E) of Exercise 11.7."""
    code: str
    title: str
    rule_description: str
    filter_type: str
    case_count: int
    total_cases_denominator: int
    case_percentage: float
    mean_duration_days: float
    mean_duration_hours: float
    mean_duration_seconds: float
    median_duration_days: float
    min_duration_days: float
    max_duration_days: float
    case_df: pd.DataFrame


@dataclass
class Exercise117Result:
    """F03 — Complete results for Exercise 11.7 (A-E) plus diagnostic notes."""
    sub_a: SubQuestion117
    sub_b: SubQuestion117
    sub_c: SubQuestion117
    sub_d: SubQuestion117
    sub_e: SubQuestion117
    overlap_c_and_d_count: int
    contains_cancelled_anywhere_count: int
    contains_cancelled_anywhere_mean_days: float
    overlap_c_and_d_case_ids: List[str] = field(default_factory=list)


@dataclass
class Exercise1115Result:
    """F04 — Results for Exercise 11.15 (Repeated complete activity >= 2x)."""
    target_activity: str
    min_occurrences: int
    lifecycle_filter: str
    rule_description: str
    matching_case_count: int
    total_cases_denominator: int
    matching_percentage: float
    cases_with_at_least_one_complete: int
    cases_with_two_all_lifecycles: int
    excluded_by_lifecycle_count: int
    example_excluded_case_id: Optional[str]
    example_excluded_events_df: pd.DataFrame
    case_summary_df: pd.DataFrame
    evidence_events_df: pd.DataFrame
    excluded_case_ids: List[str] = field(default_factory=list)
    excluded_summary_df: pd.DataFrame = field(default_factory=pd.DataFrame)


@dataclass
class Exercise1118Result:
    """F05 — Results for Exercise 11.18 (Repeated complete >= 2x by same resource)."""
    target_activity: str
    min_occurrences: int
    lifecycle_filter: str
    rule_description: str
    matching_case_count: int
    total_cases_denominator: int
    matching_percentage: float
    cases_from_1115_excluded_diff_resource: List[str]
    excluded_diff_resource_evidence_df: pd.DataFrame
    case_resource_summary_df: pd.DataFrame
    evidence_events_df: pd.DataFrame


@dataclass
class Exercise1122Result:
    """F06 — Results for Exercise 11.22 (O_Cancelled eventually followed by O_Accepted)."""
    first_activity: str
    second_activity: str
    rule_description: str
    matching_case_count: int
    total_cases_denominator: int
    matching_percentage: float
    both_present_any_order_count: int
    reverse_only_count: int
    same_offer_id_matching_count: int
    case_summary_df: pd.DataFrame
    evidence_events_df: pd.DataFrame
    excluded_case_ids: List[str] = field(default_factory=list)


def analyze_overview(ctx: EventLogContext) -> OverviewResult:
    """F02 — Computes overall event log statistics and case duration table."""
    df = ctx.df
    cs = ctx.case_summary_df

    total_cases = len(cs)
    total_events = len(df)

    # Filter valid activities consistently with valid resources
    unique_acts = sum(1 for v in df["concept:name"].dropna().unique() if is_valid_activity(v))

    if "org:resource" in df.columns:
        unique_res = sum(1 for v in df["org:resource"].dropna().unique() if is_valid_resource(v))
    else:
        unique_res = 0

    min_ts = df["time:timestamp"].min() if not df.empty else None
    max_ts = df["time:timestamp"].max() if not df.empty else None

    # Handle duration series safely against NaN
    dur_days = cs["duration_days"].fillna(0.0) if not cs.empty else pd.Series(dtype=float)
    dur_hours = cs["duration_hours"].fillna(0.0) if not cs.empty else pd.Series(dtype=float)
    dur_secs = cs["duration_seconds"].fillna(0.0) if not cs.empty else pd.Series(dtype=float)

    mean_days = float(dur_days.mean()) if total_cases > 0 else 0.0
    mean_hours = float(dur_hours.mean()) if total_cases > 0 else 0.0
    mean_secs = float(dur_secs.mean()) if total_cases > 0 else 0.0
    median_days = float(dur_days.median()) if total_cases > 0 else 0.0
    min_days = float(dur_days.min()) if total_cases > 0 else 0.0
    max_days = float(dur_days.max()) if total_cases > 0 else 0.0
    std_days = float(dur_days.std(ddof=1)) if total_cases > 1 else 0.0
    if pd.isna(std_days):
        std_days = 0.0

    # Optional enrichment (Section 12): Fast (< 45 days) vs Slow (>= 45 days) cases (Example 11.10)
    # Complementary boolean mask ensures fast_cnt + slow_cnt == total_cases (100.0%)
    fast_mask = dur_days < 45.0
    slow_mask = ~fast_mask
    fast_cnt = int(fast_mask.sum())
    slow_cnt = int(slow_mask.sum())
    fast_pct = (fast_cnt / total_cases * 100.0) if total_cases > 0 else 0.0
    slow_pct = (slow_cnt / total_cases * 100.0) if total_cases > 0 else 0.0
    fast_mean = float(dur_days[fast_mask].mean()) if fast_cnt > 0 else 0.0
    slow_mean = float(dur_days[slow_mask].mean()) if slow_cnt > 0 else 0.0
    if pd.isna(fast_mean):
        fast_mean = 0.0
    if pd.isna(slow_mean):
        slow_mean = 0.0

    lc_counts: Dict[str, int] = {}
    if ctx.report.has_lifecycle and "lifecycle:transition" in df.columns and not df.empty:
        vc = df["lifecycle:transition"].value_counts(dropna=True)
        agg: Dict[str, int] = {}
        for k, v in vc.items():
            clean_k = str(k).strip().lower()
            if clean_k not in {"", "nan", "none", "null", "undefined"}:
                agg[clean_k] = agg.get(clean_k, 0) + int(v)
        lc_counts = dict(sorted(agg.items(), key=lambda kv: kv[1], reverse=True))

    return OverviewResult(
        total_cases=total_cases,
        total_events=total_events,
        unique_activities=unique_acts,
        unique_resources=unique_res,
        log_start_time=str(min_ts) if min_ts is not None else "-",
        log_end_time=str(max_ts) if max_ts is not None else "-",
        mean_cycle_time_days=mean_days,
        mean_cycle_time_hours=mean_hours,
        mean_cycle_time_seconds=mean_secs,
        median_cycle_time_days=median_days,
        min_cycle_time_days=min_days,
        max_cycle_time_days=max_days,
        std_cycle_time_days=std_days,
        fast_cases_count=fast_cnt,
        fast_cases_pct=fast_pct,
        fast_cases_mean_days=fast_mean,
        slow_cases_count=slow_cnt,
        slow_cases_pct=slow_pct,
        slow_cases_mean_days=slow_mean,
        activity_table=ctx.activity_freq_df,
        case_table=cs,
        lifecycle_counts=lc_counts,
    )


def _make_subquestion_117(
    code: str,
    title: str,
    rule_description: str,
    filter_type: str,
    case_df: pd.DataFrame,
    total_cases: int,
) -> SubQuestion117:
    cnt = len(case_df)
    pct = (cnt / total_cases * 100.0) if total_cases > 0 else 0.0
    if cnt > 0:
        mean_d = float(case_df["duration_days"].mean())
        mean_h = float(case_df["duration_hours"].mean())
        mean_s = float(case_df["duration_seconds"].mean())
        med_d = float(case_df["duration_days"].median())
        min_d = float(case_df["duration_days"].min())
        max_d = float(case_df["duration_days"].max())
    else:
        mean_d = mean_h = mean_s = med_d = min_d = max_d = 0.0

    return SubQuestion117(
        code=code,
        title=title,
        rule_description=rule_description,
        filter_type=filter_type,
        case_count=cnt,
        total_cases_denominator=total_cases,
        case_percentage=pct,
        mean_duration_days=mean_d,
        mean_duration_hours=mean_h,
        mean_duration_seconds=mean_s,
        median_duration_days=med_d,
        min_duration_days=min_d,
        max_duration_days=max_d,
        case_df=case_df,
    )


def analyze_exercise_11_7(ctx: EventLogContext) -> Exercise117Result:
    """F03 — Computes answers and case evidence for Exercise 11.7 (A-E).

    Operates on the PM4Py-parsed event log DataFrame using case-level trace filtering
    semantics while preserving full trace cycle time computed before any event removal (Section 7.1).
    """
    df = ctx.df
    cs = ctx.case_summary_df
    total_cases = len(cs)
    case_col = "case:concept:name"
    act_col = "concept:name"

    # 11.7 A & B: All unique cases in active log
    sub_a = _make_subquestion_117(
        code="11.7 A",
        title="Jumlah Keseluruhan Case",
        rule_description="Hitung seluruh unique case/trace dari keseluruhan event log aktif.",
        filter_type="All Cases (Unique case:concept:name)",
        case_df=cs,
        total_cases=total_cases,
    )
    sub_b = _make_subquestion_117(
        code="11.7 B",
        title="Rata-rata Cycle Time Seluruh Case",
        rule_description="Durasi tiap case = timestamp event terakhir dikurangi event pertama pada trace; dihitung rata-ratanya dalam satuan hari.",
        filter_type="All Cases Cycle Time (Last Timestamp - First Timestamp)",
        case_df=cs,
        total_cases=total_cases,
    )

    # 11.7 C: Successful cases -> Case CONTAINS at least one event O_Accepted
    c_mask = df[act_col] == "O_Accepted"
    c_case_ids = df.loc[c_mask, case_col].unique()
    c_occurrences = df.loc[c_mask].groupby(case_col, sort=False).size()
    cs_c = cs.loc[cs.index.intersection(c_case_ids)].copy()
    cs_c["trigger_activity"] = "O_Accepted"
    cs_c["trigger_count"] = cs_c["case_id"].map(c_occurrences).fillna(0).astype(int)

    sub_c = _make_subquestion_117(
        code="11.7 C",
        title="Successful Cases & Rata-rata Cycle Time",
        rule_description="Contains Filter: Case memuat setidaknya satu event 'O_Accepted' (dihitung 1x per case meskipun O_Accepted muncul >1x).",
        filter_type="Contains('O_Accepted')",
        case_df=cs_c,
        total_cases=total_cases,
    )

    # 11.7 D: Unsuccessful cases -> Case CONTAINS at least one event O_Refused
    d_mask = df[act_col] == "O_Refused"
    d_case_ids = df.loc[d_mask, case_col].unique()
    d_occurrences = df.loc[d_mask].groupby(case_col, sort=False).size()
    cs_d = cs.loc[cs.index.intersection(d_case_ids)].copy()
    cs_d["trigger_activity"] = "O_Refused"
    cs_d["trigger_count"] = cs_d["case_id"].map(d_occurrences).fillna(0).astype(int)

    sub_d = _make_subquestion_117(
        code="11.7 D",
        title="Unsuccessful Cases & Rata-rata Cycle Time",
        rule_description="Contains Filter: Case memuat setidaknya satu event 'O_Refused' (tidak dipaksa saling eksklusif dengan 11.7 C).",
        filter_type="Contains('O_Refused')",
        case_df=cs_d,
        total_cases=total_cases,
    )

    # 11.7 E: Canceled cases -> LAST event in trace is O_Cancelled
    cs_e = cs[cs["last_activity"] == "O_Cancelled"].copy()
    e_occurrences = df.loc[df[act_col] == "O_Cancelled"].groupby(case_col, sort=False).size()
    cs_e["trigger_activity"] = "O_Cancelled (Endpoint)"
    cs_e["trigger_count"] = cs_e["case_id"].map(e_occurrences).fillna(0).astype(int)

    sub_e = _make_subquestion_117(
        code="11.7 E",
        title="Canceled Cases & Rata-rata Cycle Time",
        rule_description="Endpoint Filter: Event TERAKHIR pada urutan trace adalah 'O_Cancelled' (case dengan O_Cancelled di tengah trace tetapi diikuti event lain tidak lolos).",
        filter_type="EndsWith('O_Cancelled')",
        case_df=cs_e,
        total_cases=total_cases,
    )

    overlap_ids = sorted(list(set(cs_c.index).intersection(set(cs_d.index))))
    overlap_cd = len(overlap_ids)
    contains_canc_ids = df.loc[df[act_col] == "O_Cancelled", case_col].unique()
    cs_contains_canc = cs.loc[cs.index.intersection(contains_canc_ids)]
    contains_canc_mean = float(cs_contains_canc["duration_days"].mean()) if len(cs_contains_canc) > 0 else 0.0

    return Exercise117Result(
        sub_a=sub_a,
        sub_b=sub_b,
        sub_c=sub_c,
        sub_d=sub_d,
        sub_e=sub_e,
        overlap_c_and_d_count=overlap_cd,
        contains_cancelled_anywhere_count=len(cs_contains_canc),
        contains_cancelled_anywhere_mean_days=contains_canc_mean,
        overlap_c_and_d_case_ids=[str(x) for x in overlap_ids],
    )


def analyze_exercise_11_15(
    ctx: EventLogContext,
    target_activity: str = "W_Assess potential fraud",
    min_occurrences: int = 2,
    complete_only: bool = True,
) -> Exercise1115Result:
    """F04 — Analyzes cases where target_activity (W_Assess potential fraud) is completed >= 2 times.

    Matches activity name case-insensitively so 'W_Assess Potential Fraud' (PDF prompt)
    and 'W_Assess potential fraud' (BPIC17 XES concept:name) both match seamlessly.
    """
    df = ctx.df
    cs = ctx.case_summary_df
    total_cases = len(cs)
    case_col = "case:concept:name"
    act_col = "concept:name"
    lc_col = "lifecycle:transition"
    res_col = "org:resource"

    target_lower = target_activity.strip().lower()
    matching_acts = [
        v for v in df[act_col].dropna().unique()
        if str(v).strip().lower() == target_lower
    ]
    act_events = df[df[act_col].isin(matching_acts)].copy()

    # Count all lifecycle occurrences per case for comparison (Section 7.2)
    all_lc_counts = act_events.groupby(case_col, sort=False).size()
    cases_two_all_lc = all_lc_counts[all_lc_counts >= min_occurrences].index.tolist()

    has_lc = ctx.report.has_lifecycle and (lc_col in df.columns)
    if complete_only and has_lc:
        comp_events = act_events[act_events[lc_col].astype(str).str.strip().str.lower() == "complete"].copy()
        lc_label = "lifecycle:transition == 'complete'"
    else:
        comp_events = act_events.copy()
        lc_label = "Semua lifecycle (atau atribut lifecycle tidak ada)"

    comp_counts = comp_events.groupby(case_col, sort=False).size()
    cases_at_least_one = int((comp_counts >= 1).sum())
    qualifying_counts = comp_counts[comp_counts >= min_occurrences]
    qualifying_case_ids = qualifying_counts.index.tolist()

    # Find cases excluded by complete-only filter (had >=2 events across all lifecycles, but <2 complete)
    excluded_ids = sorted(list(set(cases_two_all_lc) - set(qualifying_case_ids)))
    example_excl_id = excluded_ids[0] if excluded_ids else None
    if example_excl_id is not None:
        example_excl_df = act_events[act_events[case_col] == example_excl_id].copy()
    else:
        example_excl_df = pd.DataFrame()

    if excluded_ids:
        excluded_summary_df = pd.DataFrame({
            "case_id": [str(cid) for cid in excluded_ids],
            "complete_occurrences": [int(comp_counts.get(cid, 0)) for cid in excluded_ids],
            "all_lifecycle_occurrences": [int(all_lc_counts.get(cid, 0)) for cid in excluded_ids],
        })
    else:
        excluded_summary_df = pd.DataFrame(columns=["case_id", "complete_occurrences", "all_lifecycle_occurrences"])

    # Build summary table per qualifying case
    summary_rows = []
    for cid in qualifying_case_ids:
        c_comp = comp_events[comp_events[case_col] == cid]
        c_all = act_events[act_events[case_col] == cid]
        resources_list = (
            c_comp[res_col].dropna().astype(str).tolist()
            if res_col in c_comp.columns
            else []
        )
        unique_valid_res = [r for r in dict.fromkeys(resources_list) if is_valid_resource(r)]
        dur_days = float(cs.loc[cid, "duration_days"]) if cid in cs.index else 0.0
        total_ev_in_case = int(cs.loc[cid, "event_count"]) if cid in cs.index else 0
        summary_rows.append({
            "case_id": cid,
            "complete_occurrences": int(len(c_comp)),
            "all_lifecycle_occurrences": int(len(c_all)),
            "resources_involved": ", ".join(resources_list) if resources_list else "-",
            "unique_valid_resources": len(unique_valid_res),
            "first_complete_time": str(c_comp["time:timestamp"].iloc[0]),
            "last_complete_time": str(c_comp["time:timestamp"].iloc[-1]),
            "case_total_events": total_ev_in_case,
            "case_duration_days": dur_days,
        })

    case_summary_df = pd.DataFrame(summary_rows)
    evidence_df = comp_events[comp_events[case_col].isin(qualifying_case_ids)].copy()

    rule_desc = (
        f"Pilih case dengan aktivitas '{target_activity}' berstatus {lc_label} "
        f"sebanyak minimal {min_occurrences} kali dalam satu trace."
    )
    pct = (len(qualifying_case_ids) / total_cases * 100.0) if total_cases > 0 else 0.0

    return Exercise1115Result(
        target_activity=target_activity,
        min_occurrences=min_occurrences,
        lifecycle_filter=lc_label,
        rule_description=rule_desc,
        matching_case_count=len(qualifying_case_ids),
        total_cases_denominator=total_cases,
        matching_percentage=pct,
        cases_with_at_least_one_complete=cases_at_least_one,
        cases_with_two_all_lifecycles=len(cases_two_all_lc),
        excluded_by_lifecycle_count=len(excluded_ids),
        example_excluded_case_id=example_excl_id,
        example_excluded_events_df=example_excl_df,
        case_summary_df=case_summary_df,
        evidence_events_df=evidence_df,
        excluded_case_ids=[str(x) for x in excluded_ids],
        excluded_summary_df=excluded_summary_df,
    )


def analyze_exercise_11_18(
    ctx: EventLogContext,
    target_activity: str = "W_Assess potential fraud",
    min_occurrences: int = 2,
    complete_only: bool = True,
    res_1115: Optional[Exercise1115Result] = None,
) -> Exercise1118Result:
    """F05 — Analyzes cases where target_activity is completed >= 2 times by the SAME valid resource.

    Explicitly excludes missing/empty/unknown resource values so two blank resources
    are never treated as the same resource (Section 4 & F05).
    """
    if res_1115 is None:
        res_1115 = analyze_exercise_11_15(
            ctx, target_activity=target_activity, min_occurrences=min_occurrences, complete_only=complete_only
        )
    df = ctx.df
    cs = ctx.case_summary_df
    total_cases = len(cs)
    case_col = "case:concept:name"
    act_col = "concept:name"
    lc_col = "lifecycle:transition"
    res_col = "org:resource"

    cases_1115_ids = (
        res_1115.case_summary_df["case_id"].astype(str).tolist()
        if not res_1115.case_summary_df.empty
        else []
    )

    if not ctx.report.has_resource or res_col not in df.columns:
        diff_res_cases = sorted(cases_1115_ids)
        diff_ev_df = (
            res_1115.evidence_events_df[res_1115.evidence_events_df[case_col].isin(diff_res_cases)].copy()
            if (diff_res_cases and not res_1115.evidence_events_df.empty)
            else pd.DataFrame()
        )
        return Exercise1118Result(
            target_activity=target_activity,
            min_occurrences=min_occurrences,
            lifecycle_filter=res_1115.lifecycle_filter,
            rule_description="Atribut org:resource tidak tersedia atau seluruhnya kosong/tidak valid pada dataset.",
            matching_case_count=0,
            total_cases_denominator=total_cases,
            matching_percentage=0.0,
            cases_from_1115_excluded_diff_resource=diff_res_cases,
            excluded_diff_resource_evidence_df=diff_ev_df,
            case_resource_summary_df=pd.DataFrame(),
            evidence_events_df=pd.DataFrame(),
        )

    target_lower = target_activity.strip().lower()
    matching_acts = [
        v for v in df[act_col].dropna().unique()
        if str(v).strip().lower() == target_lower
    ]
    act_events = df[df[act_col].isin(matching_acts)].copy()
    has_lc = ctx.report.has_lifecycle and (lc_col in df.columns)
    if complete_only and has_lc:
        comp_events = act_events[act_events[lc_col].astype(str).str.strip().str.lower() == "complete"].copy()
    else:
        comp_events = act_events.copy()

    # Filter out empty/missing/placeholder resources explicitly
    if comp_events.empty:
        valid_comp_events = comp_events.copy()
        valid_comp_events["_clean_resource"] = pd.Series(dtype=str)
    else:
        valid_res_mask = comp_events[res_col].apply(is_valid_resource).astype(bool)
        valid_comp_events = comp_events[valid_res_mask].copy()
        valid_comp_events["_clean_resource"] = valid_comp_events[res_col].astype(str).str.strip()

    # Group by (case_id, resource)
    pair_counts = valid_comp_events.groupby([case_col, "_clean_resource"], sort=False).size()
    qualifying_pairs = pair_counts[pair_counts >= min_occurrences]

    qualifying_case_ids = qualifying_pairs.index.get_level_values(0).unique().tolist()

    summary_rows = []
    evidence_indices = []
    for (cid, rid), cnt in qualifying_pairs.items():
        pair_ev = valid_comp_events[
            (valid_comp_events[case_col] == cid) & (valid_comp_events["_clean_resource"] == rid)
        ]
        evidence_indices.extend(pair_ev.index.tolist())
        total_comp_in_case = int((comp_events[case_col] == cid).sum())
        dur_days = float(cs.loc[cid, "duration_days"]) if cid in cs.index else 0.0
        event_ids = (
            ", ".join(pair_ev["EventID"].dropna().astype(str).tolist())
            if "EventID" in pair_ev.columns
            else "-"
        )
        summary_rows.append({
            "case_id": str(cid),
            "resource_id": str(rid),
            "same_resource_completions": int(cnt),
            "total_case_completions": total_comp_in_case,
            "first_complete_time": str(pair_ev["time:timestamp"].iloc[0]),
            "last_complete_time": str(pair_ev["time:timestamp"].iloc[-1]),
            "evidence_event_ids": event_ids,
            "case_duration_days": dur_days,
        })

    case_resource_summary_df = pd.DataFrame(summary_rows)
    evidence_df = valid_comp_events.loc[sorted(list(set(evidence_indices)))].drop(columns=["_clean_resource"], errors="ignore")

    # Identify cases that passed 11.15 (>=2 complete) but failed 11.18 (different resources or empty resources)
    diff_res_cases = sorted(list(set(cases_1115_ids) - set(qualifying_case_ids)))
    diff_res_evidence_df = comp_events[comp_events[case_col].isin(diff_res_cases)].copy()

    rule_desc = (
        f"Pilih case dengan aktivitas '{target_activity}' berstatus {res_1115.lifecycle_filter} "
        f"yang diselesaikan minimal {min_occurrences} kali oleh org:resource yang SAMA (resource kosong/tidak valid diabaikan)."
    )
    pct = (len(qualifying_case_ids) / total_cases * 100.0) if total_cases > 0 else 0.0

    return Exercise1118Result(
        target_activity=target_activity,
        min_occurrences=min_occurrences,
        lifecycle_filter=res_1115.lifecycle_filter,
        rule_description=rule_desc,
        matching_case_count=len(qualifying_case_ids),
        total_cases_denominator=total_cases,
        matching_percentage=pct,
        cases_from_1115_excluded_diff_resource=diff_res_cases,
        excluded_diff_resource_evidence_df=diff_res_evidence_df,
        case_resource_summary_df=case_resource_summary_df,
        evidence_events_df=evidence_df,
    )


def analyze_exercise_11_22(
    ctx: EventLogContext,
    first_activity: str = "O_Cancelled",
    second_activity: str = "O_Accepted",
) -> Exercise1122Result:
    """F06 — Analyzes cases where first_activity (O_Cancelled) is eventually followed by second_activity (O_Accepted).

    Definition (Section 3, 4, 7.3):
    There exists a pair of positions i < j in the trace such that event i is O_Cancelled
    and event j is O_Accepted (not necessarily adjacent).
    Condition: earliest_trace_pos(O_Cancelled) < latest_trace_pos(O_Accepted).
    """
    df = ctx.df
    cs = ctx.case_summary_df
    total_cases = len(cs)
    case_col = "case:concept:name"
    act_col = "concept:name"

    sub = df[df[act_col].isin([first_activity, second_activity])]
    first_ev = sub[sub[act_col] == first_activity]
    second_ev = sub[sub[act_col] == second_activity]

    # Earliest occurrence of first_activity per case, and latest occurrence of second_activity per case
    first_qual_all = first_ev.groupby(case_col, sort=False).first()
    second_qual_all = second_ev.groupby(case_col, sort=False).last()

    common_cases = first_qual_all.index.intersection(second_qual_all.index)
    if len(common_cases) > 0:
        valid_mask = first_qual_all.loc[common_cases, "_trace_pos"] < second_qual_all.loc[common_cases, "_trace_pos"]
        qualifying_cases = common_cases[valid_mask].tolist()
        reverse_only_cases = common_cases[~valid_mask].tolist()
    else:
        qualifying_cases = []
        reverse_only_cases = []

    has_offer = "OfferID" in df.columns
    if qualifying_cases:
        qual_sub = sub[sub[case_col].isin(qualifying_cases)].copy()
        f_df = first_qual_all.loc[qualifying_cases]
        s_df = second_qual_all.loc[qualifying_cases]
        c_df = cs.reindex(qualifying_cases)

        f_pos = f_df["_trace_pos"].to_numpy(dtype=np.int64)
        s_pos = s_df["_trace_pos"].to_numpy(dtype=np.int64)
        f_ts_series = f_df["time:timestamp"].reset_index(drop=True)
        s_ts_series = s_df["time:timestamp"].reset_index(drop=True)
        gap_events = (s_pos - f_pos - 1).astype(np.int64)
        gap_days = (s_ts_series - f_ts_series).dt.total_seconds().to_numpy() / 86400.0

        if has_offer:
            f_offer = f_df["OfferID"].where(f_df["OfferID"].notna(), "-").astype(str).to_numpy()
            s_offer = s_df["OfferID"].where(s_df["OfferID"].notna(), "-").astype(str).to_numpy()
        else:
            f_offer = np.full(len(qualifying_cases), "-", dtype=object)
            s_offer = np.full(len(qualifying_cases), "-", dtype=object)

        last_acts = c_df["last_activity"].fillna("-").astype(str).to_numpy()
        dur_days = c_df["duration_days"].fillna(0.0).to_numpy(dtype=float)

        case_summary_df = pd.DataFrame({
            "case_id": [str(cid) for cid in qualifying_cases],
            "cancelled_trace_pos": f_pos,
            "cancelled_timestamp": f_ts_series.astype(str).to_numpy(),
            "cancelled_offer_id": f_offer,
            "accepted_trace_pos": s_pos,
            "accepted_timestamp": s_ts_series.astype(str).to_numpy(),
            "accepted_offer_id": s_offer,
            "intervening_events_count": gap_events,
            "time_between_days": gap_days,
            "trace_end_activity": last_acts,
            "case_duration_days": dur_days,
        })
    else:
        qual_sub = sub.iloc[0:0].copy()
        case_summary_df = pd.DataFrame(columns=[
            "case_id",
            "cancelled_trace_pos",
            "cancelled_timestamp",
            "cancelled_offer_id",
            "accepted_trace_pos",
            "accepted_timestamp",
            "accepted_offer_id",
            "intervening_events_count",
            "time_between_days",
            "trace_end_activity",
            "case_duration_days",
        ])

    # Section 7.3 additional check: Offer-ID level analysis (labelled separately)
    same_offer_count = 0
    if has_offer and not sub.empty:
        sub_offer = sub.dropna(subset=["OfferID"])
        sub_offer = sub_offer[sub_offer["OfferID"].astype(str).str.strip() != ""]
        if not sub_offer.empty:
            f_off = sub_offer[sub_offer[act_col] == first_activity].groupby([case_col, "OfferID"], sort=False)["_trace_pos"].min()
            s_off = sub_offer[sub_offer[act_col] == second_activity].groupby([case_col, "OfferID"], sort=False)["_trace_pos"].max()
            comm_off = f_off.index.intersection(s_off.index)
            if len(comm_off) > 0:
                valid_off = comm_off[f_off.loc[comm_off] < s_off.loc[comm_off]]
                same_offer_count = int(valid_off.get_level_values(0).nunique())

    pct = (len(qualifying_cases) / total_cases * 100.0) if total_cases > 0 else 0.0
    rule_desc = (
        f"Eventually Follows Filter (Level Trace/Case): Terdapat pasangan posisi i < j dalam satu trace "
        f"di mana event ke-i adalah '{first_activity}' dan event ke-j adalah '{second_activity}' "
        f"(kedua event tidak harus bersebelahan). Persentase = (Jumlah Case Cocok / {total_cases}) × 100%."
    )

    return Exercise1122Result(
        first_activity=first_activity,
        second_activity=second_activity,
        rule_description=rule_desc,
        matching_case_count=len(qualifying_cases),
        total_cases_denominator=total_cases,
        matching_percentage=pct,
        both_present_any_order_count=len(common_cases),
        reverse_only_count=len(reverse_only_cases),
        same_offer_id_matching_count=same_offer_count,
        case_summary_df=case_summary_df,
        evidence_events_df=qual_sub,
        excluded_case_ids=[str(x) for x in reverse_only_cases],
    )


# ======================================================================
# DISCO-STYLE EXPLORATION METRICS (SIMPLE DFG, VARIANTS, RESOURCES, TIMELINE, GENERIC FILTER)
# ======================================================================
@dataclass
class DfgResult:
    """Simple Directly-Follows Graph (DFG) without process discovery miners."""

    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]
    start_edges: Dict[str, int]
    end_edges: Dict[str, int]
    max_node_freq: int
    max_edge_freq: int
    max_edge_hours: float


@dataclass
class VariantsResult:
    """Process trace variants ordered descending by frequency."""

    variants_df: pd.DataFrame
    case_variant_map: Dict[str, str]
    total_variants: int


@dataclass
class ResourceStatsResult:
    """Resource-level workload statistics (supporting F05 & 11.18 exploration)."""

    resource_df: pd.DataFrame
    total_valid_resources: int
    total_valid_resource_events: int
    missing_resource_events: int


@dataclass
class TimelineStatsResult:
    """Precomputed histogram & time-series buckets for Statistics -> Ringkasan charts."""

    time_labels: List[str]
    events_over_time: List[int]
    active_cases_over_time: List[int]
    events_per_case_labels: List[str]
    events_per_case_counts: List[int]
    duration_labels: List[str]
    duration_counts: List[int]
    variant_curve_labels: List[str]
    variant_curve_counts: List[int]
    resource_top_labels: List[str]
    resource_top_counts: List[int]


@dataclass
class GenericFilterResult:
    """Result of evaluating a user-configured process filter rule (Section 12)."""

    rule_type: str
    rule_description: str
    matching_case_count: int
    total_cases_denominator: int
    matching_percentage: float
    mean_duration_days: float
    case_summary_df: pd.DataFrame
    highlight_activity_a: str = ""
    highlight_activity_b: str = ""
    filter_level: str = "case"  # "case" or "event"
    matching_event_count: int = 0
    total_events_denominator: int = 0
    matched_activities: List[str] = field(default_factory=list)
    highlight_activities: List[str] = field(default_factory=list)
    highlight_lifecycles: List[str] = field(default_factory=list)
    event_mask: Optional[np.ndarray] = None
    cases_with_events_after_range_count: int = 0
    range_end_date: Optional[str] = None
    cases_with_events_before_range_count: int = 0
    range_start_date: Optional[str] = None
    time_mode: Optional[str] = None
    case_attr_name: str = ""
    case_attr_summary: str = ""

    @property
    def matched_event_count(self) -> int:
        """Backwards-compatible alias for matching_event_count."""
        return self.matching_event_count


@dataclass(frozen=True)
class ActivityCaseStats:
    """Case-level presence statistics for one activity in the active subset."""

    activity: str
    total_cases: int
    matching_cases: int
    percentage: float


def compute_activity_case_stats(ctx: EventLogContext, activity: str) -> ActivityCaseStats:
    """Returns how many *unique cases* in ``ctx`` contain ``activity``.

    This intentionally counts every lifecycle value: it is a presence statistic,
    not an event/lifecycle filter.  The denominator is always the active case
    subset, so it remains meaningful after stackable filters are applied.
    """
    total_cases = int(len(ctx.case_summary_df))
    if total_cases == 0 or not activity:
        return ActivityCaseStats(activity=str(activity), total_cases=total_cases, matching_cases=0, percentage=0.0)
    matching_cases = int(
        ctx.df.loc[ctx.df["concept:name"].astype(str) == str(activity), "case:concept:name"].nunique()
    )
    return ActivityCaseStats(
        activity=str(activity),
        total_cases=total_cases,
        matching_cases=matching_cases,
        percentage=(matching_cases / total_cases * 100.0) if total_cases else 0.0,
    )


# Timeframe filter modes (key -> Indonesian description used in rule text and the GUI)
TIME_FILTER_MODES: Dict[str, str] = {
    "started": "Case dimulai (event pertama) antara",
    "completed": "Case selesai (event terakhir) antara",
    "contained": "Seluruh event case berada di antara",
    "intersecting": "Case aktif (beririsan) di antara",
}

CASE_ATTR_NUMERIC_MODES: Dict[str, str] = {
    "between": "Rentang inklusif (Min <= x <= Maks)",
    "exact": "Nilai tertentu (=)",
    "gte": "Lebih besar atau sama dengan (>=)",
    "lte": "Lebih kecil atau sama dengan (<=)",
    "gt": "Lebih besar dari (>)",
    "lt": "Lebih kecil dari (<)",
}


@dataclass(frozen=True)
class CaseAttributeInfo:
    """Metadata for one numeric case-level attribute (``case:*``) detected in the active log."""

    column_name: str
    display_name: str
    non_null_cases: int
    unique_count: int
    min_value: float
    max_value: float


def _format_attr_number(val: float) -> str:
    """Formats numeric attribute values cleanly (integers without .0, floats trimmed)."""
    if pd.isna(val) or not np.isfinite(val):
        return "-"
    if float(val).is_integer():
        return f"{int(round(val)):,}".replace(",", ".")
    return f"{val:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _get_case_attribute_series(ctx: EventLogContext, col_name: str) -> pd.Series:
    """Extracts one attribute value per case, indexed by case ID string."""
    df = ctx.df
    if df.empty or col_name not in df.columns:
        return pd.Series(dtype=object)
    if ctx._case_slices is not None and len(ctx._case_slices) == len(ctx.case_summary_df):
        cids = list(ctx._case_slices.keys())
        first_pos = [sl[0] for sl in ctx._case_slices.values()]
        s = df[col_name].iloc[first_pos].reset_index(drop=True)
        s.index = pd.Index(cids, dtype=object)
        return s
    s = df.groupby("case:concept:name", sort=False)[col_name].first()
    s.index = s.index.astype(str)
    return s


def inspect_case_attributes(ctx: EventLogContext) -> List[CaseAttributeInfo]:
    """Detects numeric ``case:*`` attributes (excluding ``case:concept:name``) in the active log."""
    df = ctx.df
    if df.empty:
        return []

    attr_cols = sorted(
        (c for c in df.columns if c.startswith("case:") and c != "case:concept:name" and df[c].notna().any()),
        key=lambda c: c[5:].lower(),
    )
    results: List[CaseAttributeInfo] = []
    for col in attr_cols:
        series = _get_case_attribute_series(ctx, col)
        non_null = series.dropna()
        if non_null.empty:
            continue
        display_name = col[5:] if col.startswith("case:") else col

        # Skip datetime/bool so timestamps are not converted into epoch integers.
        is_dt = pd.api.types.is_datetime64_any_dtype(non_null)
        is_bool = pd.api.types.is_bool_dtype(non_null)
        if is_dt or is_bool:
            continue

        is_num_dtype = pd.api.types.is_numeric_dtype(non_null)
        num_parsed: Optional[pd.Series] = None
        if is_num_dtype:
            num_parsed = pd.to_numeric(non_null, errors="coerce").dropna()
        else:
            str_vals = non_null.astype(str).str.strip()
            str_vals = str_vals[str_vals != ""]
            if not str_vals.empty:
                cand = pd.to_numeric(str_vals, errors="coerce")
                valid = cand.dropna()
                if len(valid) > 0 and (len(valid) / len(str_vals)) >= 0.95:
                    num_parsed = valid

        if num_parsed is not None and not num_parsed.empty:
            finite = num_parsed[np.isfinite(num_parsed.to_numpy(dtype=float))]
            if not finite.empty:
                results.append(
                    CaseAttributeInfo(
                        column_name=col,
                        display_name=display_name,
                        non_null_cases=int(len(finite)),
                        unique_count=int(finite.nunique()),
                        min_value=float(finite.min()),
                        max_value=float(finite.max()),
                    )
                )
    return results


def _parse_date_range(start_date: Any, end_date: Any) -> Tuple[date, date]:
    """Parses an inclusive [start_date, end_date] range from date objects or ISO strings."""
    if start_date is None or end_date is None or str(start_date).strip() == "" or str(end_date).strip() == "":
        raise ValueError("Tanggal mulai dan tanggal akhir wajib diisi untuk filter waktu.")

    def _one(val: Any) -> date:
        if isinstance(val, pd.Timestamp):
            return val.date()
        if isinstance(val, date):
            return val if type(val) is date else val.date()  # datetime -> date
        try:
            return date.fromisoformat(str(val).strip()[:10])
        except ValueError as exc:
            raise ValueError(f"Format tanggal tidak valid (gunakan YYYY-MM-DD): {val}") from exc

    start_day = _one(start_date)
    end_day = _one(end_date)
    if end_day < start_day:
        raise ValueError("Tanggal akhir tidak boleh lebih awal daripada tanggal mulai.")
    return start_day, end_day


def month_date_range(year: int, month: int) -> Tuple[date, date]:
    """Returns the inclusive first and last calendar day of a month (e.g. November 2011)."""
    first = date(int(year), int(month), 1)
    last = (pd.Timestamp(first) + pd.offsets.MonthEnd(0)).date()
    return first, last


def compute_dfg_data(ctx: EventLogContext) -> DfgResult:
    """Computes a simple Directly-Follows Graph (nodes, edges, frequencies, mean duration)."""
    df = ctx.df
    cs = ctx.case_summary_df
    act_df = ctx.activity_freq_df

    if df.empty or act_df.empty:
        return DfgResult(nodes=[], edges=[], start_edges={}, end_edges={}, max_node_freq=1, max_edge_freq=1, max_edge_hours=1.0)

    start_counts = cs["first_activity"].astype(str).value_counts().to_dict() if not cs.empty else {}
    end_counts = cs["last_activity"].astype(str).value_counts().to_dict() if not cs.empty else {}

    nodes: List[Dict[str, Any]] = []
    act_sorted = act_df.sort_values(by=["event_count", "activity"], ascending=[False, True]).reset_index(drop=True)
    for rank_idx, row in enumerate(act_sorted.itertuples(index=False)):
        act_name = str(row.activity)
        nodes.append({
            "activity": act_name,
            "event_count": int(row.event_count),
            "case_count": int(row.case_count),
            "event_pct": float(row.event_pct),
            "case_pct": float(row.case_pct),
            "start_count": int(start_counts.get(act_name, 0)),
            "end_count": int(end_counts.get(act_name, 0)),
            "rank": rank_idx + 1,
        })

    max_node_freq = max((n["event_count"] for n in nodes), default=1)

    # Sort copy only if non-contiguous traces exist
    if ctx._case_slices is not None:
        work_df = df
    else:
        sort_cols = ["case:concept:name", "time:timestamp"]
        if "_trace_pos" in df.columns:
            sort_cols = ["case:concept:name", "_trace_pos"]
        work_df = df.sort_values(sort_cols, kind="mergesort")

    if len(work_df) < 2:
        return DfgResult(
            nodes=nodes,
            edges=[],
            start_edges={str(k): int(v) for k, v in start_counts.items()},
            end_edges={str(k): int(v) for k, v in end_counts.items()},
            max_node_freq=max_node_freq,
            max_edge_freq=1,
            max_edge_hours=1.0,
        )

    cid_codes, _ = pd.factorize(work_df["case:concept:name"], sort=False)
    act_codes, act_uniques = pd.factorize(work_df["concept:name"], sort=False)
    n_act = max(len(act_uniques), 1)

    same_case = cid_codes[:-1] == cid_codes[1:]
    if not np.any(same_case):
        edges: List[Dict[str, Any]] = []
    else:
        ts_next = work_df["time:timestamp"].iloc[1:].reset_index(drop=True)
        ts_curr = work_df["time:timestamp"].iloc[:-1].reset_index(drop=True)
        dt_hours = ((ts_next - ts_curr).dt.total_seconds().fillna(0.0).to_numpy() / 3600.0)
        dt_hours = np.maximum(dt_hours, 0.0)

        src_c = act_codes[:-1][same_case].astype(np.int64)
        dst_c = act_codes[1:][same_case].astype(np.int64)
        pair_key = src_c * n_act + dst_c

        trans_df = pd.DataFrame({
            "pair": pair_key,
            "cid": cid_codes[:-1][same_case],
            "dt": dt_hours[same_case],
        })
        agg = (
            trans_df.groupby("pair", sort=False)
            .agg(
                frequency=("dt", "size"),
                case_count=("cid", "nunique"),
                mean_hours=("dt", "mean"),
                median_hours=("dt", "median"),
            )
            .sort_values(by=["frequency", "case_count"], ascending=[False, False])
            .reset_index()
        )

        act_names = [str(x) for x in act_uniques]
        edges = []
        for rank_idx, r in enumerate(agg.itertuples(index=False)):
            p_val = int(r.pair)
            s_idx, d_idx = divmod(p_val, n_act)
            edges.append({
                "source": act_names[s_idx],
                "target": act_names[d_idx],
                "frequency": int(r.frequency),
                "case_count": int(r.case_count),
                "mean_duration_hours": float(r.mean_hours),
                "median_duration_hours": float(r.median_hours),
                "rank": rank_idx + 1,
            })

    max_edge_freq = max((e["frequency"] for e in edges), default=1)
    max_edge_hours = max((e["mean_duration_hours"] for e in edges), default=1.0)
    if max_edge_hours <= 0:
        max_edge_hours = 1.0

    return DfgResult(
        nodes=nodes,
        edges=edges,
        start_edges={str(k): int(v) for k, v in start_counts.items()},
        end_edges={str(k): int(v) for k, v in end_counts.items()},
        max_node_freq=max_node_freq,
        max_edge_freq=max_edge_freq,
        max_edge_hours=max_edge_hours,
    )


def compute_variants_data(ctx: EventLogContext) -> VariantsResult:
    """Computes trace variants sorted descending by case frequency."""
    df = ctx.df
    cs = ctx.case_summary_df
    if df.empty or cs.empty:
        empty_df = pd.DataFrame(columns=[
            "variant_name", "case_count", "percentage", "mean_duration_days", "mean_events", "trace_signature", "sample_case_id"
        ])
        return VariantsResult(variants_df=empty_df, case_variant_map={}, total_variants=0)

    total_cases = len(cs)
    act_codes, act_uniques = pd.factorize(df["concept:name"], sort=False)
    act_names = [str(x) for x in act_uniques]

    sig_to_cases: Dict[bytes, List[str]] = {}
    case_sig_pairs: List[Tuple[str, bytes]] = []

    if ctx._case_slices is not None:
        for cid, (s, e) in ctx._case_slices.items():
            seq_bytes = act_codes[s:e].astype(np.int32).tobytes()
            sig_to_cases.setdefault(seq_bytes, []).append(cid)
            case_sig_pairs.append((cid, seq_bytes))
    else:
        sort_cols = ["case:concept:name", "_trace_pos"] if "_trace_pos" in df.columns else ["case:concept:name", "time:timestamp"]
        work_df = df.sort_values(sort_cols, kind="mergesort")
        w_codes, w_uniques = pd.factorize(work_df["concept:name"], sort=False)
        act_names = [str(x) for x in w_uniques]
        w_cids = work_df["case:concept:name"].astype(str).to_numpy()
        # Split on case boundaries
        boundaries = np.flatnonzero(w_cids[1:] != w_cids[:-1]) + 1
        starts = np.concatenate(([0], boundaries))
        ends = np.concatenate((boundaries, [len(w_cids)]))
        for s, e in zip(starts, ends):
            cid = str(w_cids[s])
            seq_bytes = w_codes[s:e].astype(np.int32).tobytes()
            sig_to_cases.setdefault(seq_bytes, []).append(cid)
            case_sig_pairs.append((cid, seq_bytes))

    # Sort case IDs and variants by frequency desc + case ID for deterministic ties.
    # A variant frequency is the number of cases, never its number of events.
    for cids_list in sig_to_cases.values():
        cids_list.sort()
    sorted_sigs = sorted(sig_to_cases.items(), key=lambda kv: (-len(kv[1]), kv[1][0]))
    dur_map = cs["duration_days"].to_dict()
    ev_map = cs["event_count"].to_dict()

    sig_to_name: Dict[bytes, str] = {}
    rows: List[Dict[str, Any]] = []
    for idx_v, (seq_bytes, cids_list) in enumerate(sorted_sigs, start=1):
        v_name = f"Variant {idx_v}"
        sig_to_name[seq_bytes] = v_name
        cnt = len(cids_list)
        pct = (cnt / total_cases * 100.0) if total_cases > 0 else 0.0
        mean_dur = float(np.mean([dur_map.get(c, 0.0) for c in cids_list]))
        mean_ev = float(np.mean([ev_map.get(c, 0) for c in cids_list]))

        seq_arr = np.frombuffer(seq_bytes, dtype=np.int32)
        if len(seq_arr) <= 12:
            sig_str = " -> ".join(act_names[int(i)] for i in seq_arr)
        else:
            head_s = " -> ".join(act_names[int(i)] for i in seq_arr[:6])
            tail_s = " -> ".join(act_names[int(i)] for i in seq_arr[-3:])
            sig_str = f"{head_s} -> ... ({len(seq_arr) - 9} aktivitas) -> {tail_s}"

        rows.append({
            "variant_name": v_name,
            "case_count": cnt,
            "percentage": pct,
            "mean_duration_days": mean_dur,
            "mean_events": mean_ev,
            "trace_length": int(len(seq_arr)),
            "trace_signature": sig_str,
            "sample_case_id": cids_list[0],
        })

    case_variant_map = {cid: sig_to_name[seq_b] for cid, seq_b in case_sig_pairs}
    variants_df = pd.DataFrame(rows)
    return VariantsResult(
        variants_df=variants_df,
        case_variant_map=case_variant_map,
        total_variants=len(rows),
    )


def compute_resource_stats(ctx: EventLogContext) -> ResourceStatsResult:
    """Computes workload breakdown per valid org:resource (F05 & 11.18 exploration)."""
    df = ctx.df
    if df.empty or not ctx.report.has_resource or "org:resource" not in df.columns:
        empty_df = pd.DataFrame(columns=[
            "resource", "event_count", "complete_event_count", "case_count", "percentage", "top_activity"
        ])
        return ResourceStatsResult(
            resource_df=empty_df,
            total_valid_resources=0,
            total_valid_resource_events=0,
            missing_resource_events=len(df),
        )

    res_series = df["org:resource"]
    uniq_res = res_series.unique()
    valid_vals = [v for v in uniq_res if is_valid_resource(v)]
    valid_mask = res_series.isin(valid_vals)
    valid_df = df[valid_mask]
    missing_cnt = int(len(df) - len(valid_df))

    if valid_df.empty:
        empty_df = pd.DataFrame(columns=[
            "resource", "event_count", "complete_event_count", "case_count", "percentage", "top_activity"
        ])
        return ResourceStatsResult(
            resource_df=empty_df,
            total_valid_resources=0,
            total_valid_resource_events=0,
            missing_resource_events=missing_cnt,
        )

    res_clean = valid_df["org:resource"].astype(str).str.strip()
    work = pd.DataFrame({
        "resource": res_clean.to_numpy(),
        "case_id": valid_df["case:concept:name"].to_numpy(),
        "activity": valid_df["concept:name"].astype(str).to_numpy(),
    })

    if "lifecycle:transition" in valid_df.columns:
        comp_mask = valid_df["lifecycle:transition"].astype(str).str.strip().str.lower() == "complete"
        work["is_complete"] = comp_mask.to_numpy(dtype=np.int64)
    else:
        work["is_complete"] = 1

    agg = (
        work.groupby("resource", sort=False)
        .agg(
            event_count=("activity", "size"),
            complete_event_count=("is_complete", "sum"),
            case_count=("case_id", "nunique"),
        )
        .sort_values(by=["event_count", "resource"], ascending=[False, True])
        .reset_index()
    )

    # Top activity per resource
    act_counts = work.groupby(["resource", "activity"], sort=False).size().reset_index(name="cnt")
    top_acts = (
        act_counts.sort_values(by=["cnt", "activity"], ascending=[False, True])
        .drop_duplicates(subset=["resource"])
        .set_index("resource")["activity"]
        .to_dict()
    )

    total_valid_ev = int(len(valid_df))
    agg["percentage"] = (agg["event_count"] / max(total_valid_ev, 1)) * 100.0
    agg["top_activity"] = agg["resource"].map(top_acts).fillna("—")

    return ResourceStatsResult(
        resource_df=agg,
        total_valid_resources=int(len(agg)),
        total_valid_resource_events=total_valid_ev,
        missing_resource_events=missing_cnt,
    )


def compute_timeline_stats(
    ctx: EventLogContext,
    variants_res: Optional[VariantsResult] = None,
    resource_res: Optional[ResourceStatsResult] = None,
) -> TimelineStatsResult:
    """Precomputes binned series for Disco Statistics -> Ringkasan interactive charts."""
    df = ctx.df
    cs = ctx.case_summary_df

    if df.empty or cs.empty:
        return TimelineStatsResult([], [], [], [], [], [], [], [], [], [], [])

    # 1. Events over time & Active cases over time (40 bins)
    n_bins = 40
    ts_ev = pd.to_datetime(df["time:timestamp"], utc=True, errors="coerce").dropna()
    time_labels: List[str] = []
    ev_over_time: List[int] = []
    active_cases_over_time: List[int] = []

    if not ts_ev.empty:
        t_min = ts_ev.min()
        t_max = ts_ev.max()
        min_s = t_min.timestamp()
        max_s = max(t_max.timestamp(), min_s + 1.0)
        ev_sec = (ts_ev - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().to_numpy()
        counts_ev, bin_edges = np.histogram(ev_sec, bins=n_bins, range=(min_s, max_s))
        ev_over_time = [int(c) for c in counts_ev]

        c_start_ts = pd.to_datetime(cs["start_timestamp"], utc=True, errors="coerce")
        c_end_ts = pd.to_datetime(cs["end_timestamp"], utc=True, errors="coerce")
        c_start_s = (c_start_ts - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().fillna(min_s).to_numpy()
        c_end_s = (c_end_ts - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds().fillna(max_s).to_numpy()

        for b_i in range(n_bins):
            b_lo = bin_edges[b_i]
            b_hi = bin_edges[b_i + 1]
            dt_mid = pd.to_datetime(b_lo, unit="s", utc=True)
            time_labels.append(dt_mid.strftime("%Y-%m-%d"))
            active_cnt = int(np.sum((c_start_s <= b_hi) & (c_end_s >= b_lo)))
            active_cases_over_time.append(active_cnt)

    # 2. Events per case histogram
    ev_counts_arr = cs["event_count"].to_numpy(dtype=float)
    max_ev_c = max(float(np.max(ev_counts_arr)), 2.0)
    n_ev_bins = min(20, max(int(max_ev_c), 5))
    c_hist, c_edges = np.histogram(ev_counts_arr, bins=n_ev_bins, range=(0.0, max_ev_c))
    epc_labels = [f"{int(round(c_edges[i]))}-{int(round(c_edges[i + 1]))}" for i in range(len(c_hist))]
    epc_counts = [int(x) for x in c_hist]

    # 3. Case duration histogram (days)
    dur_arr = cs["duration_days"].to_numpy(dtype=float)
    max_d = max(float(np.max(dur_arr)), 10.0)
    d_hist, d_edges = np.histogram(dur_arr, bins=20, range=(0.0, max_d))
    dur_labels = [f"{int(round(d_edges[i]))}h" for i in range(len(d_hist))]
    dur_counts = [int(x) for x in d_hist]

    # 4. Top variants curve
    if variants_res is None:
        variants_res = compute_variants_data(ctx)
    v_top = variants_res.variants_df.head(20)
    var_labels = v_top["variant_name"].astype(str).tolist() if not v_top.empty else []
    var_counts = [int(x) for x in v_top["case_count"].tolist()] if not v_top.empty else []

    # 5. Top resources utilization
    if resource_res is None:
        resource_res = compute_resource_stats(ctx)
    r_top = resource_res.resource_df.head(15)
    res_labels = r_top["resource"].astype(str).tolist() if not r_top.empty else []
    res_counts = [int(x) for x in r_top["event_count"].tolist()] if not r_top.empty else []

    return TimelineStatsResult(
        time_labels=time_labels,
        events_over_time=ev_over_time,
        active_cases_over_time=active_cases_over_time,
        events_per_case_labels=epc_labels,
        events_per_case_counts=epc_counts,
        duration_labels=dur_labels,
        duration_counts=dur_counts,
        variant_curve_labels=var_labels,
        variant_curve_counts=var_counts,
        resource_top_labels=res_labels,
        resource_top_counts=res_counts,
    )


def evaluate_custom_filter(
    ctx: EventLogContext,
    rule_type: str,
    activity_a: str = "",
    activity_b: Optional[str] = None,
    min_count: int = 2,
    complete_only: bool = True,
    min_days: float = 0.0,
    max_days: float = 99999.0,
    variants_res: Optional[VariantsResult] = None,
    *,
    activity_pattern: str = "",
    activity_match_mode: str = "starts_with",
    case_sensitive: bool = False,
    lifecycle_values: Optional[List[str]] = None,
    filter_scope: str = "keep_events",
    selected_variants: Optional[List[str]] = None,
    start_date: Optional[Any] = None,
    end_date: Optional[Any] = None,
    time_mode: str = "started",
    case_attr_name: str = "",
    case_attr_mode: str = "between",
    case_attr_min: Optional[float] = None,
    case_attr_max: Optional[float] = None,
    case_attr_value: Optional[Any] = None,
) -> GenericFilterResult:
    """Evaluates generic interactive process filters (Disco-style Filters & Section 12).

    Supported rule_type:
      - "contains": Case contains activity_a at least once.
      - "startpoint": First event in trace equals activity_a.
      - "endpoint": Last event in trace equals activity_a.
      - "start_end": First event equals activity_a AND last event equals activity_b.
      - "repeated_complete": activity_a occurs >= min_count times (optionally complete-only).
      - "same_resource": activity_a occurs >= min_count times by the SAME valid org:resource.
      - "eventually_follows": activity_a precedes activity_b at trace position i < j.
      - "performance": Case duration between min_days and max_days.
      - "top_variants": Cases belonging to top min_count most frequent variants.
      - "activity_pattern": Custom string/regex activity filter (starts_with, contains, ends_with, exact, regex).
      - "lifecycle": Filter by one or more dataset lifecycle:transition values.
      - "selected_variants": Cases belonging to one or more named variants.
      - "time_range": Timeframe filter on local XES dates between start_date and end_date
        (inclusive), using time_mode:
          * "started"      : first event (trace order) falls in the range,
          * "completed"    : latest event falls in the range,
          * "contained"    : every event of the case falls in the range,
          * "intersecting" : at least one day of the case overlaps the range.
        All events of the matched cases are kept (case-level filter).
    """
    df = ctx.df
    cs = ctx.case_summary_df
    total_cases = len(cs)
    total_events = len(df)
    case_col = "case:concept:name"
    act_col = "concept:name"

    if total_cases == 0 or (
        not activity_a
        and rule_type not in (
            "performance",
            "top_variants",
            "selected_variants",
            "activity_pattern",
            "lifecycle",
            "time_range",
            "case_attribute",
        )
    ):
        empty_cs = cs.iloc[0:0].copy()
        empty_cs["detail_note"] = []
        return GenericFilterResult(
            rule_type,
            "Belum ada filter",
            0,
            total_cases,
            0.0,
            0.0,
            empty_cs,
            total_events_denominator=total_events,
        )

    matched_ids: List[str] = []
    notes_map: Dict[str, str] = {}
    rule_desc = ""
    filter_level = "case"
    final_event_mask: Optional[np.ndarray] = None
    matched_activities: List[str] = []
    highlight_activities: List[str] = []
    highlight_lifecycles: List[str] = []
    cases_with_events_after_range_count = 0
    cases_with_events_before_range_count = 0
    range_start_date: Optional[str] = None
    range_end_date: Optional[str] = None
    time_mode_used: Optional[str] = None
    case_attr_used: str = ""
    case_attr_summary: str = ""

    if rule_type == "contains":
        sub = df[df[act_col] == activity_a]
        if complete_only and ctx.report.has_lifecycle and "lifecycle:transition" in sub.columns:
            sub = sub[sub["lifecycle:transition"].astype(str).str.strip().str.lower() == "complete"]
        counts = sub.groupby(case_col, sort=False).size()
        matched_ids = [str(x) for x in counts.index.tolist()]
        notes_map = {str(cid): f"{int(cnt)}x muncul" for cid, cnt in counts.items()}
        lc_txt = " (status complete)" if (complete_only and ctx.report.has_lifecycle) else " (semua lifecycle)"
        rule_desc = f"Contains Filter: Case memuat aktivitas '{activity_a}'{lc_txt}."

    elif rule_type == "startpoint":
        matched_mask = cs["first_activity"].astype(str) == activity_a
        matched_ids = cs.index[matched_mask].astype(str).tolist()
        notes_map = {cid: f"Event awal: {activity_a}" for cid in matched_ids}
        rule_desc = f"Startpoint Filter: Event PERTAMA pada trace adalah '{activity_a}'."

    elif rule_type == "endpoint":
        matched_mask = cs["last_activity"].astype(str) == activity_a
        matched_ids = cs.index[matched_mask].astype(str).tolist()
        notes_map = {cid: f"Event akhir: {activity_a}" for cid in matched_ids}
        rule_desc = f"Endpoint Filter: Event TERAKHIR pada trace adalah '{activity_a}'."

    elif rule_type == "start_end":
        act_b = activity_b or ""
        matched_mask = (cs["first_activity"].astype(str) == activity_a) & (cs["last_activity"].astype(str) == act_b)
        matched_ids = cs.index[matched_mask].astype(str).tolist()
        notes_map = {cid: f"Awal: {activity_a}; akhir: {act_b}" for cid in matched_ids}
        rule_desc = f"Startpoint + Endpoint Filter (AND): awal '{activity_a}' dan akhir '{act_b}'."

    elif rule_type == "repeated_complete":
        sub = df[df[act_col] == activity_a]
        if complete_only and ctx.report.has_lifecycle and "lifecycle:transition" in sub.columns:
            sub = sub[sub["lifecycle:transition"].astype(str).str.strip().str.lower() == "complete"]
        counts = sub.groupby(case_col, sort=False).size()
        qual = counts[counts >= max(int(min_count), 1)]
        matched_ids = [str(x) for x in qual.index.tolist()]
        notes_map = {str(cid): f"{int(cnt)}x" for cid, cnt in qual.items()}
        lc_txt = "complete " if (complete_only and ctx.report.has_lifecycle) else ""
        rule_desc = f"Repeated Activity Filter: '{activity_a}' {lc_txt}terjadi minimal {min_count}x dalam satu case."

    elif rule_type == "same_resource":
        if not ctx.report.has_resource or "org:resource" not in df.columns:
            matched_ids = []
            rule_desc = f"Same Resource Filter: Kolom org:resource tidak tersedia pada log."
        else:
            sub = df[df[act_col] == activity_a]
            if complete_only and ctx.report.has_lifecycle and "lifecycle:transition" in sub.columns:
                sub = sub[sub["lifecycle:transition"].astype(str).str.strip().str.lower() == "complete"]
            valid_res = [v for v in sub["org:resource"].unique() if is_valid_resource(v)]
            sub_v = sub[sub["org:resource"].isin(valid_res)].copy()
            if not sub_v.empty:
                sub_v["_r"] = sub_v["org:resource"].astype(str).str.strip()
                grp = sub_v.groupby([case_col, "_r"], sort=False).size()
                qual = grp[grp >= max(int(min_count), 1)]
                for (cid, res_id), cnt in qual.items():
                    cid_s = str(cid)
                    if cid_s not in notes_map:
                        matched_ids.append(cid_s)
                        notes_map[cid_s] = f"{res_id} ({int(cnt)}x)"
            rule_desc = (
                f"Same Resource Filter: '{activity_a}' diselesaikan >= {min_count}x oleh org:resource yang SAMA."
            )

    elif rule_type == "eventually_follows":
        act_b = activity_b or activity_a
        sub = df[df[act_col].isin([activity_a, act_b])]
        if "_trace_pos" not in sub.columns:
            sub = sub.copy()
            sub["_trace_pos"] = np.arange(len(sub))
        first_a = sub[sub[act_col] == activity_a].groupby(case_col, sort=False)["_trace_pos"].min()
        last_b = sub[sub[act_col] == act_b].groupby(case_col, sort=False)["_trace_pos"].max()
        common = first_a.index.intersection(last_b.index)
        if len(common) > 0:
            valid = first_a.loc[common] < last_b.loc[common]
            qual_idx = common[valid]
            matched_ids = [str(x) for x in qual_idx.tolist()]
            for cid in qual_idx:
                cid_s = str(cid)
                notes_map[cid_s] = f"Pos {int(first_a.loc[cid])} -> {int(last_b.loc[cid])}"
        rule_desc = (
            f"Eventually Follows Filter: '{activity_a}' muncul sebelum '{act_b}' (posisi i < j dalam trace)."
        )

    elif rule_type == "performance":
        lo = float(min_days)
        hi = float(max_days) if float(max_days) >= lo else 999999.0
        durs = cs["duration_days"]
        qual_mask = (durs >= lo) & (durs <= hi)
        matched_ids = cs.index[qual_mask].astype(str).tolist()
        for cid in matched_ids:
            notes_map[cid] = f"{float(durs.loc[cid]):.2f} hari".replace(".", ",")
        rule_desc = (
            f"Performance Filter: Durasi case antara {lo:.1f} sampai {hi:.1f} hari."
        )

    elif rule_type == "time_range":
        start_day, end_day = _parse_date_range(start_date, end_date)
        mode = (time_mode or "started").strip().lower()
        if mode not in TIME_FILTER_MODES:
            raise ValueError(f"Mode filter waktu tidak dikenal: {time_mode}")

        tf = ctx.get_case_local_date_frame()
        lo = pd.Timestamp(start_day)
        hi = pd.Timestamp(end_day)
        s_d = tf["start_date"]
        e_d = tf["earliest_date"]
        l_d = tf["latest_date"]
        if mode == "started":
            mask = (s_d >= lo) & (s_d <= hi)
        elif mode == "completed":
            mask = (l_d >= lo) & (l_d <= hi)
        elif mode == "contained":
            mask = (e_d >= lo) & (l_d <= hi)
        else:  # intersecting
            mask = (e_d <= hi) & (l_d >= lo)

        sel = tf[mask.to_numpy()]
        matched_ids = sel.index.astype(str).tolist()
        cases_with_events_after_range_count = int((sel["latest_date"] > hi).sum())
        cases_with_events_before_range_count = int((sel["earliest_date"] < lo).sum())
        range_start_date = start_day.isoformat()
        range_end_date = end_day.isoformat()
        time_mode_used = mode
        starts_txt = sel["start_date"].dt.strftime("%Y-%m-%d").tolist()
        latest_txt = sel["latest_date"].dt.strftime("%Y-%m-%d").tolist()
        notes_map = {
            cid: f"Event pertama {s_txt}, event terakhir {l_txt}"
            for cid, s_txt, l_txt in zip(matched_ids, starts_txt, latest_txt)
        }
        rule_desc = (
            f"Time Filter: {TIME_FILTER_MODES[mode]} {start_day.isoformat()} sampai {end_day.isoformat()} "
            "(inklusif, tanggal lokal sesuai zona waktu asli XES). Seluruh event dari case terpilih dipertahankan."
        )

    elif rule_type == "top_variants":
        k_top = max(int(min_count), 1)
        vr = variants_res or compute_variants_data(ctx)
        top_names = set(vr.variants_df.head(k_top)["variant_name"].astype(str).tolist())
        matched_ids = [cid for cid, vname in vr.case_variant_map.items() if vname in top_names]
        for cid in matched_ids:
            notes_map[cid] = vr.case_variant_map[cid]
        rule_desc = (
            f"Variation Filter: Top {k_top} varian proses teratas ({len(top_names)} varian unik), dihitung dari case pada subset aktif."
        )

    elif rule_type == "activity_pattern":
        scope = (filter_scope or "keep_events").strip().lower()
        filter_level = "case" if scope == "keep_cases" else "event"
        raw_pattern = (activity_pattern if activity_pattern else activity_a).strip()
        if not raw_pattern:
            empty_cs = pd.DataFrame(
                columns=["case_id", "event_count", "duration_days", "first_activity", "last_activity", "detail_note"]
            )
            return GenericFilterResult(
                rule_type=rule_type,
                rule_description="Activity Filter: Masukkan teks/pola aktivitas terlebih dahulu (contoh: A_).",
                matching_case_count=0,
                total_cases_denominator=total_cases,
                matching_percentage=0.0,
                mean_duration_days=0.0,
                case_summary_df=empty_cs,
                filter_level=filter_level,
                matching_event_count=0,
                total_events_denominator=total_events,
            )

        uniq_acts = [str(v) for v in df[act_col].dropna().unique()]
        mode = (activity_match_mode or "starts_with").strip().lower()
        mode_labels = {
            "starts_with": "berawalan",
            "contains": "mengandung",
            "ends_with": "berakhiran",
            "exact": "persis sama dengan",
            "regex": "cocok regex",
        }
        mode_lbl = mode_labels.get(mode, mode)

        if mode == "regex":
            flags = 0 if case_sensitive else re.IGNORECASE
            try:
                compiled = re.compile(raw_pattern, flags)
            except re.error as exc:
                empty_cs = pd.DataFrame(
                    columns=["case_id", "event_count", "duration_days", "first_activity", "last_activity", "detail_note"]
                )
                return GenericFilterResult(
                    rule_type=rule_type,
                    rule_description=f"Activity Filter: Pola regex tidak valid ({exc}).",
                    matching_case_count=0,
                    total_cases_denominator=total_cases,
                    matching_percentage=0.0,
                    mean_duration_days=0.0,
                    case_summary_df=empty_cs,
                    filter_level=filter_level,
                    matching_event_count=0,
                    total_events_denominator=total_events,
                )
            matched_activities = sorted(a for a in uniq_acts if compiled.search(a))
        else:
            terms = [t.strip() for t in raw_pattern.split(",") if t.strip()]
            terms_cmp = terms if case_sensitive else [t.lower() for t in terms]

            def _act_matches(act_name: str) -> bool:
                a_cmp = act_name if case_sensitive else act_name.lower()
                if mode == "starts_with":
                    return any(a_cmp.startswith(t) for t in terms_cmp)
                if mode == "contains":
                    return any(t in a_cmp for t in terms_cmp)
                if mode == "ends_with":
                    return any(a_cmp.endswith(t) for t in terms_cmp)
                if mode == "exact":
                    return any(a_cmp == t for t in terms_cmp)
                return any(a_cmp.startswith(t) for t in terms_cmp)

            matched_activities = sorted(a for a in uniq_acts if _act_matches(a))

        raw_match_mask = (
            df[act_col].isin(matched_activities).to_numpy(dtype=bool)
            if matched_activities
            else np.zeros(total_events, dtype=bool)
        )
        total_ev_per_case = df.groupby(case_col, sort=False).size()

        if scope == "exclude_events":
            final_event_mask = ~raw_match_mask
            kept_df = df.loc[final_event_mask]
            kept_counts = kept_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in kept_counts.index.tolist()]
            notes_map = {
                str(cid): f"{int(cnt)}/{int(total_ev_per_case.get(cid, cnt))} event tersisa"
                for cid, cnt in kept_counts.items()
            }
            matched_set = set(matched_activities)
            highlight_activities = sorted(a for a in uniq_acts if a not in matched_set)
            scope_lbl = "Kecualikan event cocok"
        elif scope == "keep_cases":
            final_event_mask = None
            matched_df = df.loc[raw_match_mask]
            counts = matched_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in counts.index.tolist()]
            notes_map = {str(cid): f"{int(cnt)}x event cocok" for cid, cnt in counts.items()}
            highlight_activities = list(matched_activities)
            scope_lbl = "Simpan case yang memuat"
        else:
            final_event_mask = raw_match_mask
            kept_df = df.loc[final_event_mask]
            kept_counts = kept_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in kept_counts.index.tolist()]
            notes_map = {
                str(cid): f"{int(cnt)}/{int(total_ev_per_case.get(cid, cnt))} event dipertahankan"
                for cid, cnt in kept_counts.items()
            }
            highlight_activities = list(matched_activities)
            scope_lbl = "Simpan event cocok"

        cs_note = "peka huruf" if case_sensitive else "abaikan huruf besar/kecil"
        rule_desc = (
            f"Activity Filter ({scope_lbl}): Aktivitas {mode_lbl} '{raw_pattern}' "
            f"({cs_note}; {len(matched_activities)} aktivitas cocok)."
        )

    elif rule_type == "lifecycle":
        scope = (filter_scope or "keep_events").strip().lower()
        filter_level = "case" if scope == "keep_cases" else "event"
        has_lc = ctx.report.has_lifecycle and ("lifecycle:transition" in df.columns)
        if not has_lc:
            empty_cs = pd.DataFrame(
                columns=["case_id", "event_count", "duration_days", "first_activity", "last_activity", "detail_note"]
            )
            return GenericFilterResult(
                rule_type=rule_type,
                rule_description="Lifecycle Filter: Atribut 'lifecycle:transition' tidak tersedia pada dataset aktif.",
                matching_case_count=0,
                total_cases_denominator=total_cases,
                matching_percentage=0.0,
                mean_duration_days=0.0,
                case_summary_df=empty_cs,
                filter_level=filter_level,
                matching_event_count=0,
                total_events_denominator=total_events,
            )

        if lifecycle_values is not None:
            selected_clean = [str(v).strip() for v in lifecycle_values if str(v).strip()]
        elif activity_a:
            selected_clean = [t.strip() for t in str(activity_a).split(",") if t.strip()]
        else:
            selected_clean = []

        selected_lower = {v.lower() for v in selected_clean}
        if not selected_lower:
            empty_cs = pd.DataFrame(
                columns=["case_id", "event_count", "duration_days", "first_activity", "last_activity", "detail_note"]
            )
            return GenericFilterResult(
                rule_type=rule_type,
                rule_description="Lifecycle Filter: Pilih minimal satu nilai lifecycle dari dataset.",
                matching_case_count=0,
                total_cases_denominator=total_cases,
                matching_percentage=0.0,
                mean_duration_days=0.0,
                case_summary_df=empty_cs,
                filter_level=filter_level,
                matching_event_count=0,
                total_events_denominator=total_events,
            )

        uniq_lc = df["lifecycle:transition"].dropna().unique()
        matched_raw_lc = [v for v in uniq_lc if str(v).strip().lower() in selected_lower]
        raw_match_mask = (
            df["lifecycle:transition"].isin(matched_raw_lc).to_numpy(dtype=bool)
            if matched_raw_lc
            else np.zeros(total_events, dtype=bool)
        )
        total_ev_per_case = df.groupby(case_col, sort=False).size()
        lc_joined = ", ".join(selected_clean)

        if scope == "exclude_events":
            final_event_mask = ~raw_match_mask
            kept_df = df.loc[final_event_mask]
            kept_counts = kept_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in kept_counts.index.tolist()]
            notes_map = {
                str(cid): f"{int(cnt)}/{int(total_ev_per_case.get(cid, cnt))} event tersisa"
                for cid, cnt in kept_counts.items()
            }
            highlight_lifecycles = sorted(
                {
                    str(v).strip().lower()
                    for v in uniq_lc
                    if str(v).strip().lower() not in selected_lower
                    and str(v).strip().lower() not in {"", "nan", "none", "null", "undefined"}
                }
            )
            scope_lbl = "Kecualikan event cocok"
        elif scope == "keep_cases":
            final_event_mask = None
            matched_df = df.loc[raw_match_mask]
            counts = matched_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in counts.index.tolist()]
            notes_map = {
                str(cid): f"{int(cnt)}x event ({lc_joined})"
                for cid, cnt in counts.items()
            }
            highlight_lifecycles = sorted(selected_lower)
            scope_lbl = "Simpan case yang memuat"
        else:
            final_event_mask = raw_match_mask
            kept_df = df.loc[final_event_mask]
            kept_counts = kept_df.groupby(case_col, sort=False).size()
            matched_ids = [str(x) for x in kept_counts.index.tolist()]
            notes_map = {
                str(cid): f"{int(cnt)}/{int(total_ev_per_case.get(cid, cnt))} event ({lc_joined})"
                for cid, cnt in kept_counts.items()
            }
            highlight_lifecycles = sorted(selected_lower)
            scope_lbl = "Simpan event cocok"

        rule_desc = f"Lifecycle Filter ({scope_lbl}): lifecycle:transition ∈ [{lc_joined}]."

    elif rule_type == "selected_variants":
        selected = {str(name) for name in (selected_variants or []) if str(name)}
        vr = variants_res or compute_variants_data(ctx)
        matched_ids = [cid for cid, vname in vr.case_variant_map.items() if vname in selected]
        for cid in matched_ids:
            notes_map[cid] = vr.case_variant_map[cid]
        rule_desc = f"Variation Filter: {len(selected)} varian yang dipilih pada subset aktif."

    elif rule_type == "case_attribute":
        raw_attr = (case_attr_name or "").strip()
        if not raw_attr:
            raise ValueError("Pilih atribut case numerik terlebih dahulu.")
        if raw_attr in df.columns:
            col_name = raw_attr
        elif f"case:{raw_attr}" in df.columns:
            col_name = f"case:{raw_attr}"
        else:
            raise ValueError(f"Atribut case '{raw_attr}' tidak ditemukan pada dataset aktif.")

        display_name = col_name[5:] if col_name.startswith("case:") else col_name
        case_attr_used = col_name
        mode = (case_attr_mode or "between").strip().lower()
        if mode not in CASE_ATTR_NUMERIC_MODES:
            raise ValueError(f"Mode filter atribut case tidak dikenal: {case_attr_mode}")

        series = _get_case_attribute_series(ctx, col_name)
        if pd.api.types.is_datetime64_any_dtype(series):
            raise ValueError(f"Atribut '{display_name}' bertipe tanggal dan tidak mendukung filter numerik.")
        num_series = pd.to_numeric(series, errors="coerce")
        valid_mask = num_series.notna() & np.isfinite(num_series.to_numpy(dtype=float))
        if not valid_mask.any():
            raise ValueError(f"Atribut '{display_name}' tidak memiliki nilai numerik yang valid.")
        invalid_count = int((~valid_mask).sum())

        if mode == "between":
            if case_attr_min is None or case_attr_max is None:
                raise ValueError("Nilai minimum dan maksimum wajib diisi untuk mode rentang.")
            lo = float(case_attr_min)
            hi = float(case_attr_max)
            if not (np.isfinite(lo) and np.isfinite(hi)):
                raise ValueError("Nilai minimum dan maksimum harus berupa angka valid.")
            if hi < lo:
                raise ValueError("Nilai maksimum tidak boleh lebih kecil daripada nilai minimum.")
            cond_mask = valid_mask & (num_series >= lo) & (num_series <= hi)
            cond_txt = f"antara {_format_attr_number(lo)} dan {_format_attr_number(hi)} (inklusif)"
        else:
            raw_target = case_attr_value if (case_attr_value is not None and str(case_attr_value).strip() != "") else case_attr_min
            if raw_target is None or str(raw_target).strip() == "":
                raise ValueError("Masukkan nilai angka target terlebih dahulu.")
            try:
                target_val = float(raw_target)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Nilai '{raw_target}' bukan angka yang valid.") from exc
            if not np.isfinite(target_val):
                raise ValueError(f"Nilai '{raw_target}' bukan angka yang valid.")

            if mode == "exact":
                cond_mask = valid_mask & pd.Series(
                    np.isclose(num_series.fillna(np.nan).to_numpy(dtype=float), target_val, rtol=0.0, atol=1e-9, equal_nan=False),
                    index=num_series.index,
                )
                cond_txt = f"= {_format_attr_number(target_val)}"
            elif mode == "gte":
                cond_mask = valid_mask & (num_series >= target_val)
                cond_txt = f">= {_format_attr_number(target_val)}"
            elif mode == "lte":
                cond_mask = valid_mask & (num_series <= target_val)
                cond_txt = f"<= {_format_attr_number(target_val)}"
            elif mode == "gt":
                cond_mask = valid_mask & (num_series > target_val)
                cond_txt = f"> {_format_attr_number(target_val)}"
            else:  # lt
                cond_mask = valid_mask & (num_series < target_val)
                cond_txt = f"< {_format_attr_number(target_val)}"

        matched_series = num_series[cond_mask]
        matched_ids = matched_series.index.astype(str).tolist()
        notes_map = {
            str(cid): f"{display_name} = {_format_attr_number(float(val))}"
            for cid, val in matched_series.items()
        }
        if not matched_series.empty:
            extra_na = f" • {invalid_count} case tanpa nilai numerik valid diabaikan." if invalid_count else ""
            case_attr_summary = (
                f"Statistik {display_name} pada hasil filter: "
                f"min {_format_attr_number(float(matched_series.min()))}, "
                f"maks {_format_attr_number(float(matched_series.max()))}, "
                f"rata-rata {_format_attr_number(float(matched_series.mean()))}, "
                f"median {_format_attr_number(float(matched_series.median()))}.{extra_na}"
            )
        else:
            case_attr_summary = f"Tidak ada case yang memenuhi {display_name} {cond_txt}."
        rule_desc = (
            f"Case Attribute Filter: {display_name} {cond_txt}. "
            "Seluruh event dari case terpilih dipertahankan."
        )

    if matched_ids:
        matched_cs = cs.reindex(matched_ids).reset_index(drop=True)
        matched_cs["case_id"] = [str(x) for x in matched_ids]
        matched_cs["detail_note"] = matched_cs["case_id"].map(notes_map).fillna("—")
        mean_dur = float(matched_cs["duration_days"].mean())
    else:
        matched_cs = pd.DataFrame(columns=["case_id", "event_count", "duration_days", "first_activity", "last_activity", "detail_note"])
        mean_dur = 0.0

    cnt = len(matched_ids)
    pct = (cnt / total_cases * 100.0) if total_cases > 0 else 0.0
    if filter_level == "event" and final_event_mask is not None:
        matching_event_count = int(final_event_mask.sum())
    else:
        matching_event_count = (
            int(pd.to_numeric(matched_cs["event_count"], errors="coerce").fillna(0).sum())
            if matched_ids and "event_count" in matched_cs.columns
            else 0
        )
    return GenericFilterResult(
        rule_type=rule_type,
        rule_description=rule_desc,
        matching_case_count=cnt,
        total_cases_denominator=total_cases,
        matching_percentage=pct,
        mean_duration_days=mean_dur,
        case_summary_df=matched_cs,
        highlight_activity_a="" if rule_type in ("time_range", "case_attribute") else activity_a,
        highlight_activity_b=activity_b or "",
        filter_level=filter_level,
        matching_event_count=matching_event_count,
        total_events_denominator=total_events,
        matched_activities=matched_activities,
        highlight_activities=highlight_activities,
        highlight_lifecycles=highlight_lifecycles,
        event_mask=final_event_mask,
        cases_with_events_after_range_count=cases_with_events_after_range_count,
        range_end_date=range_end_date,
        cases_with_events_before_range_count=cases_with_events_before_range_count,
        range_start_date=range_start_date,
        time_mode=time_mode_used,
        case_attr_name=case_attr_used,
        case_attr_summary=case_attr_summary,
    )


@dataclass
class AnimationSegment:
    """Single normalized case transition segment for Disco-style Process Map animation."""

    t0: float  # normalized [0.0, 1.0]
    t1: float  # normalized [0.0, 1.0]
    src: str
    dst: str


@dataclass
class AnimationTimelineData:
    """Sampled timeline segments + bounds for smooth Map token animation."""

    segments: List[AnimationSegment]
    start_time_str: str
    end_time_str: str
    sampled_cases: int


def compute_dfg_animation_tokens(ctx: EventLogContext, max_cases: int = 180) -> AnimationTimelineData:
    """Builds sampled normalized transition segments for Disco-style Map Animation."""
    df = ctx.df
    cs = ctx.case_summary_df
    if df.empty or cs.empty:
        return AnimationTimelineData([], "—", "—", 0)

    cids = cs.index.astype(str).tolist()
    if len(cids) > max_cases:
        # Evenly sample across the timeline
        step = max(len(cids) // max_cases, 1)
        sampled = cids[::step][:max_cases]
    else:
        sampled = cids

    sub = df[df["case:concept:name"].isin(sampled)].copy()
    if sub.empty:
        return AnimationTimelineData([], "—", "—", 0)

    sort_cols = ["case:concept:name", "_trace_pos"] if "_trace_pos" in sub.columns else ["case:concept:name", "time:timestamp"]
    sub = sub.sort_values(sort_cols, kind="mergesort")
    ts = pd.to_datetime(sub["time:timestamp"], utc=True, errors="coerce")
    t_min = ts.min()
    t_max = ts.max()
    if pd.isna(t_min) or pd.isna(t_max):
        return AnimationTimelineData([], "—", "—", 0)

    span = max((t_max - t_min).total_seconds(), 1.0)
    rels = ((ts - t_min).dt.total_seconds().fillna(0.0) / span).to_numpy()
    sub_cids = sub["case:concept:name"].astype(str).to_numpy()
    sub_acts = sub["concept:name"].astype(str).to_numpy()

    segments: List[AnimationSegment] = []
    for i in range(len(sub) - 1):
        if sub_cids[i] == sub_cids[i + 1]:
            t0 = float(rels[i])
            t1 = float(rels[i + 1])
            if t1 <= t0:
                t1 = min(1.0, t0 + 0.004)
            segments.append(AnimationSegment(t0=t0, t1=t1, src=sub_acts[i], dst=sub_acts[i + 1]))

    return AnimationTimelineData(
        segments=segments,
        start_time_str=t_min.strftime("%Y-%m-%d %H:%M"),
        end_time_str=t_max.strftime("%Y-%m-%d %H:%M"),
        sampled_cases=len(sampled),
    )


def build_filtered_context(ctx: EventLogContext, matched_case_ids: List[str], label: str = "") -> EventLogContext:
    """Creates a filtered EventLogContext subset cleanly for Disco-style stackable filtering and Tahap 2 experiments."""
    keep_set = set(str(x) for x in matched_case_ids)
    sub_df = ctx.df[ctx.df["case:concept:name"].isin(keep_set)].copy()
    if not sub_df.empty and "_trace_pos" in sub_df.columns:
        sub_df = sub_df.sort_values(["case:concept:name", "_trace_pos"], kind="mergesort").reset_index(drop=True)
    elif not sub_df.empty:
        sub_df = sub_df.reset_index(drop=True)

    rep = ctx.report
    new_rep = replace(
        rep,
        total_cases=int(sub_df["case:concept:name"].nunique()) if not sub_df.empty else 0,
        total_events=int(len(sub_df)),
    )
    return EventLogContext(
        sub_df,
        new_rep,
        case_start_local_dates={
            case_id: local_date
            for case_id, local_date in ctx.case_start_local_dates.items()
            if case_id in keep_set
        },
        case_latest_local_dates={
            case_id: local_date
            for case_id, local_date in ctx.case_latest_local_dates.items()
            if case_id in keep_set
        },
        case_earliest_local_dates={
            case_id: local_date
            for case_id, local_date in ctx.case_earliest_local_dates.items()
            if case_id in keep_set
        },
    )


def build_filtered_event_context(
    ctx: EventLogContext,
    event_mask: np.ndarray,
    label: str = "",
) -> EventLogContext:
    """Creates an event-level filtered EventLogContext preserving trace order and recomputed lifecycle/resource metadata."""
    mask_arr = np.asarray(event_mask, dtype=bool)
    if len(mask_arr) != len(ctx.df):
        raise ValueError(
            f"Panjang event_mask ({len(mask_arr)}) tidak sesuai dengan jumlah event ({len(ctx.df)})."
        )

    sub_df = ctx.df.loc[mask_arr].copy()
    starts: Optional[np.ndarray] = None
    ends: Optional[np.ndarray] = None
    counts: Optional[np.ndarray] = None
    case_codes: Optional[np.ndarray] = None
    case_uniques: Optional[pd.Index] = None
    has_non_chrono = False

    if not sub_df.empty:
        if ctx._case_slices is not None:
            sub_df = sub_df.reset_index(drop=True)
        else:
            sort_cols = (
                ["case:concept:name", "_trace_pos"]
                if "_trace_pos" in sub_df.columns
                else ["case:concept:name", "time:timestamp"]
            )
            sub_df = sub_df.sort_values(sort_cols, kind="mergesort").reset_index(drop=True)

        sub_df["_event_idx"] = np.arange(len(sub_df), dtype=np.int64)
        case_codes, case_uniques = pd.factorize(sub_df["case:concept:name"], sort=False)
        is_contiguous = len(case_codes) <= 1 or bool((np.diff(case_codes) >= 0).all())
        if is_contiguous:
            change_idx = (
                np.flatnonzero(np.diff(case_codes)) + 1
                if len(case_codes) > 1
                else np.empty(0, dtype=np.int64)
            )
            starts = np.concatenate(([0], change_idx))
            ends = np.concatenate((change_idx, [len(sub_df)]))
            counts = ends - starts
            sub_df["_trace_pos"] = np.arange(len(sub_df), dtype=np.int64) - np.repeat(starts, counts) + 1

            ts_arr = sub_df["time:timestamp"].array
            ts_ticks = ts_arr.asi8 if hasattr(ts_arr, "asi8") else sub_df["time:timestamp"].astype("int64").to_numpy()
            if len(ts_ticks) > 1:
                same_case = case_codes[1:] == case_codes[:-1]
                backwards = same_case & (ts_ticks[1:] < ts_ticks[:-1])
                if backwards.any():
                    has_non_chrono = True
        else:
            sub_df["_trace_pos"] = sub_df.groupby("case:concept:name", sort=False).cumcount() + 1
            ts_diffs = sub_df.groupby("case:concept:name", sort=False)["time:timestamp"].diff()
            if (ts_diffs.dt.total_seconds() < 0).any():
                has_non_chrono = True

    has_lc = False
    lc_values: List[str] = []
    if "lifecycle:transition" in sub_df.columns and not sub_df.empty:
        lc_vals_raw = sub_df["lifecycle:transition"].dropna().unique()
        lc_clean = {
            str(v).strip()
            for v in lc_vals_raw
            if str(v).strip().lower() not in {"", "nan", "none", "null", "undefined"}
        }
        if lc_clean:
            has_lc = True
            lc_values = sorted(lc_clean)

    has_res = False
    if "org:resource" in sub_df.columns and not sub_df.empty:
        has_res = any(is_valid_resource(v) for v in sub_df["org:resource"].dropna().unique())

    rep = ctx.report
    new_rep = replace(
        rep,
        total_cases=int(len(case_uniques)) if case_uniques is not None else 0,
        total_events=int(len(sub_df)),
        has_lifecycle=has_lc,
        lifecycle_values=lc_values,
        has_resource=has_res,
    )
    # Preserve XES local dates for cases whose full trace survived intact; cases whose boundary events
    # were dropped omit stale local dates so get_case_local_date_frame falls back cleanly.
    orig_cs = ctx.case_summary_df
    keep_local_cids: set[str] = set()
    if not sub_df.empty and not orig_cs.empty and ctx.case_start_local_dates:
        ev_cnts = sub_df.groupby("case:concept:name", sort=False).size()
        orig_cnts = orig_cs["event_count"]
        for cid_raw, cnt_val in ev_cnts.items():
            cid_s = str(cid_raw)
            if cid_raw in orig_cnts.index and int(orig_cnts.loc[cid_raw]) == int(cnt_val):
                keep_local_cids.add(cid_s)

    return EventLogContext(
        sub_df,
        new_rep,
        case_codes=case_codes,
        case_uniques=case_uniques,
        starts=starts,
        ends=ends,
        counts=counts,
        has_non_chrono=has_non_chrono,
        case_start_local_dates={
            cid: d for cid, d in ctx.case_start_local_dates.items() if cid in keep_local_cids
        },
        case_latest_local_dates={
            cid: d for cid, d in ctx.case_latest_local_dates.items() if cid in keep_local_cids
        },
        case_earliest_local_dates={
            cid: d for cid, d in ctx.case_earliest_local_dates.items() if cid in keep_local_cids
        },
    )
