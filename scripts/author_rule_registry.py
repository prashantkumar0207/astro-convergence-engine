"""The governed rule-registry authoring process: the only RUL issuer (ADR-0121; ADR-0120 s4).

  python scripts/author_rule_registry.py --write   allocate RUL numbers for new rule keys and publish the snapshot
  python scripts/author_rule_registry.py --check   prove the committed history, snapshot and manifest are exactly
                                                   what this process produces from the committed source

Allocation: a rule key that has no RUL number gets the next one. The history is persistent and append-only:
numbers are contiguous from 1, a number is never reused, and a number is never rebound to another key or school.
Publication: the snapshot lists every authored rule version under its issued RUL number, with its content hash.
A snapshot only publishes identities the history has issued; it never allocates. After --write, the printed
SHA-256 must be set as PINNED_SNAPSHOT_SHA256 in engine/evidence/rule_registry.py, in the same reviewed commit.

Exit 0 = PASS, 1 = FAIL.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.evidence import rule_registry as registry  # noqa: E402

SOURCE_SCHEMA = "ace-rule-source-v1"
SOURCE_NAME = "source.json"
SNAPSHOT_NAME = "snapshot.json"
SOURCED_SOURCE_NAME = "sourced_source.json"
SOURCED_SNAPSHOT_NAME = "sourced_snapshot.json"
SOURCED_MANIFEST_NAME = "SOURCED_MANIFEST.json"
SOURCED_SOURCE_SCHEMA = "ace-sourced-rule-source-v1"
VERIFIED_SOURCE_NAME = "verified_source.json"
VERIFIED_SNAPSHOT_NAME = "verified_snapshot.json"
VERIFIED_SOURCE_SCHEMA = "ace-verified-rule-source-v1"
KP_FIXTURE_SOURCE_NAME = "kp_fixture_source.json"
KP_FIXTURE_SNAPSHOT_NAME = "kp_fixture_snapshot.json"
KP_FIXTURE_SOURCE_SCHEMA = "ace-kp-fixture-rule-source-v1"
KP_SOURCED_SOURCE_NAME = "kp_sourced_source.json"
KP_SOURCED_SNAPSHOT_NAME = "kp_sourced_snapshot.json"
KP_SOURCED_SOURCE_SCHEMA = "ace-kp-sourced-rule-source-v1"
KP_VERIFIED_SOURCE_NAME = "kp_verified_source.json"
KP_VERIFIED_SNAPSHOT_NAME = "kp_verified_snapshot.json"
KP_VERIFIED_SOURCE_SCHEMA = "ace-kp-verified-rule-source-v1"
VARIANT_FIELDS = ("variant", "citation", "statement", "condition", "activation_conditions", "effect", "polarity",
                  "domain", "known_variants", "certification", "declared_strength", "synthetic")


def pretty(data) -> bytes:
    return (json.dumps(data, sort_keys=True, indent=1, ensure_ascii=True) + "\n").encode("ascii")


def allocate(source: dict, history: dict, sourced_rules=()) -> dict:
    """Extend the history with one new number per new rule key. Existing allocations are never changed."""

    allocations = list(history["allocations"])
    bound = {entry["key"]: entry for entry in allocations}
    authored = {rule["key"] for rule in source["rules"]} | {rule["key"] for rule in sourced_rules}
    if len(authored) != len(source["rules"]) + len(sourced_rules):
        raise SystemExit("FAIL: a rule key is authored more than once across the two sources")
    orphans = sorted(entry["number"] for entry in allocations if entry["key"] not in authored)
    if orphans:
        raise SystemExit(f"FAIL: RUL numbers {orphans} are allocated to keys the source never authored; every "
                         f"allocation comes from the authoring process, and a published rule is never withdrawn")
    for rule in [*source["rules"], *sourced_rules]:
        if rule["key"] in bound:
            if bound[rule["key"]]["school"] != rule["school"]:
                raise SystemExit(f"FAIL: {rule['key']!r} is bound to school {bound[rule['key']]['school']!r}; a rule "
                                 f"key's school never changes")
            continue
        entry = {"number": len(allocations) + 1, "key": rule["key"], "school": rule["school"]}
        allocations.append(entry)
        bound[rule["key"]] = entry
    return {"schema": registry.HISTORY_SCHEMA, "allocations": allocations}


def publish(source: dict, history: dict, sources=(), verifications=()) -> bytes:
    """The snapshot: every authored version and variant under its issued RUL number, each validated and hashed."""

    numbers = {entry["key"]: entry["number"] for entry in history["allocations"]}
    records = []
    for rule in sorted(source["rules"], key=lambda item: numbers[item["key"]]):
        for version in rule["versions"]:
            for variant in version["variants"]:
                if set(variant) != set(VARIANT_FIELDS):
                    raise SystemExit(f"FAIL: {rule['key']} v{version['version']}: a variant carries exactly "
                                     f"{VARIANT_FIELDS}")
                record = {"rule": numbers[rule["key"]], "key": rule["key"], "version": version["version"],
                          "school": rule["school"], **variant}
                record["content_hash"] = hashlib.sha256(registry.canonical(record)).hexdigest()
                registry.rule_from_record(record, tuple(registry.source_from_record(item) for item in sources))
                records.append(record)
    if sources:
        return pretty({"schema": registry.SOURCED_SNAPSHOT_SCHEMA, "rules": records,
                       "sources": list(sources), "verifications": list(verifications)})
    return pretty({"schema": registry.SNAPSHOT_SCHEMA, "rules": records})


def manifest(snapshot: bytes, name: str = SNAPSHOT_NAME) -> bytes:
    return pretty({"schema": registry.MANIFEST_SCHEMA, "snapshot": name,
                   "sha256": hashlib.sha256(snapshot).hexdigest()})


def build_all(directory: Path):
    """Build both immutable publications from one append-only RUL allocation history."""
    source = json.loads((directory / SOURCE_NAME).read_bytes())
    sourced = json.loads((directory / SOURCED_SOURCE_NAME).read_bytes())
    if set(source) != {"schema", "rules"} or source["schema"] != SOURCE_SCHEMA:
        raise SystemExit("FAIL: not a synthetic rule source of this schema")
    if set(sourced) != {"schema", "rules", "sources", "verifications"} or \
            sourced["schema"] != SOURCED_SOURCE_SCHEMA or not sourced["rules"] or \
            len(sourced["sources"]) != 2 or sourced["verifications"] != []:
        raise SystemExit("FAIL: not the provisional two-witness source of this schema")
    if any(record["synthetic"] is not False for rule in sourced["rules"]
           for version in rule["versions"] for record in version["variants"]):
        raise SystemExit("FAIL: a sourced rule cannot be synthetic")
    if any(record["synthetic"] is not True for rule in source["rules"]
           for version in rule["versions"] for record in version["variants"]):
        raise SystemExit("FAIL: a fixture rule must remain synthetic")
    history_path = directory / registry.HISTORY_NAME
    history = json.loads(history_path.read_bytes()) if history_path.exists() else \
        {"schema": registry.HISTORY_SCHEMA, "allocations": []}
    extended = allocate(source, history, sourced["rules"] + kp_fixture_rules(directory) +
                        kp_sourced(directory)["rules"])
    synthetic_snapshot = publish(source, extended)
    sourced_snapshot = publish(sourced, extended, sourced["sources"], sourced["verifications"])
    # Validate the generated genuine publication against the same pin and schema that readers use.
    return (pretty(extended), synthetic_snapshot, manifest(synthetic_snapshot), sourced_snapshot,
            manifest(sourced_snapshot, SOURCED_SNAPSHOT_NAME))


def kp_fixture_rules(directory: Path) -> list:
    """The synthetic KP fixture rules (ADR-0139 s9.2), allocated after every earlier rule; none if none are authored."""

    path = directory / KP_FIXTURE_SOURCE_NAME
    if not path.exists():
        return []
    kp = json.loads(path.read_bytes())
    if set(kp) != {"schema", "rules"} or kp["schema"] != KP_FIXTURE_SOURCE_SCHEMA or not kp["rules"]:
        raise SystemExit("FAIL: not a KP fixture rule source of this schema")
    for rule in kp["rules"]:
        if rule["school"] != "kp" or any(record["synthetic"] is not True for version in rule["versions"]
                                         for record in version["variants"]):
            raise SystemExit("FAIL: a KP fixture rule is a synthetic KP rule")
    return kp["rules"]


def build_kp_fixtures(directory: Path):
    """The KP fixture publication and its manifest (ADR-0139 s9.2), from the committed KP fixture source and the
    allocation history the authoring process produces (which G2 holds equal to the committed one)."""

    history = json.loads(build_all(directory)[0])
    snapshot = publish({"rules": kp_fixture_rules(directory)}, history)
    return snapshot, manifest(snapshot, KP_FIXTURE_SNAPSHOT_NAME)


def build_verified(directory: Path):
    """The verified publication, its manifest and its attestations (ADR-0136 s9): generated, never hand-written, from
    the committed sourced source and the committed verified source. Version 1 of every sourced record is republished
    byte for byte; version 2 differs from it only in its claim states and declared strength. One human-review
    attestation binds each version 2 to the version 1 that was reviewed, its source references and the owner's
    confirmations. Nothing is allocated: every key must already be issued."""

    sourced = json.loads((directory / SOURCED_SOURCE_NAME).read_bytes())
    spec = json.loads((directory / VERIFIED_SOURCE_NAME).read_bytes())
    if set(spec) != {"schema", "decision", "keys", "version_2", "attestation"} or             spec["schema"] != VERIFIED_SOURCE_SCHEMA or spec["decision"] != "ADR-0136":
        raise SystemExit("FAIL: not a verified rule source of this schema")
    if spec["keys"] != [rule["key"] for rule in sourced["rules"]]:
        raise SystemExit("FAIL: the verified source names exactly the sourced publication's rules, in order")
    if set(spec["version_2"]) != {"certification", "declared_strength"}:
        raise SystemExit("FAIL: version 2 changes only the claim states and the declared strength (ADR-0136 s9.3 D1)")
    attestation = spec["attestation"]
    if set(attestation) != {"verifier", "method", "ai_assistance", "reviewed", "confirmations"} or             not attestation["confirmations"]:
        raise SystemExit("FAIL: the attestation source carries exactly its schema's fields and at least one confirmation")
    history = json.loads((directory / registry.HISTORY_NAME).read_bytes())
    return verified_publication(sourced, spec, history, VERIFIED_SNAPSHOT_NAME)


def verified_publication(sourced: dict, spec: dict, history: dict, snapshot_name: str):
    """Version 1 of every sourced record byte for byte, version 2 changing only the claim states and declared strength,
    and one human-review attestation per version 2 (ADR-0136 s9; ADR-0139 s14.2). Nothing is allocated."""

    attestation = spec["attestation"]
    issued = {entry["key"] for entry in history["allocations"]}
    rules = []
    for rule in sourced["rules"]:
        if rule["key"] not in issued or [version["version"] for version in rule["versions"]] != [1]:
            raise SystemExit(f"FAIL: {rule['key']} must be issued and published at version 1 only")
        first = rule["versions"][0]
        second = {"version": 2, "variants": [{**variant, **spec["version_2"]} for variant in first["variants"]]}
        rules.append({"key": rule["key"], "school": rule["school"], "versions": [first, second]})
    snapshot = publish({"rules": rules}, history, sourced["sources"], [])
    published = json.loads(snapshot)
    witnesses = {source["id"]: source["witness_sha256"] for source in sourced["sources"]}
    confirmations = [{"id": item["id"], "text": item["text"],
                      "sha256": hashlib.sha256(item["text"].encode("utf-8")).hexdigest()}
                     for item in attestation["confirmations"]]
    first_hashes = {(record["rule"], record["variant"]): record["content_hash"]
                    for record in published["rules"] if record["version"] == 1}
    attestations = [{"rule": record["rule"], "version": 2, "variant": record["variant"],
                     "verifier": attestation["verifier"], "method": attestation["method"],
                     "ai_assistance": attestation["ai_assistance"], "reviewed": attestation["reviewed"],
                     "reviewed_record": first_hashes[(record["rule"], record["variant"])],
                     "source": record["citation"]["source"], "witness_sha256": witnesses[record["citation"]["source"]],
                     "locator": record["citation"]["locator"], "decision": spec["decision"],
                     "confirmations": [item["sha256"] for item in confirmations]}
                    for record in published["rules"] if record["version"] == 2]
    attested = pretty({"schema": registry.ATTESTATION_SCHEMA, "decision": spec["decision"],
                       "confirmations": confirmations, "attestations": attestations})
    return snapshot, manifest(snapshot, snapshot_name), attested


def kp_sourced(directory: Path) -> dict:
    """The KP citation-only source (ADR-0139 s14.2): genuine KP rules with their sources; none if none is authored."""

    path = directory / KP_SOURCED_SOURCE_NAME
    if not path.exists():
        return {"rules": [], "sources": [], "verifications": []}
    kp = json.loads(path.read_bytes())
    if set(kp) != {"schema", "rules", "sources", "verifications"} or kp["schema"] != KP_SOURCED_SOURCE_SCHEMA or \
            not kp["rules"] or not kp["sources"] or kp["verifications"] != []:
        raise SystemExit("FAIL: not a KP sourced rule source of this schema")
    for rule in kp["rules"]:
        if rule["school"] != "kp" or any(record["synthetic"] is not False for version in rule["versions"]
                                         for record in version["variants"]):
            raise SystemExit("FAIL: a KP sourced rule is a genuine KP rule")
    return kp


def build_kp_sourced(directory: Path):
    """The KP citation-only publication and its manifest, from the committed KP sourced source and the history the
    authoring process produces (ADR-0139 s14.2)."""

    history = json.loads(build_all(directory)[0])
    kp = kp_sourced(directory)
    snapshot = publish({"rules": kp["rules"]}, history, kp["sources"], kp["verifications"])
    return snapshot, manifest(snapshot, KP_SOURCED_SNAPSHOT_NAME)


def build_kp_verified(directory: Path):
    """The KP verified publication, its manifest and its attestations (ADR-0139 s14.2), generated like build_verified()
    from the committed KP sourced source and the committed KP verified source, under ADR-0139."""

    kp = kp_sourced(directory)
    spec = json.loads((directory / KP_VERIFIED_SOURCE_NAME).read_bytes())
    if set(spec) != {"schema", "decision", "keys", "version_2", "attestation"} or \
            spec["schema"] != KP_VERIFIED_SOURCE_SCHEMA or spec["decision"] != registry.KP_ATTESTATION_DECISION:
        raise SystemExit("FAIL: not a KP verified rule source of this schema")
    if spec["keys"] != [rule["key"] for rule in kp["rules"]]:
        raise SystemExit("FAIL: the KP verified source names exactly the KP sourced publication's rules, in order")
    if set(spec["version_2"]) != {"certification", "declared_strength"}:
        raise SystemExit("FAIL: version 2 changes only the claim states and the declared strength (ADR-0139 s14.2)")
    attestation = spec["attestation"]
    if set(attestation) != {"verifier", "method", "ai_assistance", "reviewed", "confirmations"} or \
            not attestation["confirmations"]:
        raise SystemExit("FAIL: the attestation source carries exactly its schema's fields and at least one confirmation")
    history = json.loads(build_all(directory)[0])  # the produced history, which G2 holds equal to the committed one
    return verified_publication(kp, spec, history, KP_VERIFIED_SNAPSHOT_NAME)


def build(directory: Path):
    """Legacy three-file interface retained for Gate M's historical checks."""
    return build_all(directory)[:3]


