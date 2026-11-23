"""Read-only verification of the versioned RDF/OWL Turtle artifact; no database."""
import argparse
import json
from pathlib import Path
import sys

from rdflib.exceptions import ParserError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.knowledge.rental_ontology import ARTIFACT_PATH, verify_artifact


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact',type=Path,default=ARTIFACT_PATH)
    args=parser.parse_args(argv)
    try:
        report=verify_artifact(args.artifact)
        print(json.dumps(report,indent=2,sort_keys=True))
        return 0 if report['artifact_matches'] else 2
    except (OSError,ValueError,KeyError,TypeError,SyntaxError,ParserError):
        print('Ontology verification refused: check the local artifact and audited reference files. No database access or writes attempted.',file=sys.stderr)
        return 1


if __name__=='__main__':
    sys.exit(main())
