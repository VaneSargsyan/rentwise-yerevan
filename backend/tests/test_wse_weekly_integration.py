import unittest

from contextlib import nullcontext
from unittest.mock import patch

from backend.app.ingestion import wse_weekly_runner as runner


class WeeklyIntegrationTest(unittest.TestCase):

    def test_successful_workflow(self):

        attempt_id = "wse-weekly-test"

        batch = {
            "listings": [{}] * 25,
            "quarantine": [],
            "coverage": "bounded_partial_sample"
        }

        analytics = {
            "analytics_status": "completed",
            "model_version": "test-model",
            "model_saved": True,
            "review_queue_updated": True
        }

        activation = {
            "activated": True,
            "reason": "new_weekly_model",
            "version": "test-model"
        }

        with patch.multiple(
            runner,
            workflow_lock=lambda: nullcontext(),
            start_attempt=lambda: attempt_id,
            collect_weekly=lambda _: batch,
            store_weekly=lambda *_: {"imported": 25},
            update_inventory=lambda _: {"created": 25},
            cleanup_inventory=lambda _: {"archived": 0},
            run_weekly_analytics=lambda _: analytics
        ), patch(
            "backend.app.datasets.wse_staging._read_run",
            return_value=([], [], "a" * 64)
        ), patch(
            "backend.app.datasets.wse_active_dataset.activate_latest_successful_model",
            return_value=activation
        ), patch(
            "backend.app.db.wse_workflow.record_activation"
        ) as journal, patch.object(
            runner, "finish_attempt"
        ) as finish:

            result = runner.run_weekly()

            self.assertEqual(
                result["analytics_status"], "completed"
            )

            self.assertTrue(result["model_activated"])

            self.assertEqual(result["imported"], 25)

            self.assertEqual(
                finish.call_args.args[1],
                "succeeded"
            )

            journal.assert_called_once()

    def test_failed_collection(self):

        with patch(
            "backend.app.ingestion.wse_weekly_runner.workflow_lock",
            return_value=nullcontext()
        ), patch.object(
            runner, "start_attempt",
            return_value="wse-weekly-test"
        ), patch.object(
            runner, "collect_weekly",
            side_effect=RuntimeError("Test failure")
        ), patch.object(
            runner, "finish_attempt"
        ) as finish, patch.object(
            runner, "store_weekly"
        ) as storage:

            with self.assertRaises(RuntimeError):
                runner.run_weekly()

            self.assertEqual(
                finish.call_args.args[1],
                "failed"
            )

            storage.assert_not_called()


if __name__ == "__main__":
    unittest.main()
