# RentWise Yerevan

RentWise Yerevan is the synthetic research submission for Assignment 18. The main
site combines a HY/EN/RU interface, rental estimates and intervals, district
statistics, risk indicators, ontology exploration, review queues, inventory, workflow
history, and Leaflet location analysis. Rental observations and estimates are
synthetic. Metro and city-center distances are unverified reference context.

**Supported submission entry point** — build the Vite frontend, run
`app.submission:create_submission_app`, and open `http://127.0.0.1:8080/`.
The [startup guide](docs/submission/production_integration.md) gives exact commands
for dependencies, synthetic journals, production-mode serving, and local development
on ports 5173, 8001, and 8002. The [submission guide](docs/submission/README.md) covers
evidence and assignment scope.

The local WSE CSV remains outside the submission pipeline. Real listing acquisition,
training on real listings, live scheduling, and published-index serving remain
disabled. The historic `app.main` entry point and legacy commands are retired.
See the [authorization and legacy boundaries](docs/submission/production_integration.md#authorization-and-legacy-boundaries).

## Verification

From the repository root with the dependencies installed:

```sh
backend/venv/bin/python -B scripts/run_offline_tests.py --suite all
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
```

## Author

**Vane Sargsyan**

- GitHub: https://github.com/VaneSargsyan
- Portfolio: https://vane-portfolio.vercel.app/
