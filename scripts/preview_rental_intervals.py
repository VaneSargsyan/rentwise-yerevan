"""Offline synthetic interval calibration/holdout report. No files, DBs or network."""
import argparse,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.analytics.rental_intervals import train_interval_experiment


class SafeParser(argparse.ArgumentParser):
    def error(self,message):
        print(json.dumps(dict(error='invalid_calibration_arguments')))
        raise SystemExit(2)


def main(argv=None):
    SafeParser(description=__doc__).parse_args(argv)
    try:
        _,report=train_interval_experiment();print(json.dumps(report,sort_keys=True,ensure_ascii=False,allow_nan=False));return 0
    except Exception:print(json.dumps(dict(error='synthetic_calibration_unavailable')));return 1


if __name__=='__main__':sys.exit(main())
