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
    waypoints: List[Tuple[float, float]] = field(default_factory=list)
    exit_offset_y: float = 0.0
    enter_offset_y: float = 0.0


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
    margin_x = 44.0
    y_cursor = 44.0
    x_gap = 78.0
    y_gap = 40.0
    dummy_h = 18.0
    comp_gap = 72.0
    max_right = 0.0

    edge_waypoints_by_pair: Dict[Tuple[str, str], List[Tuple[float, float]]] = {}
    comp_corridors: Dict[str, Tuple[float, float, float]] = {}  # node_id -> (top_y, mid_y, bottom_y)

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

        max_layer = max(layer_map.values(), default=0)

        # Insert internal dummy routing nodes on skip-edges spanning > 1 layer so edges
        # route cleanly through empty lanes instead of slicing across intermediate boxes.
        route_dag = nx.DiGraph()
        for nid in comp:
            route_dag.add_node(nid)
        skip_chains: Dict[Tuple[str, str], List[str]] = {}
        dummy_meta: Dict[str, int] = {}
        dummy_counter = 0

        for u, v in list(dag.edges()):
            lu, lv = layer_map[u], layer_map[v]
            if lv - lu <= 1:
                route_dag.add_edge(u, v)
            else:
                chain: List[str] = []
                prev = u
                for step_l in range(lu + 1, lv):
                    did = f"__D_{dummy_counter}"
                    dummy_counter += 1
                    route_dag.add_node(did)
                    route_dag.add_edge(prev, did)
                    dummy_meta[did] = step_l
                    chain.append(did)
                    prev = did
                route_dag.add_edge(prev, v)
                skip_chains[(u, v)] = chain

        all_layer_map = dict(layer_map)
        all_layer_map.update(dummy_meta)

        layers: Dict[int, List[str]] = {L: [] for L in range(max_layer + 1)}
        for nid, L in all_layer_map.items():
            layers[L].append(nid)
        for L in layers:
            layers[L].sort(
                key=lambda nid: (
                    1 if nid in dummy_meta else 0,
                    node_meta[nid]["kind"] if nid in node_meta else "dummy",
                    node_meta[nid]["raw_name"] if nid in node_meta else nid,
                )
            )

        # Barycenter crossing reduction (8 forward/backward passes including dummy lanes)
        for _ in range(8):
            for L in range(1, max_layer + 1):
                prev_pos = {nid: idx for idx, nid in enumerate(layers[L - 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_fwd(nid: str) -> Tuple[float, str]:
                    preds = [p for p in route_dag.predecessors(nid) if p in prev_pos]
                    if not preds:
                        return (float(cur_pos.get(nid, 0)), nid)
                    return (sum(prev_pos[p] for p in preds) / len(preds), nid)

                layers[L].sort(key=_bary_fwd)

            for L in range(max_layer - 1, -1, -1):
                next_pos = {nid: idx for idx, nid in enumerate(layers[L + 1])}
                cur_pos = {nid: idx for idx, nid in enumerate(layers[L])}

                def _bary_bwd(nid: str) -> Tuple[float, str]:
                    succs = [s for s in route_dag.successors(nid) if s in next_pos]
                    if not succs:
                        return (float(cur_pos.get(nid, 0)), nid)
                    return (sum(next_pos[s] for s in succs) / len(succs), nid)

                layers[L].sort(key=_bary_bwd)

        sizes: Dict[str, Tuple[float, float]] = {}
        for nid in comp:
            sizes[nid] = _node_box_size(node_meta[nid]["kind"], node_meta[nid]["label"])
        for did in dummy_meta:
            sizes[did] = (20.0, dummy_h)

        col_widths = {
            L: max((sizes[nid][0] for nid in layers[L] if nid in node_meta), default=36.0)
            for L in range(max_layer + 1)
        }
        # Give slightly smaller vertical gap between adjacent dummy lanes to keep height tidy
        layer_heights: Dict[int, float] = {}
        for L in range(max_layer + 1):
            items_l = layers[L]
            if not items_l:
                layer_heights[L] = 60.0
                continue
            h_sum = sum(sizes[nid][1] for nid in items_l)
            g_sum = 0.0
            for idx_i in range(len(items_l) - 1):
                both_d = (items_l[idx_i] in dummy_meta) and (items_l[idx_i + 1] in dummy_meta)
                g_sum += 12.0 if both_d else y_gap
            layer_heights[L] = h_sum + g_sum

        comp_height = max(layer_heights.values(), default=60.0)

        # Count top & bottom outer back-edge corridors for this component so we reserve exact headspace
        comp_back = [(u, v) for (u, v) in back_edges if u != v]
        approx_mid_y = y_cursor + comp_height / 2.0

        dummy_centers: Dict[str, Tuple[float, float]] = {}
        temp_nodes: Dict[str, NodePos] = {}

        x_cursor = margin_x
        for L in range(max_layer + 1):
            col_w = col_widths[L]
            col_h = layer_heights[L]
            cur_y = y_cursor + (comp_height - col_h) / 2.0
            items_l = layers[L]
            for idx_i, nid in enumerate(items_l):
                nw, nh = sizes[nid]
                nx_pos = x_cursor + (col_w - nw) / 2.0
                if nid in node_meta:
                    meta = node_meta[nid]
                    temp_nodes[nid] = NodePos(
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
                else:
                    dummy_centers[nid] = (x_cursor + col_w / 2.0, cur_y + nh / 2.0)
                if idx_i < len(items_l) - 1:
                    both_d = (nid in dummy_meta) and (items_l[idx_i + 1] in dummy_meta)
                    cur_y += nh + (12.0 if both_d else y_gap)
                else:
                    cur_y += nh
            x_cursor += col_w + x_gap

        comp_top = min((n.y for n in temp_nodes.values()), default=y_cursor)
        comp_bot = max((n.y + n.height for n in temp_nodes.values()), default=y_cursor + comp_height)
        comp_mid = (comp_top + comp_bot) / 2.0

        top_back = []
        bot_back = []
        for (u, v) in comp_back:
            su, sv = temp_nodes.get(u), temp_nodes.get(v)
            if not su or not sv:
                continue
            avg_cy = (su.cy + sv.cy) / 2.0
            if avg_cy <= approx_mid_y:
                top_back.append((abs(su.cx - sv.cx), u, v))
            else:
                bot_back.append((abs(su.cx - sv.cx), u, v))

        top_back.sort(key=lambda item: (item[0], item[1], item[2]))
        bot_back.sort(key=lambda item: (item[0], item[1], item[2]))

        lane_step = 20.0
        top_headroom = len(top_back) * lane_step + (18.0 if top_back else 0.0)
        bot_tailroom = len(bot_back) * lane_step + (18.0 if bot_back else 0.0)

        # Shift this component downward by top_headroom so top back-edge rails never clip or collide
        if top_headroom > 0.0:
            for n in temp_nodes.values():
                n.y += top_headroom
            for did, (dx, dy) in list(dummy_centers.items()):
                dummy_centers[did] = (dx, dy + top_headroom)
            comp_top += top_headroom
            comp_bot += top_headroom
            comp_mid += top_headroom

        for nid, nobj in temp_nodes.items():
            all_nodes[nid] = nobj
            comp_corridors[nid] = (comp_top, comp_mid, comp_bot)

        for (u, v), chain in skip_chains.items():
            raw_pts = [dummy_centers[d] for d in chain if d in dummy_centers]
            if len(raw_pts) >= 2:
                # Gently level out middle waypoints so multi-layer skip-arcs stay smooth instead of waving
                smoothed: List[Tuple[float, float]] = [raw_pts[0]]
                for k in range(1, len(raw_pts) - 1):
                    px, py = raw_pts[k]
                    prev_y = smoothed[-1][1]
                    next_y = raw_pts[k + 1][1]
                    avg_y = 0.25 * prev_y + 0.5 * py + 0.25 * next_y
                    # Keep safe vertical separation from real nodes in the same column
                    col_nodes = [n for n in temp_nodes.values() if abs(n.cx - px) < 90.0]
                    blocked = any((n.y - 10.0) <= avg_y <= (n.y + n.height + 10.0) for n in col_nodes)
                    smoothed.append((px, py if blocked else avg_y))
                smoothed.append(raw_pts[-1])
                raw_pts = smoothed
            edge_waypoints_by_pair[(u, v)] = raw_pts

        for lane_i, (_, u, v) in enumerate(top_back):
            su, sv = all_nodes[u], all_nodes[v]
            rail_y = comp_top - 26.0 - lane_i * lane_step
            # Step out horizontally into adjacent x-gap if another box sits directly above src/dst
            has_above_u = any(n is not su and abs(n.cx - su.cx) < su.width * 0.6 and n.cy < su.cy for n in all_nodes.values())
            has_above_v = any(n is not sv and abs(n.cx - sv.cx) < sv.width * 0.6 and n.cy < sv.cy for n in all_nodes.values())
            ux = (su.x - 16.0) if has_above_u else (su.cx - 10.0)
            vx = (sv.x + sv.width + 16.0) if has_above_v else (sv.cx + 10.0)
            edge_waypoints_by_pair[(u, v)] = [(ux, rail_y), (vx, rail_y)]
        for lane_i, (_, u, v) in enumerate(bot_back):
            su, sv = all_nodes[u], all_nodes[v]
            rail_y = comp_bot + 26.0 + lane_i * lane_step
            has_below_u = any(n is not su and abs(n.cx - su.cx) < su.width * 0.6 and n.cy > su.cy for n in all_nodes.values())
            has_below_v = any(n is not sv and abs(n.cx - sv.cx) < sv.width * 0.6 and n.cy > sv.cy for n in all_nodes.values())
            ux = (su.x - 16.0) if has_below_u else (su.cx - 10.0)
            vx = (sv.x + sv.width + 16.0) if has_below_v else (sv.cx + 10.0)
            edge_waypoints_by_pair[(u, v)] = [(ux, rail_y), (vx, rail_y)]

        max_right = max(max_right, x_cursor - x_gap + margin_x)
        y_cursor = comp_bot + bot_tailroom + comp_gap

    # Assign clean back-edge flags, corridor waypoints, and sorted exit/enter port offsets
    out_buckets: Dict[str, List[Tuple[float, int]]] = {}
    in_buckets: Dict[str, List[Tuple[float, int]]] = {}

    for idx_a, arc in enumerate(arcs_out):
        if (arc.src_id, arc.dst_id) in all_back_edges:
            arc.is_back_edge = True
        else:
            src_n = all_nodes.get(arc.src_id)
            dst_n = all_nodes.get(arc.dst_id)
            if src_n and dst_n and src_n.cx >= dst_n.cx:
                arc.is_back_edge = True

        wps = edge_waypoints_by_pair.get((arc.src_id, arc.dst_id))
        if wps:
            arc.waypoints = list(wps)
        elif arc.is_back_edge and not arc.is_self_loop:
            # Fallback for back-edge broken by cx comparison: keep in safe outer corridor
            su, sv = all_nodes.get(arc.src_id), all_nodes.get(arc.dst_id)
            if su and sv:
                ct, cm, cb = comp_corridors.get(arc.src_id, (su.y, su.cy, su.y + su.height))
                rail_y = (ct - 28.0) if (su.cy + sv.cy) / 2.0 <= cm else (cb + 28.0)
                arc.waypoints = [(su.cx - 10.0, rail_y), (sv.cx + 10.0, rail_y)]

        if not arc.is_self_loop and not arc.is_back_edge:
            src_n = all_nodes.get(arc.src_id)
            dst_n = all_nodes.get(arc.dst_id)
            if src_n and dst_n:
                first_y = arc.waypoints[0][1] if arc.waypoints else dst_n.cy
                last_y = arc.waypoints[-1][1] if arc.waypoints else src_n.cy
                out_buckets.setdefault(arc.src_id, []).append((first_y, idx_a))
                in_buckets.setdefault(arc.dst_id, []).append((last_y, idx_a))

    for nid, pairs in out_buckets.items():
        if len(pairs) > 1:
            pairs.sort(key=lambda t: t[0])
            span = min(all_nodes[nid].height * 0.52, (len(pairs) - 1) * 7.0)
            for k, (_, a_idx) in enumerate(pairs):
                frac = (k / (len(pairs) - 1)) - 0.5
                arcs_out[a_idx].exit_offset_y = frac * span

    for nid, pairs in in_buckets.items():
        if len(pairs) > 1:
            pairs.sort(key=lambda t: t[0])
            span = min(all_nodes[nid].height * 0.52, (len(pairs) - 1) * 7.0)
            for k, (_, a_idx) in enumerate(pairs):
                frac = (k / (len(pairs) - 1)) - 0.5
                arcs_out[a_idx].enter_offset_y = frac * span

    total_height = max(y_cursor - comp_gap + margin_x, 140.0)
    return PetriNetLayout(
        nodes=all_nodes,
        arcs=arcs_out,
        width=max(max_right, 240.0),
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
        self.setMinimumHeight(380)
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
        for arc in layout.arcs:
            src = layout.nodes.get(arc.src_id)
            dst = layout.nodes.get(arc.dst_id)
            if src is None or dst is None:
                continue

            path = QPainterPath()
            if arc.is_self_loop:
                start = QPointF(src.cx - 4.0, src.y)
                ctrl1 = QPointF(src.cx - 30.0, src.y - 46.0)
                ctrl2 = QPointF(src.cx + 30.0, src.y - 46.0)
                end = QPointF(src.cx + 6.0, src.y)
                path.moveTo(start)
                path.cubicTo(ctrl1, ctrl2, end)
                tangent_pt = ctrl2
                tip = end
                color = QColor(ARC_BACK_COLOR)
            elif arc.is_back_edge:
                color = QColor(ARC_BACK_COLOR)
                if len(arc.waypoints) >= 2:
                    p_exit = QPointF(src.cx, src.y if arc.waypoints[0][1] < src.cy else src.y + src.height)
                    p_enter = QPointF(dst.cx, dst.y if arc.waypoints[-1][1] < dst.cy else dst.y + dst.height)
                    pts = [p_exit] + [QPointF(wx, wy) for (wx, wy) in arc.waypoints] + [p_enter]
                    start = pts[0]
                    tip = pts[-1]
                    path.moveTo(start)
                    for i in range(len(pts) - 1):
                        pa, pb = pts[i], pts[i + 1]
                        if i == 0:
                            c1 = QPointF(pa.x(), pb.y())
                            c2 = QPointF((pa.x() + pb.x()) / 2.0, pb.y())
                        elif i == len(pts) - 2:
                            c1 = QPointF((pa.x() + pb.x()) / 2.0, pa.y())
                            c2 = QPointF(pb.x(), pa.y())
                        else:
                            dx = pb.x() - pa.x()
                            c1 = QPointF(pa.x() + dx * 0.35, pa.y())
                            c2 = QPointF(pb.x() - dx * 0.35, pb.y())
                        path.cubicTo(c1, c2, pb)
                    tangent_pt = QPointF(tip.x(), pts[-2].y())
                else:
                    span = abs(src.cx - dst.cx)
                    arch_offset = -min(160.0, max(64.0, span * 0.25))
                    ctrl = QPointF((src.cx + dst.cx) / 2.0, min(src.y, dst.y) + arch_offset)
                    start = _edge_anchor_point(src, ctrl)
                    tip = _edge_anchor_point(dst, ctrl)
                    path.moveTo(start)
                    path.quadTo(ctrl, tip)
                    tangent_pt = ctrl
            else:
                color = QColor(ARC_COLOR)
                start_pt = QPointF(src.x + src.width, src.cy + arc.exit_offset_y)
                end_pt = QPointF(dst.x, dst.cy + arc.enter_offset_y)
                if src.kind == "place":
                    tgt = QPointF(arc.waypoints[0][0], arc.waypoints[0][1]) if arc.waypoints else end_pt
                    start_pt = _edge_anchor_point(src, tgt)
                if dst.kind == "place":
                    prv = QPointF(arc.waypoints[-1][0], arc.waypoints[-1][1]) if arc.waypoints else start_pt
                    end_pt = _edge_anchor_point(dst, prv)

                if arc.waypoints:
                    pts = [start_pt] + [QPointF(wx, wy) for (wx, wy) in arc.waypoints] + [end_pt]
                    path.moveTo(pts[0])
                    for i in range(len(pts) - 1):
                        pa, pb = pts[i], pts[i + 1]
                        dx = pb.x() - pa.x()
                        c1 = QPointF(pa.x() + dx * 0.45, pa.y())
                        c2 = QPointF(pb.x() - dx * 0.45, pb.y())
                        path.cubicTo(c1, c2, pb)
                    tangent_pt = QPointF(end_pt.x() - (end_pt.x() - pts[-2].x()) * 0.45, pts[-2].y())
                    tip = end_pt
                else:
                    dx = end_pt.x() - start_pt.x()
                    dy = end_pt.y() - start_pt.y()
                    if abs(dy) < 3.0 and abs(dx) < 260.0 and abs(arc.exit_offset_y) < 1.0 and abs(arc.enter_offset_y) < 1.0:
                        path.moveTo(start_pt)
                        path.lineTo(end_pt)
                        tangent_pt = start_pt
                        tip = end_pt
                    else:
                        c1 = QPointF(start_pt.x() + dx * 0.48, start_pt.y())
                        c2 = QPointF(end_pt.x() - dx * 0.48, end_pt.y())
                        path.moveTo(start_pt)
                        path.cubicTo(c1, c2, end_pt)
                        tangent_pt = c2 if math.hypot(end_pt.x() - c2.x(), end_pt.y() - c2.y()) > 2.0 else start_pt
                        tip = end_pt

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
        self.fitInView(sr.adjusted(-24, -24, 24, 24), Qt.KeepAspectRatio)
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
