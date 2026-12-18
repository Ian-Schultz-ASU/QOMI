"""Canonical Intermediate Representation (IR) and symbol projection.

A plan/program in QOMI is an immutable tree of ``Node`` objects using canonical
internal operator IDs (e.g. ``"op_0"``). ``SymbolMap`` projects those internal
IDs onto any display vocabulary (agnostic names, random glyphs, or real SQL
operator names) without altering the underlying tree or its content hash.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import random
from typing import Any, Mapping, Sequence

Scalar = int | float | bool | str
Path = tuple[int, ...]

# Glyphs chosen to avoid colliding with pretty-print punctuation: ( ) [ ] = ,
_GLYPH_ALPHABET = "!@#$%^&*~?+<>|"


@dataclass(frozen=True)
class SymbolMap:
    """Read-only display mapping from canonical IDs to presentation names."""

    ops: dict[str, str] = field(default_factory=dict)
    rules: dict[str, str] = field(default_factory=dict)

    def op_name(self, canonical: str) -> str:
        return self.ops.get(canonical, canonical)

    def rule_name(self, canonical: str) -> str:
        return self.rules.get(canonical, canonical)

    @classmethod
    def identity(cls) -> SymbolMap:
        return cls()

    @classmethod
    def agnostic(
        cls,
        op_ids: Sequence[str],
        rule_ids: Sequence[str] = (),
    ) -> SymbolMap:
        """Map IDs to neutral English-like labels (OP_0, RULE_0, ...)."""
        return cls(
            ops={op_id: f"OP_{i}" for i, op_id in enumerate(op_ids)},
            rules={rule_id: f"RULE_{i}" for i, rule_id in enumerate(rule_ids)},
        )

    @classmethod
    def random_glyphs(
        cls,
        op_ids: Sequence[str],
        rule_ids: Sequence[str] = (),
        *,
        seed: int,
        length: int = 4,
    ) -> SymbolMap:
        """Map IDs to deterministic, unique non-English symbol strings."""
        rng = random.Random(seed)
        used: set[str] = set()

        def next_token() -> str:
            while True:
                token = "".join(rng.choices(_GLYPH_ALPHABET, k=length))
                if token not in used:
                    used.add(token)
                    return token

        return cls(
            ops={op_id: next_token() for op_id in op_ids},
            rules={rule_id: next_token() for rule_id in rule_ids},
        )


@dataclass(frozen=True)
class Node:
    """Immutable, hashable tree node representing a plan or subplan."""

    op: str
    children: tuple[Node, ...] = ()
    attrs: tuple[tuple[str, Scalar], ...] = ()

    @classmethod
    def make(
        cls,
        op: str,
        children: Sequence[Node] = (),
        attrs: Mapping[str, Scalar] | None = None,
    ) -> Node:
        """Ergonomic constructor that normalizes children and sorts attrs."""
        sorted_attrs = tuple(sorted(attrs.items())) if attrs else ()
        return cls(op=op, children=tuple(children), attrs=sorted_attrs)

    def attr(self, key: str, default: Scalar | None = None) -> Scalar | None:
        """Look up an attribute value by key."""
        for k, v in self.attrs:
            if k == key:
                return v
        return default

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a canonical JSON-compatible dictionary."""
        return {
            "op": self.op,
            "attrs": dict(self.attrs),
            "children": [child.to_dict() for child in self.children],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Node:
        """Deserialize from the canonical dictionary format."""
        return cls.make(
            op=data["op"],
            children=[cls.from_dict(c) for c in data.get("children", ())],
            attrs=data.get("attrs"),
        )

    def canonical_json(self) -> str:
        """Deterministic compact JSON string for hashing and storage."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    def state_id(self) -> str:
        """Content-addressed SHA-256 hex digest of this tree."""
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def subtree_at(self, path: Path) -> Node:
        """Return the descendant node at a child-index path like (0, 1)."""
        node = self
        for idx in path:
            node = node.children[idx]
        return node

    def replace_at(self, path: Path, replacement: Node) -> Node:
        """Return a new tree with the node at ``path`` replaced."""
        if not path:
            return replacement
        idx, rest = path[0], path[1:]
        new_children = list(self.children)
        new_children[idx] = self.children[idx].replace_at(rest, replacement)
        return Node(op=self.op, children=tuple(new_children), attrs=self.attrs)

    def pretty(self, symbols: SymbolMap | None = None) -> str:
        """Render a compact, human-readable string using an optional SymbolMap."""
        name = symbols.op_name(self.op) if symbols else self.op
        attr_str = ""
        if self.attrs:
            pairs = ", ".join(f"{k}={v}" for k, v in self.attrs)
            attr_str = f"[{pairs}]"
        if not self.children:
            return f"{name}{attr_str}"
        child_str = ", ".join(c.pretty(symbols) for c in self.children)
        return f"{name}{attr_str}({child_str})"


# A search-space State is simply the root Node of a plan tree.
State = Node
