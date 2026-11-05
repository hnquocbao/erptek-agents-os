"""Allowlist policy: pure functions, no network. Everything here runs before Odoo is called."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class PolicyError(Exception):
    """Request refused by the server-side allowlist."""


LOGICAL = {"&", "|", "!"}


@dataclass(frozen=True)
class Policy:
    models: dict[str, frozenset[str]]
    operators: frozenset[str]
    max_limit: int = 200
    default_limit: int = 50
    relational: dict[str, frozenset[str]] | None = None
    relational_operators: frozenset[str] = frozenset({"=", "!=", "in", "not in"})

    @classmethod
    def load(cls, path: str | Path) -> "Policy":
        raw = yaml.safe_load(Path(path).read_text())
        return cls(
            models={m: frozenset(v["fields"]) for m, v in raw["models"].items()},
            operators=frozenset(raw.get("domain_operators", ["=", "!=", "in"])),
            max_limit=min(int(raw.get("max_limit", 200)), 200),
            default_limit=int(raw.get("default_limit", 50)),
            relational={m: frozenset(v.get("relational", [])) for m, v in raw["models"].items()},
            relational_operators=frozenset(raw.get("relational_operators", ["=", "!=", "in", "not in"])),
        )

    def check_model(self, model: Any) -> str:
        if not isinstance(model, str) or model not in self.models:
            raise PolicyError(
                f"model {model!r} is not allowlisted. Allowed models: {sorted(self.models)}"
            )
        return model

    def check_fields(self, model: str, fields: list[str] | None) -> list[str]:
        allowed = self.models[self.check_model(model)]
        if fields is None or fields == []:
            return sorted(allowed)
        if not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
            raise PolicyError("fields must be a list of field names")
        bad = [f for f in fields if f not in allowed]
        if bad:
            raise PolicyError(
                f"field(s) {bad} not allowlisted on {model}. Allowed: {sorted(allowed)}"
            )
        return list(fields)

    def check_limit(self, limit: Any) -> int:
        if limit is None:
            return self.default_limit
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise PolicyError("limit must be a positive integer")
        if limit > self.max_limit:
            raise PolicyError(f"limit {limit} exceeds maximum {self.max_limit}")
        return limit

    def check_domain(self, model: str, domain: Any) -> list:
        allowed = self.models[self.check_model(model)] | {"id"}
        if domain is None:
            return []
        if not isinstance(domain, list):
            raise PolicyError("domain must be a list of [field, operator, value] triples")
        out: list = []
        for term in domain:
            if isinstance(term, str):
                if term not in LOGICAL:
                    raise PolicyError(f"unsupported logical operator {term!r} (use &, |, !)")
                out.append(term)
                continue
            if not (isinstance(term, (list, tuple)) and len(term) == 3):
                raise PolicyError(f"invalid domain term {term!r}: expected [field, operator, value]")
            field, op, value = term
            if not isinstance(field, str) or field not in allowed:
                raise PolicyError(
                    f"domain field {field!r} not allowlisted on {model} "
                    f"(dotted paths are not allowed). Allowed: {sorted(allowed)}"
                )
            if not isinstance(op, str) or op not in self.operators:
                raise PolicyError(f"domain operator {op!r} not allowed. Allowed: {sorted(self.operators)}")
            if field in (self.relational or {}).get(model, frozenset()) or field == "id":
                # Strings on relational fields go through the target's name_search and can
                # match hidden fields (e.g. partner vat): ids only.
                if op not in self.relational_operators:
                    raise PolicyError(
                        f"operator {op!r} not allowed on relational field {field!r}; use = / != / in / not in with ids")
                vals = value if isinstance(value, (list, tuple)) else [value]
                if not all((isinstance(v, int) and not isinstance(v, bool) and v > 0) or v is False for v in vals):
                    raise PolicyError(f"relational field {field!r} only accepts integer ids (or False)")
            if isinstance(value, (dict, set)) or (
                isinstance(value, (list, tuple)) and any(isinstance(v, (list, tuple, dict)) for v in value)
            ):
                raise PolicyError("domain values must be scalars or flat lists (no sub-queries)")
            out.append([field, op, list(value) if isinstance(value, tuple) else value])
        return out
