"""Role-based access control (RBAC) + segregation of duties.

    role      can
    analyst   triage, search policies, view alerts and cases, START cases
    officer   everything an analyst can + DECIDE cases
    admin     everything + approve mappings, manage tenants
    auditor   read-only: cases + audit log (cannot act)

Four-eyes rule: the officer who decides a case cannot be the person who started it.
"""
from functools import lru_cache
from pathlib import Path

import yaml
from fastapi import Depends, Header, HTTPException
from pydantic import BaseModel

PERMISSIONS = {
    "analyst": {"triage", "policy:read", "alert:read", "case:read", "case:start"},
    "officer": {"triage", "policy:read", "alert:read", "case:read", "case:start", "case:decide"},
    "admin": {"triage", "policy:read", "alert:read", "case:read", "case:start", "case:decide",
              "mapping:approve", "tenant:admin", "audit:read", "eval:read"},
    "auditor": {"alert:read", "case:read", "audit:read", "eval:read", "policy:read"},
}


class User(BaseModel):
    name: str
    role: str
    tenants: list[str]

    def can(self, perm: str) -> bool:
        return perm in PERMISSIONS.get(self.role, set())

    def in_tenant(self, tenant: str) -> bool:
        return "*" in self.tenants or tenant in self.tenants


@lru_cache
def _users(path: str = "configs/users.yaml") -> dict[str, User]:
    data = yaml.safe_load(Path(path).read_text())
    return {u["api_key"]: User(name=u["name"], role=u["role"], tenants=u["tenants"])
            for u in data["users"]}


def current_user(x_api_key: str = Header(default="", alias="X-API-Key")) -> User:
    user = _users().get(x_api_key)
    if user is None:
        raise HTTPException(401, "missing or invalid X-API-Key")
    return user


def require(perm: str):
    def dep(user: User = Depends(current_user)) -> User:  # noqa: B008
        if not user.can(perm):
            raise HTTPException(403, f"role '{user.role}' lacks permission '{perm}'")
        return user
    return dep
