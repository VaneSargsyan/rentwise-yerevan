# Five-minute professor demonstration

Run the [production-mode startup commands](production_integration.md) from the
repository root. Seed the review and inventory journals and run the positive
weekly fixture before starting the server. Open http://127.0.0.1:8080/.

| Time | Action | What to explain |
| --- | --- | --- |
| 0:00–0:40 | Start on Overview in Armenian. Switch to English or Russian if needed. | The React app calls real FastAPI endpoints over loopback. Rental examples are synthetic; the task and controls are fully interactive. |
| 0:40–1:35 | Open **Estimator**. Choose Avan, 65 m², two rooms, floor 0 of 9. Submit, then calculate the interval. | Show the monthly estimate. The bounds and coverage describe a separate synthetic interval model. Open provenance to show model and fixture details. |
| 1:35–2:15 | Open **Price indexes**. Choose Kentron and switch among the index, median and standard deviation charts. | Pandas computes the statistics from an exact synthetic snapshot. The index uses a citywide base of 100 and the standard deviation uses the sample formula. |
| 2:15–3:10 | Open **Risk review**, compare high and low anomalies, then open the review queue. Filter Pending, select a case, choose Under review and save a short synthetic note. Open Review history. | The alert guides review. The note and decision are persisted in the local synthetic journal. |
| 3:10–4:15 | Open **Location** and follow an apartment-to-landmark link. Open **Map** and submit 40.18, 44.51. Follow the coordinate valuation link and submit the Interior preset. | RDF supplies the example relationships. Leaflet shows static reference context and explicit amenity availability. Synthetic coordinate valuation uses its own fixture coordinates. 3D requires verified footprints and heights. |
| 4:15–5:00 | Open **Workflow**, load the completed attempt and open its receipt. Switch to Inventory, open a record and show its history. | Explain weekly idempotency, repeated complete absence, soft archival and recovery. The supplied cron example is a fixture-only configuration. Close with the remaining live-data blockers. |

## Optional cleanup rehearsal

Use the same temporary synthetic journal paths from the startup guide. After
the positive week-45 run, execute the complete-absence fixture for three
successive periods before starting the app or from a second terminal with the
same exports. Each run uses the explicitly injected synthetic clock.

```sh
for week in 46 47 48; do
  backend/venv/bin/python -B scripts/manage_synthetic_workflow.py run \\
    --journal "$RENTWISE_SYNTHETIC_WORKFLOW_DB" --inventory-db "$RENTWISE_SYNTHETIC_INVENTORY_DB" \\
    --period "2026-W$week" --fixture complete-absence --attempt-id "synthetic-attempt-demo-$week" \\
    --at 2026-12-10T12:00:00Z
done
```

Filter Archived in Inventory and inspect an event history. The offline suite
also exercises restoration and partial coverage protection.

## Full-assignment gaps

Live rental ingestion and recurring collection require sufficient source
authorization and a successful bounded pilot. Real-market validation needs
eligible comparable listings and verified location provenance. Predatory-pricing
and fraud findings require evidence beyond synthetic statistical or data-quality
signals. See the [ten-requirement matrix](requirements_traceability.md).
