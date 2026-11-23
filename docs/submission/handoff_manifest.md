# Source-only handoff manifest

Build with `python3 scripts/build_submission_handoff.py --output /tmp/rentwise-step19-handoff`. The explicit selected-file list and per-file SHA-256 values are inside HANDOFF_FILES.json; the outer archive checksum is in archive_receipt.json beside the archive. No archive is a production deployment or an authorization grant.

Allowlisted: Python application/test/scripts source, strict dependency manifests, React/Vite source/config/entry points, synthetic JSON test fixtures, submission Markdown, frontend SVG/PNG presentation assets, and exactly three owner-approved reference assets: data/reference/yerevan_geography_v1.json, data/reference/yerevan_geography_v1.audit.json, data/ontology/yerevan_rentals_v0_1_0.ttl. The 34 real reference coordinates are still unverified; their inclusion is for documented structural tests, not approved valuation.

Excluded by construction: all other data trees (never traversed), real rental CSVs, local approval JSON drafts, personal correspondence, .env files, credentials, SQLite files/WAL/SHM, serialized model artifacts, virtual environments, node_modules, build outputs, caches/logs, Git metadata and historical evidence folders. frontend/src/data overrides are not included; the legacy map's optional import.glob supports their absence.

The builder reads only selected source paths and the three approved reference files; it never reads or hashes data/incoming. Symlink source files are rejected. A high-confidence private-key/AWS/GitHub-token pattern scan supplements filename controls. This is not a guarantee against all possible embedded secrets: owner source review remains necessary. Archive members are regular files under one directory; membership/content hashes are checked after construction.

A new archive must be rebuilt after source/document changes. Preserve an immutable receipt for the reviewed artifact. No upload, release publication, commit or submission is performed automatically.
