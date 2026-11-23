"""Offline invented WSE-schema previews only. Not an acquisition or import command."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.ingestion.wse_import_readiness import CASES,preview_fixture


class SafeParser(argparse.ArgumentParser):
    def error(self,message):print(json.dumps(dict(error='invalid_readiness_arguments')));raise SystemExit(2)


def main(argv=None):
    parser=SafeParser(description=__doc__);parser.add_argument('--scenario',choices=CASES+('all',),default='all');args=parser.parse_args(argv)
    try:
        reports=[preview_fixture(name) for name in CASES] if args.scenario=='all' else [preview_fixture(args.scenario)]
        print(json.dumps(dict(input_kind='synthetic_fixture',reports=reports,operational_authorization=False),sort_keys=True,ensure_ascii=False));return 0
    except Exception:print(json.dumps(dict(error='synthetic_readiness_unavailable')));return 1


if __name__=='__main__':sys.exit(main())
