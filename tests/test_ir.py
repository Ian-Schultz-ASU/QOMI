"""Unit tests for QOMI canonical IR and SymbolMap."""

from qomi.core.ir import Node, SymbolMap


def test_deterministic_hashing_ignores_attr_order() -> None:
    a = Node.make("op_0", attrs={"z": 1, "a": True})
    b = Node.make("op_0", attrs={"a": True, "z": 1})
    assert a == b
    assert a.state_id() == b.state_id()


def test_dict_round_trip() -> None:
    tree = Node.make(
        "op_join",
        children=[
            Node.make("op_scan", attrs={"rows": 100, "sorted": False}),
            Node.make("op_scan", attrs={"rows": 50, "sorted": True}),
        ],
    )
    rebuilt = Node.from_dict(tree.to_dict())
    assert rebuilt == tree
    assert rebuilt.state_id() == tree.state_id()


def test_subtree_and_immutable_replace() -> None:
    left = Node.make("op_a", attrs={"x": 1})
    right = Node.make("op_b", attrs={"x": 2})
    root = Node.make("op_root", children=[left, right])

    assert root.subtree_at(()) == root
    assert root.subtree_at((1,)) == right

    replacement = Node.make("op_c", attrs={"x": 99})
    updated = root.replace_at((1,), replacement)

    assert updated.subtree_at((1,)) == replacement
    assert root.subtree_at((1,)) == right  # original tree untouched
    assert updated.state_id() != root.state_id()


def test_symbol_map_projections() -> None:
    tree = Node.make(
        "op_0",
        children=[Node.make("op_1", attrs={"n": 10}), Node.make("op_2")],
    )

    agnostic = SymbolMap.agnostic(["op_0", "op_1", "op_2"], ["rule_0"])
    assert tree.pretty(agnostic) == "OP_0(OP_1[n=10], OP_2)"
    assert agnostic.rule_name("rule_0") == "RULE_0"

    glyphs_a = SymbolMap.random_glyphs(["op_0", "op_1", "op_2"], ["rule_0"], seed=7)
    glyphs_b = SymbolMap.random_glyphs(["op_0", "op_1", "op_2"], ["rule_0"], seed=7)
    assert glyphs_a == glyphs_b
    assert tree.pretty(glyphs_a) == tree.pretty(glyphs_b)
    assert "op_0" not in tree.pretty(glyphs_a)
