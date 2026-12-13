# Backend planning archives B2 to B7 (historical, non-runtime)

**Status:** historical record, preserved under `ADR-0157` s7 on the owner's authorization (PR #85 comment `7671444559`). These
files decide nothing and run nothing. Each package keeps the status written inside it: proposed, unexecuted, or for CEO review.
The owner's decisions on B6 and B7 are `ADR-0157` s1 and s2, not these files. Backend planning is closed. No backend
implementation is authorized.

## What is here

| Package | Archive | Reviewed baseline | SHA-256 |
|---|---|---|---|
| B2 | `ACE-backend-contract-fbdf6c4.zip` | `fbdf6c4` | `fc6b5ae73043ee3202ca716b121af95718fdcfde83ab2d1e02c55ea8ff5b69a5` |
| B3 | `ACE-B3-web-reference-fbdf6c4.zip` | `fbdf6c4` | `156a6030a427bb168a49fd17c2d2aee0f7719eb10cc776d6a5e69029e78f25a5` |
| B4 | `ACE-B4-security-fbdf6c4.zip` | `fbdf6c4` | `7d50549397986f26f82877fc087c987374c448e6d2c9c08af6671b82018002d1` |
| B4 correction and B5 | `ACE-B4-delta-B5-fbdf6c4.zip` | `fbdf6c4` | `73b7a9a64a4eb6eaacb37fc0b5aae7765c9c61253a0a5e1de751645e1fd397b5` |
| B6 | `ACE-B6-owner-review-db7aa38.zip` | `db7aa38` | `ff620a46f70fac9c5c18b3d07d3834e0641cc01924df83383da797db621e2035` |
| B7 | `ACE-B7-readiness-db7aa38.zip` | `db7aa38` | `666a5b194140124065085319ef5f7e6d2cd939ce224a15bf47f932fb32f4ed53` |

**The archives are the original bytes.** Nothing was extracted, re-packed, redacted or reconstructed. `INVENTORY.json` lists each
archive's size and SHA-256, and the size and SHA-256 of each of its 56 members.

**Pins.** The B6 and B7 manifests (`sources.json` inside each) pin every hash above. B6 and B7 are also pinned by the owner's
comments. The B3 archive embeds the B2 archive byte for byte.

**Verification.** `engine/tests/test_backend_planning_archive.py` checks:
- every digest, derived again from the committed bytes;
- each archive's own `SHA256SUMS`;
- those pins;
- that one changed byte is rejected;
- that no runtime code reads this folder.

**Disclosed content.** The members carry the public repository's URLs. They also carry two private ChatGPT conversation URLs,
which open only with the owner's login. They are not credentials. The owner chose to commit the bytes exactly. No credentials,
keys, e-mail addresses or machine paths were found. The fixtures are synthetic.

## What is not here

B0, the B1 inventory review, the web-first alignment and the CEO's reviews were never archives. They are review messages in the
owner's ChatGPT project conversation, identified by chat, turn and message in the B6 manifest (`review_sources`) and the B7
manifest (`upstream_reviews`, `ceo_B7_packet`). No standalone digest exists for them, and they are not reconstructed here. That
conversation is where they are kept.
