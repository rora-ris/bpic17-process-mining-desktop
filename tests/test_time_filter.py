from __future__ import annotations

from datetime import date

import pytest

from src.analyzer import build_filtered_context, evaluate_custom_filter, month_date_range
from src.core import load_and_validate_xes


def _write_xes(path: str, xml_content: str) -> str:
    with open(path, "w", encoding="utf-8") as file:
        file.write(xml_content.strip())
    return path


def test_time_range_uses_original_local_first_event_date_and_keeps_all_events(tmp_path):
    xes_path = _write_xes(
        str(tmp_path / "time_range.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="CASE_NOVEMBER_WITH_DECEMBER_EVENT"/>
    <event>
      <string key="concept:name" value="Start"/>
      <date key="time:timestamp" value="2011-11-01T00:30:00+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="During"/>
      <date key="time:timestamp" value="2011-11-30T23:59:00+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="After"/>
      <date key="time:timestamp" value="2011-12-01T00:01:00+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_NOVEMBER_BOUNDARY"/>
    <event>
      <string key="concept:name" value="Start"/>
      <date key="time:timestamp" value="2011-11-30T23:00:00+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="End"/>
      <date key="time:timestamp" value="2011-11-30T23:59:00+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_STARTED_OUTSIDE"/>
    <event>
      <string key="concept:name" value="Start"/>
      <date key="time:timestamp" value="2011-10-31T23:30:00+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="End"/>
      <date key="time:timestamp" value="2011-11-01T00:30:00+02:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="CASE_FIRST_EVENT_IS_NOT_EARLIEST"/>
    <event>
      <string key="concept:name" value="FirstInTrace"/>
      <date key="time:timestamp" value="2011-11-15T12:00:00+02:00"/>
    </event>
    <event>
      <string key="concept:name" value="EarlierTimestamp"/>
      <date key="time:timestamp" value="2011-11-01T00:00:00+02:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx, report = load_and_validate_xes(xes_path)
    assert report.is_valid and ctx is not None
    assert ctx.case_start_local_dates["CASE_NOVEMBER_WITH_DECEMBER_EVENT"] == date(2011, 11, 1)

    november = evaluate_custom_filter(
        ctx,
        rule_type="time_range",
        activity_a="",
        start_date="2011-11-01",
        end_date="2011-11-30",
    )

    assert november.matching_case_count == 3
    assert november.cases_with_events_after_range_count == 1
    assert set(november.case_summary_df["case_id"]) == {
        "CASE_NOVEMBER_WITH_DECEMBER_EVENT",
        "CASE_NOVEMBER_BOUNDARY",
        "CASE_FIRST_EVENT_IS_NOT_EARLIEST",
    }

    filtered_ctx = build_filtered_context(ctx, november.case_summary_df["case_id"].tolist())
    assert len(filtered_ctx.df) == 7
    assert filtered_ctx.case_start_local_dates["CASE_NOVEMBER_WITH_DECEMBER_EVENT"] == date(2011, 11, 1)

    november_fifteenth = evaluate_custom_filter(
        ctx,
        rule_type="time_range",
        activity_a="",
        start_date="2011-11-15",
        end_date="2011-11-15",
    )
    assert november_fifteenth.case_summary_df["case_id"].tolist() == [
        "CASE_FIRST_EVENT_IS_NOT_EARLIEST"
    ]


def test_time_range_requires_valid_inclusive_dates(tmp_path):
    xes_path = _write_xes(
        str(tmp_path / "single_case.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="CASE_1"/>
    <event>
      <string key="concept:name" value="Start"/>
      <date key="time:timestamp" value="2011-11-01T00:00:00+00:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx, report = load_and_validate_xes(xes_path)
    assert report.is_valid and ctx is not None

    with pytest.raises(ValueError, match="Tanggal akhir"):
        evaluate_custom_filter(
            ctx,
            rule_type="time_range",
            activity_a="",
            start_date="2011-11-02",
            end_date="2011-11-01",
        )

    with pytest.raises(ValueError, match="Mode filter waktu"):
        evaluate_custom_filter(
            ctx,
            rule_type="time_range",
            activity_a="",
            start_date="2011-11-01",
            end_date="2011-11-30",
            time_mode="invalid_mode",
        )


def test_time_range_modes_and_month_helper(tmp_path):
    assert month_date_range(2011, 11) == (date(2011, 11, 1), date(2011, 11, 30))
    assert month_date_range(2012, 2) == (date(2012, 2, 1), date(2012, 2, 29))

    xes_path = _write_xes(
        str(tmp_path / "time_modes.xes"),
        """<?xml version="1.0" encoding="UTF-8"?>
<log xes.version="1.0">
  <trace>
    <string key="concept:name" value="C_INSIDE"/>
    <event>
      <string key="concept:name" value="A"/>
      <date key="time:timestamp" value="2011-11-05T10:00:00+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="B"/>
      <date key="time:timestamp" value="2011-11-20T10:00:00+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C_START_NOV_END_DEC"/>
    <event>
      <string key="concept:name" value="A"/>
      <date key="time:timestamp" value="2011-11-01T00:15:00+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="B"/>
      <date key="time:timestamp" value="2011-12-03T12:00:00+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C_START_OCT_END_NOV"/>
    <event>
      <string key="concept:name" value="A"/>
      <date key="time:timestamp" value="2011-10-31T23:45:00+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="B"/>
      <date key="time:timestamp" value="2011-11-10T09:00:00+01:00"/>
    </event>
  </trace>
  <trace>
    <string key="concept:name" value="C_SPAN_OCT_TO_DEC"/>
    <event>
      <string key="concept:name" value="A"/>
      <date key="time:timestamp" value="2011-10-20T08:00:00+01:00"/>
    </event>
    <event>
      <string key="concept:name" value="B"/>
      <date key="time:timestamp" value="2011-12-05T08:00:00+01:00"/>
    </event>
  </trace>
</log>""",
    )
    ctx, report = load_and_validate_xes(xes_path)
    assert report.is_valid and ctx is not None

    nov_start, nov_end = month_date_range(2011, 11)

    started = evaluate_custom_filter(
        ctx, "time_range", "", start_date=nov_start, end_date=nov_end, time_mode="started"
    )
    assert set(started.case_summary_df["case_id"]) == {"C_INSIDE", "C_START_NOV_END_DEC"}
    assert started.cases_with_events_after_range_count == 1
    assert started.matched_event_count == 4

    completed = evaluate_custom_filter(
        ctx, "time_range", "", start_date=nov_start, end_date=nov_end, time_mode="completed"
    )
    assert set(completed.case_summary_df["case_id"]) == {"C_INSIDE", "C_START_OCT_END_NOV"}
    assert completed.cases_with_events_before_range_count == 1

    contained = evaluate_custom_filter(
        ctx, "time_range", "", start_date=nov_start, end_date=nov_end, time_mode="contained"
    )
    assert set(contained.case_summary_df["case_id"]) == {"C_INSIDE"}
    assert contained.cases_with_events_after_range_count == 0
    assert contained.cases_with_events_before_range_count == 0

    intersecting = evaluate_custom_filter(
        ctx, "time_range", "", start_date=nov_start, end_date=nov_end, time_mode="intersecting"
    )
    assert set(intersecting.case_summary_df["case_id"]) == {
        "C_INSIDE",
        "C_START_NOV_END_DEC",
        "C_START_OCT_END_NOV",
        "C_SPAN_OCT_TO_DEC",
    }

    filtered = build_filtered_context(ctx, started.case_summary_df["case_id"].tolist())
    assert len(filtered.df) == 4
    assert filtered.case_earliest_local_dates["C_START_NOV_END_DEC"] == date(2011, 11, 1)
    assert filtered.case_latest_local_dates["C_START_NOV_END_DEC"] == date(2011, 12, 3)
