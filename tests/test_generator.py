"""Unit tests for breadth-first search-space generation."""

from qomi.core.generator import generate_space_breadth_first
from qomi.core.ir import Node
from qomi.core.rules import Rule


def swap_children(node: Node) -> Node | None:
    """Swap the two children of any op_0 node."""
    if node.operator != "op_0":
        return None
    left_child, right_child = node.children
    return Node(
        operator=node.operator,
        children=(right_child, left_child),
        attributes=node.attributes,
    )


def example_cost(plan: Node) -> float:
    """Simple test cost: cheaper when leaf 'c' is on the left of the root."""
    if plan.children[0].operator == "c":
        return 1.0
    return 5.0


def test_generate_space_handles_cycles_and_records_all_edges() -> None:
    swap_rule = Rule(rule_id="swap", transform=swap_children)

    inner_node = Node.create("op_0", [Node.create("a"), Node.create("b")])
    seed_plan = Node.create("op_0", [inner_node, Node.create("c")])

    # Reversible swap on two nested op_0 nodes produces a 4-plan diamond with 8 edges.
    space = generate_space_breadth_first(
        seed_plans=[seed_plan],
        rules=[swap_rule],
        cost_function=example_cost,
        report_every=0,
    )

    assert len(space.costs) == 4
    assert sorted(space.depths.values()) == [0, 1, 1, 2]
    assert len(space.transitions) == 8

    # Two plans have 'c' on the left (cost 1.0), two have 'c' on the right (cost 5.0).
    assert sorted(space.costs.values()) == [1.0, 1.0, 5.0, 5.0]
