"""PySide6 Desktop GUI for BPIC17 Event Log Analysis (FBPM Chapter 11 Exercises).

Redesigned according to the unified design specification (Dark Theme reference, 4 tabs,
single visual focus per screen, and giant answer numbers).
"""

from __future__ import annotations

import math
import os
import re
import threading
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

import networkx as nx
import numpy as np
import pandas as pd
from PySide6.QtCore import (
    QAbstractTableModel,
    QDate,
    QModelIndex,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QThread,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QListView,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTabWidget,
    QTableView,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from .analyzer import (
    AnimationTimelineData,
    CASE_ATTR_NUMERIC_MODES,
    CaseAttributeInfo,
    DfgResult,
    Exercise117Result,
    Exercise1115Result,
    Exercise1118Result,
    Exercise1122Result,
    GenericFilterResult,
    OverviewResult,
    ResourceStatsResult,
    TIME_FILTER_MODES,
    TimelineStatsResult,
    VariantsResult,
    analyze_exercise_11_7,
    analyze_exercise_11_15,
    analyze_exercise_11_18,
    analyze_exercise_11_22,
    analyze_overview,
    build_filtered_context,
    build_filtered_event_context,
    compute_activity_case_stats,
    compute_dfg_animation_tokens,
    compute_dfg_data,
    compute_resource_stats,
    compute_timeline_stats,
    compute_variants_data,
    evaluate_custom_filter,
    inspect_case_attributes,
    month_date_range,
)
from .core import (
    EventLogContext,
    ValidationReport,
    get_environment_info,
    is_valid_resource,
    load_and_validate_xes,
)
from .discovery import (
    DiscoveryRunResult,
    build_metric_interpretation,
    evaluate_discovered_model,
    run_process_discovery,
)
from .exporter import (
    build_summary_dataframe,
    export_all_to_directory,
    export_context_to_xes,
    export_discovery_metrics_csv,
    generate_html_report,
    get_export_target_dataframe,
)
from .petri_view import PetriNetGraphicsView
from .synthetic import generate_synthetic_xes_file

# ======================================================================
# DESIGN TOKENS (LIGHT MODE SPECIFICATION)
# ======================================================================
NAVY = "#0B1F5C"
YELLOW = "#FFC700"
BG_CANVAS = "#F5F7FB"
BG_CARD = "#FFFFFF"
BG_SURFACE_MUTED = "#F8FAFC"
BORDER = "#E2E8F0"
TEXT_PRIMARY = "#0F172A"
TEXT_MUTED = "#64748B"
GREEN = "#16A34A"
GREEN_BG = "#DCFCE7"
GREEN_BORDER = "#86EFAC"
RED = "#DC2626"
RED_BG = "#FEE2E2"
RED_BORDER = "#FCA5A5"
AMBER_BG = "#FEF3C7"
AMBER_TEXT = "#92400E"
AMBER_BORDER = "#FCD34D"
SELECTION_BG = "#EEF2FF"
SELECTION_TEXT = "#1E3A8A"
BLUE_LINK = "#2563EB"
BLUE_BG = "#EFF6FF"
BLUE_BORDER = "#BFDBFE"

APP_STYLESHEET = f"""
QMainWindow {{
    background-color: {BG_CANVAS};
    color: {TEXT_PRIMARY};
}}

QWidget {{
    font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    font-size: 14px;
    color: {TEXT_PRIMARY};
}}

/* Universal Label reset: strictly transparent with zero borders */
QLabel {{
    background: transparent;
    border: none;
    padding: 0px;
    margin: 0px;
}}

/* Tab Bar */
QTabWidget::pane {{
    border: none;
    background-color: {BG_CANVAS};
}}

QTabBar {{
    background-color: {BG_CANVAS};
    qproperty-drawBase: 0;
}}

QTabBar::tab {{
    background-color: transparent;
    color: {TEXT_MUTED};
    font-size: 15px;
    font-weight: 500;
    padding: 10px 20px;
    margin-right: 8px;
    border: none;
    border-bottom: 3px solid transparent;
}}

QTabBar::tab:selected {{
    color: {TEXT_PRIMARY};
    font-weight: 700;
    border-bottom: 3px solid {BLUE_LINK};
}}

QTabBar::tab:hover:!selected {{
    color: {TEXT_PRIMARY};
}}

/* Push Buttons */
QPushButton {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 14px;
    font-weight: 500;
    font-size: 13px;
}}

QPushButton:hover {{
    background-color: #F1F5F9;
    border-color: #94A3B8;
}}

QPushButton:pressed {{
    background-color: #E2E8F0;
}}

QPushButton:disabled {{
    color: #94A3B8;
    border-color: #E2E8F0;
    background-color: #F8FAFC;
}}

/* Form Controls */
QLineEdit, QComboBox {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    padding: 6px 12px;
    font-size: 13px;
}}

QComboBox {{
    combobox-popup: 0;
    padding-right: 26px;
}}

QLineEdit:focus, QComboBox:focus {{
    border: 1px solid {BLUE_LINK};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
    padding-right: 4px;
}}

QComboBox QAbstractItemView {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    selection-background-color: {SELECTION_BG};
    selection-color: {SELECTION_TEXT};
    padding: 4px;
    outline: 0px;
}}

QComboBox QAbstractItemView::item {{
    min-height: 28px;
    padding: 4px 12px;
    border-radius: 4px;
}}

QRadioButton {{
    background: transparent;
    color: {TEXT_PRIMARY};
    spacing: 10px;
    font-size: 14px;
    font-weight: 600;
}}

QRadioButton::indicator {{
    width: 14px;
    height: 14px;
    border-radius: 9px;
    border: 2px solid #94A3B8;
    background-color: {BG_CARD};
}}

QRadioButton::indicator:hover {{
    border-color: {BLUE_LINK};
}}

QRadioButton::indicator:checked {{
    width: 8px;
    height: 8px;
    border-radius: 9px;
    border: 5px solid {NAVY};
    background-color: {BG_CARD};
}}

/* Tables */
QTableView {{
    background-color: {BG_CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 10px;
    gridline-color: transparent;
    selection-background-color: {SELECTION_BG};
    selection-color: {SELECTION_TEXT};
    outline: none;
    font-size: 13px;
}}

QTableView::item {{
    padding: 6px 10px;
    border-bottom: 1px solid {BORDER};
}}

QTableView::item:selected {{
    background-color: {SELECTION_BG};
    color: {SELECTION_TEXT};
}}

QHeaderView::section {{
    background-color: {BG_SURFACE_MUTED};
    color: {TEXT_MUTED};
    font-size: 12px;
    font-weight: 600;
    text-align: left;
    border: none;
    border-bottom: 1px solid {BORDER};
    padding: 8px 10px;
}}

/* Scrollbars */
QScrollBar:vertical {{
    background: transparent;
    width: 8px;
    margin: 0;
}}

QScrollBar::handle:vertical {{
    background: #CBD5E1;
    border-radius: 4px;
    min-height: 24px;
}}

QScrollBar::handle:vertical:hover {{
    background: #94A3B8;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 8px;
    margin: 0;
}}

QScrollBar::handle:horizontal {{
    background: #CBD5E1;
    border-radius: 4px;
    min-width: 24px;
}}

QScrollBar::handle:horizontal:hover {{
    background: #94A3B8;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
}}

/* Status Bar */
QStatusBar {{
    background-color: {BG_CARD};
    color: {TEXT_MUTED};
    border-top: 1px solid {BORDER};
    font-size: 12px;
    padding: 2px 12px;
}}
"""


# ======================================================================
# HELPER FUNCTIONS
# ======================================================================
_ID_MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def fmt_int(val: int) -> str:
    """Formats an integer with Indonesian dot thousand separators."""
    return f"{int(val):,}".replace(",", ".")


def fmt_num(val: float, decimals: int = 2) -> str:
    """Formats a float with Indonesian decimal comma and dot thousands."""
    formatted = f"{float(val):,.{decimals}f}"
    return formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def format_case_id_middle(full_id: str, max_len: int = 40) -> str:
    """Preserves original Case ID; truncates in the middle only if longer than max_len."""
    if not full_id:
        return "—"
    s = str(full_id)
    if len(s) <= max_len:
        return s
    head = (max_len - 1) // 2
    tail = max_len - 1 - head
    return f"{s[:head]}…{s[-tail:]}"


def shorten_case_id(full_id: str) -> str:
    """Alias preserving original Case ID with middle truncation only for very long IDs."""
    return format_case_id_middle(full_id, max_len=40)


def format_short_date(ts_str: str) -> str:
    """Formats timestamp string to compact Indonesian date like '5 Jan'."""
    if not ts_str or ts_str in ("NaT", "None", "-", "—"):
        return ""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(ts_str).strip())
    if m:
        month_idx = int(m.group(2)) - 1
        day = int(m.group(3))
        if 0 <= month_idx < 12:
            return f"{day} {_ID_MONTHS[month_idx]}"
    return str(ts_str)[:10]


def shorten_activity_name(act: str) -> str:
    """Shortens long activity names for clean chip display."""
    if not act:
        return "-"
    if "Assess potential fraud" in act or "Assess Potential Fraud" in act:
        return "W_Assess"
    if "Validate application" in act:
        return "W_Validate"
    if "Call after offers" in act:
        return "W_Call"
    return act


def format_timestamp_compact(ts_str: str) -> str:
    """Formats full timestamp string to compact readable format."""
    if not ts_str or ts_str in ("NaT", "None", "-"):
        return "-"
    clean = re.sub(r"\+00:00$", "", ts_str)
    parts = clean.split()
    if len(parts) == 2:
        date_part, time_part = parts
        time_part = time_part[:5]  # HH:MM
        return f"{date_part} {time_part}"
    return clean[:16]


