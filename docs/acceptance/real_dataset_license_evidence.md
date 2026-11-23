# Step 14 — public license evidence

Assessment date: **2026-11-21**, Asia/Yerevan. Public documentation was inspected;
no CSV, listing export, premium endpoint or dataset archive was fetched. No project
database was accessed. These findings do not register operational permission.

## Evidence register

| ID | Publisher documentation / evidence URL | Observed evidence | Boundary |
| --- | --- | --- | --- |
| A1 | [WSE November index](https://wse.am/en/indeks-arendy-erevana/2026-11) | Its citation section states CC BY 4.0 beside a CSV download link. The same table is the licensed aggregate material. | Does not license catalogue listings, scraping, personal data or source completeness. |
| A2 | `https://wse.am/indeks-arendy-erevana/2026-11.csv` | Exact href extracted from A1 HTML and resolved against its origin. | **Not fetched**: response, bytes, MIME, headers, columns and missing-cell serialization remain unverified. |
| B1 | [YerevanEstate about](https://www.yerevanestate.am/en/about) | Names Erik Budanov / DigiDog; published numbers carry CC BY 4.0. | Not a grant for underlying listings. |
| B2 | [Press](https://www.yerevanestate.am/en/press) | Explicitly permits publication, recomputation and charts; links rental CSV and JSON. | Page has mixed sale/rental month labels; preserve dataset-specific dates. |
| B3 | [API guide](https://www.yerevanestate.am/en/ai) | Public GET API, no key, up to 60 requests/minute. Individual listings require Premium. | No unlimited bulk collection or training rights to premium listings established. |
| B4 | [Public endpoint catalogue](https://www.yerevanestate.am/llms.txt) | Documents market, district, street, area, estimate, yields, history and deals endpoints; identifies press rental CSV. | Documentation only; API responses not retrieved. |
| B5 | [Rental report](https://www.yerevanestate.am/en/analytics/yerevan-rent) | November 2026 rental medians, room segments, suppression below 15 observations, unrenovated apartments excluded. | Visible table has 10 districts; coverage gaps must remain missing. |
| C1 | [Reference repository](https://github.com/oziksman/yerevan-rent-2026) | Links the original Kaggle candidate below; describes around 40,700 historical Armenia rental ads from 2022. | Repository claims are not underlying rights evidence. |
| C2 | [Real Estate Dataset Armenia](https://www.kaggle.com/datasets/molchoun/real-estate-data-armenia) | Exact original dataset URL found in C1's HTML; publisher account handle `molchoun`. | Page returned no readable content. License, publisher legal identity/authority, fields, rental periods and download conditions **UNVERIFIED**. No download. |
| L1 | [CC BY 4.0 deed](https://creativecommons.org/licenses/by/4.0/) and [legal code](https://creativecommons.org/licenses/by/4.0/legalcode.en) | Licensed material may be reproduced, shared and adapted, including commercially, subject to terms. | Only rights the licensor can grant; no warranty of accuracy/title/privacy clearance. |

WSE methodology describes active asking-rent apartments on November 1, daily rentals
excluded, duplicate properties removed, minimum cell size five, frozen issues,
and a stated 360.14 AMD/USD rate. The rate's CBA provenance is **not established**.
Rent coverage is 11 districts (Nubarashen absent), not all 12. The issue names
November and its observation date; a separate publication timestamp is not supplied.
Do not replace the observation date with an invented acquisition/publication date.

### Exact targets, not executed downloads

- WSE aggregate CSV: `https://wse.am/indeks-arendy-erevana/2026-11.csv`.
- YerevanEstate aggregate rental CSV: `https://www.yerevanestate.am/api/press/rent.csv`.
- YerevanEstate documentation endpoints: `/api/public/market`,
  `/api/public/district?district=Arabkir`, `/api/public/street?name=Komitas`,
  `/api/public/area?lat=40.1866&lng=44.515&radiusM=500`, `/api/public/estimate`,
  `/api/public/yields`, `/api/public/history`, `/api/public/deals`.
  These are documentation references, not approved acquisition instructions.
  Sale defaults must never become rental data. Premium MCP was not accessed.

## Rights interpretation and attribution

For the specifically published A/B aggregates, CC BY supports download/copy/storage,
analysis/transformation, attributed display and redistribution. This is a scoped
**VERIFIED PERMITTED public-license finding**, conditional on compliance, separate
from the project's currently denied operational execution. It does not warrant
that publishers own every upstream right or that their statistics are representative.
Individual-apartment training, model serving, recurring bulk access and premium data
remain unapproved. Aggregate adaptation rights cannot create listing observations.

Retain creator, title where supplied, source link, license link, notices/disclaimers,
and indicate changes; avoid endorsement and new downstream restrictions. Suggested
credits: WSE.AM November 2026 rental index, linked to A1; YerevanEstate, linked to the
particular rental report and its actual period. Append CC BY 4.0 and any transformations.
CC BY is not revocable at will while its conditions are met; project safety suspension,
permission expiry and correction handling remain distinct from license termination.

## Unavailable verification

Kaggle content was unreadable; metadata endpoint access was unavailable. The
YerevanEstate methodology page was unavailable through the research tool; its rental
report and API guide were accessible. Initial direct HTML access was sandbox-blocked;
the explicitly scoped approved retry read only WSE's index and the GitHub page to
extract link targets. No datasets were fetched. No contact was made, account created,
terms accepted, key obtained or source scraper executed. Additional discovery was
not required because A/B offer suitable aggregate candidates; listing-level selection
remains blocked rather than substituting unrelated sale/non-Armenian data.
