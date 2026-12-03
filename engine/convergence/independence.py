"""The independence computation (ADR-0143 WP-C2; DP-043 s3, C11; ADR-0142 s1 clarifications).

Over the support units of one side (one polarity) and one declared cut, three figures are computed and never collapsed:

- N: the number of items and of units (an over-count);
- S, structural separation: the maximum number of complete units whose dependency sets are pairwise disjoint (exact maximum
  set packing). It is the **upper** bound on independence: measurement could only lower it;
- I, conservative independence: the maximum number of complete units that are pairwise INDEPENDENT in H4 s10's positive
  sense (different systems, different origins, disjoint dependency sets, no derivation). It is the **lower** bound. UNKNOWN
  never counts.

The minimal invalidating set is a minimum hitting set of the complete units' dependency sets, the lexicographically smallest
of the minimum ones: the fewest recorded dependencies whose failure invalidates all of the recorded support. It says nothing
about whether a proposition is false. Units whose factor provenance is unavailable never enter S, I or the hitting set
(ADR-0142 s1). Correlation input is refused (structural-only V1). Each polarity is computed on its own; nothing is netted.

Everything is exact or refused: above MAX_UNITS units, a dependency universe above MAX_UNIVERSE, or a hitting-set search
above MAX_SEARCH, nothing is approximated. Nothing here scores, weights, predicts or computes confidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from itertools import combinations

MAX_UNITS = 16
MAX_UNIVERSE = 40
MAX_SEARCH = 2_000_000


class IndependenceError(ValueError):
    """An input this computation refuses."""


class Cut(Enum):
    FACTOR = "factor"
    CHART = "chart"


class PairClass(Enum):
    """A pair of units. DERIVED pairs never appear: derived and recomputed items are merged into one unit. CORRELATED
    needs measurement, which V1 refuses."""

    SHARED = "shared"
    INDEPENDENT = "independent"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class SupportUnit:
    """One contributor: its member items, system, origin, polarity, and its dependency set at the cut, or None when its
    factor provenance is unavailable (factor-incomplete)."""

    unit: str
    members: tuple
    system: str
    origin: str
    polarity: str
    dependencies: frozenset | None

    def __post_init__(self):
        if not isinstance(self.members, tuple) or not self.members or tuple(sorted(set(self.members))) != self.members or \
                self.unit != self.members[0]:
            raise IndependenceError("a unit names its members once each, sorted, and is named by the first")
        for name in ("system", "origin", "polarity"):
            if not isinstance(self.__getattribute__(name), str) or not self.__getattribute__(name):
                raise IndependenceError(f"a unit names its {name}")
        if self.dependencies is not None and (not isinstance(self.dependencies, frozenset) or not self.dependencies or
                                              not all(isinstance(key, str) for key in self.dependencies)):
            raise IndependenceError("a complete unit's dependency set is a non-empty set of node keys")


@dataclass(frozen=True, slots=True)
class Figures:
    """One side's figures at one cut. `invalidating_set` describes invalidation of recorded support only."""

    cut: Cut
    polarity: str
    items: int
    units: int
    unavailable: tuple
    separation: int
    independence: int
    packing: tuple
    invalidating_set: tuple
    pair_classes: tuple
    pair_total: int
    unknown_in_packing: int
    independence_unestablished: bool


def independent(first: SupportUnit, second: SupportUnit) -> bool:
    """H4 s10's positive INDEPENDENT, for two complete units: different systems, different origins, disjoint
    dependencies. Anything else is not independent."""

    return first.dependencies is not None and second.dependencies is not None and first.system != second.system and \
        first.origin != second.origin and first.dependencies.isdisjoint(second.dependencies)


def pair_class(first: SupportUnit, second: SupportUnit) -> PairClass:
    if first.dependencies is None or second.dependencies is None:
        return PairClass.UNKNOWN
    if not first.dependencies.isdisjoint(second.dependencies):
        return PairClass.SHARED
    return PairClass.INDEPENDENT if independent(first, second) else PairClass.UNKNOWN


def _largest(units: list, admissible) -> tuple:
    """The largest set of units pairwise admissible, the lexicographically smallest by unit name among the largest."""

    ordered = sorted(units, key=lambda unit: unit.unit)
    for size in range(len(ordered), 0, -1):
        for chosen in combinations(ordered, size):
            if all(admissible(first, second) for first, second in combinations(chosen, 2)):
                return tuple(unit.unit for unit in chosen)
    return ()


