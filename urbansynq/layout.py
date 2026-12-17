"""Turn a validated building config into a NetworkX graph."""

from __future__ import annotations

import copy
import math
from pathlib import Path

import networkx as nx

from urbansynq.config_models import load_config


def load_building(path: str | Path) -> nx.DiGraph:
    """Load a building JSON file and return a directed tree.

    Edges point from parent to child. Each node carries its config
    fields as attributes (type, rating_kva, count, rating_w, ...).
    Raises ValueError if the wiring is not a single tree.
    """
    cfg = load_config(path)

    G = nx.DiGraph()
    G.graph["name"] = cfg.building.name
    G.graph["emissions_factor_kg_per_kwh"] = cfg.emissions_factor_kg_per_kwh
    G.graph["solar"] = cfg.solar.model_dump() if cfg.solar else None

    for node in cfg.nodes:
        attrs = node.model_dump(exclude={"id", "parent"})
        G.add_node(node.id, **attrs)
        parent = getattr(node, "parent", None)
        if parent is not None:
            G.add_edge(parent, node.id)

    if not nx.is_directed_acyclic_graph(G):
        cycle = nx.find_cycle(G)
        raise ValueError(f"Wiring contains a cycle: {cycle}")

    roots = [n for n in G if G.in_degree(n) == 0]
    if len(roots) != 1:
        raise ValueError(f"Expected one root node, found {len(roots)}: {roots}")

    unreachable = set(G) - nx.descendants(G, roots[0]) - {roots[0]}
    if unreachable:
        raise ValueError(f"Nodes not connected to the root: {sorted(unreachable)}")

    return G


# --- Load rollup (D4) -------------------------------------------------------

WEEKS_PER_MONTH = 52 / 12
DEFAULT_DIVERSITY = 0.7  # assumed: share of connected load running at the same time
DEFAULT_POWER_FACTOR = 0.9  # assumed: converts kW to kVA


def rollup_loads(
    G: nx.DiGraph,
    diversity_factor: float = DEFAULT_DIVERSITY,
    power_factor: float = DEFAULT_POWER_FACTOR,
) -> dict[str, dict]:
    """Add up connected load from the leaves to the root.

    Returns, for every node:
      kw          connected load below this node (kW, no diversity applied)
      kwh_month   energy used per month below this node (kWh)
      loading_pct estimated demand / rating x 100 (None if the node has no rating)
      overloaded  True if loading_pct is above 100

    Solar nodes add nothing: they generate rather than consume.
    """
    if not 0 < diversity_factor <= 1:
        raise ValueError("diversity_factor must be between 0 and 1")
    if not 0 < power_factor <= 1:
        raise ValueError("power_factor must be between 0 and 1")

    result: dict[str, dict] = {}
    # reversed topological order = children are always processed before parents
    for node in reversed(list(nx.topological_sort(G))):
        attrs = G.nodes[node]
        kind = attrs["type"]

        if kind == "load":
            kw = attrs["count"] * attrs["rating_w"] / 1000
            kwh = kw * attrs["hours_per_day"] * attrs["days_per_week"] * WEEKS_PER_MONTH
        elif kind == "solar":
            kw, kwh = 0.0, 0.0
        else:
            children = list(G.successors(node))
            kw = sum(result[c]["kw"] for c in children)
            kwh = sum(result[c]["kwh_month"] for c in children)

        rating = attrs.get("rating_kva")
        if rating:
            demand_kva = kw * diversity_factor / power_factor
            loading_pct = demand_kva / rating * 100
            overloaded = loading_pct > 100
        else:
            loading_pct, overloaded = None, False

        result[node] = {
            "kw": kw,
            "kwh_month": kwh,
            "loading_pct": loading_pct,
            "overloaded": overloaded,
        }
    return result


# --- What-if: scale loads -----------------------------------------------------


def scale_load(
    G: nx.DiGraph,
    factor: float,
    *,
    load_type: str | None = None,
    node: str | None = None,
) -> nx.DiGraph:
    """Return a COPY of G with the selected loads scaled by `factor`.

    Meaning (assumed, to be confirmed by the group leader): the connected power of each
    selected load is multiplied by `factor`, so its kW and its monthly kWh both scale by
    `factor`. This is done through `rating_w`; `count`, `hours_per_day` and
    `days_per_week` stay the same. For example factor=0.5 with load_type="lighting"
    models halving the lighting power.

    Which loads are selected:
      - load_type=None, node=None : every load in the building
      - load_type="lighting"      : every load of that type
      - node="blockA"             : every load at or below that node (a panel or one load)
      - both                      : loads that satisfy both

    The input graph is never changed. Raises ValueError for a bad factor, an unknown
    node, or when no load matches, so a typo cannot silently do nothing.
    """
    if not math.isfinite(factor) or factor < 0:
        raise ValueError("factor must be a finite number, 0 or more")
    if node is not None and node not in G:
        raise ValueError(f"Unknown node: {node!r}")

    scope = set(G) if node is None else {node} | nx.descendants(G, node)

    H = copy.deepcopy(G)
    matched = 0
    for n in scope:
        attrs = H.nodes[n]
        if attrs["type"] != "load":
            continue
        if load_type is not None and attrs["load_type"] != load_type:
            continue
        attrs["rating_w"] = attrs["rating_w"] * factor
        matched += 1

    if matched == 0:
        where = f" at or below {node!r}" if node is not None else ""
        what = f" of type {load_type!r}" if load_type is not None else ""
        raise ValueError(f"No loads{what}{where} to scale")
    return H
