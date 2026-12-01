import json

from backend.app.ingestion.wse_weekly_runner import (
    run_weekly
)


def main():

    try:

        result = run_weekly()

        print(json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        ))

        return 0

    except PermissionError:

        print("Weekly collection is not authorized")

        return 1

    except Exception:

        print("Weekly workflow failed or unavailable")

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
