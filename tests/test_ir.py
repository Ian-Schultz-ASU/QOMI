"""Unit tests for QOMI canonical IR and SymbolMap."""

from qomi.core.ir import Node, SymbolMap


def test_deterministic_hashing_ignores_attribute_order() -> None:
    first_node = Node.create("op_0", attributes={"z": 1, "a": True})
    second_node = Node.create("op_0", attributes={"a": True, "z": 1})

    assert first_node == second_node
    assert first_node.content_hash() == second_node.content_hash()


def test_dict_round_trip() -> None:
    original_tree = Node.create(
        "op_join",
        children=[
            Node.create("op_scan", attributes={"rows": 100, "sorted": False}),
            Node.create("op_scan", attributes={"rows": 50, "sorted": True}),
        ],
    )
    rebuilt_tree = Node.from_dict(original_tree.to_dict())

    assert rebuilt_tree == original_tree
    assert rebuilt_tree.content_hash() == original_tree.content_hash()


def test_subtree_and_immutable_replace() -> None:
    left_child = Node.create("op_a", attributes={"x": 1})
    right_child = Node.create("op_b", attributes={"x": 2})
    root = Node.create("op_root", children=[left_child, right_child])

    assert root.subtree_at(()) == root
    assert root.subtree_at((1,)) == right_child

    replacement = Node.create("op_c", attributes={"x": 99})
    updated_tree = root.replace_at((1,), replacement)

    assert updated_tree.subtree_at((1,)) == replacement
    assert root.subtree_at((1,)) == right_child  # Original tree stays untouched.
    assert updated_tree.content_hash() != root.content_hash()


def test_symbol_map_projections() -> None:
    tree = Node.create(
        "op_0",
        children=[Node.create("op_1", attributes={"n": 10}), Node.create("op_2")],
    )

    agnostic_map = SymbolMap.domain_agnostic(["op_0", "op_1", "op_2"], ["rule_0"])
    assert tree.format_tree(agnostic_map) == "OP_0(OP_1[n=10], OP_2)"
    assert agnostic_map.rule_name("rule_0") == "RULE_0"

    glyph_map_a = SymbolMap.random_glyphs(["op_0", "op_1", "op_2"], ["rule_0"], seed=7)
    glyph_map_b = SymbolMap.random_glyphs(["op_0", "op_1", "op_2"], ["rule_0"], seed=7)
    assert glyph_map_a == glyph_map_b
    assert tree.format_tree(glyph_map_a) == tree.format_tree(glyph_map_b)
    assert "op_0" not in tree.format_tree(glyph_map_a)
