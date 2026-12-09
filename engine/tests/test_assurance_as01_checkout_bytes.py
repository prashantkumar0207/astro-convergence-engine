"""
ADR-0153 A (AS-01): the ten raw-byte-pinned publications keep their bytes in any checkout. Frozen before the fix; the
tenth, the factor vocabulary, by the s7 scope amendment (PR #81 comments 7515806227, 7515916277), before its edit.

Six rule-registry snapshots, two attestation files, the claim publication and the factor vocabulary are loaded only if
their bytes hash to a pin in the code. Without a narrow `-text` attribute, a checkout with `core.autocrlf=true` rewrites their line endings and
every loader correctly refuses. The fix is the attributes alone: no blob, pin, hash or loader changes.

The checks use real Git checkouts. A scratch repository holds the publications and the manifests the loaders read, with
this repository's `.gitattributes`, and is cloned under `core.autocrlf=true` and `=false`. A control repository with the
ten attribute lines removed must lose the bytes under `true`, which shows the filter is active here, so this test can
fail. One changed byte and a wrong pin must still be refused.
"""

import hashlib
import subprocess
from pathlib import Path

import pytest

from engine.convergence import claims
from engine.evidence import factors
from engine.evidence import rule_registry as registry

ROOT = Path(__file__).resolve().parents[2]
DATA = "engine/evidence/rule_registry_data"
CLAIMS = "engine/convergence/claim_publication.json"
VOCABULARY = "engine/evidence/factor_vocabulary.json"

#: path: (pin in the code, git blob at main a6e437b; unchanged by the fix)
PINNED = {
    f"{DATA}/snapshot.json": (registry.PINNED_SNAPSHOT_SHA256, "94a390bfacc9b9edbeb6aa5d3cd05632fcc93d65"),
    f"{DATA}/sourced_snapshot.json": (registry.SOURCED_PINNED_SNAPSHOT_SHA256,
                                      "af592ea040c68b65f097791d4dfe224cf8d8d1d5"),
    f"{DATA}/verified_snapshot.json": (registry.VERIFIED_PINNED_SNAPSHOT_SHA256,
                                       "22fb98b46c2dca83b38046dbd098803337187f41"),
    f"{DATA}/kp_fixture_snapshot.json": (registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256,
                                         "f3347a42e1ff188eec2d1f974082a5d81d532557"),
    f"{DATA}/kp_sourced_snapshot.json": (registry.KP_SOURCED_PINNED_SNAPSHOT_SHA256,
                                         "e4942ecc7a3617f04d389fc168d4b185433259b4"),
    f"{DATA}/kp_verified_snapshot.json": (registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256,
                                          "57c5ced0c7860868c6ff8abbe56eb22ea99ca76d"),
    f"{DATA}/attestations.json": (registry.ATTESTATIONS_SHA256, "3d8e52b334bd1c30caa84079ed20e8c51b033b77"),
    f"{DATA}/kp_attestations.json": (registry.KP_ATTESTATIONS_SHA256, "4cbde718d3a4fe11fc3824390aa3b920e563e318"),
    CLAIMS: (claims.CLAIM_PUBLICATION_SHA256, "bfff87a6ad764e45fe6b5b301cfa8f691e31e6a3"),
    VOCABULARY: (factors.FACTOR_VOCABULARY_SHA256, "6bb84ddceccb72ca98d50148fbc033ca65284194"),
}
MANIFESTS = [f"{DATA}/{name}" for name in (registry.MANIFEST_NAME, registry.SOURCED_MANIFEST_NAME,
                                          registry.VERIFIED_MANIFEST_NAME, registry.KP_FIXTURE_MANIFEST_NAME,
                                          registry.KP_SOURCED_MANIFEST_NAME, registry.KP_VERIFIED_MANIFEST_NAME)]
#: The six registry entry points and the claims loader, as (label, pin, manifest, attestations file, decision, count).
REGISTRY_LOADS = [
    ("pinned", registry.PINNED_SNAPSHOT_SHA256, registry.MANIFEST_NAME, None, None, 6),
    ("sourced", registry.SOURCED_PINNED_SNAPSHOT_SHA256, registry.SOURCED_MANIFEST_NAME, None, None, 12),
    ("verified", registry.VERIFIED_PINNED_SNAPSHOT_SHA256, registry.VERIFIED_MANIFEST_NAME,
     (registry.ATTESTATIONS_NAME, registry.ATTESTATIONS_SHA256), registry.ATTESTATION_DECISION, 24),
    ("kp_fixtures", registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256, registry.KP_FIXTURE_MANIFEST_NAME, None, None, 2),
    ("kp_sourced", registry.KP_SOURCED_PINNED_SNAPSHOT_SHA256, registry.KP_SOURCED_MANIFEST_NAME, None, None, 1),
    ("kp_verified", registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256, registry.KP_VERIFIED_MANIFEST_NAME,
     (registry.KP_ATTESTATIONS_NAME, registry.KP_ATTESTATIONS_SHA256), registry.KP_ATTESTATION_DECISION, 2),
]
CLAIM_COUNT = 5
#: The vocabulary's underlying factors (ADR-0142 W1).
VOCABULARY_COUNT = 10


def git(*args, cwd=None, data=None):
    return subprocess.run(["git", *args], cwd=cwd, input=data, capture_output=True, check=True).stdout


def committed(path):
    return git("cat-file", "blob", f"HEAD:{path}", cwd=ROOT)


def attributes(without_pins=False):
    text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    if without_pins:
        text = "".join(line for line in text.splitlines(keepends=True)
                       if not any(line.startswith(path + " ") for path in PINNED))
    return text


