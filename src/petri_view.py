"""Native interactive PySide6 Petri net renderer, layout engine, and PNG/SVG exporter."""

from __future__ import annotations

import math
import os
import textwrap
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QTransform,
)
from PySide6.QtSvg import QSvgGenerator
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsView,
    QWidget,
)

# Palette aligned with DESIGN.md Light Mode tokens
NAVY = "#0B1F5C"
BG_CARD = "#FFFFFF"
BG_SURFACE_MUTED = "#F8FAFC"
BORDER = "#E2E8F0"
TEXT_PRIMARY = "#0F172A"
TEXT_MUTED = "#64748B"
GREEN = "#16A34A"
GREEN_BG = "#DCFCE7"
BLUE_BG = "#EFF6FF"
SLATE_DARK = "#334155"
ARC_COLOR = "#475569"
ARC_BACK_COLOR = "#64748B"


@dataclass
class NodePos:
    """Layout geometry and metadata for a single Petri net place or transition."""

    node_id: str
    kind: str  # "place", "transition", "silent"
    label: str
    raw_name: str
    x: float
    y: float
    width: float
    height: float
    is_initial: bool = False
    is_final: bool = False
    tokens_im: int = 0
    tokens_fm: int = 0
    tooltip: str = ""
    layer: int = 0

    @property
    def cx(self) -> float:
        return self.x + self.width / 2.0

    @property
    def cy(self) -> float:
        return self.y + self.height / 2.0


@dataclass
class ArcGeom:
    """Layout metadata for a directed Petri net arc."""

    src_id: str
    dst_id: str
    weight: int = 1
    is_back_edge: bool = False
    is_self_loop: bool = False


@dataclass
class PetriNetLayout:
    """Complete 2D layout for a Petri net."""

    nodes: Dict[str, NodePos] = field(default_factory=dict)
    arcs: List[ArcGeom] = field(default_factory=list)
    width: float = 0.0
    height: float = 0.0