# ======================================================================
# REUSABLE BASE WIDGETS
# ======================================================================
class FlowLayout(QLayout):
    """Responsive wrapping flow layout so chips, filter controls, and toolbars adapt to any screen width."""

    def __init__(self, parent: Optional[QWidget] = None, margin: int = 0, h_spacing: int = 8, v_spacing: int = 8):
        super().__init__(parent)
        self.setContentsMargins(margin, margin, margin, margin)
        self._h_space = h_spacing
        self._v_space = v_spacing
        self._items: List[Any] = []

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Orientations(Qt.Orientation(0))

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, max(width, 1), 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x = eff.x()
        y = eff.y()
        line_h = 0
        line_items: List[Tuple[Any, int, QSize]] = []

        def _flush_line(row_y: int, row_h: int) -> None:
            if test_only:
                return
            for lit, lx, lsz in line_items:
                cy = row_y + max(0, (row_h - lsz.height()) // 2)
                lit.setGeometry(QRect(QPoint(lx, cy), lsz))

        for item in self._items:
            wid = item.widget()
            if wid is not None and wid.isHidden():
                continue
            isz = item.sizeHint()
            next_x = x + isz.width() + self._h_space
            if next_x - self._h_space > eff.right() and line_h > 0:
                _flush_line(y, line_h)
                line_items.clear()
                x = eff.x()
                y = y + line_h + self._v_space
                next_x = x + isz.width() + self._h_space
                line_h = 0
            line_items.append((item, x, isz))
            x = next_x
            line_h = max(line_h, isz.height())

        _flush_line(y, line_h)
        return y + line_h - rect.y() + m.bottom()


class KartuAngka(QFrame):
    """Reusable metric card: giant number + optional percentage, and single-line label below."""

    clicked = Signal()

    def __init__(
        self,
        code: str = "",
        value: str = "—",
        pct: str = "",
        label: str = "",
        height: int = 104,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.code = code
        self.value = value
        self.pct = pct
        self.label = label
        self.is_active = False

        self.setFixedHeight(height)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setObjectName("KartuAngka")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        # Center row: Giant value + percentage
        val_row = QHBoxLayout()
        val_row.setContentsMargins(0, 0, 0, 0)
        val_row.setSpacing(8)

        self.lbl_val = QLabel(value)
        self.lbl_val.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 28px; font-weight: 700;")
        val_row.addWidget(self.lbl_val)

        self.lbl_pct = QLabel(pct)
        self.lbl_pct.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 15px; font-weight: 500;")
        self.lbl_pct.setVisible(bool(pct))
        val_row.addWidget(self.lbl_pct)
        val_row.addStretch()
        layout.addLayout(val_row)

        # Bottom row: Single-line label ("11.7 C Berhasil" or "Case")
        combined_label = f"{code} {label}".strip() if code else label
        self.lbl_desc = QLabel(combined_label)
        self.lbl_desc.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px; font-weight: 500;")
        layout.addWidget(self.lbl_desc)

        self._update_style()

    def set_content(self, value: str, pct: str = "", label: Optional[str] = None, show_dot: bool = False) -> None:
        self.value = value
        self.pct = pct
        self.lbl_val.setText(value)
        self.lbl_pct.setText(pct)
        self.lbl_pct.setVisible(bool(pct))
        if label is not None:
            self.label = label
            combined_label = f"{self.code} {label}".strip() if self.code else label
            self.lbl_desc.setText(combined_label)

    def set_selected(self, selected: bool) -> None:
        self.is_active = selected
        self._update_style()

    def _update_style(self) -> None:
        if self.is_active:
            self.setStyleSheet(
                f"QFrame#KartuAngka {{ background-color: {SELECTION_BG}; "
                f"border: 1.5px solid {BLUE_LINK}; border-radius: 12px; }}"
                f"QLabel {{ background: transparent; border: none; }}"
            )
        else:
            self.setStyleSheet(
                f"QFrame#KartuAngka {{ background-color: {BG_CARD}; "
                f"border: 1px solid {BORDER}; border-radius: 12px; }}"
                f"QFrame#KartuAngka:hover {{ border: 1px solid #CBD5E1; background-color: #F8FAFC; }}"
                f"QLabel {{ background: transparent; border: none; }}"
            )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class ChipStatus(QFrame):
    """Validation attribute chip showing status icon and attribute name."""

    def __init__(self, name: str, is_required: bool = True, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.name = name
        self.is_required = is_required

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        layout.setSpacing(6)

        self.lbl_icon = QLabel("✓")
        self.lbl_icon.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 700; color: {GREEN};")
        layout.addWidget(self.lbl_icon)

        self.lbl_text = QLabel(name)
        self.lbl_text.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 500; color: {GREEN};")
        layout.addWidget(self.lbl_text)

        self.set_state(True)

    def set_state(self, present: bool) -> None:
        if present:
            self.lbl_icon.setText("✓")
            self.lbl_icon.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 700; color: {GREEN};")
            self.lbl_text.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 500; color: {GREEN};")
            self.setStyleSheet(
                f"background-color: {GREEN_BG}; border: 1px solid {GREEN_BORDER}; border-radius: 8px;"
            )
        else:
            if self.is_required:
                self.lbl_icon.setText("✕")
                self.lbl_icon.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 700; color: {RED};")
                self.lbl_text.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 500; color: {RED};")
                self.setStyleSheet(
                    f"background-color: {RED_BG}; border: 1px solid {RED_BORDER}; border-radius: 8px;"
                )
            else:
                self.lbl_icon.setText("—")
                self.lbl_icon.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 700; color: {TEXT_MUTED};")
                self.lbl_text.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 500; color: {TEXT_MUTED};")
                self.setStyleSheet(
                    f"background-color: {BG_SURFACE_MUTED}; border: 1px solid {BORDER}; border-radius: 8px;"
                )


class BadgeStatus(QLabel):
    """Status badge for data import status (Valid / Memuat / Gagal)."""

    def __init__(self, text: str = "Valid", status: str = "valid", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(30)
        self.setAlignment(Qt.AlignCenter)
        self.set_status(status, text)

    def set_status(self, status: str, text: str) -> None:
        self.setText(text)
        if status == "valid":
            self.setStyleSheet(
                f"background-color: {GREEN_BG}; color: {GREEN}; "
                f"border: 1px solid {GREEN_BORDER}; border-radius: 8px; "
                f"padding: 4px 14px; font-size: 13px; font-weight: 700;"
            )
        elif status == "busy":
            self.setStyleSheet(
                f"background-color: {BLUE_BG}; color: {BLUE_LINK}; "
                f"border: 1px solid {BLUE_BORDER}; border-radius: 8px; "
                f"padding: 4px 14px; font-size: 13px; font-weight: 700;"
            )
        elif status == "idle":
            self.setStyleSheet(
                f"background-color: {BG_SURFACE_MUTED}; color: {TEXT_MUTED}; "
                f"border: 1px solid {BORDER}; border-radius: 8px; "
                f"padding: 4px 14px; font-size: 13px; font-weight: 700;"
            )
        else:
            self.setStyleSheet(
                f"background-color: {RED_BG}; color: {RED}; "
                f"border: 1px solid {RED_BORDER}; border-radius: 8px; "
                f"padding: 4px 14px; font-size: 13px; font-weight: 700;"
            )


class LifecycleCheckBox(QCheckBox):
    """Clean capsule pill toggle with circular status dot for lifecycle filters."""

    def __init__(self, text: str, parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedHeight(30)
        self.setStyleSheet(
            f"QCheckBox {{ "
            f"background-color: #F1F5F9; color: #475569; "
            f"border: 1px solid {BORDER}; border-radius: 15px; "
            f"padding: 0px 13px; spacing: 8px; font-size: 13px; font-weight: 500; "
            f"}} "
            f"QCheckBox:hover {{ "
            f"background-color: #E2E8F0; border-color: #CBD5E1; color: {TEXT_PRIMARY}; "
            f"}} "
            f"QCheckBox:pressed {{ "
            f"background-color: #CBD5E1; "
            f"}} "
            f"QCheckBox:checked {{ "
            f"background-color: {NAVY}; color: #FFFFFF; "
            f"border: 1px solid {NAVY}; font-weight: 600; "
            f"}} "
            f"QCheckBox:checked:hover {{ "
            f"background-color: #16307A; border-color: #16307A; "
            f"}} "
            f"QCheckBox::indicator {{ "
            f"width: 8px; height: 8px; border-radius: 5px; "
            f"border: 1.5px solid #94A3B8; background-color: transparent; "
            f"}} "
            f"QCheckBox::indicator:hover {{ "
            f"border-color: #64748B; "
            f"}} "
            f"QCheckBox::indicator:checked {{ "
            f"width: 8px; height: 8px; border-radius: 5px; "
            f"border: 1.5px solid #FFFFFF; background-color: #FFFFFF; "
            f"}}"
        )


class BarAktivitas(QWidget):
    """Horizontal proportional activity frequency bar row (height 28px)."""

    def __init__(self, name: str, count: int, max_count: int, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(28)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(12)

        self.lbl_name = QLabel(name)
        self.lbl_name.setFixedWidth(180)
        self.lbl_name.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px;")
        self.lbl_name.setToolTip(name)
        layout.addWidget(self.lbl_name)

        # Bar canvas
        ratio = count / max(max_count, 1)
        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(10)
        self.pbar.setTextVisible(False)
        self.pbar.setRange(0, 100)
        self.pbar.setValue(int(ratio * 100))
        self.pbar.setStyleSheet(
            f"QProgressBar {{ background-color: {BORDER}; border: none; border-radius: 5px; }} "
            f"QProgressBar::chunk {{ background-color: {NAVY}; border-radius: 5px; }}"
        )
        layout.addWidget(self.pbar, stretch=1)

        self.lbl_cnt = QLabel(fmt_int(count))
        self.lbl_cnt.setMinimumWidth(85)
        self.lbl_cnt.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_cnt.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        layout.addWidget(self.lbl_cnt)


class StripAlur(QFrame):
    """Horizontal trace evidence flow showing events and highlight chips."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("StripAlur")
        self.setStyleSheet(
            f"QFrame#StripAlur {{ background: transparent; border: none; "
            f"border-top: 1px solid {BORDER}; border-bottom: 1px solid {BORDER}; }}"
        )
        self.setFixedHeight(62)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 6, 0, 6)
        main_layout.setSpacing(12)

        self.lbl_title = QLabel("Bukti:")
        self.lbl_title.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-weight: 600; font-size: 14px;")
        main_layout.addWidget(self.lbl_title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedHeight(48)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background: transparent; border: none;")

        self.flow_container = QWidget()
        self.flow_container.setStyleSheet("background: transparent;")
        self.flow_layout = QHBoxLayout(self.flow_container)
        self.flow_layout.setContentsMargins(0, 0, 0, 0)
        self.flow_layout.setSpacing(8)
        self.flow_layout.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        scroll.setWidget(self.flow_container)
        main_layout.addWidget(scroll, stretch=1)

    def set_trace(
        self,
        case_id: str,
        events: List[Dict[str, Any]],
        highlights: List[int],
        show_resource_and_date: bool = False,
    ) -> None:
        short_id = format_case_id_middle(case_id, max_len=40) if case_id else "—"
        self.lbl_title.setText(f"Bukti {short_id}:")
        self.lbl_title.setToolTip(str(case_id) if case_id else "")

        # Clear existing chips immediately so old widgets never ghost over new ones
        while self.flow_layout.count():
            item = self.flow_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if not events:
            lbl = QLabel("Tidak ada event pada case ini.")
            lbl.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;")
            self.flow_layout.addWidget(lbl)
            return

        hl_set = set(highlights)
        n_ev = len(events)
        if n_ev > 18:
            keep = {0, n_ev - 1} | hl_set
            sorted_keep = sorted(i for i in keep if 0 <= i < n_ev)
            render_items: List[Tuple[str, Any]] = []
            prev = -1
            for idx in sorted_keep:
                gap = idx - prev - 1
                if gap == 1:
                    render_items.append(("event", prev + 1))
                elif gap > 1:
                    render_items.append(("gap", gap))
                render_items.append(("event", idx))
                prev = idx
        else:
            render_items = [("event", i) for i in range(n_ev)]

        for pos_idx, (kind, payload) in enumerate(render_items):
            if kind == "gap":
                chip = QFrame()
                chip_layout = QHBoxLayout(chip)
                chip_layout.setContentsMargins(10, 4, 10, 4)
                chip.setStyleSheet(
                    f"background-color: {BG_SURFACE_MUTED}; border: 1px dashed {BORDER}; border-radius: 6px;"
                )
                lbl_gap = QLabel(f"... {payload} event lain ...")
                lbl_gap.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
                chip_layout.addWidget(lbl_gap)
                self.flow_layout.addWidget(chip)
            else:
                i = int(payload)
                ev = events[i]
                act = str(ev.get("concept:name", "—"))
                lc_raw = ev.get("lifecycle:transition", "")
                lc = "" if pd.isna(lc_raw) else str(lc_raw).strip()
                res_raw = ev.get("org:resource", "")
                res = "" if pd.isna(res_raw) else str(res_raw).strip()
                dt = format_short_date(str(ev.get("time:timestamp", "")))
                is_hl = i in hl_set
                short_act = shorten_activity_name(act)

                chip = QFrame()
                chip_layout = QHBoxLayout(chip)
                chip_layout.setContentsMargins(10, 4, 10, 4)

                parts = [short_act]
                if lc:
                    parts.append(lc)
                if show_resource_and_date or is_hl:
                    if res and res.lower() not in ("nan", "none", "null"):
                        parts.append(res)
                    elif show_resource_and_date:
                        parts.append("tanpa resource")
                    if dt:
                        parts.append(dt)
                txt = ", ".join(parts)

                if is_hl:
                    chip.setStyleSheet(
                        f"background-color: {AMBER_BG}; border: 1px solid {AMBER_BORDER}; border-radius: 6px;"
                    )
                    lbl_ev = QLabel(txt)
                    lbl_ev.setStyleSheet(f"background: transparent; border: none; color: {AMBER_TEXT}; font-weight: 600; font-size: 12px;")
                else:
                    chip.setStyleSheet(
                        f"background-color: {BG_SURFACE_MUTED}; border: 1px solid {BORDER}; border-radius: 6px;"
                    )
                    lbl_ev = QLabel(txt)
                    lbl_ev.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 12px;")

                chip_layout.addWidget(lbl_ev)
                self.flow_layout.addWidget(chip)

            # Arrow connector (pengecualian tunggal StripAlur)
            if pos_idx < len(render_items) - 1:
                lbl_arrow = QLabel("→")
                lbl_arrow.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 14px; font-weight: 700;")
                self.flow_layout.addWidget(lbl_arrow)

        self.flow_layout.addStretch()


# ======================================================================
# DATA MODELS & CUSTOM GRAPHICS FOR TABLES / CHARTS
# ======================================================================
_SORT_NUM_RE = re.compile(r"^\s*(.*?)(\d+)\s*$")


def _natural_sort_key(val: Any) -> Tuple[int, Any, str]:
    """Produces consistent ascending sort keys for numbers, natural labels, and strings."""
    if val is None:
        return (3, 0.0, "")
    if isinstance(val, (int, float, np.integer, np.floating)):
        fval = float(val)
        if math.isnan(fval):
            return (3, 0.0, "")
        return (0, fval, "")
    s = str(val).strip()
    if not s or s == "—":
        return (3, 0.0, "")
    # Variant N / natural trailing number
    m = _SORT_NUM_RE.match(s)
    if m and m.group(1) and not any(ch in m.group(1) for ch in (",", ".", "-", ":")):
        return (1, m.group(1).lower(), f"{int(m.group(2)):012d}")
    return (2, s.lower(), s)


def _setup_combo_box(cmb: QComboBox, min_width: int = 0) -> None:
    """Applies macOS-clean popup styling (no black container bar, no clipped labels)."""
    view = QListView(cmb)
    view.setUniformItemSizes(True)
    pal = view.palette()
    pal.setColor(QPalette.Base, QColor(BG_CARD))
    pal.setColor(QPalette.Window, QColor(BG_CARD))
    pal.setColor(QPalette.Text, QColor(TEXT_PRIMARY))
    pal.setColor(QPalette.Highlight, QColor(SELECTION_BG))
    pal.setColor(QPalette.HighlightedText, QColor(SELECTION_TEXT))
    view.setPalette(pal)
    cmb.setView(view)
    cmb.setSizeAdjustPolicy(QComboBox.AdjustToContents)
    cmb.setMaxVisibleItems(12)

    fm = QFontMetrics(cmb.font())
    widest = max((fm.horizontalAdvance(cmb.itemText(i)) for i in range(cmb.count())), default=80)
    target_w = max(min_width, widest + 48)
    cmb.setMinimumWidth(target_w)
    view.setMinimumWidth(max(target_w, widest + 56))
    cont = view.parentWidget()
    if cont is not None:
        cont_pal = cont.palette()
        cont_pal.setColor(QPalette.Window, QColor(BG_CARD))
        cont_pal.setColor(QPalette.Base, QColor(BG_CARD))
        cont.setPalette(cont_pal)
        cont.setStyleSheet(f"background-color: {BG_CARD}; border: 1px solid #CBD5E1; border-radius: 6px;")


def _set_sortable_model(table: QTableView, model: QAbstractTableModel) -> None:
    """Assigns a table model while preserving initial order until the user clicks a column."""
    table.setSortingEnabled(False)
    table.setModel(model)
    hh = table.horizontalHeader()
    hh.setSortIndicatorShown(True)
    hh.setSortIndicator(-1, Qt.AscendingOrder)
    table.setSortingEnabled(True)


class VirtualColumnTableModel(QAbstractTableModel):
    """Zero-copy virtual Qt TableModel backed by columnar arrays/lists for 31,509+ rows."""

    def __init__(
        self,
        headers: List[str],
        columns: List[Sequence[Any]],
        formatters: Optional[List[Optional[Callable[[Any], str]]]] = None,
        tooltips_col0: Optional[Sequence[Any]] = None,
        bold_col0: bool = True,
        sort_columns: Optional[List[Optional[Sequence[Any]]]] = None,
        pin_row0: bool = False,
        parent: Optional[QObject] = None,
    ):
        super().__init__(parent)
        self._headers = headers
        self._columns: List[List[Any]] = [
            col.tolist() if isinstance(col, np.ndarray) else list(col) for col in columns
        ]
        self._formatters = formatters or [None] * len(headers)
        self._tooltips_col0: Optional[List[Any]] = (
            tooltips_col0.tolist() if isinstance(tooltips_col0, np.ndarray) else (list(tooltips_col0) if tooltips_col0 is not None else None)
        )
        self._sort_columns: Optional[List[Optional[List[Any]]]] = None
        if sort_columns is not None:
            self._sort_columns = [
                (sc.tolist() if isinstance(sc, np.ndarray) else list(sc)) if sc is not None else None
                for sc in sort_columns
            ]
        self._bold_col0 = bold_col0
        self._pin_row0 = pin_row0
        self._row_count = len(self._columns[0]) if self._columns else 0

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return self._row_count

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._headers)

    def get_cell_value(self, row: int, col: int = 0) -> Any:
        if 0 <= row < self._row_count and 0 <= col < len(self._columns):
            return self._columns[col][row]
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if orientation == Qt.Horizontal:
            if role == Qt.DisplayRole and 0 <= section < len(self._headers):
                return self._headers[section]
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignLeft | Qt.AlignVCenter)
        return None

    def sort(self, column: int, order: Qt.SortOrder = Qt.AscendingOrder) -> None:
        if column < 0 or column >= len(self._columns) or self._row_count <= 1:
            return
        src_col = (
            self._sort_columns[column]
            if (self._sort_columns is not None and column < len(self._sort_columns) and self._sort_columns[column] is not None)
            else self._columns[column]
        )
        start_idx = 1 if (self._pin_row0 and self._row_count > 1) else 0
        indices = list(range(start_idx, self._row_count))
        reverse = (order == Qt.DescendingOrder)
        indices.sort(key=lambda idx: _natural_sort_key(src_col[idx]), reverse=reverse)
        perm = ([0] + indices) if start_idx == 1 else indices

        self.layoutAboutToBeChanged.emit()
        self._columns = [[col[i] for i in perm] for col in self._columns]
        if self._tooltips_col0 is not None:
            self._tooltips_col0 = [self._tooltips_col0[i] for i in perm]
        if self._sort_columns is not None:
            self._sort_columns = [
                ([sc[i] for i in perm] if sc is not None else None) for sc in self._sort_columns
            ]
        self._reorder_extras(perm)
        self.layoutChanged.emit()

    def _reorder_extras(self, perm: List[int]) -> None:
        pass

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        r, c = index.row(), index.column()
        if not (0 <= r < self._row_count and 0 <= c < len(self._columns)):
            return None

        raw = self._columns[c][r]
        if role == Qt.DisplayRole:
            fmt = self._formatters[c]
            return fmt(raw) if fmt is not None else str(raw)
        if role == Qt.ToolTipRole:
            if c == 0 and self._tooltips_col0 is not None:
                return str(self._tooltips_col0[r])
            fmt = self._formatters[c]
            return fmt(raw) if fmt is not None else str(raw)
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        if role == Qt.FontRole and c == 0 and self._bold_col0:
            f = QFont()
            f.setBold(True)
            return f
        return None


class Simple3ColTableModel(QAbstractTableModel):
    """Generic table model supporting left-aligned headers/cells, tooltips, backgrounds, and optional subtexts."""

    def __init__(
        self,
        headers: List[str],
        rows: List[List[Any]],
        parent: Optional[QObject] = None,
        subtexts: Optional[Dict[Tuple[int, int], str]] = None,
        tooltips: Optional[Dict[Tuple[int, int], str]] = None,
        highlight_rows: Optional[set] = None,
    ):
        super().__init__(parent)
        self._headers = headers
        self._rows = rows
        self._subtexts = subtexts or {}
        self._tooltips = tooltips or {}
        self._highlight_rows = highlight_rows or set()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self._headers)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if orientation == Qt.Horizontal:
            if role == Qt.DisplayRole and 0 <= section < len(self._headers):
                return self._headers[section]
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignLeft | Qt.AlignVCenter)
        return None

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._rows)):
            return None
        r, c = index.row(), index.column()
        val = self._rows[r][c]

        if role == Qt.DisplayRole:
            return str(val)
        if role == Qt.UserRole:
            return self._subtexts.get((r, c), "")
        if role == Qt.ToolTipRole:
            return self._tooltips.get((r, c), str(val))
        if role == Qt.TextAlignmentRole:
            return int(Qt.AlignLeft | Qt.AlignVCenter)
        if role == Qt.FontRole and c == 0:
            f = QFont()
            f.setBold(True)
            return f
        if role == Qt.BackgroundRole and r in self._highlight_rows:
            return QColor(AMBER_BG)
        if role == Qt.ForegroundRole:
            s_val = str(val)
            if s_val == "Ya":
                return QColor(GREEN)
            if "kosong" in s_val.lower() or "ditolak" in s_val.lower():
                return QColor("#B45309")
            if s_val == "Tidak":
                return QColor(TEXT_MUTED)
        return None


class ActivityLifecycleDelegate(QStyledItemDelegate):
    """Draws activity name on top and lifecycle as subtle smaller text below in the same cell."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        bg_val = index.data(Qt.BackgroundRole)
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor(SELECTION_BG))
            text_color = QColor(SELECTION_TEXT)
        elif isinstance(bg_val, QColor):
            painter.fillRect(option.rect, bg_val)
            text_color = QColor(AMBER_TEXT)
        else:
            text_color = QColor(TEXT_PRIMARY)

        act_text = str(index.data(Qt.DisplayRole) or "")
        lc_text = str(index.data(Qt.UserRole) or "")

        rect = option.rect.adjusted(10, 4, -10, -4)
        f_main = QFont(option.font)
        f_main.setPixelSize(13)
        painter.setFont(f_main)
        painter.setPen(text_color)

        if lc_text:
            top_rect = QRect(rect.left(), rect.top(), rect.width(), 18)
            bot_rect = QRect(rect.left(), rect.top() + 18, rect.width(), 16)
            painter.drawText(top_rect, Qt.AlignLeft | Qt.AlignVCenter, act_text)

            f_sub = QFont(option.font)
            f_sub.setPixelSize(12)
            painter.setFont(f_sub)
            painter.setPen(QColor(AMBER_TEXT if isinstance(bg_val, QColor) and not (option.state & QStyle.State_Selected) else TEXT_MUTED))
            painter.drawText(bot_rect, Qt.AlignLeft | Qt.AlignVCenter, lc_text)
        else:
            painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, act_text)

        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        lc_text = str(index.data(Qt.UserRole) or "")
        return QSize(200, 42 if lc_text else 30)


class HistogramDurasiWidget(QWidget):
    """Simple histogram of case durations (days) with a vertical threshold line at day 45."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(124)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._durations: np.ndarray = np.array([], dtype=float)
        self._threshold: float = 45.0

    def set_durations(self, durations: List[float] | np.ndarray) -> None:
        arr = np.asarray(durations, dtype=float)
        arr = arr[~np.isnan(arr)]
        self._durations = arr
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        pad_l, pad_r, pad_t, pad_b = 8, 8, 20, 26
        plot_w = max(w - pad_l - pad_r, 10)
        plot_h = max(h - pad_t - pad_b, 10)

        if len(self._durations) == 0:
            painter.setPen(QColor(TEXT_MUTED))
            painter.drawText(self.rect(), Qt.AlignCenter, "Belum ada data durasi")
            return

        max_val = max(float(np.max(self._durations)), 50.0)
        bins = 15
        counts, edges = np.histogram(self._durations, bins=bins, range=(0.0, max_val))
        max_cnt = max(int(np.max(counts)), 1)
        bar_w = plot_w / bins

        for i, cnt in enumerate(counts):
            bh = (cnt / max_cnt) * plot_h
            bx = pad_l + i * bar_w + 1.5
            bw = max(bar_w - 3.0, 2.0)
            by = pad_t + plot_h - bh
            mid_edge = (edges[i] + edges[i + 1]) / 2.0
            color = QColor(NAVY) if mid_edge < self._threshold else QColor("#94A3B8")
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            if cnt > 0:
                painter.drawRoundedRect(int(bx), int(by), int(bw), max(int(bh), 2), 2, 2)

        # Baseline
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.drawLine(pad_l, pad_t + plot_h, pad_l + plot_w, pad_t + plot_h)

        # Vertical dashed threshold line at 45 days
        tx = pad_l + (self._threshold / max_val) * plot_w
        pen_dash = QPen(QColor(RED), 1.5, Qt.DashLine)
        painter.setPen(pen_dash)
        painter.drawLine(int(tx), pad_t - 4, int(tx), pad_t + plot_h)

        f = painter.font()
        f.setPixelSize(12)
        painter.setFont(f)
        painter.setPen(QColor(RED))
        if int(tx) + 58 <= w - pad_r:
            label_x = int(tx) + 4
        else:
            label_x = max(pad_l, int(tx) - 52)
        painter.drawText(label_x, pad_t + 8, "45 hari")

        painter.setPen(QColor(TEXT_MUTED))
        painter.drawText(QRect(pad_l, pad_t + plot_h + 2, 48, 18), Qt.AlignLeft | Qt.AlignVCenter, "0")
        max_lbl = f"{int(round(max_val))} hari"
        painter.drawText(QRect(w - pad_r - 90, pad_t + plot_h + 2, 90, 18), Qt.AlignRight | Qt.AlignVCenter, max_lbl)


class Corong1115Widget(QWidget):
    """Clean 3-step horizontal funnel showing All Cases -> 11.15 -> 11.18."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        title = QLabel("Corong penyaringan pengulangan dan resource")
        title.setStyleSheet(f"background: transparent; border: none; font-size: 14px; font-weight: 700; color: {TEXT_PRIMARY};")
        layout.addWidget(title)

        self._rows: List[Tuple[QLabel, QProgressBar, QLabel]] = []
        row_names = ["Seluruh case", "11.15 Fraud 2x", "11.18 Resource sama"]
        for name in row_names:
            r_layout = QHBoxLayout()
            r_layout.setSpacing(12)
            lbl_n = QLabel(name)
            lbl_n.setFixedWidth(160)
            lbl_n.setStyleSheet(f"background: transparent; border: none; font-size: 13px; color: {TEXT_PRIMARY};")
            r_layout.addWidget(lbl_n)

            pbar = QProgressBar()
            pbar.setFixedHeight(12)
            pbar.setTextVisible(False)
            pbar.setRange(0, 100)
            pbar.setValue(0)
            pbar.setStyleSheet(
                f"QProgressBar {{ background-color: {BORDER}; border: none; border-radius: 6px; }} "
                f"QProgressBar::chunk {{ background-color: {NAVY}; border-radius: 6px; }}"
            )
            r_layout.addWidget(pbar, stretch=1)

            lbl_v = QLabel("—")
            lbl_v.setMinimumWidth(160)
            lbl_v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lbl_v.setStyleSheet(f"background: transparent; border: none; font-size: 13px; font-weight: 600; color: {TEXT_PRIMARY};")
            r_layout.addWidget(lbl_v)

            layout.addLayout(r_layout)
            self._rows.append((lbl_n, pbar, lbl_v))

    def set_values(self, total: int, c15: int, c18: int, dec: int = 1) -> None:
        denom = max(total, 1)
        vals = [
            (total, 100.0),
            (c15, c15 / denom * 100.0),
            (c18, c18 / denom * 100.0),
        ]
        for (_, pbar, lbl_v), (cnt, pct) in zip(self._rows, vals):
            pbar.setValue(int(round(cnt / denom * 100.0)) if cnt == 0 or cnt / denom * 100.0 >= 1 else 1)
            if cnt == 0:
                pbar.setValue(0)
            lbl_v.setText(f"{fmt_int(cnt)} ({fmt_num(pct, dec)}%)")


def format_wait_duration(seconds: float) -> str:
    """Formats seconds into a compact Indonesian waiting/transition duration label."""
    if seconds is None or pd.isna(seconds) or seconds <= 0:
        return "0 dtk"
    if seconds < 60:
        return f"{int(round(seconds))} dtk"
    if seconds < 3600:
        mins = int(round(seconds / 60.0))
        return f"{mins} mnt"
    if seconds < 86400:
        hrs = seconds / 3600.0
        if hrs >= 10:
            return f"{fmt_num(hrs, 1)} jam"
        h_int = int(hrs)
        m_int = int(round((seconds - h_int * 3600) / 60.0))
        if 0 < m_int < 60:
            return f"{h_int} jam {m_int} mnt"
        return f"{fmt_num(hrs, 1)} jam"
    days = seconds / 86400.0
    return f"{fmt_num(days, 1)} hari"


class BarColumnTableModel(VirtualColumnTableModel):
    """Virtual columnar table model that exposes normalized [0..1] bar ratios via Qt.UserRole + 1."""

    def __init__(
        self,
        headers: List[str],
        columns: List[Sequence[Any]],
        ratios_by_col: Optional[Dict[int, Sequence[float]]] = None,
        formatters: Optional[List[Optional[Callable[[Any], str]]]] = None,
        tooltips_col0: Optional[Sequence[Any]] = None,
        bold_col0: bool = True,
        sort_columns: Optional[List[Optional[Sequence[Any]]]] = None,
        pin_row0: bool = False,
        parent: Optional[QObject] = None,
    ):
        super().__init__(
            headers=headers,
            columns=columns,
            formatters=formatters,
            tooltips_col0=tooltips_col0,
            bold_col0=bold_col0,
            sort_columns=sort_columns,
            pin_row0=pin_row0,
            parent=parent,
        )
        self._ratios_by_col = {k: list(v) for k, v in (ratios_by_col or {}).items()}

    def _reorder_extras(self, perm: List[int]) -> None:
        self._ratios_by_col = {
            k: [vals[i] for i in perm] for k, vals in self._ratios_by_col.items()
        }

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if role == Qt.UserRole + 1 and index.isValid():
            col_ratios = self._ratios_by_col.get(index.column())
            if col_ratios is not None and 0 <= index.row() < len(col_ratios):
                return float(col_ratios[index.row()])
            return None
        return super().data(index, role)


class InlineBarDelegate(QStyledItemDelegate):
    """Renders text on the left and a flat proportional #0B1F5C bar on the right inside a table cell."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        painter.save()
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, QColor(SELECTION_BG))
            txt_color = QColor(SELECTION_TEXT)
        else:
            txt_color = QColor(TEXT_PRIMARY)

        text = str(index.data(Qt.DisplayRole) or "")
        ratio_val = index.data(Qt.UserRole + 1)

        rect = option.rect.adjusted(10, 4, -10, -4)
        f = QFont(option.font)
        f.setPixelSize(13)
        painter.setFont(f)
        painter.setPen(txt_color)

        if ratio_val is not None and rect.width() > 90:
            ratio = max(0.0, min(1.0, float(ratio_val)))
            text_w = min(92, max(64, int(rect.width() * 0.42)))
            text_rect = QRect(rect.left(), rect.top(), text_w, rect.height())
            painter.drawText(text_rect, Qt.AlignLeft | Qt.AlignVCenter, text)

            bar_left = rect.left() + text_w + 8
            bar_w = max(rect.right() - bar_left, 16)
            bar_h = 8
            bar_y = rect.center().y() - bar_h // 2

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(BORDER))
            painter.drawRoundedRect(bar_left, bar_y, bar_w, bar_h, 4, 4)
            fill_w = int(round(bar_w * ratio))
            if fill_w > 0:
                painter.setBrush(QColor(NAVY))
                painter.drawRoundedRect(bar_left, bar_y, max(fill_w, 3), bar_h, 4, 4)
        else:
            painter.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter, text)

        painter.restore()


class StatsChartWidget(QWidget):
    """Clean light-mode QPainter column/bar chart for Statistics -> Ringkasan."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setMinimumHeight(210)
        self.setMouseTracking(True)
        self._title: str = "Event dari waktu ke waktu"
        self._y_label: str = "Event"
        self._labels: List[str] = []
        self._values: List[int] = []
        self._bar_rects: List[Tuple[QRect, str, int]] = []
        self._hover_idx: int = -1

    def set_series(self, title: str, y_label: str, labels: List[str], values: List[int]) -> None:
        self._title = title
        self._y_label = y_label
        self._labels = list(labels)
        self._values = list(values)
        self._hover_idx = -1
        self.update()

    def mouseMoveEvent(self, event) -> None:
        pos = event.position().toPoint()
        found = -1
        for idx, (rect, lbl, val) in enumerate(self._bar_rects):
            hit_rect = rect.adjusted(-2, -20, 2, 6)
            if hit_rect.contains(pos):
                found = idx
                self.setToolTip(f"{lbl}\n{self._y_label}: {fmt_int(val)}")
                break
        if found == -1:
            self.setToolTip("")
        if found != self._hover_idx:
            self._hover_idx = found
            self.update()
        super().mouseMoveEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        painter.setPen(QPen(QColor(BORDER), 1))
        painter.setBrush(QColor(BG_CARD))
        painter.drawRoundedRect(0, 0, w - 1, h - 1, 10, 10)

        self._bar_rects = []
        if not self._values:
            painter.setPen(QColor(TEXT_MUTED))
            painter.drawText(self.rect(), Qt.AlignCenter, "Muat berkas XES untuk melihat grafik statistik.")
            return

        pad_l, pad_r, pad_t, pad_b = 58, 18, 34, 34
        plot_w = max(w - pad_l - pad_r, 40)
        plot_h = max(h - pad_t - pad_b, 40)

        f_title = QFont(painter.font())
        f_title.setPixelSize(13)
        f_title.setBold(True)
        painter.setFont(f_title)
        painter.setPen(QColor(TEXT_PRIMARY))
        painter.drawText(pad_l, 20, self._title)

        max_v = max(max(self._values), 1)
        f_axis = QFont(painter.font())
        f_axis.setPixelSize(11)
        f_axis.setBold(False)
        painter.setFont(f_axis)

        for step in range(5):
            frac = step / 4.0
            y = int(pad_t + plot_h - frac * plot_h)
            painter.setPen(QPen(QColor("#E2E8F0"), 1, Qt.DotLine if step > 0 else Qt.SolidLine))
            painter.drawLine(pad_l, y, pad_l + plot_w, y)
            tick_val = int(round(max_v * frac))
            painter.setPen(QColor(TEXT_MUTED))
            painter.drawText(QRect(4, y - 9, pad_l - 10, 18), Qt.AlignRight | Qt.AlignVCenter, fmt_int(tick_val))

        n = len(self._values)
        slot_w = plot_w / max(n, 1)
        bar_w = max(min(slot_w * 0.74, 34.0), 3.0)

        for i, val in enumerate(self._values):
            bh = (val / max_v) * plot_h
            bx = int(pad_l + i * slot_w + (slot_w - bar_w) / 2.0)
            bw = int(max(bar_w, 2.0))
            by = int(pad_t + plot_h - bh)
            rect = QRect(bx, by, bw, max(int(bh), 2 if val > 0 else 0))

            lbl = self._labels[i] if i < len(self._labels) else str(i + 1)
            self._bar_rects.append((rect, lbl, val))

            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(BLUE_LINK if i == self._hover_idx else NAVY))
            if val > 0:
                painter.drawRoundedRect(rect, 2, 2)

        painter.setPen(QColor(TEXT_MUTED))
        if self._labels:
            max_labels = max(2, plot_w // 95)
            stride = max(1, (n + max_labels - 1) // max_labels)
            shown = list(range(0, n, stride))
            if n - 1 not in shown:
                shown.append(n - 1)
            for idx in shown:
                cx = int(pad_l + idx * slot_w + slot_w / 2.0)
                lbl = self._labels[idx]
                if len(lbl) > 12:
                    lbl = lbl[:11] + "…"
                painter.drawText(QRect(cx - 45, pad_t + plot_h + 6, 90, 20), Qt.AlignCenter, lbl)


class _DfgNodeItem(QGraphicsRectItem):
    """Interactive activity box inside DfgGraphicsView."""

    def __init__(
        self,
        activity: str,
        x: float,
        y: float,
        w: float,
        h: float,
        bg_color: QColor,
        border_color: QColor,
        text_color: QColor,
        title_line: str,
        sub_line: str,
        on_click_cb: Optional[Callable[[str], None]] = None,
        is_terminal: bool = False,
    ):
        super().__init__(0, 0, w, h)
        self.activity = activity
        self._bg_color = bg_color
        self._border_color = border_color
        self._text_color = text_color
        self._on_click_cb = on_click_cb
        self._is_terminal = is_terminal
        self.setPos(x, y)
        self.setPen(QPen(border_color, 1.5))
        self.setBrush(QBrush(bg_color))
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setZValue(10)

        t1 = QGraphicsSimpleTextItem(title_line, self)
        f1 = QFont()
        f1.setPixelSize(12)
        f1.setBold(True)
        t1.setFont(f1)
        t1.setBrush(QBrush(text_color))
        r1 = t1.boundingRect()
        t1.setPos(max((w - r1.width()) / 2.0, 6.0), 7.0 if sub_line else (h - r1.height()) / 2.0)

        if sub_line:
            t2 = QGraphicsSimpleTextItem(sub_line, self)
            f2 = QFont()
            f2.setPixelSize(11)
            t2.setFont(f2)
            sub_col = QColor("#E2E8F0") if bg_color == QColor(NAVY) else QColor(TEXT_MUTED)
            t2.setBrush(QBrush(sub_col))
            r2 = t2.boundingRect()
            t2.setPos(max((w - r2.width()) / 2.0, 6.0), 25.0)

    def paint(self, painter: QPainter, option, widget=None) -> None:
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(self.pen())
        painter.setBrush(self.brush())
        radius = self.rect().height() / 2.0 if self._is_terminal else 8.0
        painter.drawRoundedRect(self.rect(), radius, radius)

    def mousePressEvent(self, event) -> None:
        if self._on_click_cb is not None and not self._is_terminal:
            self._on_click_cb(self.activity)
        super().mousePressEvent(event)


class DfgGraphicsView(QGraphicsView):
    """Interactive simple Directly-Follows Graph canvas with Disco Animation support."""

    node_selected = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QBrush(QColor(BG_CANVAS)))
        self.setStyleSheet(f"QGraphicsView {{ border: none; background-color: {BG_CANVAS}; }}")
        self._zoom_pct: int = 100
        self._node_items: Dict[str, _DfgNodeItem] = {}
        self._edge_paths: Dict[Tuple[str, str], QPainterPath] = {}
        self._node_centers: Dict[str, QPointF] = {}
        self._anim_items: List[QGraphicsEllipseItem] = []

    def clear_animation_tokens(self) -> None:
        for item in self._anim_items:
            if item.scene() == self._scene:
                self._scene.removeItem(item)
        self._anim_items.clear()

    def update_animation_frame(self, segments: Sequence[Any], t_norm: float) -> int:
        self.clear_animation_tokens()
        if not segments:
            return 0
        active_count = 0
        max_dots = 45
        for seg in segments:
            if active_count >= max_dots:
                break
            t0 = seg.t0
            t1 = max(seg.t1, t0 + 0.015)
            if t0 <= t_norm <= t1:
                frac = max(0.0, min(1.0, (t_norm - t0) / max(t1 - t0, 1e-5)))
                path = self._edge_paths.get((seg.src, seg.dst))
                if path is not None:
                    pt = path.pointAtPercent(frac)
                else:
                    p_src = self._node_centers.get(seg.src)
                    p_dst = self._node_centers.get(seg.dst)
                    if p_src is None or p_dst is None:
                        continue
                    pt = QPointF(
                        p_src.x() + (p_dst.x() - p_src.x()) * frac,
                        p_src.y() + (p_dst.y() - p_src.y()) * frac,
                    )
                dot = QGraphicsEllipseItem(pt.x() - 6.0, pt.y() - 6.0, 12.0, 12.0)
                dot.setBrush(QBrush(QColor(YELLOW)))
                dot.setPen(QPen(QColor(NAVY), 2.0))
                dot.setZValue(30)
                self._scene.addItem(dot)
                self._anim_items.append(dot)
                active_count += 1
        return active_count

    def set_zoom_pct(self, pct: int) -> None:
        pct = max(25, min(200, int(pct)))
        self._zoom_pct = pct
        scale = pct / 100.0
        self.resetTransform()
        self.scale(scale, scale)

    def fit_to_view(self) -> int:
        sr = self._scene.sceneRect()
        if sr.isEmpty():
            return self._zoom_pct
        self.fitInView(sr.adjusted(-16, -16, 16, 16), Qt.KeepAspectRatio)
        pct = max(25, min(200, int(round(self.transform().m11() * 100.0))))
        self._zoom_pct = pct
        return pct

    def render_dfg(
        self,
        dfg: Optional[DfgResult],
        act_pct: int,
        path_pct: int,
        metric_mode: str = "freq_event",
        search_query: str = "",
        precision: int = 2,
        show_secondary: bool = False,
    ) -> Tuple[int, int]:
        self.clear_animation_tokens()
        self._scene.clear()
        self._node_items.clear()
        self._edge_paths.clear()
        self._node_centers.clear()

        if not dfg or not dfg.nodes:
            msg = self._scene.addSimpleText("Muat berkas XES untuk melihat peta proses (DFG).")
            msg.setBrush(QBrush(QColor(TEXT_MUTED)))
            return 0, 0

        total_nodes = len(dfg.nodes)
        keep_n = max(1, int(math.ceil(total_nodes * max(act_pct, 1) / 100.0)))
        vis_nodes = dfg.nodes[:keep_n]
        vis_set = {n["activity"] for n in vis_nodes}
        node_info = {n["activity"]: n for n in vis_nodes}

        cand_edges = [
            e for e in dfg.edges
            if e["source"] in vis_set and e["target"] in vis_set
        ]
        if path_pct <= 0:
            vis_edges = []
        else:
            keep_e = max(1, int(math.ceil(len(cand_edges) * path_pct / 100.0))) if cand_edges else 0
            vis_edges = cand_edges[:keep_e]
            connected = {e["source"] for e in vis_edges} | {e["target"] for e in vis_edges}
            for e in cand_edges:
                if e["source"] not in connected or e["target"] not in connected:
                    vis_edges.append(e)
                    connected.add(e["source"])
                    connected.add(e["target"])

        # Step 1: Weighted cycle-breaking DFS from top start activities (strongest edges stay forward)
        adj_weighted: Dict[str, List[Dict[str, Any]]] = {}
        for e in vis_edges:
            if e["source"] != e["target"]:
                adj_weighted.setdefault(e["source"], []).append(e)
        for src in adj_weighted:
            adj_weighted[src].sort(key=lambda e: (-int(e["frequency"]), e["target"]))

        start_seeds = sorted(
            [n["activity"] for n in vis_nodes if n["start_count"] > 0],
            key=lambda a: (-node_info[a]["start_count"], -node_info[a]["event_count"]),
        )
        if not start_seeds and vis_nodes:
            start_seeds = [vis_nodes[0]["activity"]]

        visited_dfs: set = set()
        on_stack: set = set()
        back_pairs: set = set()

        def _dfs_cycle(u: str) -> None:
            visited_dfs.add(u)
            on_stack.add(u)
            for e in adj_weighted.get(u, []):
                v = e["target"]
                if v in on_stack:
                    back_pairs.add((u, v))
                elif v not in visited_dfs:
                    _dfs_cycle(v)
            on_stack.remove(u)

        for s in start_seeds:
            if s not in visited_dfs:
                _dfs_cycle(s)
        for n in vis_nodes:
            act = n["activity"]
            if act not in visited_dfs:
                _dfs_cycle(act)

        dag = nx.DiGraph()
        for n in vis_nodes:
            dag.add_node(n["activity"])
        for e in vis_edges:
            u, v = e["source"], e["target"]
            if u != v and (u, v) not in back_pairs:
                dag.add_edge(u, v)

        # Step 2: Longest-path topological layering so clinical flow progresses cleanly downward
        levels: Dict[str, int] = {}
        for u in nx.topological_sort(dag):
            preds = list(dag.predecessors(u))
            levels[u] = min(16, max((levels[p] + 1 for p in preds), default=0))

        max_lvl = max(levels.values(), default=0)

        # Step 3: Insert dummy corridor slots on skip-edges spanning >= 2 layers so arrows
        # curve through empty gaps rather than cutting right across intermediate boxes.
        route_dag = nx.DiGraph()
        for n in vis_nodes:
            route_dag.add_node(n["activity"])
        skip_chains: Dict[Tuple[str, str], List[str]] = {}
        dummy_lvl: Dict[str, int] = {}
        dummy_idx = 0

        for u, v in list(dag.edges()):
            lu, lv = levels[u], levels[v]
            if lv - lu <= 1:
                route_dag.add_edge(u, v)
            else:
                chain: List[str] = []
                prev = u
                for sl in range(lu + 1, lv):
                    did = f"__DFG_D_{dummy_idx}"
                    dummy_idx += 1
                    route_dag.add_node(did)
                    route_dag.add_edge(prev, did)
                    dummy_lvl[did] = sl
                    chain.append(did)
                    prev = did
                route_dag.add_edge(prev, v)
                skip_chains[(u, v)] = chain

        layers: Dict[int, List[str]] = {L: [] for L in range(max_lvl + 1)}
        for act, L in levels.items():
            layers[L].append(act)
        for did, L in dummy_lvl.items():
            layers[L].append(did)
        for L in layers:
            layers[L].sort(
                key=lambda nid: (
                    1 if nid in dummy_lvl else 0,
                    -node_info[nid]["event_count"] if nid in node_info else 0,
                    nid,
                )
            )

        # Step 4: 8-pass Barycenter crossing reduction across all layers (including dummy lanes)
        for _ in range(8):
            for L in range(1, max_lvl + 1):
                prev_pos = {nid: idx for idx, nid in enumerate(layers[L - 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_fwd(nid: str) -> Tuple[float, int, str]:
                    preds = [p for p in route_dag.predecessors(nid) if p in prev_pos]
                    if not preds:
                        return (float(cur_pos.get(nid, 0)), 1 if nid in dummy_lvl else 0, nid)
                    return (sum(prev_pos[p] for p in preds) / len(preds), 1 if nid in dummy_lvl else 0, nid)

                layers[L].sort(key=_bary_fwd)

            for L in range(max_lvl - 1, -1, -1):
                next_pos = {nid: idx for idx, nid in enumerate(layers[L + 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_bwd(nid: str) -> Tuple[float, int, str]:
                    succs = [s for s in route_dag.successors(nid) if s in next_pos]
                    if not succs:
                        return (float(cur_pos.get(nid, 0)), 1 if nid in dummy_lvl else 0, nid)
                    return (sum(next_pos[s] for s in succs) / len(succs), 1 if nid in dummy_lvl else 0, nid)

                layers[L].sort(key=_bary_bwd)

        # Step 4: Smooth X-stream coordinate assignment (Farhan-style multi-branch waterfall)
        # Prevents single-node tiers from collapsing into a single vertical pillar at x=0.
        node_w, node_h = 188.0, 48.0
        dummy_w = 24.0
        col_gap, row_gap = 36.0, 86.0

        # Build edge weight lookup for barycenter coordinate pulling
        edge_freq_map: Dict[Tuple[str, str], int] = {
            (e["source"], e["target"]): max(int(e["frequency"]), 1)
            for e in vis_edges if e["source"] != e["target"]
        }

        visual_rows: List[List[str]] = [layers[L] for L in range(max_lvl + 1)]
        item_w = {nid: (node_w if nid in node_info else dummy_w) for L in range(max_lvl + 1) for nid in layers[L]}

        def _resolve_row_overlaps(row_ids: List[str], x_dict: Dict[str, float]) -> None:
            if len(row_ids) <= 1:
                return
            ordered = sorted(row_ids, key=lambda nid: (x_dict.get(nid, 0.0), nid))
            for k in range(1, len(ordered)):
                prev_id, cur_id = ordered[k - 1], ordered[k]
                min_dist = (item_w[prev_id] + item_w[cur_id]) / 2.0 + col_gap
                if x_dict[cur_id] < x_dict[prev_id] + min_dist:
                    x_dict[cur_id] = x_dict[prev_id] + min_dist
            # Re-balance slightly around average so right-pushes don't drift monotonically rightward
            avg_before = sum(x_dict[nid] for nid in row_ids) / len(row_ids)
            span_center = (x_dict[ordered[0]] + x_dict[ordered[-1]]) / 2.0
            shift = avg_before - span_center
            for nid in ordered:
                x_dict[nid] += shift
            # Final strict left-to-right guarantee after re-centering
            for k in range(1, len(ordered)):
                prev_id, cur_id = ordered[k - 1], ordered[k]
                min_dist = (item_w[prev_id] + item_w[cur_id]) / 2.0 + col_gap
                if x_dict[cur_id] < x_dict[prev_id] + min_dist:
                    x_dict[cur_id] = x_dict[prev_id] + min_dist

        coord_x: Dict[str, float] = {}
        # Initialize Layer 0 roots spread cleanly across X streams
        l0 = layers.get(0, [])
        slot0 = node_w + col_gap + 28.0
        for idx0, nid in enumerate(l0):
            coord_x[nid] = (idx0 - (len(l0) - 1) / 2.0) * slot0

        # Top-down stream propagation with sibling fan-out
        for L in range(1, max_lvl + 1):
            row_ids = layers[L]
            # Group children by primary parent to fan out branching cleanly (e.g. Admission IC & NC)
            sib_offsets: Dict[str, float] = {}
            by_parent: Dict[str, List[str]] = {}
            for nid in row_ids:
                preds = [p for p in route_dag.predecessors(nid) if p in coord_x]
                if preds:
                    best_p = max(preds, key=lambda p: edge_freq_map.get((p, nid), 1))
                    by_parent.setdefault(best_p, []).append(nid)
            for parent_id, children in by_parent.items():
                if len(children) > 1:
                    children.sort(key=lambda c: (-edge_freq_map.get((parent_id, c), 1), c))
                    step_s = node_w * 0.85 + col_gap
                    for ci, cid in enumerate(children):
                        sib_offsets[cid] = (ci - (len(children) - 1) / 2.0) * step_s

            for idx_r, nid in enumerate(row_ids):
                preds = [p for p in route_dag.predecessors(nid) if p in coord_x]
                if preds:
                    ws = [float(edge_freq_map.get((p, nid), 1)) for p in preds]
                    wsum = max(sum(ws), 1.0)
                    wx = sum(coord_x[p] * w for p, w in zip(preds, ws)) / wsum
                    coord_x[nid] = wx + sib_offsets.get(nid, 0.0)
                else:
                    coord_x[nid] = (idx_r - (len(row_ids) - 1) / 2.0) * (node_w + col_gap)
            _resolve_row_overlaps(row_ids, coord_x)

        # Iterative X relaxation (pull connected chains vertically along independent X streams)
        for _ in range(6):
            for L in range(max_lvl - 1, -1, -1):
                for nid in layers[L]:
                    succs = [s for s in route_dag.successors(nid) if s in coord_x]
                    preds = [p for p in route_dag.predecessors(nid) if p in coord_x]
                    if succs:
                        ws = [float(edge_freq_map.get((nid, s), 1)) for s in succs]
                        sx = sum(coord_x[s] * w for s, w in zip(succs, ws)) / max(sum(ws), 1.0)
                        coord_x[nid] = (0.45 * coord_x[nid] + 0.55 * sx) if not preds else (0.35 * coord_x[nid] + 0.35 * sx + 0.30 * (sum(coord_x[p] for p in preds) / len(preds)))
                _resolve_row_overlaps(layers[L], coord_x)

            for L in range(1, max_lvl + 1):
                for nid in layers[L]:
                    preds = [p for p in route_dag.predecessors(nid) if p in coord_x]
                    succs = [s for s in route_dag.successors(nid) if s in coord_x]
                    if preds:
                        ws = [float(edge_freq_map.get((p, nid), 1)) for p in preds]
                        px = sum(coord_x[p] * w for p, w in zip(preds, ws)) / max(sum(ws), 1.0)
                        coord_x[nid] = (0.45 * coord_x[nid] + 0.55 * px) if not succs else (0.35 * coord_x[nid] + 0.40 * px + 0.25 * (sum(coord_x[s] for s in succs) / len(succs)))
                _resolve_row_overlaps(layers[L], coord_x)

        # Re-center the whole X span neatly around 0.0
        if coord_x:
            all_left = min(coord_x[k] - item_w[k] / 2.0 for k in coord_x)
            all_right = max(coord_x[k] + item_w[k] / 2.0 for k in coord_x)
            shift_center = -(all_left + all_right) / 2.0
            for k in coord_x:
                coord_x[k] += shift_center

        # Position activity boxes first so Mulai Log / Selesai Log align with weighted stream centers
        positions: Dict[str, QRectF] = {}
        dummy_centers: Dict[str, QPointF] = {}
        y_cursor = 112.0
        for row_items in visual_rows:
            if not row_items:
                continue
            for item_id in row_items:
                cx_i = coord_x.get(item_id, 0.0)
                if item_id in node_info:
                    act = item_id
                    ny = y_cursor
                    nx_left = cx_i - node_w / 2.0
                    positions[act] = QRectF(nx_left, ny, node_w, node_h)

                    info = node_info[act]
                    ratio = info["event_count"] / max(dfg.max_node_freq, 1)
                    is_match = bool(search_query.strip()) and (search_query.strip().lower() in act.lower())

                    if is_match:
                        bg, bd, tc = QColor(BLUE_LINK), QColor(NAVY), QColor("#FFFFFF")
                    elif ratio >= 0.65:
                        bg, bd, tc = QColor(NAVY), QColor(NAVY), QColor("#FFFFFF")
                    elif ratio >= 0.25:
                        bg, bd, tc = QColor(BLUE_BG), QColor(BLUE_BORDER), QColor(TEXT_PRIMARY)
                    else:
                        bg, bd, tc = QColor(BG_CARD), QColor("#CBD5E1"), QColor(TEXT_PRIMARY)

                    disp_act = act if len(act) <= 23 else f"{act[:21]}…"
                    if metric_mode == "freq_case":
                        sub_lbl = f"{fmt_int(info['case_count'])} case ({fmt_num(info['case_pct'], 1)}%)"
                    else:
                        sub_lbl = f"{fmt_int(info['event_count'])} ev ({fmt_int(info['case_count'])} case)"
                    if show_secondary and metric_mode in ("perf_mean", "perf_median"):
                        sub_lbl = f"{fmt_int(info['event_count'])} ev | S:{fmt_int(info['start_count'])} E:{fmt_int(info['end_count'])}"
                    item = _DfgNodeItem(
                        act, nx_left, ny, node_w, node_h, bg, bd, tc, disp_act, sub_lbl,
                        on_click_cb=lambda a: self.node_selected.emit(a),
                    )
                    item.setToolTip(
                        f"{act}\nEvent: {fmt_int(info['event_count'])}\nCase unik: {fmt_int(info['case_count'])}\n"
                        f"Mulai di sini: {fmt_int(info['start_count'])} | Akhir di sini: {fmt_int(info['end_count'])}"
                    )
                    self._scene.addItem(item)
                    self._node_items[act] = item
                    self._node_centers[act] = positions[act].center()
                else:
                    dummy_centers[item_id] = QPointF(cx_i, y_cursor + node_h / 2.0)
            y_cursor += node_h + row_gap

        max_start_edges = 6 if len(vis_nodes) <= 20 else 3
        max_end_edges = 8 if len(vis_nodes) <= 20 else 3
        start_acts = [
            a for a in sorted(vis_set, key=lambda a: -node_info[a]["start_count"])[:max_start_edges]
            if node_info[a]["start_count"] > 0 and a in positions
        ]
        end_acts = [
            a for a in sorted(vis_set, key=lambda a: -node_info[a]["end_count"])[:max_end_edges]
            if node_info[a]["end_count"] > 0 and a in positions
        ]

        if start_acts:
            sw = [float(node_info[a]["start_count"]) for a in start_acts]
            start_cx = sum(positions[a].center().x() * w for a, w in zip(start_acts, sw)) / max(sum(sw), 1.0)
        else:
            start_cx = 0.0
        if end_acts:
            ew = [float(node_info[a]["end_count"]) for a in end_acts]
            end_cx = sum(positions[a].center().x() * w for a, w in zip(end_acts, ew)) / max(sum(ew), 1.0)
        else:
            end_cx = 0.0

        start_rect = QRectF(start_cx - 68.0, 20.0, 136.0, 34.0)
        self._scene.addItem(
            _DfgNodeItem(
                "__START__", start_rect.x(), start_rect.y(), start_rect.width(), start_rect.height(),
                QColor(GREEN_BG), QColor(GREEN_BORDER), QColor(GREEN), "Mulai Log", "", is_terminal=True,
            )
        )

        end_rect = QRectF(end_cx - 68.0, y_cursor + 24.0, 136.0, 34.0)
        self._scene.addItem(
            _DfgNodeItem(
                "__END__", end_rect.x(), end_rect.y(), end_rect.width(), end_rect.height(),
                QColor(BG_SURFACE_MUTED), QColor("#94A3B8"), QColor(TEXT_PRIMARY), "Selesai Log", "", is_terminal=True,
            )
        )

        # Keep collision rects of all boxes & terminal pills so edge labels never cover boxes or overlap
        avoid_rects: List[QRectF] = [start_rect.adjusted(-4, -4, 4, 4), end_rect.adjusted(-4, -4, 4, 4)]
        avoid_rects.extend(r.adjusted(-4, -4, 4, 4) for r in positions.values())
        placed_labels: List[QRectF] = []

        min_box_x = min((r.left() for r in positions.values()), default=-120.0)
        max_box_x = max((r.right() for r in positions.values()), default=120.0)
        mid_graph_x = (min_box_x + max_box_x) / 2.0
        outer_lane_left = 0
        outer_lane_right = 0

        start_acts.sort(key=lambda a: positions[a].center().x())
        for si, act in enumerate(start_acts):
            cnt = node_info[act]["start_count"]
            lvl_a = levels.get(act, 0)
            if lvl_a <= 2:
                spread = (si - (len(start_acts) - 1) / 2.0) * 18.0
                p1 = QPointF(start_rect.center().x() + spread, start_rect.bottom())
                p2 = QPointF(positions[act].center().x(), positions[act].top())
                bow = 55.0 if lvl_a == 2 else 0.0
                c1 = QPointF(p1.x() + bow, p1.y() + (p2.y() - p1.y()) * 0.42)
                c2 = QPointF(p2.x() + bow, p2.y() - (p2.y() - p1.y()) * 0.42)
                self._draw_bezier_edge(
                    p1, c1, c2, p2, fmt_int(cnt), QColor(GREEN), 1.4, dashed=True,
                    tooltip=f"Mulai di {act}: {fmt_int(cnt)} case",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )
            else:
                # Sweep around the outer open side so deep start jumps never cut through intermediate tiers
                use_right = positions[act].center().x() >= start_rect.center().x()
                if use_right:
                    rail_x = max(positions[act].right(), start_rect.right()) + 72.0 + outer_lane_right * 28.0
                    outer_lane_right += 1
                    p1 = QPointF(start_rect.right(), start_rect.center().y())
                    p2 = QPointF(positions[act].right(), positions[act].center().y())
                else:
                    rail_x = min(positions[act].left(), start_rect.left()) - 72.0 - outer_lane_left * 28.0
                    outer_lane_left += 1
                    p1 = QPointF(start_rect.left(), start_rect.center().y())
                    p2 = QPointF(positions[act].left(), positions[act].center().y())
                self._draw_outer_loop_edge(
                    p1, rail_x, p2, fmt_int(cnt), QColor(GREEN), 1.4, dashed=True,
                    tooltip=f"Mulai di {act}: {fmt_int(cnt)} case",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )

        end_acts.sort(key=lambda a: positions[a].center().x())
        for ei, act in enumerate(end_acts):
            cnt = node_info[act]["end_count"]
            lvl_a = levels.get(act, 0)
            if lvl_a >= max(max_lvl - 2, 0):
                spread = (ei - (len(end_acts) - 1) / 2.0) * 14.0
                p1 = QPointF(positions[act].center().x(), positions[act].bottom())
                p2 = QPointF(end_rect.center().x() + spread, end_rect.top())
                c1 = QPointF(p1.x(), p1.y() + (p2.y() - p1.y()) * 0.45)
                c2 = QPointF(p2.x(), p2.y() - (p2.y() - p1.y()) * 0.45)
                self._draw_bezier_edge(
                    p1, c1, c2, p2, fmt_int(cnt), QColor(TEXT_MUTED), 1.35, dashed=True,
                    tooltip=f"Selesai di {act}: {fmt_int(cnt)} case",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )
            else:
                use_left = positions[act].center().x() <= mid_graph_x
                if use_left:
                    rail_x = min_box_x - 42.0 - outer_lane_left * 28.0
                    outer_lane_left += 1
                    p1 = QPointF(positions[act].left(), positions[act].center().y())
                    p2 = QPointF(end_rect.left(), end_rect.center().y())
                else:
                    rail_x = max_box_x + 42.0 + outer_lane_right * 28.0
                    outer_lane_right += 1
                    p1 = QPointF(positions[act].right(), positions[act].center().y())
                    p2 = QPointF(end_rect.right(), end_rect.center().y())
                self._draw_outer_loop_edge(
                    p1, rail_x, p2, fmt_int(cnt), QColor(TEXT_MUTED), 1.35, dashed=True,
                    tooltip=f"Selesai di {act}: {fmt_int(cnt)} case",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )

        # Pair detection: bidirectional neighbors (<= 2 layers apart) render as crisp opposing bowed twin curves!
        vis_pair_set = {(e["source"], e["target"]) for e in vis_edges}
        out_ports: Dict[str, List[Tuple[float, int]]] = {}
        in_ports: Dict[str, List[Tuple[float, int]]] = {}

        forward_indices: List[int] = []
        twin_loop_indices: List[int] = []
        left_loop_indices: List[Tuple[float, int]] = []
        right_loop_indices: List[Tuple[float, int]] = []
        same_row_loops: List[int] = []
        self_loops: List[int] = []

        for e_idx, e in enumerate(vis_edges):
            src, dst = e["source"], e["target"]
            if src not in positions or dst not in positions:
                continue
            if src == dst:
                self_loops.append(e_idx)
                continue
            r_src, r_dst = positions[src], positions[dst]
            is_fwd = dag.has_edge(src, dst) and (r_dst.top() > r_src.bottom() - 4.0)
            has_twin = (dst, src) in vis_pair_set
            lvl_diff = abs(levels.get(src, 0) - levels.get(dst, 0))
            if is_fwd:
                forward_indices.append(e_idx)
                chain = skip_chains.get((src, dst), [])
                first_x = dummy_centers[chain[0]].x() if chain and chain[0] in dummy_centers else r_dst.center().x()
                last_x = dummy_centers[chain[-1]].x() if chain and chain[-1] in dummy_centers else r_src.center().x()
                out_ports.setdefault(src, []).append((first_x, e_idx))
                in_ports.setdefault(dst, []).append((last_x, e_idx))
            elif has_twin and lvl_diff <= 2:
                twin_loop_indices.append(e_idx)
            elif abs(r_src.center().y() - r_dst.center().y()) < 8.0:
                same_row_loops.append(e_idx)
            elif lvl_diff <= 2 and abs(r_src.center().x() - r_dst.center().x()) <= node_w * 2.2:
                twin_loop_indices.append(e_idx)
            else:
                span_y = abs(r_src.center().y() - r_dst.center().y())
                avg_x = (r_src.center().x() + r_dst.center().x()) / 2.0
                if avg_x <= mid_graph_x:
                    left_loop_indices.append((span_y, e_idx))
                else:
                    right_loop_indices.append((span_y, e_idx))

        out_offset_x: Dict[int, float] = {}
        in_offset_x: Dict[int, float] = {}
        for act, pairs in out_ports.items():
            if len(pairs) > 1:
                pairs.sort(key=lambda t: t[0])
                span = min(node_w * 0.66, (len(pairs) - 1) * 18.0)
                for k, (_, idx_e) in enumerate(pairs):
                    out_offset_x[idx_e] = ((k / (len(pairs) - 1)) - 0.5) * span
        for act, pairs in in_ports.items():
            if len(pairs) > 1:
                pairs.sort(key=lambda t: t[0])
                span = min(node_w * 0.66, (len(pairs) - 1) * 18.0)
                for k, (_, idx_e) in enumerate(pairs):
                    in_offset_x[idx_e] = ((k / (len(pairs) - 1)) - 0.5) * span

        def _edge_style(e: Dict[str, Any]) -> Tuple[str, QColor, float]:
            if metric_mode in ("perf", "perf_mean"):
                hrs = float(e["mean_duration_hours"])
                ratio = hrs / max(dfg.max_edge_hours, 1e-6)
                lbl = format_wait_duration(hrs * 3600.0)
                if show_secondary:
                    lbl = f"{lbl} ({fmt_int(int(e['frequency']))})"
                col = QColor(RED if ratio >= 0.65 else ("#B45309" if ratio >= 0.30 else NAVY))
            elif metric_mode == "perf_median":
                hrs = float(e["median_duration_hours"])
                ratio = hrs / max(dfg.max_edge_hours, 1e-6)
                lbl = f"med {format_wait_duration(hrs * 3600.0)}"
                if show_secondary:
                    lbl = f"{lbl} ({fmt_int(int(e['frequency']))})"
                col = QColor(RED if ratio >= 0.65 else ("#B45309" if ratio >= 0.30 else NAVY))
            elif metric_mode == "freq_case":
                c_freq = int(e["case_count"])
                ratio = c_freq / max(dfg.max_edge_freq, 1)
                lbl = f"{fmt_int(c_freq)} c"
                if show_secondary:
                    lbl = f"{lbl} ({format_wait_duration(float(e['mean_duration_hours']) * 3600.0)})"
                col = QColor(NAVY if ratio >= 0.50 else ("#334155" if ratio >= 0.15 else "#64748B"))
            else:
                freq = int(e["frequency"])
                ratio = freq / max(dfg.max_edge_freq, 1)
                lbl = fmt_int(freq)
                if show_secondary:
                    lbl = f"{lbl} ({format_wait_duration(float(e['mean_duration_hours']) * 3600.0)})"
                col = QColor(NAVY if ratio >= 0.50 else ("#334155" if ratio >= 0.15 else "#64748B"))
            return lbl, col, 1.4 + min(ratio, 1.0) * 3.8

        # Draw forward edges (oppositely bowed gently when paired with a reverse edge like Leucocytes <-> CRP)
        for e_idx in forward_indices:
            e = vis_edges[e_idx]
            src, dst = e["source"], e["target"]
            r_src, r_dst = positions[src], positions[dst]
            lbl, edge_col, width = _edge_style(e)
            has_twin = (dst, src) in vis_pair_set and abs(levels.get(src, 0) - levels.get(dst, 0)) <= 2
            p1 = QPointF(r_src.center().x() + out_offset_x.get(e_idx, 0.0), r_src.bottom())
            p2 = QPointF(r_dst.center().x() + in_offset_x.get(e_idx, 0.0), r_dst.top())
            chain = skip_chains.get((src, dst), [])
            wps = [dummy_centers[d] for d in chain if d in dummy_centers]
            if has_twin and not wps:
                # Bend forward leg cleanly to the left (-30px) so the return leg takes the right (+30px)
                dx_f, dy_f = p2.x() - p1.x(), p2.y() - p1.y()
                dist_f = max(math.hypot(dx_f, dy_f), 1.0)
                nx_n, ny_n = -dy_f / dist_f, dx_f / dist_f
                bend = 28.0
                c1 = QPointF(p1.x() + dx_f * 0.30 + nx_n * bend, p1.y() + dy_f * 0.30 + ny_n * bend)
                c2 = QPointF(p1.x() + dx_f * 0.70 + nx_n * bend, p1.y() + dy_f * 0.70 + ny_n * bend)
                path_drawn = self._draw_bezier_edge(
                    p1, c1, c2, p2, lbl, edge_col, width,
                    tooltip=f"{src} -> {dst}\n{lbl}",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )
            else:
                path_drawn = self._draw_routed_bezier_edge(
                    p1, wps, p2, lbl, edge_col, width,
                    tooltip=f"{src} -> {dst}\n{lbl}",
                    avoid_rects=avoid_rects, placed_labels=placed_labels,
                )
            self._edge_paths[(src, dst)] = path_drawn

        # Twin / short upward return edges (clean opposite bow beside the forward curve, e.g. CRP -> Leucocytes)
        for t_idx, e_idx in enumerate(twin_loop_indices):
            e = vis_edges[e_idx]
            src, dst = e["source"], e["target"]
            r_src, r_dst = positions[src], positions[dst]
            lbl, edge_col, width = _edge_style(e)
            has_fwd_twin = (dst, src) in vis_pair_set
            if has_fwd_twin:
                p1 = QPointF(r_src.center().x() + 14.0, r_src.top())
                p2 = QPointF(r_dst.center().x() + 14.0, r_dst.bottom())
                dx_t, dy_t = p2.x() - p1.x(), p2.y() - p1.y()
                dist_t = max(math.hypot(dx_t, dy_t), 1.0)
                nx_t, ny_t = -dy_t / dist_t, dx_t / dist_t
                bend = 34.0
                c1 = QPointF(p1.x() + dx_t * 0.30 + nx_t * bend, p1.y() + dy_t * 0.30 + ny_t * bend)
                c2 = QPointF(p1.x() + dx_t * 0.70 + nx_t * bend, p1.y() + dy_t * 0.70 + ny_t * bend)
            else:
                on_right = r_src.center().x() >= mid_graph_x
                p1 = QPointF(r_src.right() if on_right else r_src.left(), r_src.center().y())
                p2 = QPointF(r_dst.right() if on_right else r_dst.left(), r_dst.center().y())
                bulge = (58.0 + (t_idx % 3) * 18.0) * (1.0 if on_right else -1.0)
                c1 = QPointF(p1.x() + bulge, p1.y())
                c2 = QPointF(p2.x() + bulge, p2.y())
            path_drawn = self._draw_bezier_edge(
                p1, c1, c2, p2, lbl, edge_col, width,
                tooltip=f"{src} -> {dst} (loop)\n{lbl}",
                avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
            self._edge_paths[(src, dst)] = path_drawn

        # Same-row sideways edges: compact upward bow in the row gap
        for idx_s, e_idx in enumerate(same_row_loops):
            e = vis_edges[e_idx]
            src, dst = e["source"], e["target"]
            r_src, r_dst = positions[src], positions[dst]
            lbl, edge_col, width = _edge_style(e)
            bow_h = 32.0 + (idx_s % 3) * 14.0
            p1 = QPointF(r_src.center().x(), r_src.top())
            p2 = QPointF(r_dst.center().x(), r_dst.top())
            c1 = QPointF(p1.x(), p1.y() - bow_h)
            c2 = QPointF(p2.x(), p2.y() - bow_h)
            path_drawn = self._draw_bezier_edge(
                p1, c1, c2, p2, lbl, edge_col, width,
                tooltip=f"{src} -> {dst} (antar kolom)\n{lbl}",
                avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
            self._edge_paths[(src, dst)] = path_drawn

        # Self-loops tightly hugging right border of the activity box
        for e_idx in self_loops:
            e = vis_edges[e_idx]
            src = e["source"]
            r_src = positions[src]
            lbl, edge_col, width = _edge_style(e)
            p1 = QPointF(r_src.right(), r_src.center().y() - 10.0)
            p2 = QPointF(r_src.right(), r_src.center().y() + 10.0)
            c1 = QPointF(r_src.right() + 44.0, r_src.center().y() - 26.0)
            c2 = QPointF(r_src.right() + 44.0, r_src.center().y() + 26.0)
            path_drawn = self._draw_bezier_edge(
                p1, c1, c2, p2, lbl, edge_col, width,
                tooltip=f"{src} -> {src}\n{lbl}",
                avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
            self._edge_paths[(src, src)] = path_drawn

        # Multi-layer back-edges routed neatly in outer left / right parallel channels (short loops inner, long outer)
        left_loop_indices.sort(key=lambda t: (t[0], t[1]))
        right_loop_indices.sort(key=lambda t: (t[0], t[1]))

        for lane_i, (_, e_idx) in enumerate(left_loop_indices):
            e = vis_edges[e_idx]
            src, dst = e["source"], e["target"]
            r_src, r_dst = positions[src], positions[dst]
            lbl, edge_col, width = _edge_style(e)
            rail_x = min_box_x - 48.0 - (lane_i + outer_lane_left) * 32.0
            exit_dy = ((lane_i % 3) - 1) * 8.0
            p1 = QPointF(r_src.left(), r_src.center().y() + exit_dy)
            p2 = QPointF(r_dst.left(), r_dst.center().y() - exit_dy)
            path_drawn = self._draw_outer_loop_edge(
                p1, rail_x, p2, lbl, edge_col, width,
                tooltip=f"{src} -> {dst} (loop)\n{lbl}",
                avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
            self._edge_paths[(src, dst)] = path_drawn

        for lane_i, (_, e_idx) in enumerate(right_loop_indices):
            e = vis_edges[e_idx]
            src, dst = e["source"], e["target"]
            r_src, r_dst = positions[src], positions[dst]
            lbl, edge_col, width = _edge_style(e)
            rail_x = max_box_x + 48.0 + (lane_i + outer_lane_right) * 32.0
            exit_dy = ((lane_i % 3) - 1) * 8.0
            p1 = QPointF(r_src.right(), r_src.center().y() + exit_dy)
            p2 = QPointF(r_dst.right(), r_dst.center().y() - exit_dy)
            path_drawn = self._draw_outer_loop_edge(
                p1, rail_x, p2, lbl, edge_col, width,
                tooltip=f"{src} -> {dst} (loop)\n{lbl}",
                avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
            self._edge_paths[(src, dst)] = path_drawn

        bounds = self._scene.itemsBoundingRect().adjusted(-60, -28, 60, 36)
        self._scene.setSceneRect(bounds)
        self.centerOn(bounds.center().x(), bounds.top() + min(bounds.height() * 0.45, 340.0))
        return len(vis_nodes), len(vis_edges)

    def _draw_arrow_edge(
        self,
        p1: QPointF,
        p2: QPointF,
        label: str,
        color: QColor,
        width: float,
        dashed: bool = False,
        label_t: float = 0.5,
    ) -> None:
        c1 = QPointF(p1.x(), p1.y() + (p2.y() - p1.y()) * 0.45)
        c2 = QPointF(p2.x(), p1.y() + (p2.y() - p1.y()) * 0.55)
        self._draw_bezier_edge(p1, c1, c2, p2, label, color, width, dashed=dashed, label_t=label_t)

    def _draw_routed_bezier_edge(
        self,
        p1: QPointF,
        waypoints: List[QPointF],
        p2: QPointF,
        label: str,
        color: QColor,
        width: float,
        tooltip: str = "",
        avoid_rects: Optional[List[QRectF]] = None,
        placed_labels: Optional[List[QRectF]] = None,
    ) -> QPainterPath:
        if not waypoints:
            dy = max(p2.y() - p1.y(), 32.0)
            c1 = QPointF(p1.x(), p1.y() + dy * 0.46)
            c2 = QPointF(p2.x(), p2.y() - dy * 0.46)
            return self._draw_bezier_edge(
                p1, c1, c2, p2, label, color, width,
                tooltip=tooltip, avoid_rects=avoid_rects, placed_labels=placed_labels,
            )
        pts = [p1] + waypoints + [p2]
        path = QPainterPath(pts[0])
        tangent_pt = pts[-2]
        for i in range(len(pts) - 1):
            pa, pb = pts[i], pts[i + 1]
            dy = pb.y() - pa.y()
            c1 = QPointF(pa.x(), pa.y() + dy * 0.48)
            c2 = QPointF(pb.x(), pb.y() - dy * 0.48)
            path.cubicTo(c1, c2, pb)
            tangent_pt = c2 if math.hypot(pb.x() - c2.x(), pb.y() - c2.y()) > 2.0 else pa
        return self._finalize_drawn_edge(
            path, p2, tangent_pt, label, color, width, dashed=False,
            tooltip=tooltip, avoid_rects=avoid_rects, placed_labels=placed_labels,
        )

    def _draw_outer_loop_edge(
        self,
        p1: QPointF,
        rail_x: float,
        p2: QPointF,
        label: str,
        color: QColor,
        width: float,
        dashed: bool = False,
        tooltip: str = "",
        avoid_rects: Optional[List[QRectF]] = None,
        placed_labels: Optional[List[QRectF]] = None,
    ) -> QPainterPath:
        path = QPainterPath(p1)
        corner1 = QPointF(rail_x, p1.y())
        corner2 = QPointF(rail_x, p2.y())
        path.cubicTo(QPointF((p1.x() + rail_x) * 0.5, p1.y()), corner1, QPointF(rail_x, (p1.y() + p2.y()) * 0.5 if abs(p2.y() - p1.y()) < 60 else (p1.y() + (p2.y() - p1.y()) * 0.2)))
        mid_entry_y = (p1.y() + p2.y()) * 0.5 if abs(p2.y() - p1.y()) < 60 else (p2.y() - (p2.y() - p1.y()) * 0.2)
        path.lineTo(QPointF(rail_x, mid_entry_y))
        c_end1 = corner2
        c_end2 = QPointF((p2.x() + rail_x) * 0.5, p2.y())
        path.cubicTo(c_end1, c_end2, p2)
        return self._finalize_drawn_edge(
            path, p2, c_end2, label, color, width, dashed=dashed,
            tooltip=tooltip, avoid_rects=avoid_rects, placed_labels=placed_labels,
        )

    def _draw_bezier_edge(
        self,
        p1: QPointF,
        c1: QPointF,
        c2: QPointF,
        p2: QPointF,
        label: str,
        color: QColor,
        width: float,
        dashed: bool = False,
        label_t: float = 0.5,
        tooltip: str = "",
        avoid_rects: Optional[List[QRectF]] = None,
        placed_labels: Optional[List[QRectF]] = None,
    ) -> QPainterPath:
        path = QPainterPath(p1)
        path.cubicTo(c1, c2, p2)
        tangent_pt = c2 if math.hypot(p2.x() - c2.x(), p2.y() - c2.y()) > 1e-4 else p1
        return self._finalize_drawn_edge(
            path, p2, tangent_pt, label, color, width, dashed=dashed,
            tooltip=tooltip, avoid_rects=avoid_rects, placed_labels=placed_labels,
        )

    def _finalize_drawn_edge(
        self,
        path: QPainterPath,
        p2: QPointF,
        tangent_pt: QPointF,
        label: str,
        color: QColor,
        width: float,
        dashed: bool = False,
        tooltip: str = "",
        avoid_rects: Optional[List[QRectF]] = None,
        placed_labels: Optional[List[QRectF]] = None,
    ) -> QPainterPath:
        pen = QPen(color, width, Qt.DashLine if dashed else Qt.SolidLine, Qt.RoundCap)
        edge_item = QGraphicsPathItem(path)
        edge_item.setPen(pen)
        edge_item.setZValue(2)
        if tooltip:
            edge_item.setToolTip(tooltip)
        self._scene.addItem(edge_item)

        dx, dy = p2.x() - tangent_pt.x(), p2.y() - tangent_pt.y()
        if abs(dx) < 1e-4 and abs(dy) < 1e-4:
            dx, dy = 0.0, 1.0
        angle = math.atan2(dy, dx)
        arrow_len = 9.0
        a1 = QPointF(p2.x() - arrow_len * math.cos(angle - math.pi / 6.0), p2.y() - arrow_len * math.sin(angle - math.pi / 6.0))
        a2 = QPointF(p2.x() - arrow_len * math.cos(angle + math.pi / 6.0), p2.y() - arrow_len * math.sin(angle + math.pi / 6.0))
        head_item = self._scene.addPolygon(QPolygonF([p2, a1, a2]), QPen(color, 1), QBrush(color))
        head_item.setZValue(3)

        if label:
            txt = QGraphicsSimpleTextItem(label)
            f = QFont()
            f.setPixelSize(11)
            f.setBold(True)
            txt.setFont(f)
            txt.setBrush(QBrush(color))
            tb = txt.boundingRect()
            pill_w, pill_h = tb.width() + 10.0, tb.height() + 4.0

            def _pick_label_rect() -> QRectF:
                candidates: List[Tuple[float, float]] = []
                for t_cand in (0.50, 0.38, 0.62, 0.28, 0.72, 0.44, 0.56):
                    pt_c = path.pointAtPercent(t_cand)
                    candidates.append((pt_c.x(), pt_c.y()))
                    candidates.append((pt_c.x() + 14.0, pt_c.y()))
                    candidates.append((pt_c.x() - 14.0, pt_c.y()))
                best_rect = QRectF(candidates[0][0] - pill_w / 2.0, candidates[0][1] - pill_h / 2.0, pill_w, pill_h)
                best_score = float("inf")
                for cx_c, cy_c in candidates:
                    r_cand = QRectF(cx_c - pill_w / 2.0, cy_c - pill_h / 2.0, pill_w, pill_h)
                    score = 0.0
                    if avoid_rects:
                        for ar in avoid_rects:
                            inter = r_cand.intersected(ar)
                            if not inter.isEmpty():
                                score += 1000.0 + inter.width() * inter.height()
                    if placed_labels:
                        for lr in placed_labels:
                            inter = r_cand.intersected(lr)
                            if not inter.isEmpty():
                                score += 200.0 + inter.width() * inter.height()
                    if score < best_score:
                        best_score = score
                        best_rect = r_cand
                        if score == 0.0:
                            break
                return best_rect

            pill_rect = _pick_label_rect()
            if placed_labels is not None:
                placed_labels.append(pill_rect.adjusted(-2, -2, 2, 2))

            pill_path = QPainterPath()
            pill_path.addRoundedRect(pill_rect, 5.0, 5.0)
            pill = QGraphicsPathItem(pill_path)
            pill.setBrush(QBrush(QColor(BG_CARD)))
            pill.setPen(QPen(QColor(BORDER), 1.0))
            pill.setZValue(4)
            self._scene.addItem(pill)
            txt.setPos(pill_rect.x() + 5.0, pill_rect.y() + 2.0)
            txt.setZValue(5)
            self._scene.addItem(txt)
        return path


class CaseTimelineStripWidget(QWidget):
    """Horizontal normalized timeline strip for Case Detail (Disco Screenshot 3 light mode)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setFixedHeight(78)
        self._rel_positions: List[float] = []
        self._highlights: set = set()
        self._start_txt: str = ""
        self._end_txt: str = ""

    def set_events(self, events_df: pd.DataFrame, highlights: set) -> None:
        self._highlights = set(highlights)
        self._rel_positions = []
        self._start_txt = ""
        self._end_txt = ""
        if events_df is not None and not events_df.empty and "time:timestamp" in events_df.columns:
            ts = pd.to_datetime(events_df["time:timestamp"], utc=True, errors="coerce")
            t0, t1 = ts.min(), ts.max()
            if pd.notna(t0) and pd.notna(t1):
                span = max((t1 - t0).total_seconds(), 1.0)
                rels = ((ts - t0).dt.total_seconds().fillna(0.0) / span).to_numpy()
                self._rel_positions = [float(max(0.0, min(1.0, r))) for r in rels]
                self._start_txt = t0.strftime("%d %b %Y %H:%M")
                self._end_txt = t1.strftime("%d %b %Y %H:%M")
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        painter.setPen(QPen(QColor(BORDER), 1))
        painter.setBrush(QColor(BG_CARD))
        painter.drawRoundedRect(0, 0, w - 1, h - 1, 8, 8)

        if not self._rel_positions:
            painter.setPen(QColor(TEXT_MUTED))
            painter.drawText(self.rect(), Qt.AlignCenter, "Pilih case untuk melihat garis waktu event.")
            return

        pad_l, pad_r, pad_t, pad_b = 14, 14, 14, 24
        plot_w = max(w - pad_l - pad_r, 20)
        plot_h = max(h - pad_t - pad_b, 16)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor("#EFF6FF"))
        painter.drawRoundedRect(pad_l, pad_t + plot_h - 10, plot_w, 8, 3, 3)

        for idx, pos in enumerate(self._rel_positions):
            x = int(pad_l + pos * plot_w)
            is_hl = idx in self._highlights
            bar_h = plot_h if is_hl else int(plot_h * 0.72)
            y = pad_t + plot_h - bar_h
            painter.setPen(QPen(QColor("#D97706" if is_hl else NAVY), 2.5 if is_hl else 1.8))
            painter.drawLine(x, y, x, pad_t + plot_h)

        f = QFont(painter.font())
        f.setPixelSize(11)
        painter.setFont(f)
        painter.setPen(QColor(TEXT_MUTED))
        painter.drawText(pad_l, h - 7, self._start_txt)
        painter.drawText(QRect(pad_l, h - 20, plot_w, 16), Qt.AlignRight | Qt.AlignVCenter, self._end_txt)


# ======================================================================
# DIALOGS (INFO, ABOUT, ACTIVITIES, FAST/SLOW, EXPORT)
# ======================================================================
class AboutDialog(QDialog):
    """About dialog showing environment versions (Tahap 1 & Tahap 2)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Tentang Process Mining Analyzer")
        self.setFixedSize(500, 390)
        self.setStyleSheet(f"background-color: {BG_CARD}; color: {TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Process Mining Desktop Analyzer")
        title.setStyleSheet(f"font-size: 18px; font-weight: 700; color: {TEXT_PRIMARY};")
        layout.addWidget(title)

        desc = QLabel(
            "Aplikasi Desktop Process Mining General-Purpose berbasis Python & PM4Py "
            "untuk eksplorasi event log XES, analisis Bab 11 FBPM (BPIC17), serta "
            "Process Discovery (Alpha Miner, Inductive Miner, & Heuristics Miner), pemeriksaan soundness, "
            "dan evaluasi kualitas model (Exercise 11.10 / Sepsis Cases)."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; line-height: 1.4;")
        layout.addWidget(desc)

        env = get_environment_info()
        env_box = QFrame()
        env_box.setStyleSheet(f"background-color: {BG_SURFACE_MUTED}; border: 1px solid {BORDER}; border-radius: 8px; padding: 12px;")
        eb_layout = QVBoxLayout(env_box)
        eb_layout.setSpacing(6)

        for k, v in env.items():
            row = QHBoxLayout()
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
            lbl_v = QLabel(str(v))
            lbl_v.setStyleSheet(f"color: {TEXT_PRIMARY}; font-weight: 600; font-size: 12px;")
            row.addWidget(lbl_k)
            row.addStretch()
            row.addWidget(lbl_v)
            eb_layout.addLayout(row)
        layout.addWidget(env_box)

        layout.addStretch()
        btn_close = QPushButton("Tutup")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)


class ActivityListDialog(QDialog):
    """Dialog showing complete table of all activities."""

    def __init__(self, df: pd.DataFrame, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Daftar Lengkap Frekuensi Aktivitas")
        self.resize(720, 480)
        self.setStyleSheet(f"background-color: {BG_CARD}; color: {TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        title = QLabel(f"Seluruh Aktivitas ({len(df)} Aktivitas Unik)")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        layout.addWidget(title)

        table = QTableView()
        headers = ["Aktivitas", "Jml Event", "Event Complete", "% Event", "Jml Case", "% Case"]
        rows = []
        for r in df.itertuples(index=False):
            rows.append([
                str(getattr(r, "activity", "—")),
                fmt_int(getattr(r, "event_count", 0)),
                fmt_int(getattr(r, "complete_event_count", 0)),
                f"{fmt_num(float(getattr(r, 'event_pct', 0)), 2)}%",
                fmt_int(getattr(r, "case_count", 0)),
                f"{fmt_num(float(getattr(r, 'case_pct', 0)), 2)}%",
            ])
        model = Simple3ColTableModel(headers, rows, self)
        table.setModel(model)
        table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        table.horizontalHeader().setStretchLastSection(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        table.verticalHeader().setVisible(False)
        layout.addWidget(table)

        btn_close = QPushButton("Tutup")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)


class CaseDurationDialog(QDialog):
    """Dialog showing table of cases and durations with search filter."""

    case_double_clicked = Signal(str)

    def __init__(self, df: pd.DataFrame, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Daftar Case dan Durasi")
        self.resize(760, 520)
        self.setStyleSheet(f"background-color: {BG_CARD}; color: {TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(14)

        top_row = QHBoxLayout()
        title = QLabel("Daftar Case dan Durasi")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        top_row.addWidget(title)
        top_row.addStretch()

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(180)
        self._search_timer.timeout.connect(lambda: self._on_search(self.search.text()))

        self.search = QLineEdit()
        self.search.setPlaceholderText("Cari Case ID...")
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(lambda _: self._search_timer.start())
        top_row.addWidget(self.search)
        layout.addLayout(top_row)

        self.table = QTableView()
        self._raw_df = df
        self._populate_table(df)
        self.table.doubleClicked.connect(self._on_row_double_click)
        layout.addWidget(self.table)

        hint = QLabel("Klik ganda baris case untuk membuka detailnya di Case Explorer.")
        hint.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        layout.addWidget(hint)

        btn_close = QPushButton("Tutup")
        btn_close.clicked.connect(self.accept)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)

    def _populate_table(self, df: pd.DataFrame) -> None:
        headers = ["Case ID", "Jml Event", "Durasi (Hari)", "Durasi (Jam)", "Aktivitas Awal", "Aktivitas Akhir"]
        if df.empty:
            columns: List[Sequence[Any]] = [[] for _ in headers]
            cids: Sequence[Any] = []
        else:
            cids = df["case_id"].astype(str).tolist()
            columns = [
                cids,
                df["event_count"].to_numpy(),
                df["duration_days"].to_numpy(),
                df["duration_hours"].to_numpy(),
                df["first_activity"].astype(str).tolist(),
                df["last_activity"].astype(str).tolist(),
            ]
        formatters: List[Optional[Callable[[Any], str]]] = [
            None,
            lambda v: fmt_int(int(v)),
            lambda v: f"{fmt_num(float(v), 2)} hari",
            lambda v: f"{fmt_num(float(v), 2)} jam",
            None,
            None,
        ]
        model = VirtualColumnTableModel(
            headers,
            columns,
            formatters=formatters,
            tooltips_col0=cids,
            parent=self,
        )
        self.table.setModel(model)
        hh = self.table.horizontalHeader()
        hh.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for col_idx, w in enumerate((220, 80, 115, 110, 145)):
            hh.setSectionResizeMode(col_idx, QHeaderView.Interactive)
            self.table.setColumnWidth(col_idx, w)
        hh.setSectionResizeMode(5, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)

    def _on_search(self, q: str) -> None:
        if not q.strip():
            self._populate_table(self._raw_df)
        else:
            filtered = self._raw_df[self._raw_df["case_id"].astype(str).str.contains(q.strip(), case=False, na=False)]
            self._populate_table(filtered)

    def _on_row_double_click(self, idx: QModelIndex) -> None:
        model = self.table.model()
        if model and idx.isValid():
            cid = model.data(model.index(idx.row(), 0), Qt.DisplayRole)
            if cid:
                self.case_double_clicked.emit(str(cid))
                self.accept()


class FastSlowDialog(QDialog):
    """Dialog showing Fast Cases (< 45 hr) vs Slow Cases (>= 45 hr)."""

    def __init__(self, ov: OverviewResult, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Analisis Fast Cases vs Slow Cases (45 Hari)")
        self.setFixedSize(500, 320)
        self.setStyleSheet(f"background-color: {BG_CARD}; color: {TEXT_PRIMARY};")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Fast Cases vs Slow Cases (Threshold: 45 Hari)")
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        layout.addWidget(title)

        desc = QLabel(
            "Mengacu pada Bab 11 FBPM (Example 11.10), kasus dikelompokkan menjadi:\n"
            "Fast Cases: cycle time < 45 hari\n"
            "Slow Cases: cycle time >= 45 hari"
        )
        desc.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; line-height: 1.4;")
        layout.addWidget(desc)

        box = QFrame()
        box.setStyleSheet(f"background-color: {BG_SURFACE_MUTED}; border: 1px solid {BORDER}; border-radius: 8px; padding: 14px;")
        blayout = QGridLayout(box)
        blayout.setSpacing(12)

        blayout.addWidget(QLabel("Fast Cases (< 45 hari):"), 0, 0)
        lbl_fast = QLabel(
            f"<b>{fmt_int(ov.fast_cases_count)} case</b> ({fmt_num(ov.fast_cases_pct, 1)}%, rata-rata {fmt_num(ov.fast_cases_mean_days, 2)} hari)"
        )
        lbl_fast.setStyleSheet(f"color: {GREEN};")
        blayout.addWidget(lbl_fast, 0, 1)

        blayout.addWidget(QLabel("Slow Cases (>= 45 hari):"), 1, 0)
        lbl_slow = QLabel(
            f"<b>{fmt_int(ov.slow_cases_count)} case</b> ({fmt_num(ov.slow_cases_pct, 1)}%, rata-rata {fmt_num(ov.slow_cases_mean_days, 2)} hari)"
        )
        lbl_slow.setStyleSheet(f"color: {AMBER_TEXT};")
        blayout.addWidget(lbl_slow, 1, 1)

        blayout.addWidget(QLabel("Total Denominator:"), 2, 0)
        blayout.addWidget(QLabel(f"{fmt_int(ov.total_cases)} case (100%)"), 2, 1)

        layout.addWidget(box)
        layout.addStretch()

        btn = QPushButton("Tutup")
        btn.clicked.connect(self.accept)
        layout.addWidget(btn, alignment=Qt.AlignRight)


class _ExportOptionRow(QFrame):
    """Selectable option card for ExportDialog with visible radio indicator and description."""

    def __init__(
        self,
        radio: QRadioButton,
        subtitle: str,
        extra_widget: Optional[QWidget] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.radio = radio
        self.setObjectName("ExportOptionRow")
        self.setCursor(QCursor(Qt.PointingHandCursor))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        self.radio.setCursor(QCursor(Qt.PointingHandCursor))
        layout.addWidget(self.radio)

        lbl_sub = QLabel(subtitle)
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(
            f"background: transparent; border: none; color: {TEXT_MUTED}; "
            f"font-size: 12px; padding-left: 28px;"
        )
        layout.addWidget(lbl_sub)

        if extra_widget is not None:
            extra_row = QHBoxLayout()
            extra_row.setContentsMargins(28, 4, 0, 0)
            extra_row.addWidget(extra_widget)
            layout.addLayout(extra_row)

        self.set_selected(False)

    def set_selected(self, selected: bool) -> None:
        if selected:
            self.setStyleSheet(
                f"QFrame#ExportOptionRow {{ background-color: {SELECTION_BG}; "
                f"border: 1.5px solid {BLUE_LINK}; border-radius: 10px; }}"
            )
        else:
            self.setStyleSheet(
                f"QFrame#ExportOptionRow {{ background-color: {BG_CARD}; "
                f"border: 1px solid {BORDER}; border-radius: 10px; }} "
                f"QFrame#ExportOptionRow:hover {{ background-color: {BG_SURFACE_MUTED}; border-color: #CBD5E1; }}"
            )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.radio.setChecked(True)
        super().mousePressEvent(event)


class ExportDialog(QDialog):
    """Export modal dialog with 3 choices (Summary CSV, Specific/All Cases CSV, HTML Report)."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("ExportDialog")
        self.setWindowTitle("Ekspor Hasil Analisis")
        self.setFixedWidth(540)
        self.setStyleSheet(
            f"QDialog#ExportDialog {{ background-color: {BG_CARD}; color: {TEXT_PRIMARY}; }}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Pilih Jenis Ekspor")
        title.setStyleSheet(
            f"background: transparent; border: none; font-size: 18px; font-weight: 700; color: {TEXT_PRIMARY};"
        )
        layout.addWidget(title)

        desc = QLabel("Pilih format dan cakupan data yang ingin diekspor dari hasil analisis saat ini:")
        desc.setWordWrap(True)
        desc.setStyleSheet(
            f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;"
        )
        layout.addWidget(desc)

        self.btn_group = QButtonGroup(self)

        self.r1 = QRadioButton("Ringkasan jawaban latihan (CSV)")
        self.r1.setChecked(True)
        self.btn_group.addButton(self.r1, 1)
        self.row_1 = _ExportOptionRow(
            self.r1,
            "Satu berkas CSV berisi ringkasan 8 jawaban wajib (11.7 A–E, 11.15, 11.18, 11.22).",
        )
        layout.addWidget(self.row_1)

        self.r2 = QRadioButton("Daftar case dan bukti per soal (CSV)")
        self.btn_group.addButton(self.r2, 2)
        self.cmb_case_target = QComboBox()
        self.cmb_case_target.setCursor(QCursor(Qt.PointingHandCursor))
        case_targets = [
            ("Semua soal — paket lengkap 11 berkas (folder)", "all_bundle"),
            ("Overview — Frekuensi aktivitas (CSV)", "overview_activities"),
            ("11.7 A & B — Seluruh case dan durasi (CSV)", "11_7_all"),
            ("11.7 C — Successful cases: O_Accepted (CSV)", "11_7_c"),
            ("11.7 D — Unsuccessful cases: O_Refused (CSV)", "11_7_d"),
            ("11.7 E — Canceled cases: Endpoint O_Cancelled (CSV)", "11_7_e"),
            ("11.15 — Daftar case W_Assess Potential Fraud >= 2x complete (CSV)", "11_15_cases"),
            ("11.15 — Bukti event W_Assess Potential Fraud (CSV)", "11_15_events"),
            ("11.18 — Daftar case resource sama >= 2x complete (CSV)", "11_18_cases"),
            ("11.18 — Bukti event resource sama (CSV)", "11_18_events"),
            ("11.22 — Daftar case O_Cancelled diikuti O_Accepted (CSV)", "11_22_cases"),
        ]
        for label, key in case_targets:
            self.cmb_case_target.addItem(label, key)
        _setup_combo_box(self.cmb_case_target, min_width=280)

        self.row_2 = _ExportOptionRow(
            self.r2,
            "Pilih satu tabel soal tertentu (CSV) atau paket lengkap seluruh hasil (11 berkas ke folder).",
            extra_widget=self.cmb_case_target,
        )
        layout.addWidget(self.row_2)

        self.r3 = QRadioButton("Laporan lengkap dan analitis (HTML)")
        self.btn_group.addButton(self.r3, 3)
        self.row_3 = _ExportOptionRow(
            self.r3,
            "Satu berkas HTML mandiri berisi ringkasan jawaban, parameter filter, dan tabel bukti.",
        )
        layout.addWidget(self.row_3)

        self.r4 = QRadioButton("Event log atau sublog aktif (XES)")
        self.btn_group.addButton(self.r4, 4)
        self.row_4 = _ExportOptionRow(
            self.r4,
            "Satu berkas XES (.xes atau .xes.gz) berisi event dan atribut dari log atau subset yang sedang aktif.",
        )
        layout.addWidget(self.row_4)

        layout.addSpacing(8)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_cancel = QPushButton("Batal")
        btn_cancel.setCursor(QCursor(Qt.PointingHandCursor))
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        self.btn_save = QPushButton("Simpan CSV...")
        self.btn_save.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_save.setStyleSheet(
            f"QPushButton {{ background-color: {YELLOW}; color: {NAVY}; font-weight: 700; "
            f"border: none; border-radius: 8px; padding: 7px 18px; }} "
            f"QPushButton:hover {{ background-color: #E6B300; }}"
        )
        self.btn_save.clicked.connect(self.accept)
        btn_row.addWidget(self.btn_save)
        layout.addLayout(btn_row)

        # Connect signals after populating combobox so initial setup keeps Option 1 selected
        self.cmb_case_target.activated.connect(lambda _: self.r2.setChecked(True))
        self.cmb_case_target.currentIndexChanged.connect(self._on_case_target_changed)
        self.btn_group.idToggled.connect(lambda _id, _chk: self._sync_selection_ui())
        self._sync_selection_ui()

    def _on_case_target_changed(self, _index: int) -> None:
        self.r2.setChecked(True)
        self._sync_selection_ui()

    def _sync_selection_ui(self) -> None:
        choice = self.get_selected_option()
        self.row_1.set_selected(choice == 1)
        self.row_2.set_selected(choice == 2)
        self.row_3.set_selected(choice == 3)
        self.row_4.set_selected(choice == 4)

        if choice == 1:
            self.btn_save.setText("Simpan CSV...")
        elif choice == 2:
            if self.get_selected_case_target() == "all_bundle":
                self.btn_save.setText("Pilih Folder...")
            else:
                self.btn_save.setText("Simpan CSV...")
        elif choice == 3:
            self.btn_save.setText("Simpan HTML...")
        elif choice == 4:
            self.btn_save.setText("Simpan XES...")

    def get_selected_option(self) -> int:
        return self.btn_group.checkedId()

    def get_selected_case_target(self) -> str:
        return str(self.cmb_case_target.currentData() or "all_bundle")


# ======================================================================
# DATA CONTAINER BUNDLE & WORKER THREAD
# ======================================================================
@dataclass
class FullAnalysisBundle:
    """Immutable bundle containing all analysis results for FBPM Chapter 11 & Disco views."""

    context: EventLogContext
    report: ValidationReport
    overview: OverviewResult
    ex117: Exercise117Result
    ex1115: Exercise1115Result
    ex1118: Exercise1118Result
    ex1122: Exercise1122Result
    dfg: Optional[DfgResult] = None
    variants: Optional[VariantsResult] = None
    resource_stats: Optional[ResourceStatsResult] = None
    timeline_stats: Optional[TimelineStatsResult] = None
    anim_timeline: Optional[AnimationTimelineData] = None
    case_category_tags: Dict[str, str] = field(default_factory=dict)


def _compute_case_category_tags(
    ov: OverviewResult,
    r117: Exercise117Result,
    r1115: Exercise1115Result,
    r1118: Exercise1118Result,
    r1122: Exercise1122Result,
) -> Dict[str, str]:
    """Precomputes 'Lolos di' tags per case_id in O(N)."""
    c_set = set(r117.sub_c.case_df["case_id"].astype(str)) if not r117.sub_c.case_df.empty else set()
    d_set = set(r117.sub_d.case_df["case_id"].astype(str)) if not r117.sub_d.case_df.empty else set()
    e_set = set(r117.sub_e.case_df["case_id"].astype(str)) if not r117.sub_e.case_df.empty else set()
    s15_set = set(r1115.case_summary_df["case_id"].astype(str)) if not r1115.case_summary_df.empty else set()
    s18_set = set(r1118.case_resource_summary_df["case_id"].astype(str)) if not r1118.case_resource_summary_df.empty else set()
    s22_set = set(r1122.case_summary_df["case_id"].astype(str)) if not r1122.case_summary_df.empty else set()

    tags_map: Dict[str, str] = {}
    for cid in ov.case_table["case_id"].astype(str).tolist():
        t = []
        if cid in c_set:
            t.append("C")
        if cid in d_set:
            t.append("D")
        if cid in e_set:
            t.append("E")
        if cid in s15_set:
            t.append("15")
        if cid in s18_set:
            t.append("18")
        if cid in s22_set:
            t.append("22")
        if t:
            tags_map[cid] = ", ".join(t)
    return tags_map


class AnalysisWorker(QThread):
    """Background worker thread so XES import and analysis never freeze the desktop UI."""

    progress_changed = Signal(int, str)
    finished_bundle = Signal(object)
    failed_error = Signal(str)

    def __init__(self, file_path: str, existing_context: Optional[EventLogContext] = None):
        super().__init__()
        self.file_path = file_path
        self.existing_context = existing_context

    def run(self) -> None:
        try:
            if self.existing_context is None:
                self.progress_changed.emit(15, "Membaca XES...")
                ctx, report = load_and_validate_xes(
                    self.file_path,
                    progress_callback=lambda msg: self.progress_changed.emit(40, msg),
                )
                if not report.is_valid or ctx is None:
                    self.failed_error.emit(report.error_message or "Gagal memvalidasi berkas XES.")
                    return
            else:
                ctx = self.existing_context
                report = ctx.report

            self.progress_changed.emit(60, "Menghitung ringkasan...")
            ov = analyze_overview(ctx)

            self.progress_changed.emit(75, "Menghitung Exercise 11.7...")
            r117 = analyze_exercise_11_7(ctx)

            self.progress_changed.emit(85, "Menghitung Exercise 11.15...")
            r1115 = analyze_exercise_11_15(ctx)

            self.progress_changed.emit(92, "Menghitung Exercise 11.18...")
            r1118 = analyze_exercise_11_18(ctx, res_1115=r1115)

            self.progress_changed.emit(95, "Menghitung Exercise 11.22...")
            r1122 = analyze_exercise_11_22(ctx)

            self.progress_changed.emit(97, "Menyusun peta DFG, varian, & statistik...")
            dfg_res = compute_dfg_data(ctx)
            var_res = compute_variants_data(ctx)
            res_stats = compute_resource_stats(ctx)
            tl_stats = compute_timeline_stats(ctx, variants_res=var_res, resource_res=res_stats)
            anim_tl = compute_dfg_animation_tokens(ctx)

            tags_map = _compute_case_category_tags(ov, r117, r1115, r1118, r1122)

            bundle = FullAnalysisBundle(
                context=ctx,
                report=report,
                overview=ov,
                ex117=r117,
                ex1115=r1115,
                ex1118=r1118,
                ex1122=r1122,
                dfg=dfg_res,
                variants=var_res,
                resource_stats=res_stats,
                timeline_stats=tl_stats,
                anim_timeline=anim_tl,
                case_category_tags=tags_map,
            )
            self.progress_changed.emit(100, "Siap")
            self.finished_bundle.emit(bundle)
        except Exception as exc:
            self.failed_error.emit(f"Kesalahan saat analisis: {str(exc)}\n{traceback.format_exc()}")


class DiscoveryWorker(QThread):
    """Background worker thread for PM4Py process discovery and model quality evaluation."""

    progress_changed = Signal(int, str)
    finished_discovery = Signal(object)
    failed_error = Signal(str)

    def __init__(
        self,
        *,
        mode: str,
        context: Optional[EventLogContext] = None,
        algorithm: str = "alpha",
        noise_threshold: float = 0.0,
        dependency_threshold: float = 0.5,
        max_cases: Optional[int] = None,
        existing_result: Optional[DiscoveryRunResult] = None,
    ):
        super().__init__()
        self.mode = mode  # "discover", "evaluate", "both"
        self.context = context
        self.algorithm = algorithm
        self.noise_threshold = noise_threshold
        self.dependency_threshold = dependency_threshold
        self.max_cases = max_cases
        self.existing_result = existing_result

    def run(self) -> None:
        try:
            if self.mode in ("discover", "both"):
                if self.context is None:
                    raise ValueError("Event log belum dimuat.")
                res = run_process_discovery(
                    self.context,
                    algorithm=self.algorithm,
                    noise_threshold=self.noise_threshold,
                    dependency_threshold=self.dependency_threshold,
                    max_cases=self.max_cases,
                    progress_callback=lambda pct, msg: self.progress_changed.emit(
                        int(pct * 0.45) if self.mode == "both" else pct, msg
                    ),
                )
            else:
                if self.existing_result is None:
                    raise ValueError("Belum ada model Petri net yang dapat dievaluasi.")
                res = self.existing_result

            if self.mode in ("evaluate", "both"):
                base = 45 if self.mode == "both" else 0
                span = 55 if self.mode == "both" else 100
                res = evaluate_discovered_model(
                    res,
                    progress_callback=lambda pct, msg: self.progress_changed.emit(
                        base + int(pct * span / 100.0), msg
                    ),
                )

            self.progress_changed.emit(100, "Selesai")
            self.finished_discovery.emit(res)
        except Exception as exc:
            self.failed_error.emit(f"Proses discovery/evaluasi gagal: {str(exc)}\n{traceback.format_exc()}")


# ======================================================================
# MAIN APPLICATION WINDOW
# ======================================================================
class MainWindow(QMainWindow):
    """Main Application Window for Process Mining Desktop Analyzer (PySide6)."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Process Mining Desktop Analyzer")
        screen = QApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1280, 820)
        min_w = min(880, max(760, avail.width() - 40))
        min_h = min(560, max(480, avail.height() - 40))
        init_w = min(1320, max(min_w, int(avail.width() * 0.94)))
        init_h = min(840, max(min_h, int(avail.height() * 0.92)))
        self.resize(init_w, init_h)
        self.setMinimumSize(min_w, min_h)
        self.setStyleSheet(APP_STYLESHEET)

        self.bundle: Optional[FullAnalysisBundle] = None
        self._original_bundle: Optional[FullAnalysisBundle] = None
        self._is_filtered_run: bool = False
        self.active_filter_desc: str = ""
        self._active_filter_steps: List[str] = []
        self.worker: Optional[AnalysisWorker] = None
        self.discovery_result: Optional[DiscoveryRunResult] = None
        self.discovery_worker: Optional[DiscoveryWorker] = None
        self.f02_unit: str = "hari"  # "hari", "jam", "detik"
        self.f02_precision: int = 2
        self.selected_query_code: str = "custom"
        self.stats_chart_mode: int = 0
        self.stats_sub_mode: str = "cases"
        self.map_metric_mode: str = "freq_event"
        self.selected_variant_filter: Optional[str] = None
        self.case_detail_mode: str = "graph"
        self._custom_filter_result: Optional[GenericFilterResult] = None
        self.lifecycle_checkboxes: Dict[str, QCheckBox] = {}
        self._pending_applied_filter: Optional[GenericFilterResult] = None
        self._preferred_query_case_id: Optional[str] = None
        # The activity-statistics control follows either the active log or the
        # currently displayed filter preview, never a stale earlier context.
        self._activity_stats_context: Optional[EventLogContext] = None

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(45)
        self._anim_timer.timeout.connect(self._on_map_anim_tick)
        self._anim_playing: bool = False
        self._anim_progress: float = 0.0

        self._setup_ui()
        QTimer.singleShot(150, self._prewarm_pm4py)

    @staticmethod
    def _do_prewarm_pm4py() -> None:
        try:
            import pm4py  # noqa: F401
        except Exception:
            pass

    def _prewarm_pm4py(self) -> None:
        threading.Thread(target=self._do_prewarm_pm4py, daemon=True).start()

    def closeEvent(self, event) -> None:
        self._stop_map_animation()
        if self.worker is not None and self.worker.isRunning():
            self.worker.wait(5000)
        if self.discovery_worker is not None and self.discovery_worker.isRunning():
            self.discovery_worker.wait(5000)
        super().closeEvent(event)

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Main vertical content container
        content_container = QWidget()
        c_layout = QVBoxLayout(content_container)
        c_layout.setContentsMargins(0, 0, 0, 0)
        c_layout.setSpacing(0)

        # 1. Header (height 64px, deep navy #0B1F5C)
        self._setup_header(c_layout)

        # 2. Main Tabs (Disco-aligned: Data, Map, Statistics, Cases + Tahap 2 Discovery)
        c_layout.addWidget(self._setup_tab_bar())

        # Stackable Subset Filter Banner (hidden when viewing full log)
        self.filter_banner = QFrame()
        self.filter_banner.setObjectName("ActiveFilterBanner")
        self.filter_banner.setFixedHeight(38)
        self.filter_banner.setStyleSheet(
            f"QFrame#ActiveFilterBanner {{ background-color: {BLUE_BG}; border-bottom: 1px solid {BLUE_BORDER}; }}"
        )
        fb_l = QHBoxLayout(self.filter_banner)
        fb_l.setContentsMargins(24, 0, 24, 0)
        fb_l.setSpacing(12)
        self.lbl_filter_banner = QLabel("")
        self.lbl_filter_banner.setStyleSheet(f"color: {SELECTION_TEXT}; font-size: 13px; font-weight: 600;")
        fb_l.addWidget(self.lbl_filter_banner, stretch=1)
        self.btn_reset_global_filter = QPushButton("Reset ke Log Penuh")
        self.btn_reset_global_filter.setFixedHeight(26)
        self.btn_reset_global_filter.setStyleSheet(
            f"QPushButton {{ background-color: {BG_CARD}; color: {NAVY}; border: 1px solid {BLUE_BORDER}; "
            f"border-radius: 6px; padding: 0 12px; font-size: 12px; font-weight: 700; }}"
        )
        self.btn_reset_global_filter.clicked.connect(self._reset_active_log_filter)
        fb_l.addWidget(self.btn_reset_global_filter)
        self.filter_banner.setVisible(False)
        c_layout.addWidget(self.filter_banner)

        # Area isi tab (Stacked or QTabWidget content)
        self.body_stack = QTabWidget()
        self.body_stack.setObjectName("BodyStack")
        self.body_stack.tabBar().setVisible(False)  # custom tab bar above
        self.body_stack.setStyleSheet(f"QTabWidget#BodyStack {{ background-color: {BG_CANVAS}; border: none; }}")

        self.tab_data = self._create_tab_data()
        self.tab_map = self._create_tab_map()
        self.tab_statistics = self._create_tab_statistics()
        self.tab_cases = self._create_tab_cases()
        self.tab_discovery = self._create_tab_discovery()

        self.body_stack.addTab(self.tab_data, "Data")
        self.body_stack.addTab(self.tab_map, "Map")
        self.body_stack.addTab(self.tab_statistics, "Statistics")
        self.body_stack.addTab(self.tab_cases, "Cases")
        self.body_stack.addTab(self.tab_discovery, "Discovery")

        c_layout.addWidget(self.body_stack, stretch=1)

        root_layout.addWidget(content_container, stretch=1)

        # 3. Status Bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Siap. Silakan muat berkas XES.")

    # ------------------------------------------------------------------
    # HEADER (Height 64px, #0B1F5C)
    # ------------------------------------------------------------------
    def _setup_header(self, parent_layout: QVBoxLayout) -> None:
        header = QFrame()
        header.setObjectName("MainHeader")
        header.setFixedHeight(64)
        header.setStyleSheet(
            f"QFrame#MainHeader {{ background-color: {NAVY}; border: none; }}"
        )

        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(24, 0, 24, 0)
        h_layout.setSpacing(16)

        # Left: Title + Filename
        left_box = QVBoxLayout()
        left_box.setSpacing(2)
        left_box.setAlignment(Qt.AlignVCenter)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        lbl_title = QLabel("Process Mining Analyzer")
        lbl_title.setStyleSheet("background: transparent; border: none; font-size: 18px; font-weight: 700; color: #FFFFFF;")
        title_row.addWidget(lbl_title)

        btn_about = QPushButton("ⓘ")
        btn_about.setFixedSize(22, 22)
        btn_about.setCursor(QCursor(Qt.PointingHandCursor))
        btn_about.setToolTip("Tentang Aplikasi & Informasi Lingkungan")
        btn_about.setStyleSheet(
            "QPushButton { background: transparent; border: 1px solid rgba(255,255,255,0.3); "
            "border-radius: 11px; color: #FFFFFF; font-size: 12px; font-weight: 700; padding: 0; } "
            "QPushButton:hover { background: rgba(255,255,255,0.15); }"
        )
        btn_about.clicked.connect(self._show_about_dialog)
        title_row.addWidget(btn_about)
        title_row.addStretch()
        left_box.addLayout(title_row)

        self.lbl_header_file = QLabel("Belum ada berkas dimuat")
        self.lbl_header_file.setStyleSheet("background: transparent; border: none; font-size: 12px; color: #CBD5E1;")
        left_box.addWidget(self.lbl_header_file)
        h_layout.addLayout(left_box)

        h_layout.addStretch()

        # Right: Ganti Data Dropdown, Ekspor Button
        self.btn_ganti_data = QPushButton("Ganti data ▾")
        self.btn_ganti_data.setFixedHeight(34)
        self.btn_ganti_data.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ganti_data.setStyleSheet(
            "QPushButton { background-color: rgba(255, 255, 255, 0.12); "
            "border: 1px solid rgba(255, 255, 255, 0.25); border-radius: 8px; "
            "color: #FFFFFF; font-size: 13px; font-weight: 600; padding: 0 14px; } "
            "QPushButton:hover { background-color: rgba(255, 255, 255, 0.2); }"
        )
        self.btn_ganti_data.clicked.connect(self._show_ganti_data_menu)
        h_layout.addWidget(self.btn_ganti_data)

        self.btn_ekspor = QPushButton("Ekspor")
        self.btn_ekspor.setFixedHeight(34)
        self.btn_ekspor.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_ekspor.setStyleSheet(
            f"QPushButton {{ background-color: {YELLOW}; color: {NAVY}; "
            f"border: none; border-radius: 8px; font-size: 13px; font-weight: 700; padding: 0 18px; }} "
            f"QPushButton:hover {{ background-color: #E6B300; }}"
        )
        self.btn_ekspor.clicked.connect(self.on_export_dialog)
        h_layout.addWidget(self.btn_ekspor)

        parent_layout.addWidget(header)

    def _setup_tab_bar(self) -> QWidget:
        bar_widget = QFrame()
        bar_widget.setFixedHeight(44)
        bar_widget.setStyleSheet(
            f"background-color: {BG_CANVAS}; border-bottom: 1px solid {BORDER};"
        )

        layout = QHBoxLayout(bar_widget)
        layout.setContentsMargins(24, 0, 24, 0)
        layout.setSpacing(12)

        self.tab_buttons: List[QPushButton] = []
        tab_names = [
            "Data",
            "Map",
            "Statistics",
            "Cases",
            "Discovery",
        ]

        for i, name in enumerate(tab_names):
            btn = QPushButton(name)
            btn.setFixedHeight(44)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _, idx=i: self._set_active_tab(idx))
            self.tab_buttons.append(btn)
            layout.addWidget(btn)

        layout.addStretch()
        self._update_tab_button_styles(0)
        return bar_widget

    def _set_active_tab(self, idx: int) -> None:
        if idx != 1:
            self._stop_map_animation()
        self.body_stack.setCurrentIndex(idx)
        self._update_tab_button_styles(idx)

    def _update_tab_button_styles(self, active_idx: int) -> None:
        for i, btn in enumerate(self.tab_buttons):
            if i == active_idx:
                btn.setStyleSheet(
                    f"QPushButton {{ background: transparent; border: none; "
                    f"border-bottom: 3px solid {BLUE_LINK}; color: {TEXT_PRIMARY}; "
                    f"font-size: 15px; font-weight: 700; padding: 0 16px; border-radius: 0; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background: transparent; border: none; "
                    f"border-bottom: 3px solid transparent; color: {TEXT_MUTED}; "
                    f"font-size: 15px; font-weight: 500; padding: 0 16px; border-radius: 0; }} "
                    f"QPushButton:hover {{ color: {TEXT_PRIMARY}; }}"
                )

    # ------------------------------------------------------------------
    # TAB 1: DATA (F01 & F02 — Bagian Dhimas)
    # ------------------------------------------------------------------
    def _create_tab_data(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet(f"QScrollArea {{ background-color: {BG_CANVAS}; border: none; }}")

        widget = QWidget()
        widget.setStyleSheet(f"background-color: {BG_CANVAS};")
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(14)

        # Top: Status row (Badge + Progress Bar + Dimuat X dtk)
        status_card = QFrame()
        status_card.setStyleSheet(f"background-color: transparent;")
        s_layout = QHBoxLayout(status_card)
        s_layout.setContentsMargins(0, 0, 0, 0)
        s_layout.setSpacing(14)

        self.badge_status = BadgeStatus("Valid", "valid")
        s_layout.addWidget(self.badge_status)

        self.pbar_load = QProgressBar()
        self.pbar_load.setFixedHeight(8)
        self.pbar_load.setTextVisible(False)
        self.pbar_load.setRange(0, 100)
        self.pbar_load.setValue(100)
        self.pbar_load.setStyleSheet(
            f"QProgressBar {{ background-color: {BORDER}; border: none; border-radius: 4px; }} "
            f"QProgressBar::chunk {{ background-color: {GREEN}; border-radius: 4px; }}"
        )
        s_layout.addWidget(self.pbar_load, stretch=1)

        self.lbl_load_time = QLabel("Belum ada data dimuat.")
        self.lbl_load_time.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px; font-weight: 500;")
        s_layout.addWidget(self.lbl_load_time)
        layout.addWidget(status_card)

        # Error notification box (hidden by default)
        self.box_error = QFrame()
        self.box_error.setStyleSheet(
            f"background-color: {RED_BG}; border: 1px solid {RED_BORDER}; "
            f"border-radius: 10px; padding: 14px;"
        )
        err_l = QVBoxLayout(self.box_error)
        err_l.setSpacing(4)
        self.lbl_err_title = QLabel("Impor atau Validasi XES Gagal")
        self.lbl_err_title.setStyleSheet(f"background: transparent; border: none; color: {RED}; font-weight: 700; font-size: 14px;")
        err_l.addWidget(self.lbl_err_title)
        self.lbl_err_msg = QLabel("Pesan kesalahan akan tampil di sini.")
        self.lbl_err_msg.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px;")
        err_l.addWidget(self.lbl_err_msg)
        self.box_error.setVisible(False)
        layout.addWidget(self.box_error)

        # Center: 5 Kartu Angka Besar (termasuk Resource unik)
        cards_row = QHBoxLayout()
        cards_row.setSpacing(14)

        self.card_cases = KartuAngka(value="—", label="Case", height=96)
        self.card_events = KartuAngka(value="—", label="Event", height=96)
        self.card_acts = KartuAngka(value="—", label="Aktivitas", height=96)
        self.card_resources = KartuAngka(value="—", label="Resource unik", height=96)
        self.card_dur = KartuAngka(value="—", label="Rata-rata durasi", height=96)

        cards_row.addWidget(self.card_cases)
        cards_row.addWidget(self.card_events)
        cards_row.addWidget(self.card_acts)
        cards_row.addWidget(self.card_resources)
        cards_row.addWidget(self.card_dur)
        layout.addLayout(cards_row)

        # Attribute validation row: Deretan ChipStatus responsif
        chips_row = FlowLayout(h_spacing=10, v_spacing=8)
        self.chip_case_id = ChipStatus("Case ID", is_required=True)
        self.chip_concept_name = ChipStatus("concept:name", is_required=True)
        self.chip_timestamp = ChipStatus("timestamp", is_required=True)
        self.chip_lifecycle = ChipStatus("lifecycle", is_required=False)
        self.chip_resource = ChipStatus("resource", is_required=False)
        self.chip_org_group = ChipStatus("org:group", is_required=False)

        chips_row.addWidget(self.chip_case_id)
        chips_row.addWidget(self.chip_concept_name)
        chips_row.addWidget(self.chip_timestamp)
        chips_row.addWidget(self.chip_lifecycle)
        chips_row.addWidget(self.chip_resource)
        chips_row.addWidget(self.chip_org_group)
        layout.addLayout(chips_row)

        self.lbl_detected_attrs = QLabel("")
        self.lbl_detected_attrs.setWordWrap(True)
        self.lbl_detected_attrs.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
        self.lbl_detected_attrs.setVisible(False)
        layout.addWidget(self.lbl_detected_attrs)

        # Validation warnings banner (hidden when warnings list is empty)
        self.box_warnings = QFrame()
        self.box_warnings.setObjectName("BoxWarnings")
        self.box_warnings.setStyleSheet(
            f"QFrame#BoxWarnings {{ background-color: {AMBER_BG}; border: 1px solid {AMBER_BORDER}; "
            f"border-radius: 8px; padding: 8px 12px; }}"
        )
        warn_l = QVBoxLayout(self.box_warnings)
        warn_l.setContentsMargins(0, 0, 0, 0)
        self.lbl_warnings_msg = QLabel("")
        self.lbl_warnings_msg.setWordWrap(True)
        self.lbl_warnings_msg.setStyleSheet(f"background: transparent; border: none; color: {AMBER_TEXT}; font-size: 12px;")
        warn_l.addWidget(self.lbl_warnings_msg)
        self.box_warnings.setVisible(False)
        layout.addWidget(self.box_warnings)

        # Horizontal 1 px divider separating top summary from bottom details
        h_div = QFrame()
        h_div.setFixedHeight(1)
        h_div.setStyleSheet(f"background-color: {BORDER}; border: none;")
        layout.addWidget(h_div)

        # Bottom: Two borderless sections separated by 24px space and 1px vertical line
        bottom_row = QHBoxLayout()
        bottom_row.setSpacing(24)

        # Left Section: Aktivitas terbanyak (tanpa bingkai kartu)
        card_left = QWidget()
        cl_layout = QVBoxLayout(card_left)
        cl_layout.setContentsMargins(0, 8, 0, 0)
        cl_layout.setSpacing(10)

        cl_title = QLabel("Aktivitas terbanyak")
        cl_title.setStyleSheet(f"background: transparent; border: none; font-size: 15px; font-weight: 700; color: {TEXT_PRIMARY};")
        cl_layout.addWidget(cl_title)

        self.box_act_bars = QVBoxLayout()
        self.box_act_bars.setSpacing(6)
        cl_layout.addLayout(self.box_act_bars)

        self.btn_see_all_acts = QPushButton("Lihat semua aktivitas")
        self.btn_see_all_acts.setStyleSheet(
            f"background: transparent; border: none; color: {BLUE_LINK}; "
            f"font-size: 13px; font-weight: 600; text-align: left; padding: 0;"
        )
        self.btn_see_all_acts.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_see_all_acts.clicked.connect(self._show_all_activities_dialog)
        cl_layout.addWidget(self.btn_see_all_acts)

        lc_title = QLabel("Distribusi lifecycle")
        lc_title.setStyleSheet(f"background: transparent; border: none; font-size: 15px; font-weight: 700; color: {TEXT_PRIMARY}; margin-top: 8px;")
        cl_layout.addWidget(lc_title)

        self.box_lc_bars = QVBoxLayout()
        self.box_lc_bars.setSpacing(5)
        cl_layout.addLayout(self.box_lc_bars)
        cl_layout.addStretch()

        bottom_row.addWidget(card_left, stretch=6)

        v_div = QFrame()
        v_div.setFixedWidth(1)
        v_div.setStyleSheet(f"background-color: {BORDER}; border: none;")
        bottom_row.addWidget(v_div)

        # Right Section: Durasi case (tanpa bingkai kartu)
        card_right = QWidget()
        cr_layout = QVBoxLayout(card_right)
        cr_layout.setContentsMargins(0, 8, 0, 0)
        cr_layout.setSpacing(10)

        cr_top = QHBoxLayout()
        cr_title = QLabel("Durasi case")
        cr_title.setStyleSheet(f"background: transparent; border: none; font-size: 15px; font-weight: 700; color: {TEXT_PRIMARY};")
        cr_top.addWidget(cr_title)
        cr_top.addStretch()

        # Segmented unit toggle: [Hari] [Jam] [Detik]
        self.btn_unit_day = QPushButton("Hari")
        self.btn_unit_hour = QPushButton("Jam")
        self.btn_unit_sec = QPushButton("Detik")
        for b in (self.btn_unit_day, self.btn_unit_hour, self.btn_unit_sec):
            b.setFixedHeight(26)
            b.setCursor(QCursor(Qt.PointingHandCursor))

        self.btn_unit_day.clicked.connect(lambda: self._set_f02_unit("hari"))
        self.btn_unit_hour.clicked.connect(lambda: self._set_f02_unit("jam"))
        self.btn_unit_sec.clicked.connect(lambda: self._set_f02_unit("detik"))
        self._update_unit_buttons()

        cr_top.addWidget(self.btn_unit_day)
        cr_top.addWidget(self.btn_unit_hour)
        cr_top.addWidget(self.btn_unit_sec)
        cr_layout.addLayout(cr_top)

        # Tiga baris label-nilai terpisah untuk Min, Median, Maks + Std dev & Rentang waktu
        dur_grid = QGridLayout()
        dur_grid.setContentsMargins(0, 4, 0, 4)
        dur_grid.setHorizontalSpacing(16)
        dur_grid.setVerticalSpacing(6)

        self.lbl_dur_min = QLabel("—")
        self.lbl_dur_med = QLabel("—")
        self.lbl_dur_max = QLabel("—")
        self.lbl_std_dev = QLabel("—")
        self.lbl_time_range = QLabel("—")
        self.lbl_time_range.setWordWrap(True)

        dur_rows = [
            ("Minimum", self.lbl_dur_min),
            ("Median", self.lbl_dur_med),
            ("Maksimum", self.lbl_dur_max),
            ("Simpangan baku", self.lbl_std_dev),
            ("Rentang waktu", self.lbl_time_range),
        ]
        for row_idx, (k_txt, val_lbl) in enumerate(dur_rows):
            k_lbl = QLabel(k_txt)
            k_lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
            k_lbl.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;")
            val_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            val_lbl.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
            dur_grid.addWidget(k_lbl, row_idx, 0)
            dur_grid.addWidget(val_lbl, row_idx, 1)
        dur_grid.setColumnStretch(1, 1)
        cr_layout.addLayout(dur_grid)

        # Precision selector
        prec_row = QHBoxLayout()
        prec_row.setSpacing(8)
        lbl_prec = QLabel("Ketelitian:")
        lbl_prec.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;")
        prec_row.addWidget(lbl_prec)

        self.cmb_prec = QComboBox()
        self.cmb_prec.addItems(["2 desimal", "4 desimal"])
        _setup_combo_box(self.cmb_prec, min_width=116)
        self.cmb_prec.currentIndexChanged.connect(self._on_precision_changed)
        prec_row.addWidget(self.cmb_prec)
        prec_row.addStretch()
        cr_layout.addLayout(prec_row)

        # Histogram durasi case + batas 45 hari (Example 11.10 / Bagian 12 PDF)
        hist_title = QLabel("Sebaran durasi case (batas 45 hari)")
        hist_title.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600; margin-top: 4px;")
        cr_layout.addWidget(hist_title)

        self.hist_durasi = HistogramDurasiWidget()
        cr_layout.addWidget(self.hist_durasi)

        self.lbl_fast_slow_summary = QLabel("Fast (< 45 hari): —, Slow (>= 45 hari): —")
        self.lbl_fast_slow_summary.setWordWrap(True)
        self.lbl_fast_slow_summary.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.lbl_fast_slow_summary.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
        cr_layout.addWidget(self.lbl_fast_slow_summary)

        cr_layout.addStretch()

        links_row = QHBoxLayout()
        self.btn_see_cases = QPushButton("Daftar case dan durasi")
        self.btn_see_cases.setStyleSheet(
            f"background: transparent; border: none; color: {BLUE_LINK}; "
            f"font-size: 13px; font-weight: 600; text-align: left; padding: 0;"
        )
        self.btn_see_cases.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_see_cases.clicked.connect(self._show_case_duration_dialog)
        links_row.addWidget(self.btn_see_cases)

        links_row.addStretch()

        self.btn_fast_slow = QPushButton("Rincian Fast vs Slow")
        self.btn_fast_slow.setStyleSheet(
            f"background: transparent; border: none; color: {TEXT_MUTED}; "
            f"font-size: 12px; font-weight: 500; text-align: right; padding: 0;"
        )
        self.btn_fast_slow.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_fast_slow.clicked.connect(self._show_fast_slow_dialog)
        links_row.addWidget(self.btn_fast_slow)
        cr_layout.addLayout(links_row)

        bottom_row.addWidget(card_right, stretch=4)
        layout.addLayout(bottom_row, stretch=1)

        scroll.setWidget(widget)
        return scroll

    def _set_f02_unit(self, unit: str) -> None:
        self.f02_unit = unit
        self._update_unit_buttons()
        if self.bundle:
            self._update_f02_durations(self.bundle.overview)

    def _update_unit_buttons(self) -> None:
        for u, b in (("hari", self.btn_unit_day), ("jam", self.btn_unit_hour), ("detik", self.btn_unit_sec)):
            if self.f02_unit == u:
                b.setStyleSheet(
                    f"background-color: {NAVY}; color: #FFFFFF; font-weight: 700; "
                    f"border: 1px solid {NAVY}; border-radius: 6px; padding: 2px 10px;"
                )
            else:
                b.setStyleSheet(
                    f"background-color: {BG_SURFACE_MUTED}; color: {TEXT_MUTED}; font-weight: 500; "
                    f"border: 1px solid {BORDER}; border-radius: 6px; padding: 2px 10px;"
                )

    def _on_precision_changed(self, idx: int) -> None:
        self.f02_precision = 4 if idx == 1 else 2
        if self.bundle:
            self._refresh_all_numbers_precision()

    # ------------------------------------------------------------------
    # TAB 2: PROCESS DISCOVERY & EVALUASI MODEL (TAHAP 2 — F09 s/d F12)
    # ------------------------------------------------------------------
    def _create_tab_discovery(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)

        # 1. Control row: Algorithm, Noise threshold, Scope, Action buttons
        ctrl_row = FlowLayout(h_spacing=10, v_spacing=8)

        lbl_algo = QLabel("Algoritma:")
        lbl_algo.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px; font-weight: 600;")
        ctrl_row.addWidget(lbl_algo)

        self.cmb_disc_algo = QComboBox()
        self.cmb_disc_algo.addItem("Alpha Miner (Default)", "alpha")
        self.cmb_disc_algo.addItem("Inductive Miner", "inductive")
        self.cmb_disc_algo.addItem("Heuristics Miner", "heuristics")
        _setup_combo_box(self.cmb_disc_algo, min_width=215)
        self.cmb_disc_algo.currentIndexChanged.connect(self._on_disc_algo_changed)
        ctrl_row.addWidget(self.cmb_disc_algo)

        self.lbl_disc_thresh = QLabel("Noise threshold:")
        self.lbl_disc_thresh.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;")
        ctrl_row.addWidget(self.lbl_disc_thresh)

        spin_css = f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; border-radius: 8px; padding: 4px 8px; font-size: 13px;"
        self.spn_disc_noise = QDoubleSpinBox()
        self.spn_disc_noise.setRange(0.0, 1.0)
        self.spn_disc_noise.setSingleStep(0.05)
        self.spn_disc_noise.setDecimals(2)
        self.spn_disc_noise.setValue(0.0)
        self.spn_disc_noise.setFixedWidth(78)
        self.spn_disc_noise.setEnabled(False)
        self.spn_disc_noise.setStyleSheet(spin_css)
        ctrl_row.addWidget(self.spn_disc_noise)

        self.spn_disc_dep = QDoubleSpinBox()
        self.spn_disc_dep.setRange(0.0, 1.0)
        self.spn_disc_dep.setSingleStep(0.05)
        self.spn_disc_dep.setDecimals(2)
        self.spn_disc_dep.setValue(0.50)
        self.spn_disc_dep.setFixedWidth(78)
        self.spn_disc_dep.setVisible(False)
        self.spn_disc_dep.setStyleSheet(spin_css)
        ctrl_row.addWidget(self.spn_disc_dep)

        lbl_scope = QLabel("Cakupan:")
        lbl_scope.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 13px;")
        ctrl_row.addWidget(lbl_scope)

        self.cmb_disc_scope = QComboBox()
        self.cmb_disc_scope.addItem("Seluruh log", "all")
        self.cmb_disc_scope.addItem("Subset case", "subset")
        _setup_combo_box(self.cmb_disc_scope, min_width=136)
        self.cmb_disc_scope.currentIndexChanged.connect(self._on_disc_scope_changed)
        ctrl_row.addWidget(self.cmb_disc_scope)

        self.spn_disc_subset = QSpinBox()
        self.spn_disc_subset.setRange(10, 100000)
        self.spn_disc_subset.setSingleStep(50)
        self.spn_disc_subset.setValue(200)
        self.spn_disc_subset.setFixedWidth(86)
        self.spn_disc_subset.setVisible(False)
        self.spn_disc_subset.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; border-radius: 8px; padding: 4px 8px; font-size: 13px;"
        )
        ctrl_row.addWidget(self.spn_disc_subset)

        self.btn_disc_run = QPushButton("Jalankan Discovery")
        self.btn_disc_run.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_disc_run.setStyleSheet(
            f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; border-radius: 8px; font-size: 13px; font-weight: 700; padding: 7px 14px; }} "
            f"QPushButton:hover {{ background-color: #16307A; }} "
            f"QPushButton:disabled {{ background-color: #CBD5E1; color: #FFFFFF; }}"
        )
        self.btn_disc_run.clicked.connect(lambda: self._start_discovery_worker("discover"))
        ctrl_row.addWidget(self.btn_disc_run)

        self.btn_disc_eval = QPushButton("Evaluasi Model")
        self.btn_disc_eval.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_disc_eval.setEnabled(False)
        self.btn_disc_eval.clicked.connect(lambda: self._start_discovery_worker("evaluate"))
        ctrl_row.addWidget(self.btn_disc_eval)

        self.btn_disc_both = QPushButton("Discovery dan Evaluasi")
        self.btn_disc_both.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_disc_both.clicked.connect(lambda: self._start_discovery_worker("both"))
        ctrl_row.addWidget(self.btn_disc_both)

        self.btn_disc_filter = QPushButton("Filter && Kueri")
        self.btn_disc_filter.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_disc_filter.clicked.connect(lambda: self._open_filter_workbench())
        ctrl_row.addWidget(self.btn_disc_filter)
        layout.addLayout(ctrl_row)

        # 2. Status & metadata row
        status_row = QHBoxLayout()
        status_row.setSpacing(12)
        self.badge_disc_status = BadgeStatus("Siap", "idle")
        status_row.addWidget(self.badge_disc_status)

        self.pbar_disc = QProgressBar()
        self.pbar_disc.setFixedHeight(8)
        self.pbar_disc.setFixedWidth(180)
        self.pbar_disc.setTextVisible(False)
        self.pbar_disc.setRange(0, 100)
        self.pbar_disc.setValue(0)
        self.pbar_disc.setStyleSheet(
            f"QProgressBar {{ background-color: {BORDER}; border: none; border-radius: 4px; }} "
            f"QProgressBar::chunk {{ background-color: {NAVY}; border-radius: 4px; }}"
        )
        status_row.addWidget(self.pbar_disc)

        self.lbl_disc_meta = QLabel("Muat berkas XES di tab Data lalu jalankan process discovery.")
        self.lbl_disc_meta.setWordWrap(True)
        self.lbl_disc_meta.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
        status_row.addWidget(self.lbl_disc_meta, stretch=1)
        layout.addLayout(status_row)

        # Error box (hidden unless failure)
        self.box_disc_error = QFrame()
        self.box_disc_error.setObjectName("BoxDiscError")
        self.box_disc_error.setStyleSheet(
            f"QFrame#BoxDiscError {{ background-color: {RED_BG}; border: 1px solid {RED_BORDER}; border-radius: 8px; padding: 10px 12px; }}"
        )
        derr_l = QVBoxLayout(self.box_disc_error)
        derr_l.setContentsMargins(0, 0, 0, 0)
        self.lbl_disc_err = QLabel("")
        self.lbl_disc_err.setWordWrap(True)
        self.lbl_disc_err.setStyleSheet(f"background: transparent; border: none; color: {RED}; font-size: 12px; font-weight: 600;")
        derr_l.addWidget(self.lbl_disc_err)
        self.box_disc_error.setVisible(False)
        layout.addWidget(self.box_disc_error)

        # 3. Main vertical splitter: Top Petri Net Canvas, Bottom Soundness & Metrics
        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(6)

        # --- Top Pane: Petri Net Canvas + Toolbar ---
        top_pane = QWidget()
        tp_layout = QVBoxLayout(top_pane)
        tp_layout.setContentsMargins(0, 0, 0, 4)
        tp_layout.setSpacing(8)

        tb_row = QHBoxLayout()
        tb_row.setContentsMargins(0, 0, 0, 0)
        tb_row.setSpacing(8)

        self.btn_pn_zoom_out = QPushButton("Zoom -")
        self.btn_pn_zoom_in = QPushButton("Zoom +")
        self.btn_pn_fit = QPushButton("Fit")
        self.btn_pn_reset = QPushButton("100%")
        for b in (self.btn_pn_zoom_out, self.btn_pn_zoom_in, self.btn_pn_fit, self.btn_pn_reset):
            b.setFixedHeight(28)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            tb_row.addWidget(b)

        self.lbl_disc_zoom = QLabel("100%")
        self.lbl_disc_zoom.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px; font-weight: 600; min-width: 44px;")
        tb_row.addWidget(self.lbl_disc_zoom)

        tb_row.addStretch(1)

        self.lbl_disc_markings = QLabel("IM: — , FM: —")
        self.lbl_disc_markings.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 12px; margin-right: 4px;")
        tb_row.addWidget(self.lbl_disc_markings)

        self.btn_disc_export_png = QPushButton("Ekspor PNG")
        self.btn_disc_export_png.setFixedHeight(28)
        self.btn_disc_export_png.setEnabled(False)
        self.btn_disc_export_png.clicked.connect(self._on_export_petri_png)
        tb_row.addWidget(self.btn_disc_export_png)

        self.btn_disc_export_svg = QPushButton("Ekspor SVG")
        self.btn_disc_export_svg.setFixedHeight(28)
        self.btn_disc_export_svg.setEnabled(False)
        self.btn_disc_export_svg.clicked.connect(self._on_export_petri_svg)
        tb_row.addWidget(self.btn_disc_export_svg)
        tp_layout.addLayout(tb_row)

        pn_info_row = FlowLayout(h_spacing=8, v_spacing=6)
        stat_pill_css = (
            f"background-color: {BG_SURFACE_MUTED}; color: {TEXT_PRIMARY}; "
            f"border: 1px solid {BORDER}; border-radius: 6px; padding: 3px 10px; "
            f"font-size: 12px; font-weight: 600;"
        )
        self.lbl_pn_places = QLabel("Place: —")
        self.lbl_pn_visible = QLabel("Visible transition: —")
        self.lbl_pn_silent = QLabel("Silent transition (tau): —")
        self.lbl_pn_arcs = QLabel("Arc: —")
        for badge in (self.lbl_pn_places, self.lbl_pn_visible, self.lbl_pn_silent, self.lbl_pn_arcs):
            badge.setStyleSheet(stat_pill_css)
            pn_info_row.addWidget(badge)

        leg_lbl = QLabel("Legenda: Hijau = Initial, Biru tua = Final, Kotak = Aktivitas, Gelap = Tau")
        leg_lbl.setWordWrap(True)
        leg_lbl.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
        pn_info_row.addWidget(leg_lbl)
        tp_layout.addLayout(pn_info_row)

        self.petri_view = PetriNetGraphicsView()
        self.petri_view.zoom_changed.connect(lambda pct: self.lbl_disc_zoom.setText(f"{pct}%"))
        self.btn_pn_zoom_in.clicked.connect(self.petri_view.zoom_in)
        self.btn_pn_zoom_out.clicked.connect(self.petri_view.zoom_out)
        self.btn_pn_fit.clicked.connect(self.petri_view.fit_to_view)
        self.btn_pn_reset.clicked.connect(self.petri_view.reset_zoom)
        tp_layout.addWidget(self.petri_view, stretch=1)

        splitter.addWidget(top_pane)

        # --- Bottom Pane: Soundness + 4 Quality Metrics + Diagnostics/Interpretation ---
        bot_scroll = QScrollArea()
        bot_scroll.setWidgetResizable(True)
        bot_scroll.setFrameShape(QFrame.NoFrame)
        bot_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        bot_pane = QWidget()
        bot_pane.setStyleSheet("background: transparent;")
        bp_layout = QVBoxLayout(bot_pane)
        bp_layout.setContentsMargins(0, 8, 0, 0)
        bp_layout.setSpacing(10)

        m_cards_row = QHBoxLayout()
        m_cards_row.setSpacing(12)
        self.card_disc_soundness = KartuAngka(value="—", label="Correctness (Soundness)", height=88)
        self.card_disc_fitness = KartuAngka(value="—", label="Fitness (log_fitness)", height=88)
        self.card_disc_precision = KartuAngka(value="—", label="Precision (TBR)", height=88)
        self.card_disc_generalization = KartuAngka(value="—", label="Generalization (TBR)", height=88)
        self.card_disc_simplicity = KartuAngka(value="—", label="Simplicity", height=88)

        for card in (
            self.card_disc_soundness,
            self.card_disc_fitness,
            self.card_disc_precision,
            self.card_disc_generalization,
            self.card_disc_simplicity,
        ):
            card.setCursor(QCursor(Qt.ArrowCursor))
            m_cards_row.addWidget(card)
        bp_layout.addLayout(m_cards_row)

        diag_hdr = QHBoxLayout()
        lbl_diag_title = QLabel("Diagnostik Soundness dan Interpretasi Kualitas Model")
        lbl_diag_title.setStyleSheet(f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700;")
        diag_hdr.addWidget(lbl_diag_title)
        diag_hdr.addStretch()

        self.btn_disc_export_csv = QPushButton("Ekspor Metrik CSV")
        self.btn_disc_export_csv.setFixedHeight(28)
        self.btn_disc_export_csv.setEnabled(False)
        self.btn_disc_export_csv.clicked.connect(self._on_export_discovery_csv)
        diag_hdr.addWidget(self.btn_disc_export_csv)
        bp_layout.addLayout(diag_hdr)

        self.txt_disc_diag = QTextBrowser()
        self.txt_disc_diag.setMinimumHeight(90)
        self.txt_disc_diag.setStyleSheet(
            f"QTextBrowser {{ background-color: {BG_CARD}; color: {TEXT_PRIMARY}; "
            f"border: 1px solid {BORDER}; border-radius: 10px; padding: 10px; font-size: 13px; }}"
        )
        self.txt_disc_diag.setPlainText("Belum ada evaluasi model. Jalankan Discovery lalu Evaluasi Model untuk menampilkan soundness serta metrik fitness, precision, generalization, dan simplicity.")
        bp_layout.addWidget(self.txt_disc_diag, stretch=1)

        bot_scroll.setWidget(bot_pane)
        splitter.addWidget(bot_scroll)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([420, 220])
        layout.addWidget(splitter, stretch=1)

        return widget

    def _on_disc_algo_changed(self) -> None:
        algo = str(self.cmb_disc_algo.currentData() or "alpha")
        is_im = algo == "inductive"
        is_hm = algo == "heuristics"
        self.lbl_disc_thresh.setText("Dependency threshold:" if is_hm else "Noise threshold:")
        self.spn_disc_noise.setVisible(not is_hm)
        self.spn_disc_noise.setEnabled(is_im)
        self.spn_disc_dep.setVisible(is_hm)
        self.spn_disc_dep.setEnabled(is_hm)

    def _on_disc_scope_changed(self) -> None:
        is_sub = self.cmb_disc_scope.currentData() == "subset"
        self.spn_disc_subset.setVisible(is_sub)
        self.spn_disc_subset.setEnabled(is_sub)

    def _update_petri_stat_badges(self, res: Optional[DiscoveryRunResult]) -> None:
        if res is None:
            self.lbl_pn_places.setText("Place: —")
            self.lbl_pn_visible.setText("Visible transition: —")
            self.lbl_pn_silent.setText("Silent transition (tau): —")
            self.lbl_pn_arcs.setText("Arc: —")
        else:
            self.lbl_pn_places.setText(f"Place: {fmt_int(res.num_places)}")
            self.lbl_pn_visible.setText(f"Visible transition: {fmt_int(res.num_visible_transitions)}")
            self.lbl_pn_silent.setText(f"Silent transition (tau): {fmt_int(res.num_silent_transitions)}")
            self.lbl_pn_arcs.setText(f"Arc: {fmt_int(res.num_arcs)}")

    def _reset_discovery_state(self, message: str = "Muat berkas XES di tab Data lalu jalankan process discovery.") -> None:
        self.discovery_result = None
        self.badge_disc_status.set_status("idle", "Siap")
        self.pbar_disc.setValue(0)
        self.lbl_disc_meta.setText(message)
        self.box_disc_error.setVisible(False)
        self.lbl_disc_markings.setText("IM: — , FM: —")
        self._update_petri_stat_badges(None)
        self.petri_view.clear_canvas("Jalankan process discovery untuk menampilkan model Petri net.")
        self.btn_disc_eval.setEnabled(False)
        self.btn_disc_export_png.setEnabled(False)
        self.btn_disc_export_svg.setEnabled(False)
        self.btn_disc_export_csv.setEnabled(False)
        self._reset_discovery_metric_cards()
        self.txt_disc_diag.setPlainText(
            "Belum ada evaluasi model. Jalankan Discovery lalu Evaluasi Model untuk menampilkan soundness serta metrik fitness, precision, generalization, dan simplicity."
        )

    def _reset_discovery_metric_cards(self) -> None:
        self.card_disc_soundness.set_content("—", label="Correctness (Soundness)")
        self.card_disc_soundness.lbl_val.setStyleSheet(
            f"background: transparent; border: none; color: {TEXT_PRIMARY}; font-size: 24px; font-weight: 700;"
        )
        self.card_disc_fitness.set_content("—", label="Fitness (log_fitness)")
        self.card_disc_precision.set_content("—", label="Precision (TBR)")
        self.card_disc_generalization.set_content("—", label="Generalization (TBR)")
        self.card_disc_simplicity.set_content("—", label="Simplicity")

    def _set_discovery_controls_enabled(self, enabled: bool) -> None:
        self.btn_disc_run.setEnabled(enabled)
        self.btn_disc_both.setEnabled(enabled)
        self.cmb_disc_algo.setEnabled(enabled)
        self.cmb_disc_scope.setEnabled(enabled)
        algo = str(self.cmb_disc_algo.currentData() or "alpha")
        self.spn_disc_noise.setEnabled(enabled and algo == "inductive")
        self.spn_disc_dep.setEnabled(enabled and algo == "heuristics")
        self.spn_disc_subset.setEnabled(enabled and self.cmb_disc_scope.currentData() == "subset")
        if enabled:
            has_model = self.discovery_result is not None and self.discovery_result.net is not None
            self.btn_disc_eval.setEnabled(has_model)
            self.btn_disc_export_png.setEnabled(self.petri_view.has_model())
            self.btn_disc_export_svg.setEnabled(self.petri_view.has_model())
            self.btn_disc_export_csv.setEnabled(has_model)
        else:
            self.btn_disc_eval.setEnabled(False)
            self.btn_disc_export_png.setEnabled(False)
            self.btn_disc_export_svg.setEnabled(False)
            self.btn_disc_export_csv.setEnabled(False)

    def _start_discovery_worker(self, mode: str) -> None:
        if not self.bundle:
            QMessageBox.warning(self, "Belum Ada Event Log", "Silakan muat berkas XES di tab Data terlebih dahulu.")
            return
        if self.discovery_worker is not None and self.discovery_worker.isRunning():
            return

        if mode in ("discover", "both"):
            # Prevent stale results from appearing if the new run fails
            self.discovery_result = None
            self.petri_view.clear_canvas("Memproses process discovery...")
            self.lbl_disc_markings.setText("IM: — , FM: —")
            self._update_petri_stat_badges(None)
            self._reset_discovery_metric_cards()
            self.txt_disc_diag.setPlainText("Sedang memproses model proses...")
        elif mode == "evaluate":
            if self.discovery_result is None:
                QMessageBox.warning(self, "Belum Ada Model", "Jalankan process discovery terlebih dahulu.")
                return
            self._reset_discovery_metric_cards()
            self.txt_disc_diag.setPlainText("Sedang mengevaluasi soundness dan kualitas model...")

        algo = str(self.cmb_disc_algo.currentData() or "alpha")
        noise = float(self.spn_disc_noise.value())
        dep_thresh = float(self.spn_disc_dep.value())
        max_cases = int(self.spn_disc_subset.value()) if self.cmb_disc_scope.currentData() == "subset" else None

        self.box_disc_error.setVisible(False)
        self.badge_disc_status.set_status("busy", "Memproses...")
        self.pbar_disc.setValue(5)
        self.lbl_disc_meta.setText("Memulai eksekusi PM4Py...")
        self._set_discovery_controls_enabled(False)

        self.discovery_worker = DiscoveryWorker(
            mode=mode,
            context=self.bundle.context,
            algorithm=algo,
            noise_threshold=noise,
            dependency_threshold=dep_thresh,
            max_cases=max_cases,
            existing_result=self.discovery_result,
        )
        self.discovery_worker.progress_changed.connect(self._on_discovery_progress)
        self.discovery_worker.finished_discovery.connect(self._on_discovery_finished)
        self.discovery_worker.failed_error.connect(self._on_discovery_failed)
        self.discovery_worker.start()

    def _on_discovery_progress(self, pct: int, msg: str) -> None:
        self.pbar_disc.setValue(pct)
        self.lbl_disc_meta.setText(msg)

    def _on_discovery_failed(self, err_msg: str) -> None:
        self.discovery_result = None
        self.petri_view.clear_canvas("Proses discovery atau evaluasi gagal.")
        self.lbl_disc_markings.setText("IM: — , FM: —")
        self._update_petri_stat_badges(None)
        self._reset_discovery_metric_cards()
        self.badge_disc_status.set_status("failed", "✕ Gagal")
        self.pbar_disc.setValue(0)
        self.lbl_disc_meta.setText("Eksekusi gagal. Lihat rincian kesalahan di bawah.")
        self.lbl_disc_err.setText(err_msg)
        self.box_disc_error.setVisible(True)
        self.txt_disc_diag.setPlainText(f"Gagal memproses model:\n{err_msg}")
        self._set_discovery_controls_enabled(True)
        QMessageBox.critical(self, "Kesalahan Process Discovery", err_msg.splitlines()[0])

    def _on_discovery_finished(self, result: DiscoveryRunResult) -> None:
        self.discovery_result = result
        self.box_disc_error.setVisible(False)
        self.badge_disc_status.set_status("valid", "✓ Selesai")
        self.pbar_disc.setValue(100)

        # Render Petri net if model is not yet rendered or a fresh run completed
        self.petri_view.render_petri_net(result.net, result.initial_marking, result.final_marking)
        self.lbl_disc_markings.setText(
            f"IM: {result.initial_marking_text} , FM: {result.final_marking_text}"
        )

        self._render_discovery_result()
        self._set_discovery_controls_enabled(True)

    def _render_discovery_result(self) -> None:
        res = self.discovery_result
        if res is None:
            return
        p = 4 if self.f02_precision == 4 else 4

        if res.algorithm_key == "alpha":
            param_txt = "default"
        elif res.algorithm_key == "inductive":
            param_txt = f"noise_threshold={res.parameters.get('noise_threshold', 0.0):.2f}"
        else:
            param_txt = f"dependency_threshold={res.parameters.get('dependency_threshold', 0.5):.2f}"
        eval_t_txt = (
            f", evaluasi {fmt_num(res.evaluation_time_seconds, 2)} dtk"
            if res.evaluation_time_seconds is not None
            else ""
        )
        self._update_petri_stat_badges(res)
        self.lbl_disc_meta.setText(
            f"{res.algorithm_name} ({param_txt}), {res.subset_label}, "
            f"{fmt_int(res.evaluated_events)} event, {fmt_int(res.evaluated_activities)} aktivitas, "
            f"PM4Py {res.pm4py_version}, discovery {fmt_num(res.discovery_time_seconds, 3)} dtk{eval_t_txt}, "
            f"{res.num_places} place, {res.num_visible_transitions} visible transition, "
            f"{res.num_silent_transitions} silent transition (tau), {res.num_arcs} arc."
        )

        # Update soundness & 4 quality metric cards
        s = res.soundness
        self.card_disc_soundness.set_content(s.display_label(), label="Correctness (Soundness)")
        if s.status == "sound":
            s_color = GREEN
        elif s.status == "not_sound":
            s_color = RED
        elif s.status == "na":
            s_color = AMBER_TEXT
        else:
            s_color = TEXT_PRIMARY
        self.card_disc_soundness.lbl_val.setStyleSheet(
            f"background: transparent; border: none; color: {s_color}; font-size: 24px; font-weight: 700;"
        )

        self.card_disc_fitness.set_content(res.fitness.display_value(p), label="Fitness (log_fitness)")
        self.card_disc_precision.set_content(res.precision.display_value(p), label="Precision (TBR)")
        self.card_disc_generalization.set_content(res.generalization.display_value(p), label="Generalization (TBR)")
        self.card_disc_simplicity.set_content(res.simplicity.display_value(p), label="Simplicity")

        if res.evaluation_time_seconds is None and s.status == "pending":
            self.txt_disc_diag.setPlainText(
                f"Model {res.algorithm_name} selesai ditemukan ({res.num_places} place, "
                f"{res.num_visible_transitions} visible transition, {res.num_silent_transitions} silent transition [tau], {res.num_arcs} arc).\n"
                f"Klik 'Evaluasi Model' untuk menjalankan pemeriksaan soundness dan empat metrik kualitas PM4Py."
            )
        else:
            diag_block = "\n".join(f"- {d}" for d in s.diagnostics_summary) if s.diagnostics_summary else "-"
            interp = build_metric_interpretation(res)
            self.txt_disc_diag.setPlainText(
                f"Diagnostik Soundness ({s.display_label()}):\n{diag_block}\n\n"
                f"Ringkasan Interpretasi Metrik:\n{interp}"
            )

    def _on_export_petri_png(self) -> None:
        if not self.discovery_result or not self.petri_view.has_model():
            QMessageBox.warning(self, "Belum Ada Model", "Jalankan process discovery terlebih dahulu.")
            return
        base = os.path.splitext(self.discovery_result.source_file_name)[0].replace(" ", "_").lower()
        default_name = f"petri_net_{base}_{self.discovery_result.algorithm_key}.png"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor Gambar Petri Net (PNG)", default_name, "PNG Image (*.png)")
        if not path:
            return
        try:
            self.petri_view.export_png(path, scale=2.0)
            QMessageBox.information(self, "Ekspor Berhasil", f"Gambar Petri net disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor PNG Gagal", str(exc))

    def _on_export_petri_svg(self) -> None:
        if not self.discovery_result or not self.petri_view.has_model():
            QMessageBox.warning(self, "Belum Ada Model", "Jalankan process discovery terlebih dahulu.")
            return
        base = os.path.splitext(self.discovery_result.source_file_name)[0].replace(" ", "_").lower()
        default_name = f"petri_net_{base}_{self.discovery_result.algorithm_key}.svg"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor Gambar Petri Net (SVG)", default_name, "SVG Vector (*.svg)")
        if not path:
            return
        try:
            self.petri_view.export_svg(path)
            QMessageBox.information(self, "Ekspor Berhasil", f"Gambar vektor Petri net disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor SVG Gagal", str(exc))

    def _on_export_discovery_csv(self) -> None:
        if not self.discovery_result:
            QMessageBox.warning(self, "Belum Ada Model", "Jalankan process discovery terlebih dahulu.")
            return
        base = os.path.splitext(self.discovery_result.source_file_name)[0].replace(" ", "_").lower()
        default_name = f"discovery_metrics_{base}_{self.discovery_result.algorithm_key}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Ekspor Metrik Discovery (CSV)", default_name, "CSV Files (*.csv)")
        if not path:
            return
        try:
            export_discovery_metrics_csv(path, self.discovery_result)
            QMessageBox.information(self, "Ekspor Berhasil", f"Metrik process discovery disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor CSV Gagal", str(exc))

    # ------------------------------------------------------------------
    # TAB 2: MAP (DISCO-STYLE DFG + PROCESS ANIMATION + SECONDARY METRICS)
    # ------------------------------------------------------------------
    def _create_tab_map(self) -> QWidget:
        widget = QWidget()
        root = QVBoxLayout(widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        toolbar = QFrame()
        toolbar.setObjectName("MapToolbar")
        toolbar.setFixedHeight(50)
        toolbar.setStyleSheet(
            f"QFrame#MapToolbar {{ background-color: {BG_CARD}; border-bottom: 1px solid {BORDER}; }}"
        )
        tb_l = QHBoxLayout(toolbar)
        tb_l.setContentsMargins(20, 0, 20, 0)
        tb_l.setSpacing(12)

        lbl_z = QLabel("Zoom:")
        lbl_z.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px; font-weight: 600;")
        tb_l.addWidget(lbl_z)

        self.slider_map_zoom = QSlider(Qt.Horizontal)
        self.slider_map_zoom.setRange(25, 200)
        self.slider_map_zoom.setValue(100)
        self.slider_map_zoom.setFixedWidth(150)
        self.slider_map_zoom.valueChanged.connect(self._on_map_zoom_changed)
        tb_l.addWidget(self.slider_map_zoom)

        self.lbl_map_zoom = QLabel("100%")
        self.lbl_map_zoom.setFixedWidth(44)
        self.lbl_map_zoom.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 600;")
        tb_l.addWidget(self.lbl_map_zoom)

        btn_fit_map = QPushButton("Fit")
        btn_fit_map.setFixedHeight(30)
        btn_fit_map.clicked.connect(self._fit_map_zoom)
        tb_l.addWidget(btn_fit_map)

        btn_reset_zoom = QPushButton("100%")
        btn_reset_zoom.setFixedHeight(30)
        btn_reset_zoom.clicked.connect(lambda: self.slider_map_zoom.setValue(100))
        tb_l.addWidget(btn_reset_zoom)

        tb_l.addStretch()

        self.map_search = QLineEdit()
        self.map_search.setMinimumWidth(140)
        self.map_search.setMaximumWidth(250)
        self.map_search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.map_search.setPlaceholderText("Cari aktivitas di peta...")
        self.map_search.textChanged.connect(lambda _: self._render_tab_map())
        tb_l.addWidget(self.map_search)

        self.btn_map_filter = QPushButton("Filter && Kueri")
        self.btn_map_filter.setFixedHeight(32)
        self.btn_map_filter.setStyleSheet(
            f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; "
            f"border-radius: 8px; padding: 0 14px; font-weight: 600; font-size: 13px; }} "
            f"QPushButton:hover {{ background-color: #16307A; }}"
        )
        self.btn_map_filter.clicked.connect(lambda: self._open_filter_workbench())
        tb_l.addWidget(self.btn_map_filter)

        root.addWidget(toolbar)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        canvas_wrap = QVBoxLayout()
        canvas_wrap.setContentsMargins(0, 0, 0, 0)
        canvas_wrap.setSpacing(0)

        self.dfg_view = DfgGraphicsView()
        self.dfg_view.node_selected.connect(self._on_map_node_selected)
        canvas_wrap.addWidget(self.dfg_view, stretch=1)

        map_footer = QFrame()
        map_footer.setObjectName("MapFooter")
        map_footer.setFixedHeight(44)
        map_footer.setStyleSheet(
            f"QFrame#MapFooter {{ background-color: {BG_CARD}; border-top: 1px solid {BORDER}; }}"
        )
        mf_l = QHBoxLayout(map_footer)
        mf_l.setContentsMargins(16, 0, 16, 0)
        mf_l.setSpacing(10)

        self.btn_map_anim = QPushButton("▶ Animasi")
        self.btn_map_anim.setFixedHeight(28)
        self.btn_map_anim.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_map_anim.setStyleSheet(
            f"QPushButton {{ background-color: {BG_SURFACE_MUTED}; color: {NAVY}; border: 1px solid {BORDER}; "
            f"border-radius: 6px; padding: 0 12px; font-weight: 700; font-size: 12px; }}"
        )
        self.btn_map_anim.clicked.connect(self._toggle_map_animation)
        mf_l.addWidget(self.btn_map_anim)

        self.slider_map_anim = QSlider(Qt.Horizontal)
        self.slider_map_anim.setRange(0, 1000)
        self.slider_map_anim.setValue(0)
        self.slider_map_anim.setMinimumWidth(100)
        self.slider_map_anim.setMaximumWidth(180)
        self.slider_map_anim.valueChanged.connect(self._on_map_anim_scrub)
        mf_l.addWidget(self.slider_map_anim)

        self.cmb_map_speed = QComboBox()
        self.cmb_map_speed.addItems(["1x", "2x", "5x"])
        self.cmb_map_speed.setFixedHeight(28)
        _setup_combo_box(self.cmb_map_speed, min_width=76)
        mf_l.addWidget(self.cmb_map_speed)

        self.lbl_map_anim_time = QLabel("Siap animasi")
        self.lbl_map_anim_time.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        mf_l.addWidget(self.lbl_map_anim_time)

        self.lbl_map_status = QLabel("Klik node untuk rincian atau saring kasus.")
        self.lbl_map_status.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        mf_l.addWidget(self.lbl_map_status, stretch=1)

        self.btn_map_filter_selected = QPushButton("Saring ke Log Aktif")
        self.btn_map_filter_selected.setFixedHeight(28)
        self.btn_map_filter_selected.setVisible(False)
        self.btn_map_filter_selected.clicked.connect(self._filter_selected_map_activity)
        mf_l.addWidget(self.btn_map_filter_selected)
        canvas_wrap.addWidget(map_footer)

        body.addLayout(canvas_wrap, stretch=1)

        detail_scroll = QScrollArea()
        detail_scroll.setFixedWidth(258)
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setFrameShape(QFrame.NoFrame)
        detail_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        detail_scroll.setStyleSheet(f"QScrollArea {{ background-color: {BG_CARD}; border-left: 1px solid {BORDER}; }}")

        detail_panel = QFrame()
        detail_panel.setObjectName("MapDetailPanel")
        detail_panel.setStyleSheet(
            f"QFrame#MapDetailPanel {{ background-color: {BG_CARD}; border: none; }}"
        )
        dp_l = QVBoxLayout(detail_panel)
        dp_l.setContentsMargins(16, 16, 16, 16)
        dp_l.setSpacing(12)

        lbl_det_hdr = QLabel("Detail Peta Proses")
        lbl_det_hdr.setStyleSheet(f"font-size: 15px; font-weight: 700; color: {TEXT_PRIMARY};")
        dp_l.addWidget(lbl_det_hdr)

        sliders_row = QHBoxLayout()
        sliders_row.setSpacing(20)

        col_act = QVBoxLayout()
        col_act.setAlignment(Qt.AlignHCenter)
        lbl_a_hdr = QLabel("Aktivitas")
        lbl_a_hdr.setAlignment(Qt.AlignCenter)
        lbl_a_hdr.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {TEXT_MUTED};")
        col_act.addWidget(lbl_a_hdr)
        self.slider_map_acts = QSlider(Qt.Vertical)
        self.slider_map_acts.setRange(5, 100)
        self.slider_map_acts.setValue(100)
        self.slider_map_acts.setFixedHeight(165)
        self.slider_map_acts.valueChanged.connect(self._on_map_sliders_changed)
        col_act.addWidget(self.slider_map_acts, alignment=Qt.AlignHCenter)
        self.lbl_map_acts_val = QLabel("100%")
        self.lbl_map_acts_val.setAlignment(Qt.AlignCenter)
        self.lbl_map_acts_val.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {TEXT_PRIMARY};")
        col_act.addWidget(self.lbl_map_acts_val)
        sliders_row.addLayout(col_act)

        col_path = QVBoxLayout()
        col_path.setAlignment(Qt.AlignHCenter)
        lbl_p_hdr = QLabel("Jalur")
        lbl_p_hdr.setAlignment(Qt.AlignCenter)
        lbl_p_hdr.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {TEXT_MUTED};")
        col_path.addWidget(lbl_p_hdr)
        self.slider_map_paths = QSlider(Qt.Vertical)
        self.slider_map_paths.setRange(0, 100)
        self.slider_map_paths.setValue(35)
        self.slider_map_paths.setFixedHeight(165)
        self.slider_map_paths.valueChanged.connect(self._on_map_sliders_changed)
        col_path.addWidget(self.slider_map_paths, alignment=Qt.AlignHCenter)
        self.lbl_map_paths_val = QLabel("35%")
        self.lbl_map_paths_val.setAlignment(Qt.AlignCenter)
        self.lbl_map_paths_val.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {TEXT_PRIMARY};")
        col_path.addWidget(self.lbl_map_paths_val)
        sliders_row.addLayout(col_path)

        dp_l.addLayout(sliders_row)

        div_m = QFrame()
        div_m.setFixedHeight(1)
        div_m.setStyleSheet(f"background-color: {BORDER}; border: none;")
        dp_l.addWidget(div_m)

        lbl_metric_hdr = QLabel("Metrik Peta (DFG)")
        lbl_metric_hdr.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {TEXT_PRIMARY};")
        dp_l.addWidget(lbl_metric_hdr)

        self.btn_map_freq = QPushButton("Frekuensi")
        self.btn_map_freq.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_map_freq.clicked.connect(lambda: self._set_map_metric("freq"))
        dp_l.addWidget(self.btn_map_freq)

        self.btn_map_perf = QPushButton("Performa")
        self.btn_map_perf.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_map_perf.clicked.connect(lambda: self._set_map_metric("perf"))
        dp_l.addWidget(self.btn_map_perf)

        self.cmb_map_metric = QComboBox()
        self.cmb_map_metric.addItems([
            "Absolut (Event)",
            "Frekuensi Case",
            "Rata-rata Durasi",
            "Median Durasi",
        ])
        _setup_combo_box(self.cmb_map_metric, min_width=185)
        self.cmb_map_metric.currentIndexChanged.connect(self._on_map_metric_combo_changed)
        dp_l.addWidget(self.cmb_map_metric)

        self.chk_map_secondary = QCheckBox("Tampilkan metrik sekunder")
        self.chk_map_secondary.setStyleSheet(f"font-size: 12px; color: {TEXT_PRIMARY};")
        self.chk_map_secondary.stateChanged.connect(lambda _: self._render_tab_map())
        dp_l.addWidget(self.chk_map_secondary)

        self.lbl_map_counts = QLabel("Menampilkan — aktivitas, — jalur")
        self.lbl_map_counts.setWordWrap(True)
        self.lbl_map_counts.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        dp_l.addWidget(self.lbl_map_counts)

        dp_l.addStretch()
        detail_scroll.setWidget(detail_panel)
        body.addWidget(detail_scroll)

        root.addLayout(body, stretch=1)
        self._selected_map_activity: str = ""
        self._update_map_metric_buttons()
        return widget

    def _on_map_zoom_changed(self, val: int) -> None:
        self.lbl_map_zoom.setText(f"{val}%")
        self.dfg_view.set_zoom_pct(val)

    def _on_map_sliders_changed(self) -> None:
        self.lbl_map_acts_val.setText(f"{self.slider_map_acts.value()}%")
        self.lbl_map_paths_val.setText(f"{self.slider_map_paths.value()}%")
        self._render_tab_map()

    def _on_map_metric_combo_changed(self, idx: int) -> None:
        modes = ["freq_event", "freq_case", "perf_mean", "perf_median"]
        self.map_metric_mode = modes[idx] if 0 <= idx < len(modes) else "freq_event"
        self._update_map_metric_buttons()
        self._render_tab_map()

    def _set_map_metric(self, mode: str) -> None:
        mapping = {
            "freq": ("freq_event", 0),
            "freq_event": ("freq_event", 0),
            "freq_case": ("freq_case", 1),
            "perf": ("perf_mean", 2),
            "perf_mean": ("perf_mean", 2),
            "perf_median": ("perf_median", 3),
        }
        norm_mode, cmb_idx = mapping.get(mode, ("freq_event", 0))
        self.map_metric_mode = norm_mode
        self.cmb_map_metric.blockSignals(True)
        self.cmb_map_metric.setCurrentIndex(cmb_idx)
        self.cmb_map_metric.blockSignals(False)
        self._update_map_metric_buttons()
        self._render_tab_map()

    def _update_map_metric_buttons(self) -> None:
        is_perf = self.map_metric_mode.startswith("perf")
        for btn, active in ((self.btn_map_freq, not is_perf), (self.btn_map_perf, is_perf)):
            if active:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: 1px solid {NAVY}; "
                    f"border-radius: 8px; padding: 6px 12px; font-weight: 700; font-size: 12px; text-align: left; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {BG_SURFACE_MUTED}; color: {TEXT_PRIMARY}; border: 1px solid {BORDER}; "
                    f"border-radius: 8px; padding: 6px 12px; font-weight: 500; font-size: 12px; text-align: left; }} "
                    f"QPushButton:hover {{ background-color: {SELECTION_BG}; }}"
                )

    def _toggle_map_animation(self) -> None:
        if not self.bundle or not self.bundle.anim_timeline or not self.bundle.anim_timeline.segments:
            return
        if self._anim_playing:
            self._stop_map_animation()
        else:
            if self._anim_progress >= 0.995:
                self._anim_progress = 0.0
            self._anim_playing = True
            self.btn_map_anim.setText("⏸ Jeda")
            self._anim_timer.start()

    def _stop_map_animation(self) -> None:
        self._anim_playing = False
        self._anim_timer.stop()
        if hasattr(self, "btn_map_anim"):
            self.btn_map_anim.setText("▶ Animasi")
        if hasattr(self, "dfg_view"):
            self.dfg_view.clear_animation_tokens()

    def _on_map_anim_tick(self) -> None:
        if not self.bundle or not self.bundle.anim_timeline:
            self._stop_map_animation()
            return
        spd_mult = [1.0, 2.0, 5.0][self.cmb_map_speed.currentIndex()] if hasattr(self, "cmb_map_speed") else 1.0
        self._anim_progress += 0.004 * spd_mult
        if self._anim_progress > 1.0:
            self._anim_progress = 0.0
        self.slider_map_anim.blockSignals(True)
        self.slider_map_anim.setValue(int(self._anim_progress * 1000))
        self.slider_map_anim.blockSignals(False)
        self._render_anim_frame()

    def _on_map_anim_scrub(self, val: int) -> None:
        self._anim_progress = val / 1000.0
        self._render_anim_frame()

    def _render_anim_frame(self) -> None:
        if not self.bundle or not self.bundle.anim_timeline:
            return
        atl = self.bundle.anim_timeline
        cnt = self.dfg_view.update_animation_frame(atl.segments, self._anim_progress)
        pct_i = int(round(self._anim_progress * 100))
        self.lbl_map_anim_time.setText(f"{pct_i}% ({cnt} token)")

    def _on_map_node_selected(self, act_name: str) -> None:
        self._selected_map_activity = act_name
        if self.bundle and self.bundle.dfg:
            match = next((n for n in self.bundle.dfg.nodes if n["activity"] == act_name), None)
            if match:
                self.lbl_map_status.setText(
                    f"Dipilih: {act_name} — {fmt_int(match['event_count'])} ev, "
                    f"{fmt_int(match['case_count'])} case"
                )
                self.btn_map_filter_selected.setVisible(True)
                return
        self.lbl_map_status.setText(f"Dipilih: {act_name}")
        self.btn_map_filter_selected.setVisible(bool(act_name))

    def _fit_map_zoom(self) -> None:
        pct = self.dfg_view.fit_to_view()
        self.slider_map_zoom.blockSignals(True)
        self.slider_map_zoom.setValue(pct)
        self.slider_map_zoom.blockSignals(False)
        self.lbl_map_zoom.setText(f"{pct}%")

    def _filter_selected_map_activity(self) -> None:
        if not self._selected_map_activity or not self.bundle:
            return
        self._open_filter_workbench(preset="custom", activity_a=self._selected_map_activity)

    def _render_tab_map(self) -> None:
        b = self.bundle
        if not b or not b.dfg:
            return
        self._stop_map_animation()
        n_nodes, n_edges = self.dfg_view.render_dfg(
            b.dfg,
            act_pct=self.slider_map_acts.value(),
            path_pct=self.slider_map_paths.value(),
            metric_mode=self.map_metric_mode,
            search_query=self.map_search.text(),
            precision=self.f02_precision,
            show_secondary=self.chk_map_secondary.isChecked(),
        )
        self.lbl_map_counts.setText(
            f"Menampilkan {n_nodes} dari {len(b.dfg.nodes)} aktivitas, {n_edges} dari {len(b.dfg.edges)} jalur."
        )

    # ------------------------------------------------------------------
    # TAB 3: STATISTICS (DISCO SIDEBAR + OVERVIEW / ACTIVITY / RESOURCE / FILTER & KUERI)
    # ------------------------------------------------------------------
    def _create_tab_statistics(self) -> QWidget:
        widget = QWidget()
        root = QHBoxLayout(widget)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("StatsSidebar")
        sidebar.setFixedWidth(205)
        sidebar.setStyleSheet(
            f"QFrame#StatsSidebar {{ background-color: {BG_CARD}; border-right: 1px solid {BORDER}; }}"
        )
        sb_l = QVBoxLayout(sidebar)
        sb_l.setContentsMargins(14, 18, 14, 18)
        sb_l.setSpacing(8)

        lbl_sb_hdr = QLabel("Tampilan Statistik")
        lbl_sb_hdr.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 700; padding-left: 6px;")
        sb_l.addWidget(lbl_sb_hdr)

        self.stats_nav_buttons: List[QPushButton] = []
        nav_defs = [
            ("Ringkasan", "Statistik global log"),
            ("Aktivitas", "Kelas aktivitas"),
            ("Resource", "Beban kerja resource"),
            ("Filter && Kueri", "Kueri kasus && filter"),
        ]
        for idx, (title_txt, sub_txt) in enumerate(nav_defs):
            btn = QPushButton(f"{title_txt}\n{sub_txt}")
            btn.setFixedHeight(54)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.clicked.connect(lambda _, i=idx: self._select_stats_view(i))
            self.stats_nav_buttons.append(btn)
            sb_l.addWidget(btn)

        sb_l.addStretch()
        root.addWidget(sidebar)

        self.stats_stack = QStackedWidget()
        self.stats_stack.setStyleSheet(f"background-color: {BG_CANVAS};")

        self.stats_page_overview = self._build_stats_overview_page()
        self.stats_page_activity = self._build_stats_activity_page()
        self.stats_page_resource = self._build_stats_resource_page()
        self.stats_page_filter = self._build_stats_filter_page()

        self.stats_stack.addWidget(self.stats_page_overview)
        self.stats_stack.addWidget(self.stats_page_activity)
        self.stats_stack.addWidget(self.stats_page_resource)
        self.stats_stack.addWidget(self.stats_page_filter)

        root.addWidget(self.stats_stack, stretch=1)
        self._select_stats_view(0)
        return widget

    def _build_stats_overview_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        hdr_row = QHBoxLayout()
        lbl_h = QLabel("Ringkasan Statistik Global")
        lbl_h.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        hdr_row.addWidget(lbl_h)
        hdr_row.addStretch()
        btn_go_filter = QPushButton("Filter && Kueri")
        btn_go_filter.setStyleSheet(
            f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }}"
        )
        btn_go_filter.clicked.connect(lambda: self._select_stats_view(3))
        hdr_row.addWidget(btn_go_filter)
        layout.addLayout(hdr_row)

        top_box = QFrame()
        top_box.setObjectName("StatsOverviewTop")
        top_box.setStyleSheet(
            f"QFrame#StatsOverviewTop {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}"
        )
        top_l = QHBoxLayout(top_box)
        top_l.setContentsMargins(14, 14, 14, 14)
        top_l.setSpacing(14)

        chart_pills_col = QVBoxLayout()
        chart_pills_col.setSpacing(6)
        self.stats_chart_buttons: List[QPushButton] = []
        chart_labels = [
            "Event dari waktu ke waktu",
            "Case aktif per waktu",
            "Varian case",
            "Event per case",
            "Durasi case",
            "Utilisasi resource",
        ]
        for idx, c_lbl in enumerate(chart_labels):
            b = QPushButton(c_lbl)
            b.setFixedWidth(165)
            b.setFixedHeight(32)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.clicked.connect(lambda _, ci=idx: self._select_stats_chart(ci))
            self.stats_chart_buttons.append(b)
            chart_pills_col.addWidget(b)
        chart_pills_col.addStretch()
        top_l.addLayout(chart_pills_col)

        self.stats_chart = StatsChartWidget()
        top_l.addWidget(self.stats_chart, stretch=1)

        g_col = QFrame()
        g_col.setFixedWidth(255)
        g_col.setStyleSheet(f"background: transparent; border-left: 1px solid {BORDER}; padding-left: 10px;")
        gl = QGridLayout(g_col)
        gl.setContentsMargins(12, 0, 4, 0)
        gl.setVerticalSpacing(6)
        gl.setHorizontalSpacing(8)

        self.lbl_gs_vals: Dict[str, QLabel] = {}
        gs_rows = [
            ("events", "Event"),
            ("cases", "Case"),
            ("activities", "Aktivitas"),
            ("resources", "Resource"),
            ("median", "Median durasi"),
            ("mean", "Rata-rata durasi"),
            ("start", "Mulai"),
            ("end", "Selesai"),
        ]
        for r_idx, (key, title_k) in enumerate(gs_rows):
            lk = QLabel(title_k)
            lk.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
            lv = QLabel("—")
            lv.setMinimumWidth(115)
            lv.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lv.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px; font-weight: 700;")
            gl.addWidget(lk, r_idx, 0)
            gl.addWidget(lv, r_idx, 1)
            self.lbl_gs_vals[key] = lv
        top_l.addWidget(g_col)

        ov_splitter = QSplitter(Qt.Vertical)
        ov_splitter.setChildrenCollapsible(False)
        ov_splitter.setHandleWidth(6)
        top_box.setMinimumHeight(180)
        ov_splitter.addWidget(top_box)

        sub_pane = QWidget()
        sub_pane.setMinimumHeight(170)
        sp_l = QVBoxLayout(sub_pane)
        sp_l.setContentsMargins(0, 4, 0, 0)
        sp_l.setSpacing(8)

        sub_bar = QHBoxLayout()
        sub_bar.setSpacing(8)
        self.btn_stats_cases = QPushButton("Cases")
        self.btn_stats_cases.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_stats_cases.clicked.connect(lambda: self._select_stats_sub_mode("cases"))
        sub_bar.addWidget(self.btn_stats_cases)

        self.btn_stats_variants = QPushButton("Variants")
        self.btn_stats_variants.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_stats_variants.clicked.connect(lambda: self._select_stats_sub_mode("variants"))
        sub_bar.addWidget(self.btn_stats_variants)

        sub_bar.addStretch()

        self.stats_sub_search = QLineEdit()
        self.stats_sub_search.setMinimumWidth(140)
        self.stats_sub_search.setMaximumWidth(230)
        self.stats_sub_search.setPlaceholderText("Cari Case ID / Varian...")
        self._stats_sub_timer = QTimer(self)
        self._stats_sub_timer.setSingleShot(True)
        self._stats_sub_timer.setInterval(180)
        self._stats_sub_timer.timeout.connect(self._render_stats_sub_table)
        self.stats_sub_search.textChanged.connect(lambda _: self._stats_sub_timer.start())
        sub_bar.addWidget(self.stats_sub_search)

        sp_l.addLayout(sub_bar)

        self.table_stats_sub = QTableView()
        self.table_stats_sub.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_stats_sub.horizontalHeader().setStretchLastSection(True)
        self.table_stats_sub.verticalHeader().setVisible(False)
        self.table_stats_sub.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_stats_sub.setItemDelegateForColumn(1, InlineBarDelegate(self.table_stats_sub))
        self.table_stats_sub.setItemDelegateForColumn(5, InlineBarDelegate(self.table_stats_sub))
        self.table_stats_sub.doubleClicked.connect(self._on_stats_sub_double_clicked)
        sp_l.addWidget(self.table_stats_sub, stretch=1)

        ov_splitter.addWidget(sub_pane)
        ov_splitter.setStretchFactor(0, 3)
        ov_splitter.setStretchFactor(1, 3)
        ov_splitter.setSizes([310, 260])
        layout.addWidget(ov_splitter, stretch=1)

        self._update_stats_chart_buttons()
        self._update_stats_sub_buttons()
        return page

    def _build_stats_activity_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        self.lbl_stats_act_info = QLabel("Kelas Aktivitas")
        self.lbl_stats_act_info.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        top.addWidget(self.lbl_stats_act_info)
        top.addStretch()
        self.stats_act_search = QLineEdit()
        self.stats_act_search.setFixedWidth(240)
        self.stats_act_search.setPlaceholderText("Cari nama aktivitas...")
        self.stats_act_search.textChanged.connect(lambda _: self._render_stats_activity_table())
        top.addWidget(self.stats_act_search)
        layout.addLayout(top)

        self.table_stats_acts = QTableView()
        self.table_stats_acts.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_stats_acts.horizontalHeader().setStretchLastSection(True)
        self.table_stats_acts.verticalHeader().setVisible(False)
        self.table_stats_acts.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_stats_acts.setItemDelegateForColumn(1, InlineBarDelegate(self.table_stats_acts))
        layout.addWidget(self.table_stats_acts, stretch=1)
        return page

    def _build_stats_resource_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        top = QHBoxLayout()
        self.lbl_stats_res_info = QLabel("Beban Kerja Resource")
        self.lbl_stats_res_info.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        top.addWidget(self.lbl_stats_res_info)
        top.addStretch()
        self.stats_res_search = QLineEdit()
        self.stats_res_search.setFixedWidth(240)
        self.stats_res_search.setPlaceholderText("Cari ID resource...")
        self.stats_res_search.textChanged.connect(lambda _: self._render_stats_resource_table())
        top.addWidget(self.stats_res_search)
        layout.addLayout(top)

        self.table_stats_res = QTableView()
        self.table_stats_res.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_stats_res.horizontalHeader().setStretchLastSection(True)
        self.table_stats_res.verticalHeader().setVisible(False)
        self.table_stats_res.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_stats_res.setItemDelegateForColumn(1, InlineBarDelegate(self.table_stats_res))
        layout.addWidget(self.table_stats_res, stretch=1)
        return page

    def _build_stats_filter_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        hdr_lbl = QLabel("Filter Kustom Event Log")
        hdr_lbl.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        layout.addWidget(hdr_lbl)

        self.custom_filter_bar = QFrame()
        self.custom_filter_bar.setObjectName("CustomFilterBar")
        self.custom_filter_bar.setStyleSheet(
            f"QFrame#CustomFilterBar {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        bar_v = QVBoxLayout(self.custom_filter_bar)
        bar_v.setContentsMargins(12, 10, 12, 10)
        bar_v.setSpacing(8)

        cf_top_widget = QWidget()
        cf_top_widget.setStyleSheet("background: transparent;")
        cf_l = FlowLayout(cf_top_widget, margin=0, h_spacing=10, v_spacing=8)

        self.cmb_custom_rule = QComboBox()
        for label_txt, rule_key in (
            ("Contains Activity", "contains"),
            ("Endpoint Activity (Akhir Trace)", "endpoint"),
            ("Repeated Activity (>= N kali)", "repeated_complete"),
            ("Same Resource (>= N kali)", "same_resource"),
            ("Eventually Follows (A -> B)", "eventually_follows"),
            ("Performance (Durasi Hari)", "performance"),
            ("Top Varian (Variation)", "top_variants"),
            ("Activity Filter (Custom String)", "activity_pattern"),
            ("Lifecycle Filter", "lifecycle"),
            ("Startpoint Activity (Awal Trace)", "startpoint"),
            ("Varian Tertentu (Variation)", "selected_variants"),
            ("Startpoint + Endpoint (AND)", "start_end"),
            ("Rentang Waktu Case (Timeframe)", "time_range"),
            ("Case Attribute Filter", "case_attribute"),
        ):
            self.cmb_custom_rule.addItem(label_txt, rule_key)
        _setup_combo_box(self.cmb_custom_rule, min_width=240)
        self.cmb_custom_rule.currentIndexChanged.connect(self._on_custom_rule_changed)
        cf_l.addWidget(self.cmb_custom_rule)

        self.cmb_custom_act_a = QComboBox()
        _setup_combo_box(self.cmb_custom_act_a, min_width=190)
        self.lbl_startpoint = QLabel("Awal (Startpoint)")
        self.lbl_startpoint.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 600;")
        cf_l.addWidget(self.lbl_startpoint)
        cf_l.addWidget(self.cmb_custom_act_a)

        self.lbl_custom_arrow = QLabel("->")
        self.lbl_custom_arrow.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px; font-weight: 700;")
        cf_l.addWidget(self.lbl_custom_arrow)

        self.cmb_custom_act_b = QComboBox()
        _setup_combo_box(self.cmb_custom_act_b, min_width=190)
        self.lbl_endpoint = QLabel("Akhir (Endpoint)")
        self.lbl_endpoint.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 600;")
        cf_l.addWidget(self.lbl_endpoint)
        cf_l.addWidget(self.cmb_custom_act_b)

        self.cmb_act_match_mode = QComboBox()
        self.cmb_act_match_mode.addItem("Berawalan (Starts with)", "starts_with")
        self.cmb_act_match_mode.addItem("Mengandung (Contains)", "contains")
        self.cmb_act_match_mode.addItem("Berakhiran (Ends with)", "ends_with")
        self.cmb_act_match_mode.addItem("Persis sama (Exact)", "exact")
        self.cmb_act_match_mode.addItem("Regex", "regex")
        _setup_combo_box(self.cmb_act_match_mode, min_width=185)
        cf_l.addWidget(self.cmb_act_match_mode)

        self.txt_custom_act_pattern = QLineEdit()
        self.txt_custom_act_pattern.setPlaceholderText("Contoh: A_ atau A_, O_")
        self.txt_custom_act_pattern.setMinimumWidth(200)
        self.txt_custom_act_pattern.returnPressed.connect(self._run_custom_filter)
        cf_l.addWidget(self.txt_custom_act_pattern)

        self.chk_act_case_sensitive = QCheckBox("Peka huruf")
        self.chk_act_case_sensitive.setChecked(False)
        self.chk_act_case_sensitive.setStyleSheet(f"QCheckBox {{ background: transparent; color: {TEXT_PRIMARY}; font-size: 13px; }}")
        cf_l.addWidget(self.chk_act_case_sensitive)

        self.cmb_filter_scope = QComboBox()
        self.cmb_filter_scope.addItem("Simpan event cocok", "keep_events")
        self.cmb_filter_scope.addItem("Kecualikan event cocok", "exclude_events")
        self.cmb_filter_scope.addItem("Simpan case yang memuat", "keep_cases")
        _setup_combo_box(self.cmb_filter_scope, min_width=195)
        cf_l.addWidget(self.cmb_filter_scope)

        self.cmb_custom_variant = QComboBox()
        _setup_combo_box(self.cmb_custom_variant, min_width=190)
        self.cmb_custom_variant.currentIndexChanged.connect(self._render_activity_case_stats)
        cf_l.addWidget(self.cmb_custom_variant)

        self.spn_custom_min = QSpinBox()
        self.spn_custom_min.setRange(1, 500)
        self.spn_custom_min.setValue(2)
        self.spn_custom_min.setPrefix("Min ")
        self.spn_custom_min.setSuffix("x")
        self.spn_custom_min.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; border-radius: 6px; padding: 4px 8px;"
        )
        cf_l.addWidget(self.spn_custom_min)

        self.spn_perf_min = QDoubleSpinBox()
        self.spn_perf_min.setRange(0.0, 9999.0)
        self.spn_perf_min.setValue(0.0)
        self.spn_perf_min.setDecimals(1)
        self.spn_perf_min.setPrefix("Min ")
        self.spn_perf_min.setSuffix(" hari")
        self.spn_perf_min.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; border-radius: 6px; padding: 4px 8px;"
        )
        cf_l.addWidget(self.spn_perf_min)

        self.spn_perf_max = QDoubleSpinBox()
        self.spn_perf_max.setRange(0.0, 99999.0)
        self.spn_perf_max.setValue(45.0)
        self.spn_perf_max.setDecimals(1)
        self.spn_perf_max.setPrefix("Maks ")
        self.spn_perf_max.setSuffix(" hari")
        self.spn_perf_max.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; border-radius: 6px; padding: 4px 8px;"
        )
        cf_l.addWidget(self.spn_perf_max)

        self.lbl_custom_date_from = QLabel("Mulai")
        self.lbl_custom_date_from.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")

        # Timeframe mode: which part of the case must fall within the date range
        self.cmb_time_mode = QComboBox()
        for mode_key, mode_label in (
            ("started", "Dimulai dalam rentang"),
            ("completed", "Selesai dalam rentang"),
            ("contained", "Seluruhnya dalam rentang"),
            ("intersecting", "Beririsan dengan rentang"),
        ):
            self.cmb_time_mode.addItem(mode_label, mode_key)
        self.cmb_time_mode.setToolTip(
            "Dimulai: tanggal event pertama case. Selesai: tanggal event terakhir. "
            "Seluruhnya: semua event berada dalam rentang. Beririsan: case aktif pada rentang. "
            "Semua tanggal memakai zona waktu asli pada berkas XES."
        )
        _setup_combo_box(self.cmb_time_mode, min_width=200)
        cf_l.addWidget(self.cmb_time_mode)

        # Month preset (fills the inclusive first and last day of the month)
        self.cmb_time_month = QComboBox()
        self.cmb_time_month.addItem("Rentang kustom", None)
        _setup_combo_box(self.cmb_time_month, min_width=170)
        self.cmb_time_month.currentIndexChanged.connect(self._on_time_month_preset_changed)
        cf_l.addWidget(self.cmb_time_month)

        cf_l.addWidget(self.lbl_custom_date_from)

        self.date_custom_from = QDateEdit()
        self.date_custom_from.setCalendarPopup(True)
        self.date_custom_from.setDisplayFormat("yyyy-MM-dd")
        self.date_custom_from.setDate(QDate.currentDate())
        self.date_custom_from.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; "
            "border-radius: 6px; padding: 4px 8px;"
        )
        cf_l.addWidget(self.date_custom_from)

        self.lbl_custom_date_to = QLabel("Sampai")
        self.lbl_custom_date_to.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
        cf_l.addWidget(self.lbl_custom_date_to)

        self.date_custom_to = QDateEdit()
        self.date_custom_to.setCalendarPopup(True)
        self.date_custom_to.setDisplayFormat("yyyy-MM-dd")
        self.date_custom_to.setDate(QDate.currentDate())
        self.date_custom_to.setStyleSheet(
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; "
            "border-radius: 6px; padding: 4px 8px;"
        )
        cf_l.addWidget(self.date_custom_to)
        self.date_custom_from.dateChanged.connect(self._on_time_dates_edited)
        self.date_custom_to.dateChanged.connect(self._on_time_dates_edited)

        # Case Attribute Filter controls (numeric range/exact/comparisons & categorical text)
        self._case_attr_infos: Dict[str, CaseAttributeInfo] = {}
        self.cmb_case_attr = QComboBox()
        _setup_combo_box(self.cmb_case_attr, min_width=190)
        self.cmb_case_attr.currentIndexChanged.connect(self._on_case_attr_changed)
        cf_l.addWidget(self.cmb_case_attr)

        self.cmb_case_attr_mode = QComboBox()
        _setup_combo_box(self.cmb_case_attr_mode, min_width=210)
        self.cmb_case_attr_mode.currentIndexChanged.connect(self._on_case_attr_mode_changed)
        cf_l.addWidget(self.cmb_case_attr_mode)

        self.lbl_case_attr_min = QLabel("Min")
        self.lbl_case_attr_min.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
        cf_l.addWidget(self.lbl_case_attr_min)

        spin_css = (
            f"background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid #CBD5E1; "
            "border-radius: 6px; padding: 4px 8px;"
        )
        self.spn_case_attr_min = QDoubleSpinBox()
        self.spn_case_attr_min.setRange(-1_000_000_000_000.0, 1_000_000_000_000.0)
        self.spn_case_attr_min.setDecimals(2)
        self.spn_case_attr_min.setSingleStep(1000.0)
        self.spn_case_attr_min.setMinimumWidth(130)
        self.spn_case_attr_min.setStyleSheet(spin_css)
        cf_l.addWidget(self.spn_case_attr_min)

        self.lbl_case_attr_max = QLabel("Sampai")
        self.lbl_case_attr_max.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 13px;")
        cf_l.addWidget(self.lbl_case_attr_max)

        self.spn_case_attr_max = QDoubleSpinBox()
        self.spn_case_attr_max.setRange(-1_000_000_000_000.0, 1_000_000_000_000.0)
        self.spn_case_attr_max.setDecimals(2)
        self.spn_case_attr_max.setSingleStep(1000.0)
        self.spn_case_attr_max.setMinimumWidth(130)
        self.spn_case_attr_max.setStyleSheet(spin_css)
        cf_l.addWidget(self.spn_case_attr_max)

        self.lbl_case_attr_empty = QLabel("Tidak ada atribut case numerik pada dataset ini.")
        self.lbl_case_attr_empty.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-style: italic;")
        cf_l.addWidget(self.lbl_case_attr_empty)

        self.chk_custom_complete = QCheckBox("Hanya complete")
        self.chk_custom_complete.setChecked(True)
        self.chk_custom_complete.setStyleSheet(f"QCheckBox {{ background: transparent; color: {TEXT_PRIMARY}; font-size: 13px; }}")
        cf_l.addWidget(self.chk_custom_complete)

        self.btn_run_custom_filter = QPushButton("Uji Filter")
        self.btn_run_custom_filter.setStyleSheet(
            f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 700; }}"
        )
        self.btn_run_custom_filter.clicked.connect(self._run_custom_filter)
        cf_l.addWidget(self.btn_run_custom_filter)

        bar_v.addWidget(cf_top_widget)

        # Dynamic dataset-driven Lifecycle selector box (visible for Lifecycle Filter)
        self.lifecycle_selector_box = QWidget()
        self.lifecycle_selector_box.setStyleSheet("background: transparent;")
        lc_box_l = QVBoxLayout(self.lifecycle_selector_box)
        lc_box_l.setContentsMargins(0, 4, 0, 0)
        lc_box_l.setSpacing(6)

        lc_hdr = QHBoxLayout()
        lc_hdr.setContentsMargins(0, 0, 0, 0)
        lc_hdr.setSpacing(8)
        lbl_lc_title = QLabel("Pilih Lifecycle dari Dataset:")
        lbl_lc_title.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 700;")
        lc_hdr.addWidget(lbl_lc_title)

        self.btn_lc_select_all = QPushButton("Pilih Semua")
        self.btn_lc_select_all.setFixedHeight(24)
        self.btn_lc_select_all.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_lc_select_all.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {BLUE_LINK}; border: none; border-radius: 12px; padding: 0 10px; font-size: 12px; font-weight: 600; }} "
            f"QPushButton:hover {{ background-color: #F1F5F9; }}"
        )
        self.btn_lc_select_all.clicked.connect(lambda: self._set_all_lifecycle_checkboxes(True))
        lc_hdr.addWidget(self.btn_lc_select_all)

        self.btn_lc_clear_all = QPushButton("Kosongkan")
        self.btn_lc_clear_all.setFixedHeight(24)
        self.btn_lc_clear_all.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_lc_clear_all.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {TEXT_MUTED}; border: none; border-radius: 12px; padding: 0 10px; font-size: 12px; font-weight: 600; }} "
            f"QPushButton:hover {{ background-color: #F1F5F9; color: {TEXT_PRIMARY}; }}"
        )
        self.btn_lc_clear_all.clicked.connect(lambda: self._set_all_lifecycle_checkboxes(False))
        lc_hdr.addWidget(self.btn_lc_clear_all)
        lc_hdr.addStretch()
        lc_box_l.addLayout(lc_hdr)

        self.lc_checkbox_host = QWidget()
        self.lc_checkbox_host.setStyleSheet("background: transparent;")
        self.lc_checkbox_layout = FlowLayout(self.lc_checkbox_host, margin=0, h_spacing=8, v_spacing=8)
        lc_box_l.addWidget(self.lc_checkbox_host)

        self.lbl_lc_empty = QLabel("Atribut lifecycle:transition tidak tersedia pada dataset ini.")
        self.lbl_lc_empty.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-style: italic;")
        self.lbl_lc_empty.setVisible(False)
        lc_box_l.addWidget(self.lbl_lc_empty)

        self.lifecycle_selector_box.setVisible(False)
        bar_v.addWidget(self.lifecycle_selector_box)

        layout.addWidget(self.custom_filter_bar)

        activity_stats_box = QVBoxLayout()
        activity_stats_box.setSpacing(2)
        activity_stats_row = QHBoxLayout()
        activity_stats_row.setContentsMargins(4, 0, 4, 0)
        activity_stats_row.addWidget(QLabel("Statistik case aktivitas:"))
        self.cmb_activity_stats = QComboBox()
        _setup_combo_box(self.cmb_activity_stats, min_width=220)
        self.cmb_activity_stats.currentIndexChanged.connect(self._render_activity_case_stats)
        activity_stats_row.addWidget(self.cmb_activity_stats)
        activity_stats_row.addStretch(1)
        activity_stats_box.addLayout(activity_stats_row)

        self.lbl_activity_subset_hint = QLabel("Aktivitas tersedia pada subset aktif.")
        self.lbl_activity_subset_hint.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 12px; padding: 0 4px;"
        )
        activity_stats_box.addWidget(self.lbl_activity_subset_hint)
        self.lbl_activity_case_stats = QLabel("Pilih aktivitas untuk melihat statistik case pada subset aktif.")
        self.lbl_activity_case_stats.setStyleSheet(
            f"color: {TEXT_MUTED}; font-size: 12px; padding: 2px 4px;"
        )
        activity_stats_box.addWidget(self.lbl_activity_case_stats)
        layout.addLayout(activity_stats_box)

        ans_card = QFrame()
        ans_card.setObjectName("QueryAnswerCard")
        ans_card.setStyleSheet(
            f"QFrame#QueryAnswerCard {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 12px; }}"
        )
        ac_l = QHBoxLayout(ans_card)
        ac_l.setContentsMargins(18, 14, 18, 14)
        ac_l.setSpacing(20)

        left_ans = QVBoxLayout()
        left_ans.setSpacing(6)

        num_row = QHBoxLayout()
        num_row.setSpacing(10)
        self.lbl_q_answer = QLabel("—")
        self.lbl_q_answer.setStyleSheet(f"font-size: 32px; font-weight: 700; color: {TEXT_PRIMARY};")
        num_row.addWidget(self.lbl_q_answer)

        self.lbl_q_pct = QLabel("")
        self.lbl_q_pct.setStyleSheet(f"font-size: 18px; font-weight: 500; color: {TEXT_MUTED};")
        num_row.addWidget(self.lbl_q_pct)

        self.lbl_q_badge = QLabel("—")
        self.lbl_q_badge.setStyleSheet(
            f"background-color: {BG_SURFACE_MUTED}; color: {TEXT_PRIMARY}; "
            f"border: 1px solid {BORDER}; border-radius: 6px; padding: 3px 10px; font-size: 12px; font-weight: 600;"
        )
        num_row.addWidget(self.lbl_q_badge)

        self.lbl_q_dur_badge = QLabel("")
        self.lbl_q_dur_badge.setStyleSheet(
            f"background-color: {BLUE_BG}; color: {BLUE_LINK}; "
            f"border: 1px solid {BLUE_BORDER}; border-radius: 6px; padding: 3px 10px; font-size: 12px; font-weight: 600;"
        )
        self.lbl_q_dur_badge.setVisible(False)
        num_row.addWidget(self.lbl_q_dur_badge)
        num_row.addStretch()
        left_ans.addLayout(num_row)

        self.lbl_q_rule = QLabel("Atur aturan filter proses di atas lalu klik Uji Filter.")
        self.lbl_q_rule.setWordWrap(True)
        self.lbl_q_rule.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {TEXT_PRIMARY};")
        left_ans.addWidget(self.lbl_q_rule)

        self.lbl_q_subnote = QLabel("")
        self.lbl_q_subnote.setWordWrap(True)
        self.lbl_q_subnote.setStyleSheet(f"font-size: 12px; color: {TEXT_MUTED};")
        self.lbl_q_subnote.setVisible(False)
        left_ans.addWidget(self.lbl_q_subnote)

        ac_l.addLayout(left_ans, stretch=1)

        layout.addWidget(ans_card)

        self.table_query_cases = QTableView()
        self.table_query_cases.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_query_cases.horizontalHeader().setStretchLastSection(True)
        self.table_query_cases.verticalHeader().setVisible(False)
        self.table_query_cases.setSelectionBehavior(QAbstractItemView.SelectRows)
        # Match the other Statistics pages: only the QTableView scrolls.
        # The compact minimum keeps evidence and actions visible in short windows.
        self.table_query_cases.setMinimumHeight(120)
        self.table_query_cases.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.table_query_cases.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table_query_cases.clicked.connect(
            lambda idx: self._on_tab_table_clicked(idx, "_raw_ids_query", self.strip_query, self.selected_query_code)
        )
        layout.addWidget(self.table_query_cases, stretch=1)

        self.strip_query = StripAlur()
        layout.addWidget(self.strip_query)

        act_row = FlowLayout(h_spacing=10, v_spacing=8)
        btn_exp = QPushButton("Buka di Cases")
        btn_exp.clicked.connect(lambda: self._open_table_selection_in_explorer(self.table_query_cases, "_raw_ids_query"))
        act_row.addWidget(btn_exp)

        btn_csv = QPushButton("Ekspor CSV hasil ini")
        btn_csv.clicked.connect(lambda: self._export_table_csv(self.table_query_cases, self.selected_query_code))
        act_row.addWidget(btn_csv)

        self.btn_export_filter_xes = QPushButton("Ekspor XES hasil ini")
        self.btn_export_filter_xes.clicked.connect(self._export_current_filter_xes)
        act_row.addWidget(self.btn_export_filter_xes)

        self.btn_apply_active_filter = QPushButton("Terapkan ke Log Aktif")
        self.btn_apply_active_filter.setStyleSheet(
            f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }}"
        )
        self.btn_apply_active_filter.clicked.connect(self._apply_current_query_to_active_log)
        act_row.addWidget(self.btn_apply_active_filter)

        btn_rerun = QPushButton("Jalankan ulang")
        btn_rerun.clicked.connect(self.on_rerun_all)
        act_row.addWidget(btn_rerun)
        layout.addLayout(act_row)

        self._on_custom_rule_changed()
        return page

    # ------------------------------------------------------------------
    # STATISTICS VIEW CONTROLLERS
    # ------------------------------------------------------------------
    def _open_filter_workbench(self, preset: Optional[str] = None, activity_a: Optional[str] = None) -> None:
        self._set_active_tab(2)
        self._select_stats_view(3)
        self.selected_query_code = "custom"
        if activity_a:
            idx = self.cmb_custom_act_a.findText(activity_a)
            if idx >= 0:
                self.cmb_custom_act_a.setCurrentIndex(idx)
            self._run_custom_filter()
        elif self._custom_filter_result is None and self.bundle is not None:
            self._run_custom_filter()
        else:
            self._render_filter_query_view()

    def _select_stats_view(self, idx: int) -> None:
        self.stats_stack.setCurrentIndex(idx)
        for i, btn in enumerate(self.stats_nav_buttons):
            if i == idx:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {SELECTION_BG}; color: {SELECTION_TEXT}; "
                    f"border: 1.5px solid {BLUE_LINK}; border-radius: 8px; padding: 8px 12px; "
                    f"font-weight: 700; font-size: 13px; text-align: left; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: transparent; color: {TEXT_PRIMARY}; "
                    f"border: 1px solid transparent; border-radius: 8px; padding: 8px 12px; "
                    f"font-weight: 500; font-size: 13px; text-align: left; }} "
                    f"QPushButton:hover {{ background-color: {BG_SURFACE_MUTED}; }}"
                )

    def _select_stats_chart(self, idx: int) -> None:
        self.stats_chart_mode = idx
        self._update_stats_chart_buttons()
        self._render_stats_chart()

    def _update_stats_chart_buttons(self) -> None:
        for i, btn in enumerate(self.stats_chart_buttons):
            if i == self.stats_chart_mode:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: none; "
                    f"border-radius: 8px; padding: 5px 10px; font-weight: 700; font-size: 12px; text-align: left; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {BG_SURFACE_MUTED}; color: {TEXT_PRIMARY}; "
                    f"border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 10px; font-weight: 500; font-size: 12px; text-align: left; }} "
                    f"QPushButton:hover {{ background-color: {SELECTION_BG}; }}"
                )

    def _select_stats_sub_mode(self, mode: str) -> None:
        self.stats_sub_mode = mode
        self._update_stats_sub_buttons()
        self._render_stats_sub_table()

    def _update_stats_sub_buttons(self) -> None:
        for m, b in (("cases", self.btn_stats_cases), ("variants", self.btn_stats_variants)):
            if self.stats_sub_mode == m:
                b.setStyleSheet(
                    f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: 1px solid {NAVY}; "
                    f"border-radius: 8px; padding: 5px 16px; font-weight: 700; font-size: 13px; }}"
                )
            else:
                b.setStyleSheet(
                    f"QPushButton {{ background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid {BORDER}; "
                    f"border-radius: 8px; padding: 5px 16px; font-weight: 500; font-size: 13px; }}"
                )

    def _render_tab_statistics(self) -> None:
        b = self.bundle
        if not b:
            return
        p = self.f02_precision
        ov = b.overview

        self.lbl_gs_vals["events"].setText(fmt_int(ov.total_events))
        self.lbl_gs_vals["cases"].setText(fmt_int(ov.total_cases))
        self.lbl_gs_vals["activities"].setText(fmt_int(ov.unique_activities))
        self.lbl_gs_vals["resources"].setText(fmt_int(ov.unique_resources))
        self.lbl_gs_vals["median"].setText(f"{fmt_num(ov.median_cycle_time_days, p)} hari")
        self.lbl_gs_vals["mean"].setText(f"{fmt_num(ov.mean_cycle_time_days, p)} hari")
        self.lbl_gs_vals["start"].setText(format_timestamp_compact(str(ov.log_start_time)))
        self.lbl_gs_vals["end"].setText(format_timestamp_compact(str(ov.log_end_time)))

        n_var = b.variants.total_variants if b.variants else 0
        self.btn_stats_cases.setText(f"Cases ({fmt_int(ov.total_cases)})")
        self.btn_stats_variants.setText(f"Variants ({fmt_int(n_var)})")

        self._render_stats_chart()
        self._render_stats_sub_table()
        self._render_stats_activity_table()
        self._render_stats_resource_table()
        self._populate_custom_filter_activities()
        self._populate_custom_filter_lifecycles()
        if self._custom_filter_result is None:
            self._run_custom_filter()
        else:
            self._render_filter_query_view()

    def _render_stats_chart(self) -> None:
        b = self.bundle
        if not b or not b.timeline_stats:
            return
        tl = b.timeline_stats
        mode = self.stats_chart_mode
        if mode == 0:
            self.stats_chart.set_series("Event dari waktu ke waktu", "Event", tl.time_labels, tl.events_over_time)
        elif mode == 1:
            self.stats_chart.set_series("Case aktif per waktu", "Case aktif", tl.time_labels, tl.active_cases_over_time)
        elif mode == 2:
            self.stats_chart.set_series("Distribusi Top 20 Varian Case", "Case", tl.variant_curve_labels, tl.variant_curve_counts)
        elif mode == 3:
            self.stats_chart.set_series("Distribusi Jumlah Event per Case", "Case", tl.events_per_case_labels, tl.events_per_case_counts)
        elif mode == 4:
            self.stats_chart.set_series("Distribusi Durasi Case (hari)", "Case", tl.duration_labels, tl.duration_counts)
        else:
            self.stats_chart.set_series("Utilisasi Top 15 Resource", "Event", tl.resource_top_labels, tl.resource_top_counts)

    def _render_stats_sub_table(self) -> None:
        b = self.bundle
        if not b:
            return
        p = self.f02_precision
        q = self.stats_sub_search.text().strip().lower()

        if self.stats_sub_mode == "cases":
            df = b.overview.case_table
            if q and not df.empty:
                df = df[df["case_id"].astype(str).str.lower().str.contains(q, regex=False, na=False)]
            cids = df["case_id"].astype(str).tolist() if not df.empty else []
            ev_arr = df["event_count"].to_numpy() if not df.empty else np.array([])
            max_ev = max(int(np.max(ev_arr)), 1) if len(ev_arr) > 0 else 1
            ev_ratios = (ev_arr / max_ev).tolist() if len(ev_arr) > 0 else []

            var_map = b.variants.case_variant_map if b.variants else {}
            var_col = [var_map.get(c, "—") for c in cids]
            starts = [format_timestamp_compact(str(x)) for x in df["start_timestamp"].tolist()] if not df.empty else []
            ends = [format_timestamp_compact(str(x)) for x in df["end_timestamp"].tolist()] if not df.empty else []
            dur_arr = df["duration_days"].to_numpy() if not df.empty else np.array([])
            max_dur = max(float(np.max(dur_arr)), 1e-6) if len(dur_arr) > 0 else 1.0
            dur_ratios = (dur_arr / max_dur).tolist() if len(dur_arr) > 0 else []

            self._stats_sub_raw_cids = cids
            model = BarColumnTableModel(
                ["Case ID", "Event", "Varian", "Mulai", "Selesai", "Durasi"],
                [cids, ev_arr, var_col, starts, ends, dur_arr],
                ratios_by_col={1: ev_ratios, 5: dur_ratios},
                formatters=[
                    None,
                    lambda v: fmt_int(int(v)),
                    None,
                    None,
                    None,
                    lambda v: f"{fmt_num(float(v), p)} hari",
                ],
                tooltips_col0=cids,
                parent=self,
            )
            _set_sortable_model(self.table_stats_sub, model)
            hh = self.table_stats_sub.horizontalHeader()
            hh.setSectionResizeMode(QHeaderView.Interactive)
            self.table_stats_sub.setColumnWidth(0, 200)
            self.table_stats_sub.setColumnWidth(1, 150)
            self.table_stats_sub.setColumnWidth(2, 110)
            self.table_stats_sub.setColumnWidth(3, 140)
            self.table_stats_sub.setColumnWidth(4, 140)
            hh.setSectionResizeMode(5, QHeaderView.Stretch)
        else:
            vdf = b.variants.variants_df if b.variants else pd.DataFrame()
            if q and not vdf.empty:
                mask = (
                    vdf["variant_name"].astype(str).str.lower().str.contains(q, regex=False, na=False)
                    | vdf["trace_signature"].astype(str).str.lower().str.contains(q, regex=False, na=False)
                )
                vdf = vdf[mask]
            vnames = vdf["variant_name"].astype(str).tolist() if not vdf.empty else []
            cnt_arr = vdf["case_count"].to_numpy() if not vdf.empty else np.array([])
            max_cnt = max(int(np.max(cnt_arr)), 1) if len(cnt_arr) > 0 else 1
            cnt_ratios = (cnt_arr / max_cnt).tolist() if len(cnt_arr) > 0 else []
            pcts = vdf["percentage"].to_numpy() if not vdf.empty else np.array([])
            ev_means = vdf["mean_events"].to_numpy() if not vdf.empty else np.array([])
            dur_means = vdf["mean_duration_days"].to_numpy() if not vdf.empty else np.array([])
            sigs = vdf["trace_signature"].astype(str).tolist() if not vdf.empty else []

            self._stats_sub_raw_variants = vnames
            model = BarColumnTableModel(
                ["Varian", "Jumlah Case", "% Log", "Rata-rata Event", "Rata-rata Durasi", "Alur Aktivitas"],
                [vnames, cnt_arr, pcts, ev_means, dur_means, sigs],
                ratios_by_col={1: cnt_ratios},
                formatters=[
                    None,
                    lambda v: fmt_int(int(v)),
                    lambda v: f"{fmt_num(float(v), p)}%",
                    lambda v: f"{fmt_num(float(v), 1)} ev",
                    lambda v: f"{fmt_num(float(v), p)} hari",
                    None,
                ],
                tooltips_col0=sigs,
                parent=self,
            )
            _set_sortable_model(self.table_stats_sub, model)
            hh = self.table_stats_sub.horizontalHeader()
            hh.setSectionResizeMode(QHeaderView.Interactive)
            self.table_stats_sub.setColumnWidth(0, 110)
            self.table_stats_sub.setColumnWidth(1, 150)
            self.table_stats_sub.setColumnWidth(2, 85)
            self.table_stats_sub.setColumnWidth(3, 120)
            self.table_stats_sub.setColumnWidth(4, 130)
            hh.setSectionResizeMode(5, QHeaderView.Stretch)

    def _on_stats_sub_double_clicked(self, idx: QModelIndex) -> None:
        if not idx.isValid():
            return
        model = self.table_stats_sub.model()
        r = idx.row()
        if isinstance(model, VirtualColumnTableModel):
            key_val = model.get_cell_value(r, 0)
            if key_val is None:
                return
            if self.stats_sub_mode == "cases":
                self._select_case_in_explorer(str(key_val))
            else:
                self._open_variant_in_cases(str(key_val))
            return
        if self.stats_sub_mode == "cases":
            cids = getattr(self, "_stats_sub_raw_cids", [])
            if 0 <= r < len(cids):
                self._select_case_in_explorer(cids[r])
        else:
            vnames = getattr(self, "_stats_sub_raw_variants", [])
            if 0 <= r < len(vnames):
                self._open_variant_in_cases(vnames[r])

    def _render_stats_activity_table(self) -> None:
        b = self.bundle
        if not b:
            return
        p = self.f02_precision
        df = b.overview.activity_table
        q = self.stats_act_search.text().strip().lower()
        if q and not df.empty:
            df = df[df["activity"].astype(str).str.lower().str.contains(q, regex=False, na=False)]
        self.lbl_stats_act_info.setText(f"Kelas Aktivitas ({len(df)} aktivitas ditampilkan)")

        acts = df["activity"].astype(str).tolist() if not df.empty else []
        evs = df["event_count"].to_numpy() if not df.empty else np.array([])
        max_ev = max(int(np.max(evs)), 1) if len(evs) > 0 else 1
        ratios = (evs / max_ev).tolist() if len(evs) > 0 else []
        comps = df["complete_event_count"].to_numpy() if not df.empty else np.array([])
        epcts = df["event_pct"].to_numpy() if not df.empty else np.array([])
        cases = df["case_count"].to_numpy() if not df.empty else np.array([])
        cpcts = df["case_pct"].to_numpy() if not df.empty else np.array([])

        model = BarColumnTableModel(
            ["Aktivitas", "Jml Event", "Event Complete", "% Event", "Jml Case", "% Case"],
            [acts, evs, comps, epcts, cases, cpcts],
            ratios_by_col={1: ratios},
            formatters=[
                None,
                lambda v: fmt_int(int(v)),
                lambda v: fmt_int(int(v)),
                lambda v: f"{fmt_num(float(v), p)}%",
                lambda v: fmt_int(int(v)),
                lambda v: f"{fmt_num(float(v), p)}%",
            ],
            tooltips_col0=acts,
            parent=self,
        )
        _set_sortable_model(self.table_stats_acts, model)
        hh = self.table_stats_acts.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        self.table_stats_acts.setColumnWidth(0, 240)
        self.table_stats_acts.setColumnWidth(1, 180)
        self.table_stats_acts.setColumnWidth(2, 130)
        self.table_stats_acts.setColumnWidth(3, 100)
        self.table_stats_acts.setColumnWidth(4, 110)
        hh.setSectionResizeMode(5, QHeaderView.Stretch)

    def _render_stats_resource_table(self) -> None:
        b = self.bundle
        if not b or not b.resource_stats:
            return
        p = self.f02_precision
        rs = b.resource_stats
        df = rs.resource_df
        q = self.stats_res_search.text().strip().lower()
        if q and not df.empty:
            df = df[df["resource"].astype(str).str.lower().str.contains(q, regex=False, na=False)]
        self.lbl_stats_res_info.setText(
            f"Resource ({fmt_int(rs.total_valid_resources)} resource valid, "
            f"{fmt_int(rs.missing_resource_events)} event tanpa resource)"
        )

        res_ids = df["resource"].astype(str).tolist() if not df.empty else []
        evs = df["event_count"].to_numpy() if not df.empty else np.array([])
        max_ev = max(int(np.max(evs)), 1) if len(evs) > 0 else 1
        ratios = (evs / max_ev).tolist() if len(evs) > 0 else []
        comps = df["complete_event_count"].to_numpy() if not df.empty else np.array([])
        pcts = df["percentage"].to_numpy() if not df.empty else np.array([])
        cases = df["case_count"].to_numpy() if not df.empty else np.array([])
        tops = df["top_activity"].astype(str).tolist() if not df.empty else []

        model = BarColumnTableModel(
            ["Resource", "Jml Event", "Event Complete", "% Event Valid", "Jml Case", "Aktivitas Dominan"],
            [res_ids, evs, comps, pcts, cases, tops],
            ratios_by_col={1: ratios},
            formatters=[
                None,
                lambda v: fmt_int(int(v)),
                lambda v: fmt_int(int(v)),
                lambda v: f"{fmt_num(float(v), p)}%",
                lambda v: fmt_int(int(v)),
                None,
            ],
            tooltips_col0=res_ids,
            parent=self,
        )
        _set_sortable_model(self.table_stats_res, model)
        hh = self.table_stats_res.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        self.table_stats_res.setColumnWidth(0, 160)
        self.table_stats_res.setColumnWidth(1, 180)
        self.table_stats_res.setColumnWidth(2, 130)
        self.table_stats_res.setColumnWidth(3, 115)
        self.table_stats_res.setColumnWidth(4, 100)
        hh.setSectionResizeMode(5, QHeaderView.Stretch)

    # ------------------------------------------------------------------
    # STATISTICS -> FILTER & KUERI WORKBENCH (BAB 11 + DISCO FILTERS)
    # ------------------------------------------------------------------
    def _populate_custom_filter_activities(self) -> None:
        b = self.bundle
        if not b:
            return
        acts = b.overview.activity_table["activity"].astype(str).tolist()
        for cmb in (self.cmb_custom_act_a, self.cmb_custom_act_b):
            curr = cmb.currentText()
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItems(acts)
            if curr in acts:
                cmb.setCurrentText(curr)
            _setup_combo_box(cmb, min_width=190)
            cmb.blockSignals(False)

        self._populate_activity_stats_activities(self._activity_stats_context or b.context)

        variant_current = self.cmb_custom_variant.currentText()
        variants = b.variants.variants_df["variant_name"].astype(str).tolist() if b.variants else []
        self.cmb_custom_variant.blockSignals(True)
        self.cmb_custom_variant.clear()
        self.cmb_custom_variant.addItems(variants)
        if variant_current in variants:
            self.cmb_custom_variant.setCurrentText(variant_current)
        _setup_combo_box(self.cmb_custom_variant, min_width=190)
        self.cmb_custom_variant.blockSignals(False)

        tf = b.context.get_case_local_date_frame()
        month_names = (
            "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember",
        )
        self.cmb_time_month.blockSignals(True)
        self.cmb_time_month.clear()
        self.cmb_time_month.addItem("Rentang kustom", None)
        if not tf.empty:
            min_date = tf["earliest_date"].min().date()
            max_date = tf["latest_date"].max().date()
            ym_pairs = sorted(
                {(d.year, d.month) for d in tf["start_date"]}
                | {(d.year, d.month) for d in tf["latest_date"]}
            )
            for yr, mo in ym_pairs:
                self.cmb_time_month.addItem(f"{month_names[mo]} {yr}", f"{yr:04d}-{mo:02d}")
            self.date_custom_from.blockSignals(True)
            self.date_custom_to.blockSignals(True)
            self.date_custom_from.setDate(QDate(min_date.year, min_date.month, min_date.day))
            self.date_custom_to.setDate(QDate(max_date.year, max_date.month, max_date.day))
            self.date_custom_from.blockSignals(False)
            self.date_custom_to.blockSignals(False)
        _setup_combo_box(self.cmb_time_month, min_width=170)
        self.cmb_time_month.blockSignals(False)

        self._populate_custom_filter_case_attributes()

    def _populate_custom_filter_case_attributes(self) -> None:
        """Populates the case attribute dropdown from the active log context."""
        b = self.bundle
        if not b:
            return
        prev_col = str(self.cmb_case_attr.currentData() or "")
        infos = inspect_case_attributes(b.context)
        self._case_attr_infos = {info.column_name: info for info in infos}

        self.cmb_case_attr.blockSignals(True)
        self.cmb_case_attr.clear()
        for info in infos:
            self.cmb_case_attr.addItem(info.display_name, info.column_name)
        if prev_col and prev_col in self._case_attr_infos:
            idx = self.cmb_case_attr.findData(prev_col)
            if idx >= 0:
                self.cmb_case_attr.setCurrentIndex(idx)
        _setup_combo_box(self.cmb_case_attr, min_width=190)
        self.cmb_case_attr.blockSignals(False)
        self._on_case_attr_changed()

    def _current_case_attr_info(self) -> Optional[CaseAttributeInfo]:
        col = str(self.cmb_case_attr.currentData() or "")
        return self._case_attr_infos.get(col)

    def _on_case_attr_changed(self) -> None:
        """Updates mode choices and default bounds when the selected case attribute changes."""
        info = self._current_case_attr_info()
        prev_mode = str(self.cmb_case_attr_mode.currentData() or "")
        self.cmb_case_attr_mode.blockSignals(True)
        self.cmb_case_attr_mode.clear()
        if info is not None:
            for k, lbl in CASE_ATTR_NUMERIC_MODES.items():
                self.cmb_case_attr_mode.addItem(lbl, k)
            self.spn_case_attr_min.setValue(info.min_value)
            self.spn_case_attr_max.setValue(info.max_value)
        idx = self.cmb_case_attr_mode.findData(prev_mode)
        if idx >= 0:
            self.cmb_case_attr_mode.setCurrentIndex(idx)
        _setup_combo_box(self.cmb_case_attr_mode, min_width=210)
        self.cmb_case_attr_mode.blockSignals(False)
        self._on_case_attr_mode_changed()

    def _on_case_attr_mode_changed(self) -> None:
        """Syncs visibility of Case Attribute value widgets with the chosen mode."""
        if str(self.cmb_custom_rule.currentData() or "") == "case_attribute":
            self._on_custom_rule_changed()

    def _populate_activity_stats_activities(self, ctx: EventLogContext) -> None:
        """Makes the statistics selector match the active log or shown preview."""
        stats_current = self.cmb_activity_stats.currentText()
        acts = (
            ctx.activity_freq_df["activity"].astype(str).tolist()
            if not ctx.activity_freq_df.empty
            else []
        )
        self.cmb_activity_stats.blockSignals(True)
        self.cmb_activity_stats.clear()
        self.cmb_activity_stats.addItems(acts)
        if stats_current in acts:
            self.cmb_activity_stats.setCurrentText(stats_current)
        _setup_combo_box(self.cmb_activity_stats, min_width=220)
        self.cmb_activity_stats.blockSignals(False)
        self._render_activity_case_stats()

    def _render_activity_case_stats(self, *_args: Any) -> None:
        """Shows distinct-case activity presence against the active subset."""
        b = self.bundle
        if not b or not hasattr(self, "cmb_activity_stats"):
            return
        stats_ctx = self._activity_stats_context or b.context
        stats = compute_activity_case_stats(stats_ctx, self.cmb_activity_stats.currentText())
        self.lbl_activity_case_stats.setText(
            f"{fmt_int(stats.matching_cases)} dari {fmt_int(stats.total_cases)} case "
            f"memuat '{stats.activity}' ({fmt_num(stats.percentage, self.f02_precision)}%)."
        )

    def _populate_custom_filter_lifecycles(self) -> None:
        b = self.bundle
        if not b:
            return
        prev_checked = {k for k, cb in self.lifecycle_checkboxes.items() if cb.isChecked()}

        while self.lc_checkbox_layout.count():
            item = self.lc_checkbox_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self.lifecycle_checkboxes.clear()

        lc_items: List[Tuple[str, Optional[int]]] = []
        if b.overview.lifecycle_counts:
            lc_items = [(str(k), int(v)) for k, v in b.overview.lifecycle_counts.items()]
        elif b.report.has_lifecycle and b.report.lifecycle_values:
            lc_items = [(str(v).strip().lower(), None) for v in b.report.lifecycle_values if str(v).strip()]

        if not lc_items:
            self.lbl_lc_empty.setVisible(True)
            self.btn_lc_select_all.setEnabled(False)
            self.btn_lc_clear_all.setEnabled(False)
            return

        self.lbl_lc_empty.setVisible(False)
        self.btn_lc_select_all.setEnabled(True)
        self.btn_lc_clear_all.setEnabled(True)

        avail_keys = [k.strip().lower() for k, _ in lc_items]
        has_overlap = bool(prev_checked.intersection(avail_keys))

        for lc_name, lc_cnt in lc_items:
            lc_key = lc_name.strip().lower()
            label_txt = f"{lc_name} ({fmt_int(lc_cnt)})" if lc_cnt is not None else lc_name
            cb = LifecycleCheckBox(label_txt)
            cb.setProperty("lifecycle_value", lc_key)
            cb.setToolTip(f"Klik untuk mengaktifkan/nonaktifkan filter lifecycle '{lc_name}'")
            if has_overlap:
                cb.setChecked(lc_key in prev_checked)
            elif "complete" in avail_keys:
                cb.setChecked(lc_key == "complete")
            else:
                cb.setChecked(lc_key == avail_keys[0])
            self.lc_checkbox_layout.addWidget(cb)
            self.lifecycle_checkboxes[lc_key] = cb

    def _set_all_lifecycle_checkboxes(self, checked: bool) -> None:
        for cb in self.lifecycle_checkboxes.values():
            cb.setChecked(checked)

    def _get_selected_lifecycles(self) -> List[str]:
        return [lc_key for lc_key, cb in self.lifecycle_checkboxes.items() if cb.isChecked()]

        tf = b.context.get_case_local_date_frame()
        month_names = (
            "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember",
        )
        self.cmb_time_month.blockSignals(True)
        self.cmb_time_month.clear()
        self.cmb_time_month.addItem("Rentang kustom", None)
        if not tf.empty:
            min_date = tf["earliest_date"].min().date()
            max_date = tf["latest_date"].max().date()
            ym_pairs = sorted(
                {(d.year, d.month) for d in tf["start_date"]}
                | {(d.year, d.month) for d in tf["latest_date"]}
            )
            for yr, mo in ym_pairs:
                self.cmb_time_month.addItem(f"{month_names[mo]} {yr}", f"{yr:04d}-{mo:02d}")
            self.date_custom_from.blockSignals(True)
            self.date_custom_to.blockSignals(True)
            self.date_custom_from.setDate(QDate(min_date.year, min_date.month, min_date.day))
            self.date_custom_to.setDate(QDate(max_date.year, max_date.month, max_date.day))
            self.date_custom_from.blockSignals(False)
            self.date_custom_to.blockSignals(False)
        _setup_combo_box(self.cmb_time_month, min_width=170)
        self.cmb_time_month.blockSignals(False)

    def _selected_month_ym(self) -> Optional[Tuple[int, int]]:
        val = self.cmb_time_month.currentData()
        if not val:
            return None
        if isinstance(val, (tuple, list)) and len(val) == 2:
            return int(val[0]), int(val[1])
        parts = str(val).split("-")
        return (int(parts[0]), int(parts[1])) if len(parts) == 2 else None

    def _on_time_month_preset_changed(self, _idx: int = 0) -> None:
        ym = self._selected_month_ym()
        if not ym:
            return
        first, last = month_date_range(ym[0], ym[1])
        for w in (self.date_custom_from, self.date_custom_to):
            w.blockSignals(True)
        self.date_custom_from.setDate(QDate(first.year, first.month, first.day))
        self.date_custom_to.setDate(QDate(last.year, last.month, last.day))
        for w in (self.date_custom_from, self.date_custom_to):
            w.blockSignals(False)

    def _on_time_dates_edited(self, _d: Any = None) -> None:
        """Switches the month preset back to 'Rentang kustom' when dates are edited manually."""
        ym = self._selected_month_ym()
        if not ym:
            return
        first, last = month_date_range(ym[0], ym[1])
        cur_from = self.date_custom_from.date().toPython()
        cur_to = self.date_custom_to.date().toPython()
        if cur_from != first or cur_to != last:
            self.cmb_time_month.blockSignals(True)
            self.cmb_time_month.setCurrentIndex(0)
            self.cmb_time_month.blockSignals(False)

    def _on_custom_rule_changed(self) -> None:
        r_type = str(self.cmb_custom_rule.currentData() or "contains")
        is_seq = r_type in ("eventually_follows", "start_end")
        is_start_end = r_type == "start_end"
        is_perf = r_type == "performance"
        is_top_var = r_type == "top_variants"
        is_selected_var = r_type == "selected_variants"
        is_rep = r_type in ("repeated_complete", "same_resource", "top_variants")
        is_act_pat = r_type == "activity_pattern"
        is_lc = r_type == "lifecycle"
        is_time_range = r_type == "time_range"
        is_case_attr = r_type == "case_attribute"
        has_case_attrs = is_case_attr and (self._current_case_attr_info() is not None)
        ca_mode = str(self.cmb_case_attr_mode.currentData() or "between") if has_case_attrs else ""
        is_ca_between = has_case_attrs and ca_mode == "between"

        self.cmb_custom_act_a.setVisible(
            r_type in ("contains", "endpoint", "startpoint", "repeated_complete", "same_resource", "eventually_follows", "start_end")
        )
        self.lbl_startpoint.setVisible(is_start_end)
        self.lbl_custom_arrow.setVisible(is_seq)
        self.lbl_custom_arrow.setText("->" if r_type == "eventually_follows" else "DAN")
        self.lbl_endpoint.setVisible(is_start_end)
        self.cmb_custom_act_b.setVisible(is_seq)
        self.cmb_act_match_mode.setVisible(is_act_pat)
        self.txt_custom_act_pattern.setVisible(is_act_pat)
        self.chk_act_case_sensitive.setVisible(is_act_pat)
        self.cmb_filter_scope.setVisible(is_act_pat or is_lc)
        self.lifecycle_selector_box.setVisible(is_lc)
        self.spn_custom_min.setVisible(is_rep)
        self.cmb_custom_variant.setVisible(is_selected_var)
        if is_top_var:
            self.spn_custom_min.setPrefix("Top ")
            self.spn_custom_min.setSuffix(" varian")
        else:
            self.spn_custom_min.setPrefix("Min ")
            self.spn_custom_min.setSuffix("x")
        self.spn_perf_min.setVisible(is_perf)
        self.spn_perf_max.setVisible(is_perf)
        self.lbl_custom_date_from.setVisible(is_time_range)
        self.date_custom_from.setVisible(is_time_range)
        self.lbl_custom_date_to.setVisible(is_time_range)
        self.date_custom_to.setVisible(is_time_range)
        self.cmb_time_mode.setVisible(is_time_range)
        self.cmb_time_month.setVisible(is_time_range)
        self.cmb_case_attr.setVisible(has_case_attrs)
        self.cmb_case_attr_mode.setVisible(has_case_attrs)
        self.lbl_case_attr_min.setText("Min" if is_ca_between else "Nilai")
        self.lbl_case_attr_min.setVisible(has_case_attrs)
        self.spn_case_attr_min.setVisible(has_case_attrs)
        self.lbl_case_attr_max.setVisible(is_ca_between)
        self.spn_case_attr_max.setVisible(is_ca_between)
        self.lbl_case_attr_empty.setVisible(is_case_attr and not has_case_attrs)
        self.chk_custom_complete.setVisible(r_type in ("contains", "repeated_complete", "same_resource"))
        self.custom_filter_bar.updateGeometry()

    def _run_custom_filter(self) -> None:
        b = self.bundle
        if not b:
            return
        r_type = str(self.cmb_custom_rule.currentData() or "contains")
        try:
            self._custom_filter_result = evaluate_custom_filter(
                b.context,
                rule_type=r_type,
                activity_a=self.cmb_custom_act_a.currentText(),
                activity_b=self.cmb_custom_act_b.currentText(),
                min_count=int(self.spn_custom_min.value()),
                complete_only=self.chk_custom_complete.isChecked(),
                min_days=float(self.spn_perf_min.value()),
                max_days=float(self.spn_perf_max.value()),
                variants_res=b.variants,
                activity_pattern=self.txt_custom_act_pattern.text(),
                activity_match_mode=str(self.cmb_act_match_mode.currentData() or "starts_with"),
                case_sensitive=self.chk_act_case_sensitive.isChecked(),
                lifecycle_values=self._get_selected_lifecycles(),
                filter_scope=str(self.cmb_filter_scope.currentData() or "keep_events"),
                selected_variants=[self.cmb_custom_variant.currentText()],
                start_date=self.date_custom_from.date().toString("yyyy-MM-dd"),
                end_date=self.date_custom_to.date().toString("yyyy-MM-dd"),
                time_mode=str(self.cmb_time_mode.currentData() or "started"),
                case_attr_name=str(self.cmb_case_attr.currentData() or ""),
                case_attr_mode=str(self.cmb_case_attr_mode.currentData() or "between"),
                case_attr_min=float(self.spn_case_attr_min.value()),
                case_attr_max=float(self.spn_case_attr_max.value()),
                case_attr_value=float(self.spn_case_attr_min.value()),
            )
        except ValueError as exc:
            self._custom_filter_result = None
            self._render_filter_query_view()
            QMessageBox.warning(self, "Parameter Filter Tidak Valid", str(exc))
            return
        flt = self._custom_filter_result
        if flt.filter_level == "event" and flt.event_mask is not None:
            self._activity_stats_context = build_filtered_event_context(b.context, flt.event_mask)
        else:
            cids = flt.case_summary_df["case_id"].astype(str).tolist() if not flt.case_summary_df.empty else []
            self._activity_stats_context = build_filtered_context(b.context, cids)
        self._populate_activity_stats_activities(self._activity_stats_context)
        self._render_filter_query_view()

    def _apply_current_query_to_active_log(self) -> None:
        b = self.bundle
        if not b:
            return
        flt = self._custom_filter_result
        ids = getattr(self, "_raw_ids_query", [])
        if flt is not None and flt.filter_level == "event" and flt.event_mask is not None:
            if flt.matching_event_count == 0 or not ids:
                QMessageBox.information(self, "Filter Kosong", "Tidak ada event cocok untuk diterapkan sebagai subset aktif.")
                return
            self._apply_event_subset_filter(flt.event_mask, flt.rule_description)
            return
        if not ids:
            QMessageBox.information(self, "Filter Kosong", "Tidak ada case cocok untuk diterapkan sebagai subset aktif.")
            return
        self._apply_case_subset_filter(ids, self.lbl_q_rule.text())

    def _capture_pending_filter_selection(self) -> None:
        """Preserves preview metadata and currently selected Case ID across async subset reloads."""
        self._pending_applied_filter = self._custom_filter_result
        selected_row = self.table_query_cases.currentIndex().row()
        raw_ids = getattr(self, "_raw_ids_query", [])
        self._preferred_query_case_id = (
            str(raw_ids[selected_row]) if 0 <= selected_row < len(raw_ids) else None
        )

    def _apply_event_subset_filter(self, event_mask: np.ndarray, desc: str) -> None:
        if not self.bundle:
            return
        self._capture_pending_filter_selection()
        filtered_ctx = build_filtered_event_context(self.bundle.context, event_mask, label=desc)
        self._active_filter_steps.append(desc)
        self._is_filtered_run = True
        self.active_filter_desc = " + ".join(self._active_filter_steps)
        self._reset_discovery_state("Log aktif disaring (level event). Jalankan Process Discovery untuk menganalisis subset.")
        self.start_analysis(
            self.bundle.report.file_path,
            existing_context=filtered_ctx,
            keep_original_bundle=True,
        )

    def _apply_case_subset_filter(self, case_ids: List[str], desc: str) -> None:
        if not self.bundle or not case_ids:
            return
        self._capture_pending_filter_selection()
        filtered_ctx = build_filtered_context(self.bundle.context, case_ids, label=desc)
        self._active_filter_steps.append(desc)
        self._is_filtered_run = True
        self.active_filter_desc = " + ".join(self._active_filter_steps)
        self._reset_discovery_state("Log aktif disaring. Jalankan Process Discovery untuk menganalisis subset.")
        self.start_analysis(
            self.bundle.report.file_path,
            existing_context=filtered_ctx,
            keep_original_bundle=True,
        )

    def _restore_applied_filter_presentation(self, ctx: EventLogContext) -> Optional[GenericFilterResult]:
        """Rebinds a pending preview to its newly loaded active context."""
        pending = self._pending_applied_filter
        self._pending_applied_filter = None
        if pending is None:
            return None

        detail_notes: Dict[str, str] = {}
        if not pending.case_summary_df.empty and "detail_note" in pending.case_summary_df.columns:
            detail_notes = (
                pending.case_summary_df.set_index("case_id")["detail_note"].astype(str).to_dict()
            )
        active_cases = ctx.case_summary_df.reset_index(drop=True).copy()
        active_cases["detail_note"] = active_cases["case_id"].astype(str).map(detail_notes).fillna("—")
        active_count = int(len(active_cases))
        active_events = (
            int(ctx.report.total_events)
            if pending.filter_level == "event"
            else (int(pd.to_numeric(active_cases["event_count"], errors="coerce").fillna(0).sum()) if active_count else 0)
        )
        return GenericFilterResult(
            rule_type=pending.rule_type,
            rule_description=pending.rule_description,
            matching_case_count=active_count,
            total_cases_denominator=pending.total_cases_denominator,
            matching_percentage=pending.matching_percentage,
            mean_duration_days=float(active_cases["duration_days"].mean()) if active_count else 0.0,
            case_summary_df=active_cases,
            highlight_activity_a=pending.highlight_activity_a,
            highlight_activity_b=pending.highlight_activity_b,
            filter_level=pending.filter_level,
            matching_event_count=active_events,
            total_events_denominator=pending.total_events_denominator,
            matched_activities=list(pending.matched_activities),
            highlight_activities=list(pending.highlight_activities),
            highlight_lifecycles=list(pending.highlight_lifecycles),
            cases_with_events_after_range_count=pending.cases_with_events_after_range_count,
            range_end_date=pending.range_end_date,
            cases_with_events_before_range_count=pending.cases_with_events_before_range_count,
            range_start_date=pending.range_start_date,
            time_mode=pending.time_mode,
            case_attr_name=pending.case_attr_name,
            case_attr_summary=pending.case_attr_summary,
        )

    def _reset_active_log_filter(self) -> None:
        if self._original_bundle is None:
            return
        self._is_filtered_run = False
        self.active_filter_desc = ""
        self._active_filter_steps = []
        self._pending_applied_filter = None
        self._preferred_query_case_id = None
        self.filter_banner.setVisible(False)
        self._reset_discovery_state("Kembali ke log penuh. Jalankan Process Discovery jika diperlukan.")
        self._on_analysis_finished(self._original_bundle)

    def _render_filter_query_view(self) -> None:
        b = self.bundle
        if not b:
            return
        p = self.f02_precision
        code = "custom"
        self.selected_query_code = "custom"
        self.lbl_q_subnote.setVisible(False)
        self.lbl_q_dur_badge.setVisible(False)

        raw_ids: List[str] = []
        headers: List[str] = ["Case", "Durasi", "Bukti Aturan"]
        columns: List[Sequence[Any]] = [[], [], []]
        formatters: List[Optional[Callable[[Any], str]]] = [None, lambda v: f"{fmt_num(float(v), p)} hari", None]

        flt = self._custom_filter_result
        if flt is None:
            self.lbl_q_answer.setText("—")
            self.lbl_q_pct.setText("")
            self.lbl_q_badge.setText("Tekan Uji Filter")
            self.lbl_q_rule.setText("Atur aturan filter proses di atas lalu klik Uji Filter.")
        else:
            if flt.filter_level == "event":
                ev_pct = (
                    (flt.matching_event_count / flt.total_events_denominator * 100.0)
                    if flt.total_events_denominator > 0
                    else 0.0
                )
                self.lbl_q_answer.setText(f"{fmt_int(flt.matching_event_count)} event")
                self.lbl_q_pct.setText(f"{fmt_num(ev_pct, p)}%")
                self.lbl_q_badge.setText(
                    f"{fmt_int(flt.matching_event_count)} dari {fmt_int(flt.total_events_denominator)} event • "
                    f"{fmt_int(flt.matching_case_count)} dari {fmt_int(flt.total_cases_denominator)} case"
                )
            else:
                self.lbl_q_answer.setText(f"{fmt_int(flt.matching_case_count)} case")
                self.lbl_q_pct.setText(f"{fmt_num(flt.matching_percentage, p)}%")
                self.lbl_q_badge.setText(
                    f"{fmt_int(flt.matching_case_count)} dari {fmt_int(flt.total_cases_denominator)} case"
                )
            self.lbl_q_dur_badge.setText(f"Rata-rata {fmt_num(flt.mean_duration_days, p)} hari")
            self.lbl_q_dur_badge.setVisible(True)
            self.lbl_q_rule.setText(flt.rule_description)
            if flt.rule_type == "activity_pattern":
                if flt.matched_activities:
                    shown = flt.matched_activities[:10]
                    extra = (
                        f" (+{len(flt.matched_activities) - 10} lainnya)"
                        if len(flt.matched_activities) > 10
                        else ""
                    )
                    self.lbl_q_subnote.setText(f"Aktivitas cocok: {', '.join(shown)}{extra}")
                else:
                    self.lbl_q_subnote.setText("Tidak ada aktivitas yang cocok dengan pola pada log aktif.")
                self.lbl_q_subnote.setVisible(True)
            elif flt.rule_type == "lifecycle" and flt.highlight_lifecycles:
                self.lbl_q_subnote.setText(f"Lifecycle terpilih/disorot: {', '.join(flt.highlight_lifecycles)}")
                self.lbl_q_subnote.setVisible(True)
            elif flt.rule_type == "time_range":
                self.lbl_q_subnote.setText(
                    f"Analisis: {fmt_int(flt.cases_with_events_after_range_count)} case hasil filter memiliki "
                    f"setidaknya satu event setelah {flt.range_end_date} dan "
                    f"{fmt_int(flt.cases_with_events_before_range_count)} case memiliki event sebelum "
                    f"{flt.range_start_date} (tanggal lokal asli). Seluruh {fmt_int(flt.matched_event_count)} event "
                    f"dari case terpilih tetap dipertahankan."
                )
                self.lbl_q_subnote.setVisible(True)
            elif flt.rule_type == "case_attribute" and flt.case_attr_summary:
                self.lbl_q_subnote.setText(flt.case_attr_summary)
                self.lbl_q_subnote.setVisible(True)
            df_src = flt.case_summary_df
            if not df_src.empty:
                raw_ids = df_src["case_id"].astype(str).tolist()
                columns = [raw_ids, df_src["duration_days"].to_numpy(), df_src["detail_note"].astype(str).tolist()]

        self._raw_ids_query = raw_ids
        model = VirtualColumnTableModel(headers, columns, formatters=formatters, tooltips_col0=raw_ids, parent=self)
        self.table_query_cases.setModel(model)
        hh = self.table_query_cases.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_query_cases.setColumnWidth(0, 260)
        self.table_query_cases.setColumnWidth(1, 180)

        if raw_ids:
            selected_id = self._preferred_query_case_id
            row = raw_ids.index(selected_id) if selected_id in raw_ids else 0
            self.table_query_cases.selectRow(row)
            self._update_evidence_strip(self.strip_query, raw_ids[row], code)
            self._preferred_query_case_id = None
        else:
            self.strip_query.set_trace("", [], [])

    # ------------------------------------------------------------------
    # SHARED EVIDENCE & ACTION HELPERS FOR QUERY TABLES
    # ------------------------------------------------------------------
    def _on_tab_table_clicked(self, idx: QModelIndex, ids_attr: str, strip: StripAlur, code: str) -> None:
        raw_ids = getattr(self, ids_attr, [])
        if not idx.isValid() or not raw_ids:
            return
        r = idx.row()
        if 0 <= r < len(raw_ids):
            self._update_evidence_strip(strip, raw_ids[r], code)

    def _update_evidence_strip(self, strip: StripAlur, case_id: str, code: str) -> None:
        b = self.bundle
        if not b or not case_id:
            return
        events_df = b.context.get_case_events(case_id)
        if events_df.empty:
            strip.set_trace(case_id, [], [])
            return

        ev_list = events_df.to_dict(orient="records")
        if code == "custom" and self._custom_filter_result is not None:
            flt = self._custom_filter_result
            if flt.rule_type == "activity_pattern":
                hl_acts = set(flt.highlight_activities)
                hl_indices = [i for i, ev in enumerate(ev_list) if str(ev.get("concept:name", "")).strip() in hl_acts]
            elif flt.rule_type == "lifecycle":
                hl_lcs = set(flt.highlight_lifecycles)
                hl_indices = [
                    i
                    for i, ev in enumerate(ev_list)
                    if str(ev.get("lifecycle:transition", "")).strip().lower() in hl_lcs
                ]
            elif flt.rule_type == "startpoint" and ev_list:
                hl_indices = [0]
            elif flt.rule_type == "endpoint" and ev_list:
                hl_indices = [len(ev_list) - 1]
            elif flt.rule_type == "start_end" and ev_list:
                hl_indices = sorted({0, len(ev_list) - 1})
            else:
                hl_acts = {flt.highlight_activity_a}
                if flt.highlight_activity_b:
                    hl_acts.add(flt.highlight_activity_b)
                hl_indices = [i for i, ev in enumerate(ev_list) if str(ev.get("concept:name", "")).strip() in hl_acts]
        else:
            hl_indices = self._compute_highlight_indices(ev_list, code, has_lifecycle=b.report.has_lifecycle)

        strip.set_trace(
            case_id,
            ev_list,
            hl_indices,
            show_resource_and_date=(code in ("11.15", "11.18")),
        )

    @staticmethod
    def _compute_highlight_indices(
        ev_list: List[Dict[str, Any]],
        code: str,
        *,
        has_lifecycle: bool = True,
    ) -> List[int]:
        """Determines which event indices in a trace are evidence for the given exercise code."""
        hl_indices: List[int] = []
        if code == "11.7 C":
            hl_indices = [i for i, ev in enumerate(ev_list) if str(ev.get("concept:name", "")).strip() == "O_Accepted"]
        elif code == "11.7 D":
            hl_indices = [i for i, ev in enumerate(ev_list) if str(ev.get("concept:name", "")).strip() == "O_Refused"]
        elif code == "11.7 E":
            if ev_list and str(ev_list[-1].get("concept:name", "")).strip() == "O_Cancelled":
                hl_indices = [len(ev_list) - 1]
        elif code in ("11.15", "11.18"):
            fraud_comp_indices: List[int] = []
            res_counts: Dict[str, List[int]] = {}
            for i, ev in enumerate(ev_list):
                act_ok = str(ev.get("concept:name", "")).strip().lower() == "w_assess potential fraud"
                if not act_ok:
                    continue
                if has_lifecycle:
                    lc_ok = str(ev.get("lifecycle:transition", "")).strip().lower() == "complete"
                else:
                    lc_ok = True
                if lc_ok:
                    fraud_comp_indices.append(i)
                    res_val = ev.get("org:resource")
                    if is_valid_resource(res_val):
                        r_clean = str(res_val).strip()
                        res_counts.setdefault(r_clean, []).append(i)
            if code == "11.18":
                same_res_indices = [i for idxs in res_counts.values() if len(idxs) >= 2 for i in idxs]
                hl_indices = sorted(same_res_indices) if same_res_indices else fraud_comp_indices
            else:
                hl_indices = fraud_comp_indices
        elif code == "11.22":
            for i, ev in enumerate(ev_list):
                if str(ev.get("concept:name", "")).strip() in ("O_Cancelled", "O_Accepted"):
                    hl_indices.append(i)
        return hl_indices

    def _open_table_selection_in_explorer(self, table_view: QTableView, ids_attr: str) -> None:
        raw_ids = getattr(self, ids_attr, [])
        if not raw_ids:
            return
        row = table_view.currentIndex().row()
        if row < 0:
            row = 0
        self._select_case_in_explorer(raw_ids[row])

    def _get_full_export_df_for_label(self, label: str) -> Optional[pd.DataFrame]:
        """Returns the full untruncated DataFrame corresponding to an exercise tab export."""
        b = self.bundle
        if not b:
            return None
        if label in ("11.7 A", "11.7 B"):
            return b.overview.case_table
        if label == "11.7 C":
            return b.ex117.sub_c.case_df
        if label == "11.7 D":
            return b.ex117.sub_d.case_df
        if label == "11.7 E":
            return b.ex117.sub_e.case_df
        if label == "11.15":
            if hasattr(self, "chk_show_excluded") and self.chk_show_excluded.isChecked():
                return b.ex1115.excluded_summary_df
            return b.ex1115.case_summary_df
        if label == "11.18":
            if hasattr(self, "chk_show_excluded") and self.chk_show_excluded.isChecked():
                excl = b.ex1118.cases_from_1115_excluded_diff_resource
                df15 = b.ex1115.case_summary_df
                res_map = dict(zip(df15["case_id"].astype(str), df15["resources_involved"].astype(str))) if not df15.empty else {}
                rows = [
                    {
                        "case_id": cid,
                        "resources_involved": res_map.get(cid, "-"),
                        "reason": "Resource kosong" if res_map.get(cid, "").strip() in ("", "-", "nan") else "Resource berbeda",
                    }
                    for cid in excl
                ]
                return pd.DataFrame(rows)
            return b.ex1118.case_resource_summary_df
        if label == "11.22":
            return b.ex1122.case_summary_df
        if label == "custom" and getattr(self, "_custom_filter_result", None) is not None:
            return self._custom_filter_result.case_summary_df
        return None

    def _build_current_filter_sublog_context(self) -> Optional[EventLogContext]:
        b = self.bundle
        if not b:
            return None
        flt = self._custom_filter_result
        if flt is not None and flt.filter_level == "event" and flt.event_mask is not None:
            if flt.matching_event_count <= 0:
                return None
            return build_filtered_event_context(b.context, flt.event_mask, flt.rule_description)
        ids = getattr(self, "_raw_ids_query", [])
        if not ids:
            return None
        return build_filtered_context(b.context, ids, self.lbl_q_rule.text())

    def _suggest_filter_xes_filename(self) -> str:
        b = self.bundle
        if not b:
            return "sublog_filtered.xes"
        raw_name = b.report.file_name or "event_log.xes"
        stem = raw_name[:-7] if raw_name.lower().endswith(".xes.gz") else os.path.splitext(raw_name)[0]
        r_type = str(self.cmb_custom_rule.currentData() or "filtered")
        if r_type == "activity_pattern":
            pat = re.sub(r"[^a-zA-Z0-9_-]+", "", self.txt_custom_act_pattern.text().strip()).strip("_")
            if pat:
                if "bpi_challenge_2012" in stem.lower() and pat.upper() == "A":
                    return "BPIC2012_A.xes"
                return f"{stem}_{pat}.xes"
        safe_rule = re.sub(r"[^a-zA-Z0-9_-]+", "_", r_type).strip("_") or "filtered"
        return f"{stem}_{safe_rule}.xes"

    def _export_current_filter_xes(self) -> None:
        if not self.bundle:
            QMessageBox.warning(self, "Belum Ada Hasil", "Silakan muat berkas XES terlebih dahulu.")
            return
        sub_ctx = self._build_current_filter_sublog_context()
        if sub_ctx is None or sub_ctx.df.empty:
            QMessageBox.information(
                self,
                "Filter Kosong",
                "Tidak ada event atau case yang cocok untuk diekspor ke berkas XES.",
            )
            return
        default_name = self._suggest_filter_xes_filename()
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Sublog XES",
            default_name,
            "XES Files (*.xes *.xes.gz)",
        )
        if not path:
            return
        try:
            saved_path = export_context_to_xes(path, sub_ctx)
            QMessageBox.information(
                self,
                "Ekspor XES Berhasil",
                f"Sublog XES ({sub_ctx.report.total_cases:,} case, {sub_ctx.report.total_events:,} event) disimpan ke:\n{saved_path}",
            )
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor XES Gagal", str(exc))

    def _export_table_csv(self, table_view: QTableView, label: str) -> None:
        if not self.bundle:
            QMessageBox.warning(self, "Belum Ada Hasil", "Silakan muat berkas XES terlebih dahulu.")
            return
        safe_lbl = label.replace(" ", "_").replace(".", "_")
        path, _ = QFileDialog.getSaveFileName(
            self, f"Ekspor CSV {label}", f"hasil_{safe_lbl}.csv", "CSV Files (*.csv)"
        )
        if not path:
            return
        try:
            full_df = self._get_full_export_df_for_label(label)
            if full_df is not None:
                full_df.to_csv(path, index=False, encoding="utf-8-sig")
            else:
                model = table_view.model()
                if isinstance(model, Simple3ColTableModel):
                    df = pd.DataFrame(model._rows, columns=model._headers)
                    df.to_csv(path, index=False, encoding="utf-8-sig")
            QMessageBox.information(self, "Ekspor Berhasil", f"Tabel soal {label} disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor Gagal", str(exc))

    # ------------------------------------------------------------------
    # TAB 4: CASES (DISCO 3-PANE: VARIANTS | CASES | CASE GRAPH + TABLE)
    # ------------------------------------------------------------------
    def _create_tab_cases(self) -> QWidget:
        widget = QWidget()
        root = QHBoxLayout(widget)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(6)

        # ---- PANE 1: Variants List ----
        pane_var = QFrame()
        pane_var.setObjectName("CasesVarPane")
        pane_var.setMinimumWidth(185)
        pane_var.setMaximumWidth(260)
        pane_var.setStyleSheet(
            f"QFrame#CasesVarPane {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        vl = QVBoxLayout(pane_var)
        vl.setContentsMargins(10, 10, 10, 10)
        vl.setSpacing(8)

        self.lbl_cases_var_hdr = QLabel("Variants (0)")
        self.lbl_cases_var_hdr.setStyleSheet(f"font-size: 13px; font-weight: 700; color: {TEXT_PRIMARY};")
        vl.addWidget(self.lbl_cases_var_hdr)

        self.table_variants = QTableView()
        self.table_variants.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_variants.horizontalHeader().setStretchLastSection(True)
        self.table_variants.verticalHeader().setVisible(False)
        self.table_variants.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_variants.setStyleSheet("QTableView { border: none; border-radius: 6px; }")
        self.table_variants.clicked.connect(self._on_variant_clicked)
        vl.addWidget(self.table_variants, stretch=1)
        splitter.addWidget(pane_var)

        # ---- PANE 2: Cases Filter + Virtual Case List ----
        pane_cases = QFrame()
        pane_cases.setObjectName("CasesListPane")
        pane_cases.setMinimumWidth(250)
        pane_cases.setStyleSheet(
            f"QFrame#CasesListPane {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        cl = QVBoxLayout(pane_cases)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(8)

        self._exp_search_timer = QTimer(self)
        self._exp_search_timer.setSingleShot(True)
        self._exp_search_timer.setInterval(180)
        self._exp_search_timer.timeout.connect(self._apply_explorer_filter)

        search_row = QHBoxLayout()
        search_row.setSpacing(6)
        self.exp_search = QLineEdit()
        self.exp_search.setPlaceholderText("Cari Case ID...")
        self.exp_search.textChanged.connect(lambda _: self._exp_search_timer.start())
        search_row.addWidget(self.exp_search, stretch=1)

        btn_reset = QPushButton("Reset")
        btn_reset.clicked.connect(self._on_explorer_reset)
        search_row.addWidget(btn_reset)
        cl.addLayout(search_row)

        self.cmb_exp_group = QComboBox()
        self.cmb_exp_group.addItems([
            "Semua case",
            "Contains O_Accepted (11.7 C)",
            "Contains O_Refused (11.7 D)",
            "Endpoint O_Cancelled (11.7 E)",
            "Fraud >= 2x complete (11.15)",
            "Resource sama (11.18)",
            "O_Cancelled -> O_Accepted (11.22)",
        ])
        _setup_combo_box(self.cmb_exp_group, min_width=200)
        self.cmb_exp_group.currentIndexChanged.connect(self._on_explorer_group_changed)
        cl.addWidget(self.cmb_exp_group)

        self.lbl_exp_group_info = QLabel("Memuat daftar case...")
        self.lbl_exp_group_info.setWordWrap(True)
        self.lbl_exp_group_info.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
        cl.addWidget(self.lbl_exp_group_info)

        self.table_exp_cases = QTableView()
        self.table_exp_cases.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_exp_cases.horizontalHeader().setStretchLastSection(True)
        self.table_exp_cases.verticalHeader().setVisible(False)
        self.table_exp_cases.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table_exp_cases.setStyleSheet("QTableView { border: none; border-radius: 6px; }")
        self.table_exp_cases.clicked.connect(self._on_exp_case_clicked)
        cl.addWidget(self.table_exp_cases, stretch=1)
        splitter.addWidget(pane_cases)

        # ---- PANE 3: Right Case Inspector (Timeline Strip + Graph/Table Switch) ----
        pane_detail = QWidget()
        dl = QVBoxLayout(pane_detail)
        dl.setContentsMargins(6, 0, 0, 0)
        dl.setSpacing(10)

        hdr_row = QHBoxLayout()
        hdr_text_col = QVBoxLayout()
        hdr_text_col.setSpacing(2)
        self.lbl_exp_summary = QLabel("Pilih sebuah case untuk melihat alur event.")
        self.lbl_exp_summary.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {TEXT_PRIMARY};")
        hdr_text_col.addWidget(self.lbl_exp_summary)

        self.lbl_exp_flow = QLabel("—")
        self.lbl_exp_flow.setStyleSheet(f"font-size: 12px; color: {TEXT_MUTED};")
        hdr_text_col.addWidget(self.lbl_exp_flow)
        hdr_row.addLayout(hdr_text_col, stretch=1)

        btn_cases_filter = QPushButton("Filter && Kueri")
        btn_cases_filter.clicked.connect(lambda: self._open_filter_workbench())
        hdr_row.addWidget(btn_cases_filter)
        dl.addLayout(hdr_row)

        # Top timeline + right metrics box (Disco Case view top strip)
        strip_box = QFrame()
        strip_box.setObjectName("CaseTimelineBox")
        strip_box.setStyleSheet(
            f"QFrame#CaseTimelineBox {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        sb_l = QHBoxLayout(strip_box)
        sb_l.setContentsMargins(12, 10, 12, 10)
        sb_l.setSpacing(14)

        self.case_timeline_strip = CaseTimelineStripWidget()
        sb_l.addWidget(self.case_timeline_strip, stretch=1)

        meta_box = QWidget()
        meta_box.setMinimumWidth(175)
        meta_box.setMaximumWidth(220)
        mg = QGridLayout(meta_box)
        mg.setContentsMargins(6, 0, 0, 0)
        mg.setVerticalSpacing(4)
        mg.setHorizontalSpacing(8)
        self.lbl_case_meta: Dict[str, QLabel] = {}
        for r_i, (mk, mt) in enumerate([("events", "Event"), ("start", "Mulai"), ("dur", "Durasi"), ("variant", "Varian")]):
            lk = QLabel(mt)
            lk.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px;")
            lv = QLabel("—")
            lv.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            lv.setStyleSheet(f"color: {TEXT_PRIMARY}; font-size: 12px; font-weight: 700;")
            mg.addWidget(lk, r_i, 0)
            mg.addWidget(lv, r_i, 1)
            self.lbl_case_meta[mk] = lv
        sb_l.addWidget(meta_box)
        dl.addWidget(strip_box)

        # Switcher: Graph | Table + Detail Attributes checkbox
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)
        self.btn_case_graph = QPushButton("Graph")
        self.btn_case_graph.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_case_graph.clicked.connect(lambda: self._set_case_detail_mode("graph"))
        mode_row.addWidget(self.btn_case_graph)

        self.btn_case_table = QPushButton("Table")
        self.btn_case_table.setCursor(QCursor(Qt.PointingHandCursor))
        self.btn_case_table.clicked.connect(lambda: self._set_case_detail_mode("table"))
        mode_row.addWidget(self.btn_case_table)

        mode_row.addStretch()

        self.chk_exp_detail = QCheckBox("Tampilkan detail (Offer ID, Event ID / Atribut)")
        self.chk_exp_detail.setStyleSheet(f"font-size: 13px; color: {TEXT_MUTED};")
        self.chk_exp_detail.stateChanged.connect(self._on_exp_detail_toggled)
        mode_row.addWidget(self.chk_exp_detail)
        dl.addLayout(mode_row)

        # Stacked Detail Area: Page 0 = Graph Step Cards, Page 1 = Structured Event Table
        self.case_detail_stack = QStackedWidget()

        self.case_graph_scroll = QScrollArea()
        self.case_graph_scroll.setWidgetResizable(True)
        self.case_graph_scroll.setStyleSheet(
            f"QScrollArea {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        self.case_graph_container = QWidget()
        self.case_graph_container.setStyleSheet(f"background-color: {BG_CARD};")
        self.case_graph_layout = QVBoxLayout(self.case_graph_container)
        self.case_graph_layout.setContentsMargins(20, 16, 20, 16)
        self.case_graph_layout.setSpacing(4)
        self.case_graph_layout.setAlignment(Qt.AlignTop)
        self.case_graph_scroll.setWidget(self.case_graph_container)
        self.case_detail_stack.addWidget(self.case_graph_scroll)

        self.table_exp_events = QTableView()
        self.table_exp_events.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.table_exp_events.horizontalHeader().setStretchLastSection(True)
        self.table_exp_events.verticalHeader().setVisible(False)
        self.table_exp_events.setItemDelegateForColumn(1, ActivityLifecycleDelegate(self.table_exp_events))
        self.case_detail_stack.addWidget(self.table_exp_events)

        dl.addWidget(self.case_detail_stack, stretch=1)
        splitter.addWidget(pane_detail)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 6)
        root.addWidget(splitter, stretch=1)

        self._set_case_detail_mode("graph")
        return widget

    def _set_case_detail_mode(self, mode: str) -> None:
        self.case_detail_mode = mode
        self.case_detail_stack.setCurrentIndex(0 if mode == "graph" else 1)
        for m, btn in (("graph", self.btn_case_graph), ("table", self.btn_case_table)):
            if mode == m:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {NAVY}; color: #FFFFFF; border: 1px solid {NAVY}; "
                    f"border-radius: 8px; padding: 5px 16px; font-weight: 700; font-size: 13px; }}"
                )
            else:
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid {BORDER}; "
                    f"border-radius: 8px; padding: 5px 16px; font-weight: 500; font-size: 13px; }}"
                )

    def _render_cases_variants_list(self) -> None:
        b = self.bundle
        if not b or not b.variants:
            return
        vdf = b.variants.variants_df
        total_cases = b.overview.total_cases
        self.lbl_cases_var_hdr.setText(f"Variants ({fmt_int(b.variants.total_variants)})")

        names = ["Semua log"]
        counts_txt = [f"{fmt_int(total_cases)} case"]
        sort_cnts: List[int] = [total_cases]
        raw_keys: List[Optional[str]] = [None]
        tooltips = [f"Tampilkan seluruh {fmt_int(total_cases)} case"]

        if not vdf.empty:
            for r in vdf.itertuples(index=False):
                vn = str(r.variant_name)
                names.append(vn)
                counts_txt.append(f"{fmt_int(int(r.case_count))} ({fmt_num(float(r.percentage), 1)}%)")
                sort_cnts.append(int(r.case_count))
                raw_keys.append(vn)
                tooltips.append(f"{vn}: {r.trace_signature}")

        self._variant_row_keys = raw_keys
        model = VirtualColumnTableModel(
            ["Varian", "Case"],
            [names, counts_txt],
            sort_columns=[None, sort_cnts],
            tooltips_col0=tooltips,
            pin_row0=True,
            parent=self,
        )
        _set_sortable_model(self.table_variants, model)
        hh = self.table_variants.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table_variants.setColumnWidth(0, 108)
        self.table_variants.selectRow(0)

    def _on_variant_clicked(self, idx: QModelIndex) -> None:
        if not idx.isValid():
            return
        model = self.table_variants.model()
        r = idx.row()
        if isinstance(model, VirtualColumnTableModel):
            val = model.get_cell_value(r, 0)
            self.selected_variant_filter = None if (val is None or str(val) == "Semua log") else str(val)
            self._on_explorer_group_changed()
            return
        if hasattr(self, "_variant_row_keys") and 0 <= r < len(self._variant_row_keys):
            self.selected_variant_filter = self._variant_row_keys[r]
            self._on_explorer_group_changed()

    def _open_variant_in_cases(self, variant_name: str) -> None:
        self._set_active_tab(self.body_stack.indexOf(self.tab_cases))
        self.selected_variant_filter = variant_name
        if hasattr(self, "_variant_row_keys") and variant_name in self._variant_row_keys:
            row_i = self._variant_row_keys.index(variant_name)
            self.table_variants.selectRow(row_i)
        self._on_explorer_group_changed()

    def _on_explorer_group_changed(self) -> None:
        if not self.bundle:
            return
        idx = self.cmb_exp_group.currentIndex()
        b = self.bundle
        total = b.overview.total_cases

        if idx == 0:
            df = b.overview.case_table
            info = f"Menampilkan {fmt_int(len(df))} dari {fmt_int(total)} case"
        elif idx == 1:
            df = b.ex117.sub_c.case_df
            info = f"11.7 C (Contains O_Accepted): {fmt_int(len(df))} ({fmt_num(b.ex117.sub_c.case_percentage, self.f02_precision)}%)"
        elif idx == 2:
            df = b.ex117.sub_d.case_df
            info = f"11.7 D (Contains O_Refused): {fmt_int(len(df))} ({fmt_num(b.ex117.sub_d.case_percentage, self.f02_precision)}%)"
        elif idx == 3:
            df = b.ex117.sub_e.case_df
            info = f"11.7 E (Endpoint O_Cancelled): {fmt_int(len(df))} ({fmt_num(b.ex117.sub_e.case_percentage, self.f02_precision)}%)"
        elif idx == 4:
            df = b.ex1115.case_summary_df
            info = f"11.15 (Fraud >= 2x complete): {fmt_int(len(df))} ({fmt_num(b.ex1115.matching_percentage, self.f02_precision)}%)"
        elif idx == 5:
            df = b.ex1118.case_resource_summary_df
            info = f"11.18 (Resource sama): {fmt_int(b.ex1118.matching_case_count)} ({fmt_num(b.ex1118.matching_percentage, self.f02_precision)}%)"
        else:
            df = b.ex1122.case_summary_df
            info = f"11.22 (O_Cancelled -> O_Accepted): {fmt_int(len(df))} ({fmt_num(b.ex1122.matching_percentage, self.f02_precision)}%)"

        if self.selected_variant_filter and b.variants and not df.empty:
            v_map = b.variants.case_variant_map
            mask = df["case_id"].astype(str).map(lambda c: v_map.get(c) == self.selected_variant_filter)
            df = df[mask]
            info = f"{self.selected_variant_filter} + {info}: {fmt_int(len(df))} case"

        self.lbl_exp_group_info.setText(info)
        self._exp_current_df = df
        self._apply_explorer_filter()

    def _apply_explorer_filter(self) -> None:
        self._on_explorer_filter(self.exp_search.text())

    def _on_explorer_filter(self, text: str) -> None:
        if not hasattr(self, "_exp_current_df") or self._exp_current_df is None:
            return
        if not text.strip():
            self._populate_explorer_case_list(self._exp_current_df)
        else:
            filtered = self._exp_current_df[
                self._exp_current_df["case_id"].astype(str).str.contains(text.strip(), regex=False, case=False, na=False)
            ]
            self._populate_explorer_case_list(filtered)

    def _on_explorer_reset(self) -> None:
        self.exp_search.clear()
        self.selected_variant_filter = None
        if hasattr(self, "table_variants") and self.table_variants.model() is not None:
            self.table_variants.selectRow(0)
        self.cmb_exp_group.setCurrentIndex(0)
        if self.bundle:
            self._on_explorer_group_changed()

    def _populate_explorer_case_list(self, df: pd.DataFrame) -> None:
        headers = ["Case ID", "Event", "Lolos di"]
        tags_map = self.bundle.case_category_tags if self.bundle else getattr(self, "_case_category_tags", {})
        cids = df["case_id"].astype(str).tolist() if not df.empty else []
        if df.empty:
            ecnts: Sequence[Any] = []
        elif "event_count" in df.columns:
            ecnts = df["event_count"].to_numpy()
        elif "case_total_events" in df.columns:
            ecnts = df["case_total_events"].to_numpy()
        elif self.bundle is not None and not self.bundle.overview.case_table.empty:
            ev_map = self.bundle.overview.case_table["event_count"]
            ecnts = [int(ev_map.get(cid, 0)) if cid in ev_map.index else "—" for cid in cids]
        else:
            ecnts = ["—"] * len(cids)

        tags_col = [tags_map.get(str(cid), "—") for cid in cids]
        self._exp_raw_cids = cids
        model = VirtualColumnTableModel(
            headers,
            [cids, ecnts, tags_col],
            tooltips_col0=cids,
            parent=self,
        )
        _set_sortable_model(self.table_exp_cases, model)
        hh = self.table_exp_cases.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Interactive)
        hh.setSectionResizeMode(1, QHeaderView.Interactive)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.table_exp_cases.setColumnWidth(0, 185)
        self.table_exp_cases.setColumnWidth(1, 62)

        if cids:
            self.table_exp_cases.selectRow(0)
            self._display_explorer_case_events(cids[0])
        else:
            self.lbl_exp_summary.setText("Tidak ada case yang cocok dengan filter.")
            self.lbl_exp_flow.setText("—")
            self._current_exp_ev_df = pd.DataFrame()
            self.case_timeline_strip.set_events(pd.DataFrame(), set())
            self._render_case_graph_view(pd.DataFrame(), set())
            self.table_exp_events.setModel(Simple3ColTableModel(["Waktu", "Aktivitas", "Resource"], [], self))

    def _on_exp_case_clicked(self, idx: QModelIndex) -> None:
        if not idx.isValid():
            return
        row = idx.row()
        model = self.table_exp_cases.model()
        if isinstance(model, VirtualColumnTableModel):
            cid = model.get_cell_value(row, 0)
            if cid is not None:
                self._display_explorer_case_events(str(cid))
            return
        if hasattr(self, "_exp_raw_cids") and 0 <= row < len(self._exp_raw_cids):
            self._display_explorer_case_events(self._exp_raw_cids[row])

    def _display_explorer_case_events(self, case_id: str) -> None:
        b = self.bundle
        if not b or not case_id:
            return
        ev_df = b.context.get_case_events(case_id)
        if ev_df.empty:
            return

        cs = b.context.case_summary_df
        dur_d = 0.0
        f_act = "-"
        l_act = "-"
        start_s = "-"
        if case_id in cs.index:
            row = cs.loc[case_id]
            dur_d = float(row["duration_days"])
            f_act = str(row["first_activity"])
            l_act = str(row["last_activity"])
            start_s = format_timestamp_compact(str(row["start_timestamp"]))

        var_name = b.variants.case_variant_map.get(case_id, "—") if b.variants else "—"
        self.lbl_exp_summary.setText(
            f"{format_case_id_middle(case_id, max_len=45)} ({fmt_int(len(ev_df))} event)"
        )
        self.lbl_exp_summary.setToolTip(str(case_id))
        self.lbl_exp_flow.setText(f"Aktivitas awal: {f_act}, aktivitas akhir: {l_act}")

        self.lbl_case_meta["events"].setText(fmt_int(len(ev_df)))
        self.lbl_case_meta["start"].setText(start_s)
        self.lbl_case_meta["dur"].setText(f"{fmt_num(dur_d, self.f02_precision)} hari")
        self.lbl_case_meta["variant"].setText(var_name)

        self._current_exp_case_id = case_id
        self._current_exp_ev_df = ev_df
        self._render_explorer_events_table()

    def _on_exp_detail_toggled(self, _) -> None:
        self._render_explorer_events_table()

    def _resolve_detail_extra_columns(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        has_bpic_detail = ("OfferID" in df.columns) or ("EventID" in df.columns)
        if has_bpic_detail:
            return True, ["OfferID", "EventID"]
        core_skip = {
            "case:concept:name",
            "concept:name",
            "time:timestamp",
            "lifecycle:transition",
            "org:resource",
            "_event_idx",
            "_trace_pos",
        }
        avail = (
            self.bundle.report.detected_event_attributes
            if self.bundle and self.bundle.report.detected_event_attributes
            else [c for c in df.columns if c not in core_skip and not str(c).startswith("case:")]
        )
        extra_cols = [c for c in avail if c in df.columns and c not in core_skip][:3]
        return False, extra_cols

    def _render_explorer_events_table(self) -> None:
        if not hasattr(self, "_current_exp_ev_df") or self._current_exp_ev_df.empty:
            return
        df = self._current_exp_ev_df
        show_detail = self.chk_exp_detail.isChecked()

        has_bpic_detail, extra_cols = self._resolve_detail_extra_columns(df)
        if show_detail:
            headers = (
                ["Waktu", "Aktivitas", "Resource", "Offer ID", "Event ID"]
                if has_bpic_detail
                else ["Waktu", "Aktivitas", "Resource"] + extra_cols
            )
        else:
            headers = ["Waktu", "Aktivitas", "Resource"]

        rows: List[List[Any]] = []
        subtexts: Dict[Tuple[int, int], str] = {}
        ev_list = df.to_dict(orient="records")
        for idx_r, rec in enumerate(ev_list):
            ts_str = format_timestamp_compact(str(rec.get("time:timestamp", "—")))
            act = str(rec.get("concept:name", "—"))
            lc_raw = rec.get("lifecycle:transition", "")
            lc = "" if pd.isna(lc_raw) else str(lc_raw).strip()
            if lc:
                subtexts[(idx_r, 1)] = f"lifecycle: {lc}"

            res_raw = rec.get("org:resource", "")
            if pd.isna(res_raw) or not str(res_raw).strip():
                grp_raw = rec.get("org:group", "")
                res = "—" if pd.isna(grp_raw) or not str(grp_raw).strip() else str(grp_raw).strip()
            else:
                res = str(res_raw).strip()

            if show_detail:
                extra_vals = []
                for col_name in extra_cols:
                    raw_v = rec.get(col_name, "")
                    extra_vals.append("—" if pd.isna(raw_v) or not str(raw_v).strip() else str(raw_v).strip())
                rows.append([ts_str, act, res] + extra_vals)
            else:
                rows.append([ts_str, act, res])

        group_code_map = {1: "11.7 C", 2: "11.7 D", 3: "11.7 E", 4: "11.15", 5: "11.18", 6: "11.22"}
        code = group_code_map.get(self.cmb_exp_group.currentIndex(), "")
        has_lc = self.bundle.report.has_lifecycle if self.bundle else True
        hl_rows = set(self._compute_highlight_indices(ev_list, code, has_lifecycle=has_lc)) if code else set()

        model = Simple3ColTableModel(headers, rows, self, subtexts=subtexts, highlight_rows=hl_rows)
        self.table_exp_events.setModel(model)
        self.table_exp_events.verticalHeader().setDefaultSectionSize(44 if subtexts else 32)
        self.table_exp_events.resizeRowsToContents()
        hh = self.table_exp_events.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.Interactive)
        self.table_exp_events.setColumnWidth(0, 145)
        self.table_exp_events.setColumnWidth(1, 240)
        if show_detail and len(headers) > 3:
            self.table_exp_events.setColumnWidth(2, 110)
            for col_i in range(3, len(headers) - 1):
                self.table_exp_events.setColumnWidth(col_i, 120)
            hh.setSectionResizeMode(len(headers) - 1, QHeaderView.Stretch)
        else:
            hh.setSectionResizeMode(2, QHeaderView.Stretch)

        self.case_timeline_strip.set_events(df, hl_rows)
        self._render_case_graph_view(df, hl_rows)

    def _render_case_graph_view(self, df: pd.DataFrame, hl_rows: set) -> None:
        while self.case_graph_layout.count():
            item = self.case_graph_layout.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if df is None or df.empty:
            lbl = QLabel("Pilih sebuah case untuk melihat diagram alur event.")
            lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 13px;")
            self.case_graph_layout.addWidget(lbl)
            return

        show_detail = self.chk_exp_detail.isChecked()
        _, extra_cols = self._resolve_detail_extra_columns(df)
        ev_list = df.to_dict(orient="records")
        ts_series = pd.to_datetime(df["time:timestamp"], utc=True, errors="coerce")
        ts_list = ts_series.tolist()

        max_cards = 120
        n_total = len(ev_list)
        render_count = min(n_total, max_cards)

        card_h = 72 if show_detail else 58
        for idx in range(render_count):
            rec = ev_list[idx]
            is_hl = idx in hl_rows
            act = str(rec.get("concept:name", "—"))
            ts_str = format_timestamp_compact(str(rec.get("time:timestamp", "—")))
            lc_raw = rec.get("lifecycle:transition", "")
            lc = "" if pd.isna(lc_raw) else str(lc_raw).strip()

            res_raw = rec.get("org:resource", "")
            if pd.isna(res_raw) or not str(res_raw).strip():
                grp_raw = rec.get("org:group", "")
                res = "tanpa resource" if pd.isna(grp_raw) or not str(grp_raw).strip() else str(grp_raw).strip()
            else:
                res = str(res_raw).strip()

            card = QFrame()
            card.setObjectName("CaseGraphCard")
            card.setFixedHeight(card_h)
            card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            if is_hl:
                card.setStyleSheet(
                    f"QFrame#CaseGraphCard {{ background-color: {AMBER_BG}; border: 1px solid {AMBER_BORDER}; border-radius: 10px; }}"
                )
            else:
                card.setStyleSheet(
                    f"QFrame#CaseGraphCard {{ background-color: {BG_SURFACE_MUTED}; border: 1px solid {BORDER}; border-radius: 10px; }}"
                )
            cl = QHBoxLayout(card)
            cl.setContentsMargins(12, 8, 14, 8)
            cl.setSpacing(12)

            badge_num = QLabel(str(idx + 1))
            badge_num.setFixedSize(28, 28)
            badge_num.setAlignment(Qt.AlignCenter)
            badge_num.setStyleSheet(
                f"background-color: {AMBER_TEXT if is_hl else NAVY}; color: #FFFFFF; "
                f"border-radius: 6px; font-size: 12px; font-weight: 700;"
            )
            cl.addWidget(badge_num)

            txt_col = QVBoxLayout()
            txt_col.setSpacing(2)
            lbl_act = QLabel(act)
            lbl_act.setStyleSheet(
                f"color: {AMBER_TEXT if is_hl else TEXT_PRIMARY}; font-size: 13px; font-weight: 700;"
            )
            txt_col.addWidget(lbl_act)

            meta_line = f"{ts_str}   oleh {res}"
            if lc:
                meta_line += f"   (lifecycle: {lc})"
            if show_detail:
                for col_name in extra_cols:
                    raw_v = rec.get(col_name, "")
                    if not pd.isna(raw_v) and str(raw_v).strip() and str(raw_v).strip().lower() != "nan":
                        meta_line += f"   {col_name}: {str(raw_v).strip()}"
            lbl_meta = QLabel(meta_line)
            lbl_meta.setWordWrap(True)
            lbl_meta.setStyleSheet(f"color: {AMBER_TEXT if is_hl else TEXT_MUTED}; font-size: 12px;")
            txt_col.addWidget(lbl_meta)
            cl.addLayout(txt_col, stretch=1)

            self.case_graph_layout.addWidget(card)

            if idx < render_count - 1:
                conn_w = QWidget()
                conn_w.setFixedHeight(28)
                conn_w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                conn_row = QHBoxLayout(conn_w)
                conn_row.setContentsMargins(20, 2, 0, 2)
                conn_row.setSpacing(8)
                t_curr = ts_list[idx]
                t_next = ts_list[idx + 1]
                wait_sec = 0.0
                if pd.notna(t_curr) and pd.notna(t_next):
                    wait_sec = max((t_next - t_curr).total_seconds(), 0.0)
                arrow_lbl = QLabel(f"↓   {format_wait_duration(wait_sec)}")
                arrow_lbl.setStyleSheet(
                    f"background-color: {BG_CARD}; color: {TEXT_MUTED}; border: 1px solid {BORDER}; "
                    f"border-radius: 6px; padding: 2px 10px; font-size: 11px; font-weight: 600;"
                )
                conn_row.addWidget(arrow_lbl)
                conn_row.addStretch()
                self.case_graph_layout.addWidget(conn_w)

        if n_total > max_cards:
            lbl_cap = QLabel(
                f"Menampilkan {max_cards} dari {fmt_int(n_total)} event pada mode Graph. Buka tab Table untuk melihat semua event."
            )
            lbl_cap.setFixedHeight(28)
            lbl_cap.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; padding-top: 6px;")
            self.case_graph_layout.addWidget(lbl_cap)

        total_h = 32 + render_count * card_h + max(render_count - 1, 0) * (28 + 8) + (36 if n_total > max_cards else 0)
        self.case_graph_container.setMinimumHeight(total_h)
        self.case_graph_container.adjustSize()

    def _select_case_in_explorer(self, case_id: str) -> None:
        self._set_active_tab(self.body_stack.indexOf(self.tab_cases))
        self.selected_variant_filter = None
        if hasattr(self, "table_variants") and self.table_variants.model() is not None:
            self.table_variants.selectRow(0)
        self.cmb_exp_group.setCurrentIndex(0)
        self.exp_search.setText(case_id)
        self._display_explorer_case_events(case_id)

    # ------------------------------------------------------------------
    # ACTIONS & LOGIC HANDLERS
    # ------------------------------------------------------------------
    def _show_about_dialog(self) -> None:
        dlg = AboutDialog(self)
        dlg.exec()

    def _show_all_activities_dialog(self) -> None:
        if not self.bundle:
            return
        dlg = ActivityListDialog(self.bundle.overview.activity_table, self)
        dlg.exec()

    def _show_case_duration_dialog(self) -> None:
        if not self.bundle:
            return
        dlg = CaseDurationDialog(self.bundle.overview.case_table, self)
        dlg.case_double_clicked.connect(self._select_case_in_explorer)
        dlg.exec()

    def _show_fast_slow_dialog(self) -> None:
        if not self.bundle:
            return
        dlg = FastSlowDialog(self.bundle.overview, self)
        dlg.exec()

    def _show_ganti_data_menu(self) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            f"QMenu {{ background-color: {BG_CARD}; color: {TEXT_PRIMARY}; border: 1px solid {BORDER}; "
            f"border-radius: 8px; padding: 6px; }} "
            f"QMenu::item {{ padding: 6px 14px; border-radius: 4px; }} "
            f"QMenu::item:selected {{ background-color: {SELECTION_BG}; color: {SELECTION_TEXT}; }}"
        )

        act_browse = menu.addAction("Impor Berkas XES (.xes / .xes.gz)...")
        act_browse.triggered.connect(self.on_browse_xes)

        act_rerun = menu.addAction("Jalankan Ulang Semua Analisis")
        act_rerun.triggered.connect(self.on_rerun_all)

        pos = self.btn_ganti_data.mapToGlobal(QPoint(0, self.btn_ganti_data.height()))
        menu.exec(pos)

    def on_browse_xes(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Berkas Event Log XES", os.getcwd(), "XES Files (*.xes *.xes.gz)"
        )
        if path:
            self.start_analysis(path)

    def on_load_sepsis(self) -> None:
        proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        rel_candidates = (
            "data/Sepsis Cases - Event Log.xes.gz",
            "Sepsis Cases - Event Log.xes.gz",
            "data/Sepsis Cases - Event Log.xes",
            "Sepsis Cases - Event Log.xes",
            "data/Sepsis_Cases_-_Event_Log.xes.gz",
            "data/SepsisCases.xes",
            "data/Sepsis.xes",
        )
        for base_dir in (os.getcwd(), proj_root, os.path.expanduser("~/Downloads")):
            for rel in rel_candidates:
                cand = os.path.join(base_dir, rel)
                if os.path.exists(cand):
                    self.start_analysis(cand)
                    return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Berkas Sepsis Cases Event Log (.xes / .xes.gz)",
            os.path.expanduser("~/Downloads"),
            "XES Files (*.xes *.xes.gz)",
        )
        if path:
            self.start_analysis(path)

    def on_load_bpic17(self) -> None:
        proj_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        rel_candidates = (
            "data/BPI Challenge 2017.xes.gz",
            "BPI Challenge 2017.xes.gz",
            "data/BPI_Challenge_2017.xes.gz",
            "BPI_Challenge_2017.xes.gz",
            "data/BPI Challenge 2017.xes",
            "BPI Challenge 2017.xes",
        )
        for base_dir in (os.getcwd(), proj_root):
            for rel in rel_candidates:
                cand = os.path.join(base_dir, rel)
                if os.path.exists(cand):
                    self.start_analysis(cand)
                    return
        QMessageBox.warning(
            self,
            "Berkas BPIC17 Tidak Ditemukan",
            "Unduh dataset BPI Challenge 2017 (.xes.gz) dan letakkan di folder proyek atau data/.",
        )

    def on_load_synthetic_log(self) -> None:
        syn_path = os.path.join(os.getcwd(), "data", "synthetic_edge_cases.xes")
        try:
            generate_synthetic_xes_file(syn_path)
            self.start_analysis(syn_path)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Membuat Log Sintetis", str(exc))

    def on_rerun_all(self) -> None:
        if not self.bundle:
            return
        self.start_analysis(
            self.bundle.report.file_path,
            existing_context=self.bundle.context,
            keep_original_bundle=self._is_filtered_run,
        )

    def start_analysis(
        self,
        file_path: str,
        existing_context: Optional[EventLogContext] = None,
        keep_original_bundle: bool = False,
    ) -> None:
        if self.worker is not None and self.worker.isRunning():
            return

        if not keep_original_bundle:
            self._is_filtered_run = False
            self.active_filter_desc = ""
            self._active_filter_steps = []
            if hasattr(self, "filter_banner"):
                self.filter_banner.setVisible(False)
        self._reset_discovery_state("Menunggu pemuatan event log selesai...")
        self.lbl_header_file.setText(os.path.basename(file_path))
        self.badge_status.set_status("busy", "Memuat...")
        self.pbar_load.setValue(5)
        self.lbl_load_time.setText("Membaca XES...")
        self.box_error.setVisible(False)
        self.box_warnings.setVisible(False)
        self.lbl_detected_attrs.setVisible(False)
        self.btn_ganti_data.setEnabled(False)
        self.btn_ekspor.setEnabled(False)
        self.status_bar.showMessage("Memuat dan menganalisis event log...")

        self.worker = AnalysisWorker(file_path=file_path, existing_context=existing_context)
        self.worker.progress_changed.connect(self._on_analysis_progress)
        self.worker.finished_bundle.connect(self._on_analysis_finished)
        self.worker.failed_error.connect(self._on_analysis_failed)
        self.worker.start()

    def _on_analysis_progress(self, pct: int, msg: str) -> None:
        self.pbar_load.setValue(pct)
        self.lbl_load_time.setText(msg)

    def _on_analysis_failed(self, err_msg: str) -> None:
        self._pending_applied_filter = None
        self._reset_discovery_state("Gagal memuat berkas XES.")
        self.btn_ganti_data.setEnabled(True)
        self.btn_ekspor.setEnabled(self.bundle is not None)
        self.badge_status.set_status("failed", "✕ Gagal")
        self.pbar_load.setValue(0)
        self.lbl_load_time.setText("Gagal memuat berkas.")
        self.box_error.setVisible(True)
        self.lbl_err_msg.setText(err_msg)
        self.status_bar.showMessage("Gagal memuat berkas XES.")
        QMessageBox.critical(self, "Kesalahan Impor / Validasi XES", err_msg)

    def _on_analysis_finished(self, bundle: FullAnalysisBundle) -> None:
        self.btn_ganti_data.setEnabled(True)
        self.btn_ekspor.setEnabled(True)
        self.bundle = bundle
        if not self._is_filtered_run:
            self._original_bundle = bundle
            self.filter_banner.setVisible(False)
        else:
            orig_cases = self._original_bundle.overview.total_cases if self._original_bundle else bundle.overview.total_cases
            orig_events = self._original_bundle.overview.total_events if self._original_bundle else bundle.overview.total_events
            step_cnt = len(self._active_filter_steps)
            step_prefix = f"Filter aktif ({step_cnt} lapis)" if step_cnt > 1 else "Filter aktif"
            banner_txt = (
                f"{step_prefix}: {self.active_filter_desc} "
                f"(Menampilkan {fmt_int(bundle.overview.total_cases)}/{fmt_int(orig_cases)} case • "
                f"{fmt_int(bundle.overview.total_events)}/{fmt_int(orig_events)} event)"
            )
            self.lbl_filter_banner.setText(banner_txt)
            self.lbl_filter_banner.setToolTip(banner_txt)
            self.filter_banner.setVisible(True)
        rep = bundle.report
        ov = bundle.overview

        self.badge_status.set_status("valid", "✓ Valid")
        self.pbar_load.setValue(100)
        self.lbl_load_time.setText(f"Data dimuat dalam {fmt_num(rep.load_time_seconds, 2)} detik.")
        self.lbl_header_file.setText(rep.file_name)
        self.status_bar.showMessage("Siap.")

        if rep.warnings:
            self.lbl_warnings_msg.setText("Peringatan validasi: " + " | ".join(rep.warnings))
            self.box_warnings.setVisible(True)
        else:
            self.box_warnings.setVisible(False)

        if bundle.case_category_tags:
            self._case_category_tags = bundle.case_category_tags
        else:
            self._case_category_tags = _compute_case_category_tags(
                ov, bundle.ex117, bundle.ex1115, bundle.ex1118, bundle.ex1122
            )

        # 1. Update Tab Data
        self.card_cases.set_content(fmt_int(rep.total_cases), label="Case")
        self.card_events.set_content(fmt_int(rep.total_events), label="Event")
        self.card_acts.set_content(fmt_int(ov.unique_activities), label="Aktivitas")
        self.card_resources.set_content(fmt_int(ov.unique_resources), label="Resource unik")

        # Chips
        has_cid = "case:concept:name" not in rep.missing_required and rep.is_valid
        has_act = "concept:name" not in rep.missing_required and rep.is_valid
        has_ts = "time:timestamp" not in rep.missing_required and rep.is_valid
        self.chip_case_id.set_state(has_cid)
        self.chip_concept_name.set_state(has_act)
        self.chip_timestamp.set_state(has_ts)
        self.chip_lifecycle.set_state(rep.has_lifecycle)
        self.chip_resource.set_state(rep.has_resource)
        self.chip_org_group.set_state(rep.has_org_group)

        extra_attrs = rep.detected_event_attributes[:10]
        if extra_attrs:
            more = f" (+{len(rep.detected_event_attributes) - 10} lainnya)" if len(rep.detected_event_attributes) > 10 else ""
            self.lbl_detected_attrs.setText(
                f"Atribut tambahan terdeteksi ({len(rep.available_columns)} kolom): {', '.join(extra_attrs)}{more}"
            )
            self.lbl_detected_attrs.setVisible(True)
        else:
            self.lbl_detected_attrs.setVisible(False)

        self._reset_discovery_state(
            f"Log aktif siap ({rep.file_name}, {fmt_int(rep.total_cases)} case, {fmt_int(rep.total_events)} event). "
            "Pilih algoritma lalu jalankan Process Discovery."
        )

        # Activity Bars (top 5)
        while self.box_act_bars.count():
            item = self.box_act_bars.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        top5 = ov.activity_table.head(5)
        max_cnt = top5["event_count"].max() if not top5.empty else 1
        for _, r in top5.iterrows():
            act_bar = BarAktivitas(str(r["activity"]), int(r["event_count"]), max_cnt)
            self.box_act_bars.addWidget(act_bar)

        self.btn_see_all_acts.setText(f"Lihat semua {ov.unique_activities} aktivitas")

        # Lifecycle Distribution Bars (Section 3a)
        while self.box_lc_bars.count():
            item = self.box_lc_bars.takeAt(0)
            w = item.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()

        if ov.lifecycle_counts:
            max_lc = max(ov.lifecycle_counts.values())
            for lc_name, lc_cnt in ov.lifecycle_counts.items():
                self.box_lc_bars.addWidget(BarAktivitas(lc_name, lc_cnt, max_lc))
        else:
            lbl_nolc = QLabel("Atribut lifecycle:transition tidak tersedia pada log ini.")
            lbl_nolc.setStyleSheet(f"background: transparent; border: none; color: {TEXT_MUTED}; font-size: 12px;")
            self.box_lc_bars.addWidget(lbl_nolc)

        # Time range & Histogram
        t_start = format_timestamp_compact(str(ov.log_start_time))
        t_end = format_timestamp_compact(str(ov.log_end_time))
        self.lbl_time_range.setText(f"{t_start} – {t_end}")
        if not ov.case_table.empty:
            self.hist_durasi.set_durations(ov.case_table["duration_days"].to_numpy())
        else:
            self.hist_durasi.set_durations([])

        # Smart default Jalur % and zoom on Map (clean backbone on large logs)
        if bundle.dfg is not None:
            default_paths = 100 if len(bundle.dfg.edges) <= 25 else 18
            default_zoom = 100 if len(bundle.dfg.nodes) <= 12 else 82
            self.slider_map_acts.blockSignals(True)
            self.slider_map_paths.blockSignals(True)
            self.slider_map_zoom.blockSignals(True)
            self.slider_map_acts.setValue(100)
            self.slider_map_paths.setValue(default_paths)
            self.slider_map_zoom.setValue(default_zoom)
            self.lbl_map_acts_val.setText("100%")
            self.lbl_map_paths_val.setText(f"{default_paths}%")
            self.lbl_map_zoom.setText(f"{default_zoom}%")
            self.dfg_view.set_zoom_pct(default_zoom)
            self.slider_map_acts.blockSignals(False)
            self.slider_map_paths.blockSignals(False)
            self.slider_map_zoom.blockSignals(False)
        self._custom_filter_result = self._restore_applied_filter_presentation(bundle.context)
        self._activity_stats_context = bundle.context
        self.selected_variant_filter = None

        # Refresh all precision-dependent numbers across Data, Map, Statistics, Cases
        self._refresh_all_numbers_precision()

        # 3. Update Cases Explorer (Variants + Case List)
        self._render_cases_variants_list()
        self._on_explorer_group_changed()

    def _refresh_all_numbers_precision(self) -> None:
        b = self.bundle
        if not b:
            return
        p = self.f02_precision
        ov = b.overview
        self._update_f02_durations(ov)

        # Fast vs Slow summary
        self.lbl_fast_slow_summary.setText(
            f"Fast (< 45 hari): {fmt_int(ov.fast_cases_count)} ({fmt_num(ov.fast_cases_pct, p)}%), "
            f"Slow (>= 45 hari): {fmt_int(ov.slow_cases_count)} ({fmt_num(ov.slow_cases_pct, p)}%)"
        )

        # Refresh Map, Statistics (Ringkasan, Aktivitas, Resource, Filter & Kueri), and Case metadata
        self._render_tab_map()
        self._render_tab_statistics()
        if hasattr(self, "_current_exp_case_id") and self._current_exp_case_id:
            self._display_explorer_case_events(self._current_exp_case_id)

    def _update_f02_durations(self, ov: OverviewResult) -> None:
        p = self.f02_precision
        if self.f02_unit == "hari":
            unit_s = "hari"
            mean_val = f"{fmt_num(ov.mean_cycle_time_days, p)} hari"
            min_v = fmt_num(ov.min_cycle_time_days, p)
            med_v = fmt_num(ov.median_cycle_time_days, p)
            max_v = fmt_num(ov.max_cycle_time_days, p)
            std_v = f"{fmt_num(ov.std_cycle_time_days, p)} hari"
        elif self.f02_unit == "jam":
            unit_s = "jam"
            mean_val = f"{fmt_num(ov.mean_cycle_time_hours, p)} jam"
            min_v = fmt_num(ov.min_cycle_time_days * 24, p)
            med_v = fmt_num(ov.median_cycle_time_days * 24, p)
            max_v = fmt_num(ov.max_cycle_time_days * 24, p)
            std_v = f"{fmt_num(ov.std_cycle_time_days * 24, p)} jam"
        else:
            unit_s = "dtk"
            mean_val = f"{fmt_int(round(ov.mean_cycle_time_days * 86400))} dtk"
            min_v = fmt_int(round(ov.min_cycle_time_days * 86400))
            med_v = fmt_int(round(ov.median_cycle_time_days * 86400))
            max_v = fmt_int(round(ov.max_cycle_time_days * 86400))
            std_v = f"{fmt_int(round(ov.std_cycle_time_days * 86400))} dtk"

        self.card_dur.set_content(mean_val, label="Rata-rata durasi")
        self.lbl_dur_min.setText(f"{min_v} {unit_s}")
        self.lbl_dur_med.setText(f"{med_v} {unit_s}")
        self.lbl_dur_max.setText(f"{max_v} {unit_s}")
        self.lbl_std_dev.setText(std_v)

    # ------------------------------------------------------------------
    # EXPORT DIALOG & EXPORT LOGIC
    # ------------------------------------------------------------------
    def on_export_dialog(self) -> None:
        if not self.bundle:
            QMessageBox.warning(self, "Belum Ada Hasil", "Silakan muat berkas XES terlebih dahulu.")
            return

        dlg = ExportDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return

        choice = dlg.get_selected_option()
        b = self.bundle
        base_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", os.path.splitext(b.report.file_name)[0]).strip("_").lower() or "event_log"

        try:
            if choice == 1:
                # Ringkasan jawaban CSV
                path, _ = QFileDialog.getSaveFileName(
                    self, "Simpan Ringkasan Jawaban CSV", f"ringkasan_jawaban_{base_slug}.csv", "CSV Files (*.csv)"
                )
                if path:
                    sum_df = build_summary_dataframe(
                        b.context, b.overview, b.ex117, b.ex1115, b.ex1118, b.ex1122
                    )
                    sum_df.to_csv(path, index=False, encoding="utf-8-sig")
                    QMessageBox.information(self, "Ekspor Berhasil", f"Ringkasan jawaban disimpan ke:\n{path}")

            elif choice == 2:
                target_key = dlg.get_selected_case_target()
                if target_key == "all_bundle":
                    out_dir = QFileDialog.getExistingDirectory(self, "Pilih Folder Tujuan Ekspor Paket Lengkap")
                    if out_dir:
                        exported = export_all_to_directory(
                            out_dir, b.context, b.overview, b.ex117, b.ex1115, b.ex1118, b.ex1122
                        )
                        QMessageBox.information(
                            self,
                            "Ekspor Berhasil",
                            f"{len(exported)} berkas hasil analisis disimpan ke folder:\n{out_dir}",
                        )
                else:
                    df, default_name, title = get_export_target_dataframe(
                        target_key, b.context, b.overview, b.ex117, b.ex1115, b.ex1118, b.ex1122
                    )
                    path, _ = QFileDialog.getSaveFileName(
                        self, f"Simpan {title}", default_name, "CSV Files (*.csv)"
                    )
                    if path:
                        df.to_csv(path, index=False, encoding="utf-8-sig")
                        QMessageBox.information(self, "Ekspor Berhasil", f"{title} disimpan ke:\n{path}")

            elif choice == 3:
                # HTML Report
                path, _ = QFileDialog.getSaveFileName(
                    self, "Simpan Laporan HTML", f"laporan_analisis_{base_slug}.html", "HTML Files (*.html)"
                )
                if path:
                    sum_df = build_summary_dataframe(
                        b.context, b.overview, b.ex117, b.ex1115, b.ex1118, b.ex1122
                    )
                    html_txt = generate_html_report(
                        b.context, b.overview, b.ex117, b.ex1115, b.ex1118, b.ex1122, sum_df
                    )
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(html_txt)
                    QMessageBox.information(self, "Ekspor Berhasil", f"Laporan HTML disimpan ke:\n{path}")

            elif choice == 4:
                is_subset = bool(getattr(self, "_active_filter_labels", []))
                default_xes = f"{base_slug}_subset.xes" if is_subset else f"{base_slug}.xes"
                path, _ = QFileDialog.getSaveFileName(
                    self, "Simpan Event Log XES", default_xes, "XES Files (*.xes *.xes.gz)"
                )
                if path:
                    saved_path = export_context_to_xes(path, b.context)
                    QMessageBox.information(
                        self,
                        "Ekspor Berhasil",
                        f"Event log XES ({b.report.total_cases:,} case, {b.report.total_events:,} event) disimpan ke:\n{saved_path}",
                    )
        except Exception as exc:
            QMessageBox.critical(self, "Ekspor Gagal", str(exc))
