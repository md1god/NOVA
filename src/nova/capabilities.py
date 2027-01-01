from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class CapabilityGrant:
    name: str
    kind: str
    scope: str
    attenuated: bool = False
    expires_ms: int | None = None

    def validate(self) -> None:
        if not self.name: raise ValueError('name required')
        if not self.kind: raise ValueError('kind required')
        if not self.scope: raise ValueError('scope required')
        if self.expires_ms is not None and (not isinstance(self.expires_ms, int) or isinstance(self.expires_ms, bool) or self.expires_ms < 0):
            raise ValueError('expires_ms must be non-negative int')

    def allows(self, *, kind: str, scope: str, now_ms: int | None = None) -> bool:
        self.validate()
        if kind != self.kind: return False
        if scope != self.scope: return False
        if self.expires_ms is not None:
            # Missing time information must never turn an expiring grant into
            # an indefinitely valid capability.
            if type(now_ms) is not int or now_ms > self.expires_ms:
                return False
        return True

    def attenuate(self, *, scope: str | None = None, expires_ms: int | None = None) -> 'CapabilityGrant':
        self.validate()
        new_scope = self.scope if scope is None else scope
        new_exp = self.expires_ms if expires_ms is None else expires_ms
        if scope is not None and scope != self.scope:
            raise ValueError('attenuation cannot widen scope')
        if self.expires_ms is not None and new_exp is not None and new_exp > self.expires_ms:
            raise ValueError('attenuation cannot extend expiry')
        result = CapabilityGrant(self.name, self.kind, new_scope, True, new_exp)
        # Validate the narrowed grant as well: bool is an int subclass in Python,
        # but is never a valid expiry timestamp.
        result.validate()
        return result