def scratch_repository(folder, attributes_text):
    folder.mkdir()
    git("init", "-q", cwd=folder)
    (folder / ".gitattributes").write_bytes(attributes_text.encode("utf-8"))
    tracked = git("ls-files", "--", DATA, cwd=ROOT).decode().split()
    assert set(MANIFESTS) <= set(tracked)
    for path in [*tracked, CLAIMS, VOCABULARY]:
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(committed(path))
    git("-c", "core.autocrlf=false", "add", "-A", cwd=folder)
    git("-c", "core.autocrlf=false", "-c", "user.name=ace-test", "-c", "user.email=ace-test@example.invalid",
        "commit", "-q", "-m", "publications", cwd=folder)
    return folder


def checkout(source, destination, policy):
    git("-c", f"core.autocrlf={policy}", "clone", "-q", "--no-hardlinks", str(source), str(destination))
    return destination


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_all(clone):
    """Every loader on the checkout's files, explicitly addressed; returns the record counts."""

    counts = {}
    for label, pin, manifest, attestation, decision, _count in REGISTRY_LOADS:
        attested = ()
        if attestation is not None:
            attested = registry.load_attestations(clone / DATA / attestation[0], attestation[1], decision)
        counts[label] = len(registry.load_registry(clone / DATA, pin, manifest, attested).rules())
    counts["claims"] = len(claims.load_claims(clone / CLAIMS, claims.CLAIM_PUBLICATION_SHA256))
    counts["factor_vocabulary"] = len(factors.load_vocabulary(clone / VOCABULARY,
                                                              factors.FACTOR_VOCABULARY_SHA256)["underlying"])
    return counts


EXPECTED_COUNTS = {**{label: count for label, *_rest, count in REGISTRY_LOADS}, "claims": CLAIM_COUNT,
                   "factor_vocabulary": VOCABULARY_COUNT}


def test_each_pinned_publication_is_marked_minus_text():
    for path in PINNED:
        assert git("check-attr", "text", "--", path, cwd=ROOT).decode().strip() == f"{path}: text: unset", path


def test_no_publication_blob_or_pin_changed():
    for path, (pin, blob) in PINNED.items():
        assert git("rev-parse", f"HEAD:{path}", cwd=ROOT).decode().strip() == blob, path
        assert hashlib.sha256(committed(path)).hexdigest() == pin, path


@pytest.mark.parametrize("policy", ["true", "false"])
def test_a_clean_checkout_keeps_every_pinned_byte_and_every_loader_loads(tmp_path, policy):
    clone = checkout(scratch_repository(tmp_path / "source", attributes()), tmp_path / "clone", policy)
    for path, (pin, _blob) in PINNED.items():
        assert digest(clone / path) == pin, (policy, path)
    assert load_all(clone) == EXPECTED_COUNTS


def test_without_the_attributes_the_filter_rewrites_the_bytes_and_every_loader_refuses(tmp_path):
    clone = checkout(scratch_repository(tmp_path / "source", attributes(without_pins=True)), tmp_path / "clone", "true")
    for path, (pin, _blob) in PINNED.items():
        assert digest(clone / path) != pin, path
    for label, pin, manifest, attestation, decision, _count in REGISTRY_LOADS:
        with pytest.raises(registry.RegistryError):
            if attestation is not None:
                registry.load_attestations(clone / DATA / attestation[0], attestation[1], decision)
            registry.load_registry(clone / DATA, pin, manifest)
    with pytest.raises(claims.ClaimError):
        claims.load_claims(clone / CLAIMS, claims.CLAIM_PUBLICATION_SHA256)
    with pytest.raises(factors.FactorError):
        factors.load_vocabulary(clone / VOCABULARY, factors.FACTOR_VOCABULARY_SHA256)


def test_one_changed_byte_and_a_wrong_pin_are_still_refused(tmp_path):
    clone = checkout(scratch_repository(tmp_path / "source", attributes()), tmp_path / "clone", "true")
    for path in (f"{DATA}/snapshot.json", f"{DATA}/attestations.json", CLAIMS, VOCABULARY):
        raw = bytearray((clone / path).read_bytes())
        raw[len(raw) // 2] ^= 0x01
        (clone / path).write_bytes(bytes(raw))
    with pytest.raises(registry.RegistryError):
        registry.load_registry(clone / DATA, registry.PINNED_SNAPSHOT_SHA256)
    with pytest.raises(registry.RegistryError):
        registry.load_attestations(clone / DATA / registry.ATTESTATIONS_NAME, registry.ATTESTATIONS_SHA256)
    with pytest.raises(claims.ClaimError):
        claims.load_claims(clone / CLAIMS, claims.CLAIM_PUBLICATION_SHA256)
    with pytest.raises(factors.FactorError):
        factors.load_vocabulary(clone / VOCABULARY, factors.FACTOR_VOCABULARY_SHA256)
    wrong = "0" * 64
    with pytest.raises(registry.RegistryError):
        registry.load_registry(clone / DATA, wrong, registry.SOURCED_MANIFEST_NAME)
    with pytest.raises(registry.RegistryError):
        registry.load_attestations(clone / DATA / registry.KP_ATTESTATIONS_NAME, wrong, registry.KP_ATTESTATION_DECISION)
    with pytest.raises(claims.ClaimError):
        claims.load_claims(clone / CLAIMS, wrong)
    with pytest.raises(factors.FactorError):
        factors.load_vocabulary(clone / VOCABULARY, wrong)
