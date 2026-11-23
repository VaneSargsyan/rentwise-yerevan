"""Run from the repository root; dry-run never opens a database."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.governance.operational_authorization import require_operational_acquisition, AcquisitionArgumentParser
from backend.app.ingestion.exchange_rates import fetch_rate, read_rate_fixture
from backend.app.ingestion.wse_client import SourceError, fetch_properties, read_fixture
from backend.app.ingestion.wse_pipeline import observation_time, process_properties


def main(argv=None):
    parser = AcquisitionArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--observed-at", help="Evidenced capture timestamp with timezone; never inferred from mtime")
    parser.add_argument("--rate-fixture", type=Path, help="CBA SOAP XML evidence")
    parser.add_argument("--commit", action="store_true", help="Explicit staging-only write")
    parser.add_argument("--db", type=Path, help="Initialized staging database; production is blocked")
    args = parser.parse_args(argv)
    if args.commit and args.db is None:
        parser.error("--commit requires an explicit --db staging path")
    if args.fixture is None and args.observed_at:
        parser.error("--observed-at is only valid for fixture replay")
    try:
        if args.fixture:
            rows = read_fixture(args.fixture)
            observed = observation_time(args.observed_at) if args.observed_at else None
        else:
            require_operational_acquisition('wse', 'wse-public-properties', 'yerevan-active-rentals')
            rows = fetch_properties()
            observed = datetime.now(timezone.utc).isoformat()
        rate = None
        warnings = []
        if observed and any(row.get("currency") == "USD" and row.get("city") == "Ереван"
                            and row.get("transaction_type") == "rent"
                            and row.get("property_type") == "apartment" and row.get("status") == "active" for row in rows):
            as_of = datetime.fromisoformat(observed).date()
            try:
                if args.rate_fixture:
                    rate = read_rate_fixture(args.rate_fixture, as_of)
                elif not args.fixture:
                    rate = fetch_rate(as_of)
            except SourceError as error:
                warnings.append(str(error))
        result = process_properties(rows, rate, observed, "fixture" if args.fixture else "live")
        report = {"mode": "commit" if args.commit else "dry-run", "observed_at": observed,
                  "origin": result.origin, "fingerprint": result.fingerprint,
                  "summary": result.summary, "warnings": warnings,
                  "source_url_policy": "null: listing URL format unverified",
                  "completeness_verified": False}
        if args.commit:
            from backend.app.db.ingestion_repository import commit_ingestion
            report["run_id"] = commit_ingestion(result, args.db)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    except (SourceError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
