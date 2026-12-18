"""Breadth-first search-space graph generator."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import time
from typing import Sequence

from qomi.core.ir import Node
from qomi.core.rules import CostFunction, Rule, Transition, find_transitions


@dataclass(frozen=True)
class GeneratedSpace:
    """All unique plans (with their costs and depths) and edges in a generated space."""

    costs: dict[Node, float]
    depths: dict[Node, int]
    transitions: list[Transition]


def generate_space_breadth_first(
    seed_plans: Sequence[Node],
    rules: Sequence[Rule],
    cost_function: CostFunction,
    *,
    report_every: int = 500,
    warn_after_seconds: float = 60.0,
) -> GeneratedSpace:
    """Generate the full search-space graph reachable from seed_plans.

    Prints progress and a lower-bound remaining-time estimate every
    ``report_every`` expanded plans (set to 0 to silence). Warns if the
    currently queued frontier alone is estimated to exceed ``warn_after_seconds``.
    """
    costs: dict[Node, float] = {}
    depths: dict[Node, int] = {}
    transitions: list[Transition] = []

    # Queue holds (plan, steps_from_seed) pairs for breadth-first generation.
    queue: deque[tuple[Node, int]] = deque()
    start_time = time.monotonic()
    expanded_count = 0

    # Register every starting plan at depth 0.
    for seed_plan in seed_plans:
        if seed_plan in costs:
            continue
        costs[seed_plan] = cost_function(seed_plan)
        depths[seed_plan] = 0
        queue.append((seed_plan, 0))

    while queue:
        current_plan, current_depth = queue.popleft()
        expanded_count += 1

        # Try every rule on current_plan to find all outgoing transitions.
        for rule in rules:
            for transition in find_transitions(current_plan, rule):
                destination = transition.destination

                # If this plan has never been seen before, score and enqueue it.
                if destination not in costs:
                    costs[destination] = cost_function(destination)
                    depths[destination] = current_depth + 1
                    queue.append((destination, current_depth + 1))

                # Record edges to both new and already-seen plans (keeps cycles/diamonds).
                transitions.append(transition)

        # Periodically print progress and a simple time estimate for the queued frontier.
        if report_every > 0 and expanded_count % report_every == 0:
            elapsed_seconds = time.monotonic() - start_time
            plans_per_second = expanded_count / max(elapsed_seconds, 1e-6)
            estimated_seconds = len(queue) / plans_per_second

            print(
                f"[generator] depth={current_depth} | discovered={len(costs)} | "
                f"expanded={expanded_count} | queued={len(queue)} | "
                f"rate={plans_per_second:.1f} plans/s | "
                f"est_queued_time={estimated_seconds:.1f}s"
            )
            if estimated_seconds >= warn_after_seconds:
                print(
                    f"[generator] WARNING: queued frontier alone is estimated at "
                    f"{estimated_seconds:.1f}s (space may be intractable; Ctrl+C to stop)."
                )

    return GeneratedSpace(costs=costs, depths=depths, transitions=transitions)
