# Step 14 — real dataset source comparison

Date: 2026-11-21. Evidence URLs, scope and failed verification attempts are recorded
in [the license register](real_dataset_license_evidence.md). No datasets imported.

| Candidate | Publisher / type / place / time | License and classification | Rights by purpose | Quality / compatibility / blockers |
| --- | --- | --- | --- | --- |
| [A: WSE published index](https://wse.am/en/indeks-arendy-erevana/2026-11) | WSE.AM; aggregate asking rents and separate sale metrics; Yerevan; November issue, snapshot November 1, 2026 | CC BY 4.0, evidence A1/A2/L1; **VERIFIED PERMITTED for published aggregates only** | Copy/collection of published file, storage, analysis, display, redistribution permitted with attribution; apartment ML/inference and weekly catalogue collection **PERMISSION REQUIRED** | Rental table: 11 districts; suppressed cells; source-conditioned asking prices. CSV schema/bytes not inspected. Compatible with separate benchmark contract, never individual ML examples. Operational provider DENY. |
| [B: YerevanEstate](https://www.yerevanestate.am/en/about) | Erik Budanov / DigiDog; public aggregates plus separately restricted individual listings; Yerevan; collection claimed since Dec 2024; rental report Nov 2026 | CC BY 4.0 for published numbers, B1–B5/L1; **VERIFIED PERMITTED for published aggregates**; premium listing use **PERMISSION REQUIRED** | Public aggregate access documented at ≤60 requests/minute, storage/recomputation/display/redistribution under license. Listing-level training/serving and unrestricted bulk extraction not established | Rental report has 10 visible districts; suppression and condition selection differ from WSE. API fields/actual response periods not validated. Documentation supports recurring aggregate candidate, not operational activation or complete weekly inventories. |
| [C: historical Armenia dataset](https://www.kaggle.com/datasets/molchoun/real-estate-data-armenia) | `molchoun` account; original publisher identity/authority unverified; repository describes listing-level Armenia, 2022 | License/evidence absent from readable page: **UNVERIFIED** | Collection/download, storage, analysis, educational use, transformations, training, inference/display and redistribution all **UNVERIFIED**; do not read/copy/import | About 40,700 rental rows is a repository claim. Original fields, units, dates, duplicate identities and long-term status unknown. Four-year age makes it unsuitable for current-market validation without a separately justified historical study. |

Attribution: retain source/license links, supplied notices and change statements.
No approval of underlying scraping is inferred from either aggregate license. No
source listing ID proves a unique physical property. Public API documentation is
not an authorization record in RentWise governance.

## Purpose-specific selection

| Purpose | Selected candidate | Readiness |
| --- | --- | --- |
| A. Real district benchmarks | **A: WSE frozen published rental index**; B as separately labeled comparison | Best bounded snapshot candidate. Publication date evidence, actual CSV schema, checksum, approved aggregate access and attribution receipt still required. Missing districts remain missing. |
| B. Listing-level ML training | **None — BLOCKED** | Neither public aggregate source supplies licensed individual apartments; C rights not verified. No aggregate pseudo-apartments and no synthetic relabeling. |
| C. Weekly recurring acquisition | **B for public aggregate refresh candidate only** | Documented weekly publication/API makes it the preferred research candidate; automated schedule/operational authorization still BLOCKED. No eligible listing-inventory source. |
| D. Historical comparison | **A's frozen November issue** for future matched-period aggregates | Its prior-issue link is a discovery pointer only, not a verified historical series. C's 2022 listings remain BLOCKED. Match populations/periods/units before comparison. |

## December 1 feasibility

An attributed, isolated real aggregate benchmark is the shortest plausible route,
conditional on approved acquisition and schema inspection. It cannot establish
listing-level model accuracy, physical-property deduplication, fair rents or geographic
valuation. Rights review, real cohorts, external geography and independent model
validation have no guaranteed completion date. Existing 37 requirement statuses
are unchanged; new documentary evidence narrows aggregate-source uncertainty only.
