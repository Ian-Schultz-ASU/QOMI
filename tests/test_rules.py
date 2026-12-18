"""Unit tests for rewrite rules and transition discovery."""

from qomi.core.ir import Node
from qomi.core.rules import Rule, find_transitions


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


def test_find_transitions_matches_root_and_nested() -> None:
    swap_rule = Rule(rule_id="swap", transform=swap_children)

    inner_node = Node.create("op_0", [Node.create("a"), Node.create("b")])
    root_plan = Node.create("op_0", [inner_node, Node.create("c")])

    transitions = find_transitions(root_plan, swap_rule)

    assert [transition.tree_path for transition in transitions] == [(), (0,)]
    assert transitions[0].destination.format_tree() == "op_0(c, op_0(a, b))"
    assert transitions[1].destination.format_tree() == "op_0(op_0(b, a), c)"