def _wrap_transition_label(text: str, width: int = 18, max_lines: int = 3) -> str:
    """Wraps long transition labels cleanly so nodes stay compact and readable."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return "—"
    lines = textwrap.wrap(cleaned, width=width, break_long_words=True, break_on_hyphens=True)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if len(lines[-1]) > 2:
            lines[-1] = lines[-1][:-1] + "…"
    return "\n".join(lines)


def _node_box_size(kind: str, wrapped_label: str) -> Tuple[float, float]:
    if kind == "place":
        return 42.0, 42.0
    if kind == "silent":
        return 24.0, 46.0
    lines = wrapped_label.split("\n")
    max_chars = max((len(ln) for ln in lines), default=6)
    w = float(max(118, min(176, max_chars * 8 + 26)))
    h = float(max(44, len(lines) * 17 + 18))
    return w, h


def _break_cycles_dfs(graph: nx.DiGraph, start_nodes: List[str]) -> Set[Tuple[str, str]]:
    """Identifies back-edges via DFS starting from initial-marking / root nodes."""
    visited: Set[str] = set()
    on_stack: Set[str] = set()
    back_edges: Set[Tuple[str, str]] = set()

    def dfs(u: str) -> None:
        visited.add(u)
        on_stack.add(u)
        for v in graph.successors(u):
            if u == v:
                back_edges.add((u, v))
            elif v in on_stack:
                back_edges.add((u, v))
            elif v not in visited:
                dfs(v)
        on_stack.remove(u)

    for s in start_nodes:
        if s in graph and s not in visited:
            dfs(s)
    for n in graph.nodes():
        if n not in visited:
            dfs(n)
    return back_edges


def compute_petri_net_layout(net: Any, initial_marking: Any, final_marking: Any) -> PetriNetLayout:
    """Computes a layered Left-to-Right layout for a PM4Py Petri net using NetworkX."""
    if net is None:
        return PetriNetLayout()

    im = initial_marking or {}
    fm = final_marking or {}

    graph = nx.DiGraph()
    obj_to_id: Dict[int, str] = {}
    node_meta: Dict[str, Dict[str, Any]] = {}

    places_sorted = sorted(net.places, key=lambda p: str(getattr(p, "name", "")))
    for idx, p in enumerate(places_sorted):
        nid = f"P_{idx}"
        obj_to_id[id(p)] = nid
        t_im = int(im.get(p, 0))
        t_fm = int(fm.get(p, 0))
        is_im = t_im > 0
        is_fm = t_fm > 0
        p_name = str(getattr(p, "name", nid))
        tip_parts = [f"Place: {p_name}"]
        if is_im:
            tip_parts.append(f"Initial marking: {t_im} token")
        if is_fm:
            tip_parts.append(f"Final marking: {t_fm} token")
        graph.add_node(nid)
        node_meta[nid] = {
            "kind": "place",
            "label": "",
            "raw_name": p_name,
            "is_initial": is_im,
            "is_final": is_fm,
            "tokens_im": t_im,
            "tokens_fm": t_fm,
            "tooltip": "\n".join(tip_parts),
        }

    trans_sorted = sorted(
        net.transitions,
        key=lambda t: (t.label is None, str(t.label or ""), str(getattr(t, "name", ""))),
    )
    for idx, t in enumerate(trans_sorted):
        nid = f"T_{idx}"
        obj_to_id[id(t)] = nid
        t_name = str(getattr(t, "name", nid))
        if t.label is None:
            kind = "silent"
            wrapped = "τ"
            tip = f"Silent transition (tau)\nID: {t_name}"
        else:
            kind = "transition"
            wrapped = _wrap_transition_label(str(t.label))
            tip = f"Aktivitas: {t.label}\nTransition ID: {t_name}"
        graph.add_node(nid)
        node_meta[nid] = {
            "kind": kind,
            "label": wrapped,
            "raw_name": t_name,
            "is_initial": False,
            "is_final": False,
            "tokens_im": 0,
            "tokens_fm": 0,
            "tooltip": tip,
        }

    arcs_out: List[ArcGeom] = []
    seen_edges: Set[Tuple[str, str]] = set()
    for arc in net.arcs:
        src = obj_to_id.get(id(arc.source))
        dst = obj_to_id.get(id(arc.target))
        if src is None or dst is None:
            continue
        weight = int(getattr(arc, "weight", 1) or 1)
        if (src, dst) not in seen_edges:
            graph.add_edge(src, dst, weight=weight)
            seen_edges.add((src, dst))
        arcs_out.append(
            ArcGeom(
                src_id=src,
                dst_id=dst,
                weight=weight,
                is_self_loop=(src == dst),
            )
        )

    if graph.number_of_nodes() == 0:
        return PetriNetLayout()

    components = list(nx.weakly_connected_components(graph))
    components.sort(
        key=lambda comp: (
            0 if any(node_meta[n]["is_initial"] for n in comp) else 1,
            -len(comp),
        )
    )

    all_nodes: Dict[str, NodePos] = {}
    all_back_edges: Set[Tuple[str, str]] = set()
    margin_x = 36.0
    y_cursor = 36.0
    x_gap = 64.0
    y_gap = 34.0
    comp_gap = 56.0
    max_right = 0.0

    for comp in components:
        sub = graph.subgraph(comp).copy()
        starts = [n for n in comp if node_meta[n]["is_initial"]]
        if not starts:
            starts = [n for n in comp if sub.in_degree(n) == 0]
        if not starts:
            starts = sorted(comp)[:1]

        back_edges = _break_cycles_dfs(sub, starts)
        all_back_edges |= back_edges

        dag = sub.copy()
        for u, v in back_edges:
            if dag.has_edge(u, v):
                dag.remove_edge(u, v)

        # Topological longest-path layer assignment
        layer_map: Dict[str, int] = {}
        for u in nx.topological_sort(dag):
            preds = list(dag.predecessors(u))
            layer_map[u] = max((layer_map[p] + 1 for p in preds), default=0)

        # Push initial places to layer 0 if no predecessors kept them there, and final places rightward
        max_layer = max(layer_map.values(), default=0)
        layers: Dict[int, List[str]] = {L: [] for L in range(max_layer + 1)}
        for nid, L in layer_map.items():
            layers[L].append(nid)
        for L in layers:
            layers[L].sort(key=lambda nid: (node_meta[nid]["kind"], node_meta[nid]["raw_name"]))

        # Barycenter crossing reduction (4 forward/backward sweeps)
        for _ in range(4):
            for L in range(1, max_layer + 1):
                prev_pos = {nid: idx for idx, nid in enumerate(layers[L - 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_fwd(nid: str) -> Tuple[float, str]:
                    preds = [p for p in dag.predecessors(nid) if p in prev_pos]
                    if not preds:
                        return (float(cur_pos.get(nid, 0)), nid)
                    return (sum(prev_pos[p] for p in preds) / len(preds), nid)

                layers[L].sort(key=_bary_fwd)

            for L in range(max_layer - 1, -1, -1):
                next_pos = {nid: idx for idx, nid in enumerate(layers[L + 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_bwd(nid: str) -> Tuple[float, str]:
                    succs = [s for s in dag.successors(nid) if s in next_pos]
                    if not succs:
                        return (float(cur_pos.get(nid, 0)), nid)
                    return (sum(next_pos[s] for s in succs) / len(succs), nid)

                layers[L].sort(key=_bary_bwd)

        # Compute node box sizes & layer dimensions
        sizes: Dict[str, Tuple[float, float]] = {
            nid: _node_box_size(node_meta[nid]["kind"], node_meta[nid]["label"])
            for nid in comp
        }
        col_widths = {
            L: max((sizes[nid][0] for nid in layers[L]), default=42.0)
            for L in range(max_layer + 1)
        }
        layer_heights = {
            L: (sum(sizes[nid][1] for nid in layers[L]) + max(0, len(layers[L]) - 1) * y_gap)
            for L in range(max_layer + 1)
        }
        comp_height = max(layer_heights.values(), default=60.0)

        x_cursor = margin_x
        for L in range(max_layer + 1):
            col_w = col_widths[L]
            col_h = layer_heights[L]
            cur_y = y_cursor + (comp_height - col_h) / 2.0
            for nid in layers[L]:
                nw, nh = sizes[nid]
                nx_pos = x_cursor + (col_w - nw) / 2.0
                meta = node_meta[nid]
                all_nodes[nid] = NodePos(
                    node_id=nid,
                    kind=meta["kind"],
                    label=meta["label"],
                    raw_name=meta["raw_name"],
                    x=nx_pos,
                    y=cur_y,
                    width=nw,
                    height=nh,
                    is_initial=meta["is_initial"],
                    is_final=meta["is_final"],
                    tokens_im=meta["tokens_im"],
                    tokens_fm=meta["tokens_fm"],
                    tooltip=meta["tooltip"],
                    layer=L,
                )
                cur_y += nh + y_gap
            x_cursor += col_w + x_gap

        max_right = max(max_right, x_cursor - x_gap + margin_x)
        y_cursor += comp_height + comp_gap

    for arc in arcs_out:
        if (arc.src_id, arc.dst_id) in all_back_edges:
            arc.is_back_edge = True
        else:
            src_n = all_nodes.get(arc.src_id)
            dst_n = all_nodes.get(arc.dst_id)
            if src_n and dst_n and src_n.cx >= dst_n.cx:
                arc.is_back_edge = True

    total_height = max(y_cursor - comp_gap + margin_x, 120.0)
    return PetriNetLayout(
        nodes=all_nodes,
        arcs=arcs_out,
        width=max(max_right, 200.0),
        height=total_height,
    )


def _edge_anchor_point(node: NodePos, target_pt: QPointF) -> QPointF:
    """Computes intersection point on a place circle or transition rectangle border."""
    cx, cy = node.cx, node.cy
    dx = target_pt.x() - cx
    dy = target_pt.y() - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return QPointF(cx, cy)

    if node.kind == "place":
        r = node.width / 2.0
        dist = math.hypot(dx, dy)
        return QPointF(cx + (dx / dist) * r, cy + (dy / dist) * r)

    hw = node.width / 2.0
    hh = node.height / 2.0
    sx = hw / abs(dx) if abs(dx) > 1e-6 else float("inf")
    sy = hh / abs(dy) if abs(dy) > 1e-6 else float("inf")
    scale = min(sx, sy)
    return QPointF(cx + dx * scale, cy + dy * scale)


def _arrowhead_polygon(tip: QPointF, prev: QPointF, size: float = 9.0) -> QPolygonF:
    dx = tip.x() - prev.x()
    dy = tip.y() - prev.y()
    length = math.hypot(dx, dy)
    if length < 1e-6:
        return QPolygonF()
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    base = QPointF(tip.x() - ux * size, tip.y() - uy * size)
    left = QPointF(base.x() + px * (size * 0.48), base.y() + py * (size * 0.48))
    right = QPointF(base.x() - px * (size * 0.48), base.y() - py * (size * 0.48))
    return QPolygonF([tip, left, right])


class PetriNetGraphicsView(QGraphicsView):
    """Interactive QGraphicsView displaying Petri nets with zoom, pan, fit, and PNG/SVG export."""

    zoom_changed = Signal(int)

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._has_model = False
        self._current_scale = 1.0
        self._min_scale = 0.12
        self._max_scale = 4.0

        self.setRenderHints(
            QPainter.Antialiasing
            | QPainter.TextAntialiasing
            | QPainter.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.SmartViewportUpdate)
        self.setMinimumHeight(300)
        self.setStyleSheet(
            f"QGraphicsView {{ background-color: {BG_CARD}; border: 1px solid {BORDER}; border-radius: 10px; }}"
        )
        self.clear_canvas("Jalankan process discovery untuk menampilkan model Petri net.")

    def has_model(self) -> bool:
        return self._has_model

    def current_zoom_percent(self) -> int:
        return int(round(self._current_scale * 100))

    def clear_canvas(self, message: str = "Belum ada model Petri net.") -> None:
        self._scene.clear()
        self._has_model = False
        self.resetTransform()
        self._current_scale = 1.0

        txt = self._scene.addSimpleText(message)
        f = QFont("Segoe UI")
        f.setPixelSize(14)
        txt.setFont(f)
        txt.setBrush(QBrush(QColor(TEXT_MUTED)))
        br = txt.boundingRect()
        txt.setPos(-br.width() / 2.0, -br.height() / 2.0)
        self._scene.setSceneRect(QRectF(-260, -100, 520, 200))
        self.zoom_changed.emit(100)

    def render_petri_net(self, net: Any, initial_marking: Any, final_marking: Any) -> PetriNetLayout:
        """Builds graphics items for the given PM4Py Petri net and fits it to view."""
        self._scene.clear()
        layout = compute_petri_net_layout(net, initial_marking, final_marking)
        if not layout.nodes:
            self.clear_canvas("Model Petri net kosong (0 place/transition).")
            return layout

        self._has_model = True
        self._draw_arcs(layout)
        self._draw_nodes(layout)

        self._scene.setSceneRect(QRectF(0.0, 0.0, layout.width, layout.height))
        self.fit_to_view()
        return layout

    def _draw_arcs(self, layout: PetriNetLayout) -> None:
        for arc_idx, arc in enumerate(layout.arcs):
            src = layout.nodes.get(arc.src_id)
            dst = layout.nodes.get(arc.dst_id)
            if src is None or dst is None:
                continue

            path = QPainterPath()
            if arc.is_self_loop:
                start = QPointF(src.cx, src.y)
                ctrl1 = QPointF(src.cx - 28, src.y - 46)
                ctrl2 = QPointF(src.cx + 28, src.y - 46)
                end = QPointF(src.cx + 8, src.y)
                path.moveTo(start)
                path.cubicTo(ctrl1, ctrl2, end)
                tangent_pt = ctrl2
                tip = end
                color = QColor(ARC_BACK_COLOR)
            elif arc.is_back_edge:
                arch_sign = -1.0 if (arc_idx % 2 == 0) else 1.0
                span = abs(src.cx - dst.cx)
                arch_offset = min(150.0, max(54.0, span * 0.22)) * arch_sign
                mid_x = (src.cx + dst.cx) / 2.0
                mid_y = (src.cy + dst.cy) / 2.0 + arch_offset
                ctrl = QPointF(mid_x, mid_y)
                start = _edge_anchor_point(src, ctrl)
                tip = _edge_anchor_point(dst, ctrl)
                path.moveTo(start)
                path.quadTo(ctrl, tip)
                tangent_pt = ctrl
                color = QColor(ARC_BACK_COLOR)
            else:
                dx = dst.cx - src.cx
                dy = dst.cy - src.cy
                if abs(dy) < 4.0 and abs(dx) < 260.0:
                    start = _edge_anchor_point(src, QPointF(dst.cx, dst.cy))
                    tip = _edge_anchor_point(dst, QPointF(src.cx, src.cy))
                    path.moveTo(start)
                    path.lineTo(tip)
                    tangent_pt = start
                else:
                    c1 = QPointF(src.cx + dx * 0.45, src.cy)
                    c2 = QPointF(src.cx + dx * 0.55, dst.cy)
                    start = _edge_anchor_point(src, c1)
                    tip = _edge_anchor_point(dst, c2)
                    path.moveTo(start)
                    path.cubicTo(c1, c2, tip)
                    tangent_pt = c2 if math.hypot(tip.x() - c2.x(), tip.y() - c2.y()) > 2.0 else start
                color = QColor(ARC_COLOR)

            pen = QPen(color, 1.5)
            if arc.is_back_edge:
                pen.setStyle(Qt.DashLine)
            pen.setCapStyle(Qt.RoundCap)
            item = QGraphicsPathItem(path)
            item.setPen(pen)
            item.setZValue(1)
            self._scene.addItem(item)

            poly = _arrowhead_polygon(tip, tangent_pt, size=8.5)
            if not poly.isEmpty():
                arrow_item = self._scene.addPolygon(poly, QPen(color, 1.0), QBrush(color))
                arrow_item.setZValue(1)

            if arc.weight > 1:
                mid = path.pointAtPercent(0.5)
                w_lbl = QGraphicsSimpleTextItem(str(arc.weight))
                wf = QFont("Segoe UI")
                wf.setPixelSize(12)
                wf.setBold(True)
                w_lbl.setFont(wf)
                w_lbl.setBrush(QBrush(QColor(NAVY)))
                w_lbl.setPos(mid.x() + 4, mid.y() - 14)
                w_lbl.setZValue(3)
                self._scene.addItem(w_lbl)

    def _draw_nodes(self, layout: PetriNetLayout) -> None:
        font_trans = QFont("Segoe UI")
        font_trans.setPixelSize(12)
        font_trans.setWeight(QFont.Medium)

        font_badge = QFont("Segoe UI")
        font_badge.setPixelSize(12)
        font_badge.setBold(True)

        for node in layout.nodes.values():
            if node.kind == "place":
                self._draw_place(node, font_badge)
            elif node.kind == "silent":
                self._draw_silent_transition(node, font_badge)
            else:
                self._draw_visible_transition(node, font_trans)

    def _draw_place(self, node: NodePos, font_badge: QFont) -> None:
        rect = QRectF(node.x, node.y, node.width, node.height)
        if node.is_initial and node.is_final:
            fill = QColor(GREEN_BG)
            stroke = QColor(GREEN)
            badge = "IM/FM"
        elif node.is_initial:
            fill = QColor(GREEN_BG)
            stroke = QColor(GREEN)
            badge = "IM"
        elif node.is_final:
            fill = QColor(BLUE_BG)
            stroke = QColor(NAVY)
            badge = "FM"
        else:
            fill = QColor(BG_CARD)
            stroke = QColor("#475569")
            badge = ""

        ellipse = QGraphicsEllipseItem(rect)
        ellipse.setBrush(QBrush(fill))
        ellipse.setPen(QPen(stroke, 2.0))
        ellipse.setToolTip(node.tooltip)
        ellipse.setZValue(2)
        self._scene.addItem(ellipse)

        if node.is_final:
            inner = rect.adjusted(5.0, 5.0, -5.0, -5.0)
            inner_item = QGraphicsEllipseItem(inner)
            inner_item.setBrush(Qt.NoBrush)
            inner_item.setPen(QPen(QColor(NAVY), 1.5))
            inner_item.setToolTip(node.tooltip)
            inner_item.setZValue(2)
            self._scene.addItem(inner_item)

        if node.is_initial:
            if node.tokens_im == 1:
                dot = QGraphicsEllipseItem(QRectF(node.cx - 5.5, node.cy - 5.5, 11.0, 11.0))
                dot.setBrush(QBrush(QColor(GREEN)))
                dot.setPen(Qt.NoPen)
                dot.setToolTip(node.tooltip)
                dot.setZValue(3)
                self._scene.addItem(dot)
            else:
                tok_txt = QGraphicsSimpleTextItem(str(node.tokens_im))
                tok_txt.setFont(font_badge)
                tok_txt.setBrush(QBrush(QColor(GREEN)))
                br = tok_txt.boundingRect()
                tok_txt.setPos(node.cx - br.width() / 2.0, node.cy - br.height() / 2.0)
                tok_txt.setZValue(3)
                self._scene.addItem(tok_txt)

        if badge:
            b_txt = QGraphicsSimpleTextItem(badge)
            b_txt.setFont(font_badge)
            b_txt.setBrush(QBrush(QColor(GREEN if node.is_initial else NAVY)))
            br = b_txt.boundingRect()
            b_txt.setPos(node.cx - br.width() / 2.0, node.y + node.height + 3.0)
            b_txt.setZValue(3)
            self._scene.addItem(b_txt)

    def _draw_silent_transition(self, node: NodePos, font_badge: QFont) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(node.x, node.y, node.width, node.height), 4.0, 4.0)
        item = QGraphicsPathItem(path)
        item.setBrush(QBrush(QColor(SLATE_DARK)))
        item.setPen(QPen(QColor("#1E293B"), 1.2))
        item.setToolTip(node.tooltip)
        item.setZValue(2)
        self._scene.addItem(item)

        tau = QGraphicsSimpleTextItem("τ")
        tau.setFont(font_badge)
        tau.setBrush(QBrush(QColor("#FFFFFF")))
        br = tau.boundingRect()
        tau.setPos(node.cx - br.width() / 2.0, node.cy - br.height() / 2.0)
        tau.setToolTip(node.tooltip)
        tau.setZValue(3)
        self._scene.addItem(tau)

    def _draw_visible_transition(self, node: NodePos, font_trans: QFont) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(node.x, node.y, node.width, node.height), 8.0, 8.0)
        item = QGraphicsPathItem(path)
        item.setBrush(QBrush(QColor(BG_CARD)))
        item.setPen(QPen(QColor(NAVY), 1.6))
        item.setToolTip(node.tooltip)
        item.setZValue(2)
        self._scene.addItem(item)

        txt = self._scene.addText(node.label, font_trans)
        txt.setDefaultTextColor(QColor(TEXT_PRIMARY))
        txt.setTextWidth(node.width - 14.0)
        opt = txt.document().defaultTextOption()
        opt.setAlignment(Qt.AlignCenter)
        txt.document().setDefaultTextOption(opt)
        br = txt.boundingRect()
        txt.setPos(node.x + (node.width - br.width()) / 2.0, node.y + (node.height - br.height()) / 2.0)
        txt.setToolTip(node.tooltip)
        txt.setZValue(3)

    # ------------------------------------------------------------------
    # ZOOM, FIT & EXPORT
    # ------------------------------------------------------------------
    def wheelEvent(self, event) -> None:
        if not self._has_model:
            super().wheelEvent(event)
            return
        angle = event.angleDelta().y()
        if angle == 0:
            return
        factor = 1.15 if angle > 0 else (1.0 / 1.15)
        self._apply_zoom_factor(factor)

    def _apply_zoom_factor(self, factor: float) -> None:
        target = max(self._min_scale, min(self._max_scale, self._current_scale * factor))
        actual_factor = target / self._current_scale if self._current_scale > 0 else 1.0
        self.scale(actual_factor, actual_factor)
        self._current_scale = target
        self.zoom_changed.emit(self.current_zoom_percent())

    def zoom_in(self) -> None:
        if self._has_model:
            self._apply_zoom_factor(1.2)

    def zoom_out(self) -> None:
        if self._has_model:
            self._apply_zoom_factor(1.0 / 1.2)

    def reset_zoom(self) -> None:
        self.resetTransform()
        self._current_scale = 1.0
        self.zoom_changed.emit(100)

    def fit_to_view(self) -> None:
        if not self._has_model:
            return
        sr = self._scene.sceneRect()
        if sr.isEmpty():
            return
        self.fitInView(sr.adjusted(-16, -16, 16, 16), Qt.KeepAspectRatio)
        t = self.transform()
        self._current_scale = max(self._min_scale, min(self._max_scale, t.m11()))
        self.zoom_changed.emit(self.current_zoom_percent())

    def export_png(self, file_path: str, scale: float = 2.0) -> str:
        """Exports the full Petri net scene to a high-DPI PNG image."""
        if not self._has_model:
            raise ValueError("Belum ada model Petri net untuk diekspor.")
        out_dir = os.path.dirname(os.path.abspath(file_path))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        src_rect = self._scene.sceneRect().adjusted(-24.0, -24.0, 24.0, 24.0)
        max_dim = max(src_rect.width(), src_rect.height(), 1.0)
        safe_scale = min(float(scale), 8192.0 / max_dim)
        img_w = max(1, int(math.ceil(src_rect.width() * safe_scale)))
        img_h = max(1, int(math.ceil(src_rect.height() * safe_scale)))

        image = QImage(img_w, img_h, QImage.Format_ARGB32)
        image.fill(QColor(BG_CARD))

        painter = QPainter(image)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self._scene.render(painter, QRectF(0.0, 0.0, float(img_w), float(img_h)), src_rect)
        painter.end()

        if not image.save(file_path, "PNG"):
            raise IOError(f"Gagal menyimpan berkas PNG ke: {file_path}")
        return file_path

    def export_svg(self, file_path: str) -> str:
        """Exports the full Petri net scene to a scalable SVG file."""
        if not self._has_model:
            raise ValueError("Belum ada model Petri net untuk diekspor.")
        out_dir = os.path.dirname(os.path.abspath(file_path))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)

        src_rect = self._scene.sceneRect().adjusted(-24.0, -24.0, 24.0, 24.0)
        w = max(1, int(math.ceil(src_rect.width())))
        h = max(1, int(math.ceil(src_rect.height())))

        generator = QSvgGenerator()
        generator.setFileName(file_path)
        generator.setSize(QSize(w, h))
        generator.setViewBox(QRect(0, 0, w, h))
        generator.setTitle("Petri Net Process Model")

        painter = QPainter()
        if not painter.begin(generator):
            raise IOError(f"Gagal memulai QSvgGenerator untuk: {file_path}")
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        painter.fillRect(QRectF(0.0, 0.0, float(w), float(h)), QColor(BG_CARD))
        self._scene.render(painter, QRectF(0.0, 0.0, float(w), float(h)), src_rect)
        painter.end()
        return file_path
