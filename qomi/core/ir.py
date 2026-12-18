"""Canonical Intermediate Representation (IR) and symbol projection.

Every query plan in QOMI is an immutable tree of ``Node`` objects using
canonical internal operator IDs (e.g. ``"op_0"``). ``SymbolMap`` translates
those internal IDs into display names (domain-agnostic labels, random glyphs,
or real database operator names) without changing the tree or its hash.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import random
from typing import Any, Mapping, Sequence

# Allowed primitive value types for node attributes (JSON-safe and hashable).
Scalar = int | float | bool | str

# Address of a node inside a single plan tree, e.g. (0, 1) = child 0, then child 1.
# Empty tuple () means the root of the tree.
TreePath = tuple[int, ...]

# Non-alphanumeric glyphs that never collide with format_tree() syntax: ( ) [ ] = ,
_GLYPH_ALPHABET = "!@#$%^&*~?+<>|"


@dataclass(frozen=True)
class SymbolMap:
    """Display mapping from internal IDs to presentation names."""

    operators: dict[str, str] = field(default_factory=dict)
    rules: dict[str, str] = field(default_factory=dict)

    def operator_name(self, canonical_id: str) -> str:
        """Return the display name for an operator ID (or the raw ID if unmapped)."""
        return self.operators.get(canonical_id, canonical_id)

    def rule_name(self, canonical_id: str) -> str:
        """Return the display name for a rule ID (or the raw ID if unmapped)."""
        return self.rules.get(canonical_id, canonical_id)

    @classmethod
    def identity(cls) -> SymbolMap:
        """Return a passthrough map that keeps all internal IDs unchanged."""
        return cls()

    @classmethod
    def domain_agnostic(
        cls,
        operator_ids: Sequence[str],
        rule_ids: Sequence[str] = (),
    ) -> SymbolMap:
        """Map IDs to neutral, domain-free English labels (OP_0, RULE_0, ...)."""
        operator_mapping = {
            operator_id: f"OP_{index}"
            for index, operator_id in enumerate(operator_ids)
        }
        rule_mapping = {
            rule_id: f"RULE_{index}"
            for index, rule_id in enumerate(rule_ids)
        }
        return cls(operators=operator_mapping, rules=rule_mapping)

    @classmethod
    def random_glyphs(
        cls,
        operator_ids: Sequence[str],
        rule_ids: Sequence[str] = (),
        *,
        seed: int,
        length: int = 4,
    ) -> SymbolMap:
        """Map IDs to deterministic, unique non-English symbol tokens."""
        random_generator = random.Random(seed)
        used_tokens: set[str] = set()

        def next_unique_token() -> str:
            while True:
                token = "".join(random_generator.choices(_GLYPH_ALPHABET, k=length))
                if token not in used_tokens:
                    used_tokens.add(token)
                    return token

        operator_mapping = {
            operator_id: next_unique_token() for operator_id in operator_ids
        }
        rule_mapping = {
            rule_id: next_unique_token() for rule_id in rule_ids
        }
        return cls(operators=operator_mapping, rules=rule_mapping)


@dataclass(frozen=True)
class Node:
    """Immutable, hashable tree node representing a plan or subplan."""

    operator: str
    children: tuple[Node, ...] = ()
    # Stored as sorted (key, value) pairs so Node is immutable and hashable.
    attributes: tuple[tuple[str, Scalar], ...] = ()

    @classmethod
    def create(
        cls,
        operator: str,
        children: Sequence[Node] = (),
        attributes: Mapping[str, Scalar] | None = None,
    ) -> Node:
        """Build a Node from a plain list of children and a dict of attributes."""
        sorted_attributes = tuple(sorted(attributes.items())) if attributes else ()
        return cls(
            operator=operator,
            children=tuple(children),
            attributes=sorted_attributes,
        )

    def get_attribute(self, key: str, default: Scalar | None = None) -> Scalar | None:
        """Look up an attribute value by key, returning default if absent."""
        for attr_key, attr_value in self.attributes:
            if attr_key == key:
                return attr_value
        return default

    def to_dict(self) -> dict[str, Any]:
        """Serialize this tree to a plain JSON-compatible dictionary."""
        return {
            "operator": self.operator,
            "attributes": dict(self.attributes),
            "children": [child.to_dict() for child in self.children],
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Node:
        """Rebuild a Node tree from the dictionary produced by to_dict()."""
        child_nodes = [
            cls.from_dict(child_data) for child_data in data.get("children", ())
        ]
        return cls.create(
            operator=data["operator"],
            children=child_nodes,
            attributes=data.get("attributes"),
        )

    def canonical_json(self) -> str:
        """Return a deterministic compact JSON string for hashing and storage."""
        return json.dumps(self.to_dict(), sort_keys=True, separators=(",", ":"))

    def content_hash(self) -> str:
        """Return the SHA-256 hex digest of this tree's canonical JSON."""
        encoded = self.canonical_json().encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def subtree_at(self, tree_path: TreePath) -> Node:
        """Return the descendant node located at tree_path (e.g. (0, 1))."""
        current = self
        for child_index in tree_path:
            current = current.children[child_index]
        return current

    def replace_at(self, tree_path: TreePath, replacement: Node) -> Node:
        """Return a brand-new tree with the node at tree_path swapped out."""
        if not tree_path:
            return replacement

        # Recursively rebuild only the nodes along tree_path; original tree is untouched.
        first_index = tree_path[0]
        remaining_path = tree_path[1:]
        updated_children = list(self.children)
        updated_children[first_index] = self.children[first_index].replace_at(
            remaining_path, replacement
        )
        return Node(
            operator=self.operator,
            children=tuple(updated_children),
            attributes=self.attributes,
        )

    def format_tree(self, symbols: SymbolMap | None = None) -> str:
        """Format this tree as a compact readable string using an optional SymbolMap."""
        display_name = symbols.operator_name(self.operator) if symbols else self.operator

        attribute_text = ""
        if self.attributes:
            formatted_pairs = ", ".join(
                f"{key}={value}" for key, value in self.attributes
            )
            attribute_text = f"[{formatted_pairs}]"

        if not self.children:
            return f"{display_name}{attribute_text}"

        children_text = ", ".join(
            child.format_tree(symbols) for child in self.children
        )
        return f"{display_name}{attribute_text}({children_text})"