def main(argv: list[str]) -> int:
    directory = Path(argv[argv.index("--dir") + 1]) if "--dir" in argv else registry.DATA_DIR
    produced = build_all(directory) + build_verified(directory) + build_kp_fixtures(directory) + \
        build_kp_sourced(directory) + build_kp_verified(directory)
    files = (registry.HISTORY_NAME, SNAPSHOT_NAME, registry.MANIFEST_NAME,
             SOURCED_SNAPSHOT_NAME, SOURCED_MANIFEST_NAME, VERIFIED_SNAPSHOT_NAME, registry.VERIFIED_MANIFEST_NAME,
             registry.ATTESTATIONS_NAME, KP_FIXTURE_SNAPSHOT_NAME, registry.KP_FIXTURE_MANIFEST_NAME,
             KP_SOURCED_SNAPSHOT_NAME, registry.KP_SOURCED_MANIFEST_NAME, KP_VERIFIED_SNAPSHOT_NAME,
             registry.KP_VERIFIED_MANIFEST_NAME, registry.KP_ATTESTATIONS_NAME)
    if "--write" in argv:
        for name, content in zip(files, produced):
            (directory / name).write_bytes(content)
        print(f"published: {SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[1]).hexdigest()}")
        print(f"published: {SOURCED_SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[3]).hexdigest()}")
        print(f"published: {VERIFIED_SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[5]).hexdigest()}")
        print(f"published: {registry.ATTESTATIONS_NAME} sha256 {hashlib.sha256(produced[7]).hexdigest()}")
        print(f"published: {KP_FIXTURE_SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[8]).hexdigest()}")
        print(f"published: {KP_SOURCED_SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[10]).hexdigest()}")
        print(f"published: {KP_VERIFIED_SNAPSHOT_NAME} sha256 {hashlib.sha256(produced[12]).hexdigest()}")
        print(f"published: {registry.KP_ATTESTATIONS_NAME} sha256 {hashlib.sha256(produced[14]).hexdigest()}")
        return 0
    errors = [name for name, expected in zip(files, produced)
              if not (directory / name).exists() or (directory / name).read_bytes() != expected]
    if errors:
        print("FAIL: the committed registry files are not exactly what the governed authoring process produces:")
        for name in errors:
            print("   ", name)
        return 1
    print("PASS: the six snapshots, their manifests, both attestation files and one RUL history were generated by the "
          "authoring process")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
