"""The preserved B2 to B7 backend planning archives (ADR-0157 s7): byte-exact, hash-verified, non-runtime.

docs/history/backend_planning/ holds the six original archives and INVENTORY.json. These tests re-derive every archive and member
digest from the committed bytes, check each archive's own SHA256SUMS, cross-check the pins the B6 and B7 manifests and the owner's
comments recorded, and show the checker rejects one changed byte. Nothing outside the tests reads the folder.
"""

import hashlib
import io
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / "docs" / "history" / "backend_planning"
INVENTORY = json.loads((ARCHIVE / "INVENTORY.json").read_text(encoding="utf-8"))
OWNER_PINS = {  # PR #84 comments 7609547721 (B6) and 7649376763 (B7)
    "ACE-B6-owner-review-db7aa38.zip": "ff620a46f70fac9c5c18b3d07d3834e0641cc01924df83383da797db621e2035",
    "ACE-B7-readiness-db7aa38.zip": "666a5b194140124065085319ef5f7e6d2cd939ce224a15bf47f932fb32f4ed53",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def mismatches(entry: dict, data: bytes) -> list:
    """Every difference between an inventory entry and an archive's bytes (empty when they agree)."""

    found = [] if sha(data) == entry["sha256"] and len(data) == entry["bytes"] else [f"{entry['file']}: archive digest"]
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            held = {i.filename: sha(z.read(i)) for i in z.infolist() if not i.is_dir()}
    except zipfile.BadZipFile:
        return found + [f"{entry['file']}: not a readable archive"]
    expected = {m["name"]: m["sha256"] for m in entry["members"]}
    return found + [f"{entry['file']}: {name}" for name in sorted(set(held) | set(expected)) if held.get(name) != expected.get(name)]


def members(name: str) -> dict:
    with zipfile.ZipFile(ARCHIVE / name) as z:
        return {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}


def test_the_folder_holds_exactly_the_inventoried_archives():
    files = {p.name for p in ARCHIVE.iterdir() if p.is_file()}
    assert files == {a["file"] for a in INVENTORY["archives"]} | {"INVENTORY.json", "README.md"}
    assert [a["package"] for a in INVENTORY["archives"]] == ["B2", "B3", "B4", "B4 correction and B5", "B6", "B7"]


def test_every_archive_and_member_matches_the_inventory():
    for entry in INVENTORY["archives"]:
        assert mismatches(entry, (ARCHIVE / entry["file"]).read_bytes()) == [], entry["file"]


def test_each_archive_verifies_against_its_own_sha256sums():
    for entry in INVENTORY["archives"]:
        held = members(entry["file"])
        sums_name = next(name for name in held if name.endswith("/SHA256SUMS"))
        folder = sums_name.rsplit("/", 1)[0]
        listed = {}
        for line in held[sums_name].decode("utf-8").splitlines():
            digest, name = line.split(maxsplit=1)
            listed[f"{folder}/{name.lstrip('*').strip()}"] = digest
        assert listed and set(listed) == set(held) - {sums_name}, entry["file"]
        assert all(sha(held[name]) == digest for name, digest in listed.items()), entry["file"]


def test_the_pins_recorded_by_the_manifests_and_the_owner_hold():
    by_file = {a["file"]: a["sha256"] for a in INVENTORY["archives"]}
    for name, digest in OWNER_PINS.items():
        assert by_file[name] == digest
    b6 = json.loads(members("ACE-B6-owner-review-db7aa38.zip")["ACE-B6-owner-review/sources.json"])
    b7 = json.loads(members("ACE-B7-readiness-db7aa38.zip")["ACE-B7-readiness-db7aa38/sources.json"])
    pinned = [(a["file"], a["sha256"]) for a in b6["artifacts"]] + [(a["file"], a["sha256"]) for a in b7["archives"]]
    assert len(pinned) == 9 and all(by_file[name] == digest for name, digest in pinned)
    embedded = members("ACE-B3-web-reference-fbdf6c4.zip")["ACE-B3-web-reference-fbdf6c4/ACE-backend-contract-fbdf6c4.zip"]
    assert embedded == (ARCHIVE / "ACE-backend-contract-fbdf6c4.zip").read_bytes()


def test_the_checker_rejects_one_changed_byte():
    entry = INVENTORY["archives"][4]
    data = bytearray((ARCHIVE / entry["file"]).read_bytes())
    data[len(data) // 2] ^= 0x01
    assert mismatches(entry, bytes(data))
    renamed = dict(entry, members=[dict(m, name=m["name"] + ".x") if k == 0 else m for k, m in enumerate(entry["members"])])
    assert mismatches(renamed, (ARCHIVE / entry["file"]).read_bytes())


def test_nothing_outside_the_tests_reads_the_archive():
    readers = [p.relative_to(ROOT).as_posix() for folder in ("engine", "scripts", "app") if (ROOT / folder).is_dir()
               for p in (ROOT / folder).rglob("*.py") if "tests" not in p.parts and
               "history/backend_planning" in p.read_text(encoding="utf-8", errors="replace")]
    assert readers == []
