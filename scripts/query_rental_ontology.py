"""Read-only SPARQL demo over verified local ontology; no database or real rentals."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.knowledge.rental_queries import OntologyQueries, QUERIES


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=tuple(sorted(QUERIES)) + ('demo',))
    parser.add_argument('--district')
    parser.add_argument('--apartment')
    parser.add_argument('--reference-id')
    parser.add_argument('--relationship', choices=('nearest', 'nearby'))
    args = parser.parse_args(argv)
    try:
        parameters = {key: value for key, value in dict(district=args.district, apartment=args.apartment,
            reference_id=args.reference_id, relationship=args.relationship).items() if value is not None}
        if args.operation == 'demo' and parameters:
            raise ValueError('Demo accepts no filters')
        queries = OntologyQueries.from_artifact()
        report = queries.demo() if args.operation == 'demo' else queries.run(args.operation, **parameters)
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
        return 0
    except (ValueError, TypeError, KeyError, OSError, SyntaxError):
        print('Ontology query refused: check fixed operation, permitted filters and audited local artifact. No writes or database access attempted.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
