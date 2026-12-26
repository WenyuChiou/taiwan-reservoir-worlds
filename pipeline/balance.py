"""A bounded stock with explicit additions, withdrawals and overflow.

All arguments use the same unit. These functions know nothing about dates,
reservoirs, demand policy or how an action was chosen.
"""
from __future__ import annotations

from dataclasses import dataclass
import math


def finite(*values: float) -> None:
    if any(type(x) not in (float, int) or not math.isfinite(x) for x in values):
        raise ValueError("All amounts must be finite numbers")


@dataclass(frozen=True)
class Step:
    applied: float
    overflow: float
    end: float
    unserved: float
    underflow: float

    @property
    def out(self):
        return self.applied + self.overflow


def step(start: float, addition: float, requested: float, adjustment: float,
         capacity: float) -> Step:
    finite(start, addition, requested, adjustment, capacity)
    if min(start, addition, requested) < 0 or capacity <= 0:
        raise ValueError("Invalid starting amount, addition, withdrawal or capacity")
    # A capacity change may leave the opening stock above the new bound.
    # Account for it here instead of silently truncating the opening stock.
    net = math.fsum((start, addition, adjustment))
    available = max(0.0, net)
    applied = min(requested, available)
    remaining = available - applied
    return Step(applied, max(0.0, remaining - capacity), min(capacity, remaining),
                requested - applied, max(0.0, -net))


def trace(initial, additions, requests, adjustments, capacities):
    """Run one step per observation and fail on any unequal input lengths."""
    current = initial
    for delta, request, fix, cap in zip(additions, requests, adjustments, capacities, strict=True):
        result = step(current, delta, request, fix, cap)
        yield result
        current = result.end


def linked_addition(observed, upstream_observed, upstream_alternative, transfer_capacity,
                    closure_threshold, closure_share):
    """Difference from a reference transfer. Other contributions stay fixed."""
    finite(observed, upstream_observed, upstream_alternative, transfer_capacity,
           closure_threshold, closure_share)
    if (min(observed, upstream_observed, upstream_alternative, closure_threshold) < 0
            or transfer_capacity <= 0 or not 0 <= closure_share <= 1):
        raise ValueError("Invalid coupling")
    reference = min(upstream_observed, transfer_capacity)
    if upstream_observed > closure_threshold and observed < closure_share * reference:
        return observed
    return max(0.0, observed + min(upstream_alternative, transfer_capacity) - reference)
