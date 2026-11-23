"""Fresh permission-gated SELECT queries; no RDF input, exports or database writes."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.knowledge.authorized_queries import query_authorized_ontology, QUERIES


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=sorted(QUERIES))
    parser.add_argument('--db',required=True,type=Path)
    parser.add_argument('--run-id',required=True)
    parser.add_argument('--authorization-id',required=True)
    parser.add_argument('--purpose',required=True,choices=('statistical_analysis','ml_training','educational_presentation'))
    parser.add_argument('--evaluated-at',required=True)
    parser.add_argument('--noncommercial',action='store_true')
    parser.add_argument('--exclude-personal-data',action='store_true')
    parser.add_argument('--attribution',action='store_true')
    parser.add_argument('--observation-id')
    parser.add_argument('--listing-id')
    parser.add_argument('--district')
    parser.add_argument('--reference-id')
    parser.add_argument('--relationship',choices=('nearest','nearby'))
    args=parser.parse_args(argv)
    filters={k:v for k,v in dict(observation_id=args.observation_id,listing_id=args.listing_id,district=args.district,
        reference_id=args.reference_id,relationship=args.relationship).items() if v is not None}
    try:
        report=query_authorized_ontology(args.db,ingestion_run_id=args.run_id,authorization_id=args.authorization_id,
            purpose=args.purpose,evaluated_at=args.evaluated_at,operation=args.operation,filters=filters,
            noncommercial=args.noncommercial,excludes_personal_data=args.exclude_personal_data,attribution=args.attribution)
        print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
        return 0 if report['eligibility']=='ready' else 2
    except (ValueError,TypeError,KeyError,OSError,OverflowError,sqlite3.DatabaseError):
        print('Authorized query refused: check fixed operation, filters, explicit eligibility context and audited references. No writes attempted.',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