def maximum_packing(units: list) -> tuple:
    return _largest(units, lambda first, second: first.dependencies.isdisjoint(second.dependencies))


def maximum_independent(units: list) -> tuple:
    return _largest(units, independent)


def minimum_hitting_set(units: list, lower_bound: int = 0) -> tuple:
    """The lexicographically smallest of the minimum sets of dependencies meeting every complete unit's set."""

    if not units:
        return ()
    universe = sorted(set().union(*(unit.dependencies for unit in units)))
    work = 0
    for size in range(max(lower_bound, 1), len(universe) + 1):
        for chosen in combinations(universe, size):
            work += 1
            if work > MAX_SEARCH:
                raise IndependenceError(f"the minimum hitting set exceeds the exact search bound ({MAX_SEARCH}); it is "
                                        f"refused, never approximated")
            picked = set(chosen)
            if all(not unit.dependencies.isdisjoint(picked) for unit in units):
                return chosen
    raise IndependenceError("no hitting set exists")


def require_structural(correlations) -> None:
    """Any correlation input, a null measurement included, is refused (CE4; V6). Only the empty tuple is no input."""

    if type(correlations) is not tuple or correlations:
        raise IndependenceError("correlation input is refused: V1 is structural-only, and measurement may only ever lower "
                                "a count (DP-043 C3; the independence principle)")


def require_side(units: list) -> None:
    if not units or not all(type(unit) is SupportUnit for unit in units):
        raise IndependenceError("a side is one or more SupportUnits")
    if len({unit.unit for unit in units}) != len(units) or \
            len({member for unit in units for member in unit.members}) != sum(len(unit.members) for unit in units):
        raise IndependenceError("each unit, and each item, appears once")


def require_one_polarity(units: list) -> None:
    if len({unit.polarity for unit in units}) != 1:
        raise IndependenceError("one side has one polarity; each polarity is computed on its own and never netted")


def require_bounds(units: list, universe: set) -> None:
    if len(units) > MAX_UNITS:
        raise IndependenceError(f"more than {MAX_UNITS} units on one side: refused, never approximated")
    if len(universe) > MAX_UNIVERSE:
        raise IndependenceError(f"a dependency universe above {MAX_UNIVERSE}: refused, never approximated")


def compute(units, cut: Cut, correlations=()) -> Figures:
    """One side's figures at one cut (ADR-0143 V2 to V8)."""

    require_structural(correlations)
    if not isinstance(cut, Cut):
        raise IndependenceError("a computation declares its cut: factor or chart")
    units = list(units)
    require_side(units)
    require_one_polarity(units)
    complete = [unit for unit in units if unit.dependencies is not None]
    universe = set().union(*(unit.dependencies for unit in complete)) if complete else set()
    require_bounds(units, universe)
    packing = maximum_packing(complete)
    independence = maximum_independent(complete)
    hitting = minimum_hitting_set(complete, len(packing))
    by_name = {unit.unit: unit for unit in units}
    counts = {item: 0 for item in PairClass}
    for first, second in combinations(sorted(units, key=lambda unit: unit.unit), 2):
        counts[pair_class(first, second)] += 1
    unknown = sum(1 for first, second in combinations(packing, 2)
                  if pair_class(by_name[first], by_name[second]) is PairClass.UNKNOWN)
    return Figures(cut=cut, polarity=units[0].polarity, items=sum(len(unit.members) for unit in units), units=len(units),
                   unavailable=tuple(sorted(unit.unit for unit in units if unit.dependencies is None)),
                   separation=len(packing), independence=len(independence), packing=packing, invalidating_set=hitting,
                   pair_classes=tuple((item.value, counts[item]) for item in PairClass),
                   pair_total=len(units) * (len(units) - 1) // 2, unknown_in_packing=unknown,
                   independence_unestablished=unknown > 0)


__all__ = ["Cut", "Figures", "IndependenceError", "MAX_SEARCH", "MAX_UNITS", "MAX_UNIVERSE", "PairClass", "SupportUnit",
           "compute", "independent", "maximum_independent", "maximum_packing", "minimum_hitting_set", "pair_class",
           "require_bounds", "require_one_polarity", "require_side", "require_structural"]
