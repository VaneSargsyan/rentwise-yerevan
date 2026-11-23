"""Import-safe blocked external acquisition; no network or output writes."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.governance.operational_authorization import require_operational_acquisition, AcquisitionDenied, AcquisitionArgumentParser

OUTPUT = Path("data/processed/yerevan_universities.json")

query = """
[out:json][timeout:60];
area["name:en"="Yerevan"]["boundary"="administrative"]->.city;
(
  nwr["amenity"="university"](area.city);
);
out center;
"""

def main(argv=None):
    parser = AcquisitionArgumentParser(description='University acquisition: operational authority unavailable.')
    parser.parse_args(argv)
    try:
        require_operational_acquisition('overpass', 'overpass-universities', 'yerevan-universities')
    except AcquisitionDenied as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
