"""Rewrite rules, search-space transitions, and cost function types."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterator

from qomi.core.ir import Node, TreePath

# A cost function scores any plan tree with a single numeric cost (lower is better).
CostFunction = Callable[[Node], float]


@dataclass(frozen=True)
class Transition:
    """One optimization-time edge in the search-space graph: source -> destination."""

    source: Node
    destination: Node
    rule_id: str
    tree_path: TreePath


@dataclass(frozen=True)
class Rule:
    """A general rewrite law: given a subtree, return its replacement or None."""

    rule_id: str
    transform: Callable[[Node], Node | None]


def _iter_tree_paths(node: Node, prefix: TreePath = ()) -> Iterator[TreePath]:
    """Yield the TreePath address of every node in the tree, depth-first."""
    yield prefix
    for child_index, child in enumerate(node.children):
        # Append this child's index to build its full address from the root.
        child_path = prefix + (child_index,)
        yield from _iter_tree_paths(child, child_path)


def find_transitions(plan: Node, rule: Rule) -> list[Transition]:
    """Return every 1-step Transition reachable from plan using rule (non-greedy)."""
    transitions: list[Transition] = []

    for tree_path in _iter_tree_paths(plan):
        # Grab the subtree at this address and test whether the rule matches it.
        old_subtree = plan.subtree_at(tree_path)
        new_subtree = rule.transform(old_subtree)

        if new_subtree is None:
            continue

        # Splice the rewritten subtree into a fresh copy of the full plan.
        new_plan = plan.replace_at(tree_path, new_subtree)

        # Skip no-op rewrites where the resulting plan is identical.
        if new_plan != plan:
            transition = Transition(
                source=plan,
                destination=new_plan,
                rule_id=rule.rule_id,
                tree_path=tree_path,
            )
            transitions.append(transition)

    return transitions
