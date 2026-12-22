"""Core data types, validation, and Shafer discounting for Dempster-Shafer Theory."""

from __future__ import annotations

from typing import Dict, FrozenSet, Hashable, Iterable, Sequence, Tuple

FocalSet = FrozenSet[Hashable]
MassFunction = Dict[FocalSet, float]


def validate_mass_function(mass: MassFunction, tol: float = 1e-6) -> None:
    """Validate that a mass function satisfies Dempster-Shafer axioms.

    Axioms:
    - m(empty_set) == 0 (no empty focal elements)
    - m(A) >= 0 for all focal elements A
    - sum(m(A)) == 1 within tolerance `tol`
    """
    if not mass:
        raise ValueError("Mass function cannot be empty.")

    total = 0.0
    for focal_set, value in mass.items():
        if len(focal_set) == 0:
            if abs(value) > tol:
                raise ValueError("Empty set must have mass 0 in a normalized mass function.")
            continue
        if value < -tol:
            raise ValueError(f"Mass value must be non-negative, got {value} for {focal_set}.")
        total += value

    if abs(total - 1.0) > tol:
        raise ValueError(f"Sum of masses must equal 1.0, got {total:.8f}.")


def discount_mass(
    mass: MassFunction,
    reliability: float,
    universe: FocalSet,
) -> MassFunction:
    """Apply Shafer's discounting rule with reliability factor alpha in [0, 1].

    m^alpha(A) = alpha * m(A)                  for A != U
    m^alpha(U) = (1 - alpha) + alpha * m(U)    for A == U

    If alpha == 1.0, the source is fully reliable (mass unchanged).
    If alpha == 0.0, the source is completely discounted (all mass assigned to U).
    """
    if not (0.0 <= reliability <= 1.0):
        raise ValueError(f"Reliability factor alpha must be in [0, 1], got {reliability}.")

    if reliability == 1.0:
        return dict(mass)

    discounted: MassFunction = {}
    for focal_set, value in mass.items():
        if len(focal_set) == 0 or value == 0.0:
            continue
        scaled = reliability * value
        if scaled > 0.0:
            discounted[focal_set] = discounted.get(focal_set, 0.0) + scaled

    ignorance_add = 1.0 - reliability
    if ignorance_add > 0.0:
        discounted[universe] = discounted.get(universe, 0.0) + ignorance_add

    return discounted


def build_universe_index(
    mass_functions: Sequence[MassFunction],
    universe: Iterable[Hashable] | None = None,
) -> Tuple[Tuple[Hashable, ...], Dict[Hashable, int]]:
    """Build deterministic element-to-index mapping for the frame of discernment U."""
    elements = set(universe) if universe is not None else set()
    for m in mass_functions:
        for focal_set in m:
            elements.update(focal_set)
    try:
        ordered = tuple(sorted(elements))  # type: ignore[type-var]
    except TypeError:
        ordered = tuple(sorted(elements, key=str))
    index = {elem: idx for idx, elem in enumerate(ordered)}
    return ordered, index
