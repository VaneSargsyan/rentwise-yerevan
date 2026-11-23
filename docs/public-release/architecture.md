# Public release architecture

The current submission is a numeric-loopback FastAPI app with a built React/Vite
platform preview at `/` and an academic workspace at `/research-demo/`.
The Lab reuses the synthetic research APIs, SQLite demonstration journals,
Pandas/scikit-learn, and RDFLib. Its evidence endpoints parse fixed invented HTML,
read the estimator's in-memory evaluation, and report the latest actual journal
success alongside the cron example. They provide no execution or scheduling API.

A future public deployment needs an explicit allowlist of public read-only routes
and static assets. It must exclude Lab mutations, private pilot configuration and
all paths to its files. Keep any administrative environment authenticated and
separate. Loopback, same-origin and private filesystem controls are essential to
the current demo. They do not authenticate shared users.

The experimental combined-CSV marketplace router was removed from the unified
app. It was capable of reading an unverified local CSV, fitting a model and
generating listing references and confidence-like bands. It remains outside the
supported serving graph. No combined CSV was inspected.

Public-facing published comparisons should use an independently approved
aggregate contract with source date, exact matching dimensions, amounts, and
attribution. Model-based valuation has its own contract and remains synthetic
until real training and validation are authorized. See the
[requirements matrix](requirements-matrix.md).
