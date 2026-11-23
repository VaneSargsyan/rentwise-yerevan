"""Reproducible synthetic test runner; protected ingestion checks use a temporary stand-in."""
import argparse,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--suite',choices=('all','acceptance','concurrency'),default='all')
    args=parser.parse_args(argv)
    from backend.app.db.database import initialize_database
    import backend.tests.test_wse_ingestion as ingestion_tests
    import backend.app.db.ingestion_repository as repository
    if args.suite=='all':names=['backend.tests.'+p.stem for p in sorted((ROOT/'backend/tests').glob('test_*.py'))]
    elif args.suite=='acceptance':names=['backend.tests.test_synthetic_acceptance']
    else:
        names=['backend.tests.test_weekly_runner.WeeklyRunnerTests.'+name for _ in range(20) for name in (
            'test_different_concurrent_operations_serialize_or_refuse_safely','test_concurrent_same_operation_has_one_mutation')]
    with tempfile.TemporaryDirectory(prefix='rentwise-offline-regression-') as directory:
        standin=Path(directory)/'synthetic-protected.sqlite';initialize_database(standin)
        with patch.object(ingestion_tests,'DB_PATH',standin),patch.object(repository,'DB_PATH',standin):
            suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in names)
            print(json.dumps(dict(suite=args.suite,test_count=suite.countTestCases(),protected_database='temporary_synthetic_stand_in',skips_requested=0)),flush=True)
            result=unittest.TextTestRunner(verbosity=2).run(suite)
            print(json.dumps(dict(suite=args.suite,run=result.testsRun,failures=len(result.failures),errors=len(result.errors),skipped=len(result.skipped))),flush=True)
            return 0 if result.wasSuccessful() else 1


if __name__=='__main__':sys.exit(main())
