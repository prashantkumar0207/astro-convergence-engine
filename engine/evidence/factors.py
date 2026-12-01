"""The governed factor vocabulary and an item's factor set (ADR-0142 WP-C1; DP-043 s4).

Two layers:
- an **underlying factor** is profile-independent: a planet's position at the chart's instant, the lunar node axis (Rahu and
  Ketu are one factor), the ascendant, the midheaven;
- a **profile factor** is a fact computed under one calculation profile, named by its kind and subject: a graha's sidereal
  position or motion, the ascendant's sign, a Placidus cusp. Each derives from the underlying factors the vocabulary names.

The vocabulary is a closed table, `factor_vocabulary.json`, pinned here by SHA-256. A changed table, or a factor it does not
list, is refused. Independence is counted at the underlying layer, so two ayanamshas cannot manufacture separation: the
same body under two profiles is two profile factors and one underlying factor (DP-043 s3.4, s4.1).

A FactorSet is what an evaluator read to decide an item's rule on its chart, in full (DP-043 s3.3). Nothing here
evaluates a chart, scores, weights or predicts.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

FACTOR_VOCABULARY_SCHEMA = "ace-factor-vocabulary-v1"
FACTOR_VOCABULARY_NAME = "factor_vocabulary.json"
FACTOR_VOCABULARY_PATH = Path(__file__).resolve().parent / FACTOR_VOCABULARY_NAME
#: The pinned vocabulary. Changing the table requires changing this pin, in a reviewed commit (ADR-0142 W1).
FACTOR_VOCABULARY_SHA256 = "af1d19148eda9de9b2c51b93faa5db3f0402512c821ea185bde5809c7a8fd0fd"
FACTOR_SET_SCHEMA = "ace-factor-set-v1"
#: The provenance graph version whose factor layer this records (ADR-0142 W3). Version 1 has no factor layer.
FACTOR_GRAPH_VERSION = 2
_VOCABULARY: list = []


class FactorError(ValueError):
    """A factor, vocabulary or factor set this module refuses."""


@dataclass(frozen=True, slots=True, order=True)
class ProfileFactor:
    """One profile factor: its kind and subject. Its profile is the FactorSet's."""

    kind: str
    subject: str


@dataclass(frozen=True, slots=True)
class FactorSet:
    """Every factor an evaluator read to decide one item's rule on its chart, under one profile, with the underlying
    factors they derive from. Both tuples are sorted and free of duplicates."""

    profile: str
    profile_factors: tuple
    underlying: tuple

    def __post_init__(self):
        if not isinstance(self.profile, str) or not self.profile:
            raise FactorError("a factor set names its profile")
        if not isinstance(self.profile_factors, tuple) or not self.profile_factors or \
                not all(type(item) is ProfileFactor for item in self.profile_factors) or \
                tuple(sorted(set(self.profile_factors))) != self.profile_factors:
            raise FactorError("a factor set lists at least one profile factor, sorted and once each")
        if self.underlying != underlying_of(self.profile_factors):
            raise FactorError("a factor set's underlying factors are exactly those its profile factors derive from")


def load_vocabulary(path: Path = FACTOR_VOCABULARY_PATH, pinned_sha256: str = FACTOR_VOCABULARY_SHA256) -> dict:
    """The vocabulary, only if its bytes match the pin and it is exactly this schema."""

    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise FactorError(f"the factor vocabulary cannot be read: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != pinned_sha256:
        raise FactorError("the factor vocabulary's bytes do not match the pinned hash; refusing to load (ADR-0142 W1)")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"schema", "underlying", "profile_kinds"} or \
            data["schema"] != FACTOR_VOCABULARY_SCHEMA:
        raise FactorError("not a factor vocabulary of this schema")
    underlying = set(data["underlying"])
    for kind, subjects in data["profile_kinds"].items():
        for subject, sources in subjects.items():
            if not sources or not set(sources) <= underlying:
                raise FactorError(f"profile factor {kind}:{subject} derives from factors the vocabulary does not list")
    return data


def vocabulary() -> dict:
    if not _VOCABULARY:
        _VOCABULARY.append(load_vocabulary())
    return _VOCABULARY[0]


def derives_from(factor: ProfileFactor) -> tuple:
    """The underlying factors one profile factor derives from. A factor the vocabulary does not list is refused."""

    kinds = vocabulary()["profile_kinds"]
    if type(factor) is not ProfileFactor or factor.kind not in kinds or factor.subject not in kinds[factor.kind]:
        raise FactorError(f"{factor!r} is not in the governed factor vocabulary (ADR-0142 W1)")
    return tuple(kinds[factor.kind][factor.subject])


def underlying_of(profile_factors) -> tuple:
    return tuple(sorted({source for factor in profile_factors for source in derives_from(factor)}))


def factor_set(profile: str, read) -> FactorSet:
    """The FactorSet of everything an evaluator read, given as (kind, subject) pairs."""

    factors = tuple(sorted({ProfileFactor(kind=kind, subject=subject) for kind, subject in read}))
    return FactorSet(profile=profile, profile_factors=factors, underlying=underlying_of(factors))


def factor_set_record(item: FactorSet) -> dict:
    return {"schema": FACTOR_SET_SCHEMA, "graph_version": FACTOR_GRAPH_VERSION, "profile": item.profile,
            "profile_factors": [[factor.kind, factor.subject] for factor in item.profile_factors],
            "underlying": list(item.underlying)}


def factor_set_from_record(data) -> FactorSet:
    if not isinstance(data, dict) or set(data) != {"schema", "graph_version", "profile", "profile_factors", "underlying"} or \
            data["schema"] != FACTOR_SET_SCHEMA or data["graph_version"] != FACTOR_GRAPH_VERSION:
        raise FactorError("not a factor set of this schema and graph version")
    factors = tuple(ProfileFactor(kind=kind, subject=subject) for kind, subject in data["profile_factors"])
    return FactorSet(profile=data["profile"], profile_factors=factors, underlying=tuple(data["underlying"]))


__all__ = ["FACTOR_GRAPH_VERSION", "FACTOR_SET_SCHEMA", "FACTOR_VOCABULARY_NAME", "FACTOR_VOCABULARY_PATH",
           "FACTOR_VOCABULARY_SCHEMA", "FACTOR_VOCABULARY_SHA256", "FactorError", "FactorSet", "ProfileFactor", "derives_from",
           "factor_set", "factor_set_from_record", "factor_set_record", "load_vocabulary", "underlying_of", "vocabulary"]
