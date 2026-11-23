# Submission architecture

The supported loopback entry point is `app.submission:create_submission_app`.
It serves the built React/Vite frontend and both FastAPI surfaces on one origin.
Development uses Vite proxies to the same research and reference-map services.

| Layer | Responsibility |
| --- | --- |
| React and Vite | HY/EN/RU overview and six hash-addressable tools. Visited views retain their state during navigation. |
| FastAPI | Typed synthetic endpoints under `/api/research/synthetic` and reference-map endpoints under `/api/location` and `/api/amenities`. |
| Pandas and scikit-learn | District aggregation, sample dispersion, group-aware model evaluation and synthetic interval calibration. The model, interval and coordinate endpoints return separate results. |
| RDFLib, RDF/OWL and SPARQL | Versioned ontology schema and graph-backed explorer. Relationship direction and available distances come from RDF assertions. |
| SQLite and offline CLI | Separate synthetic review, inventory and workflow journals. The browser can persist review decisions. Inventory and workflow use explicit fixture commands and show audit history in the UI. |
| WSE pipeline | Separate parser, staging and governed analytics adapter. Live source processing requires existing source authorization. |

## Data shown in the demo

- Synthetic listing examples, prices, intervals, ontology coordinates and journal
  events use invented fixtures. A genuine backend calculation on fixture data
  establishes that the pipeline works. Real-market validity remains unevaluated.
- The Leaflet view displays a reference basemap and static metro context.
  Point selection runs the reference and amenity APIs. Verified amenity coverage
  is currently unavailable. The coordinate valuation link opens the separate
  synthetic assessment and keeps the real-map point in the reference lookup.
- The overview distinguishes listing-derived statistics from publisher
  aggregates. Both real-data views are unavailable in the submission.

## 3D decision

MapLibre GL JS is an open-source WebGL candidate. Its fill-extrusion layer takes
polygon footprints and source-provided heights in meters. The official building
example demonstrates the rendering approach using a vector tile source.
[MapLibre introduction](https://maplibre.org/maplibre-gl-js/docs/) ·
[Fill extrusion specification](https://maplibre.org/maplibre-style-spec/layers/#fill-extrusion) ·
[Building example](https://maplibre.org/maplibre-gl-js/docs/examples/display-buildings-in-3d/)

The checkout supplies no verified Yerevan footprint and height source or approved
3D tile resources. The UI therefore marks 3D unavailable and leaves Leaflet 2D
active. A future implementation needs verified polygon/height lineage and
coverage, attribution and service terms, and WebGL/device fallback testing.

See the [compliance matrix](requirements_traceability.md) and
[local startup commands](production_integration.md).
