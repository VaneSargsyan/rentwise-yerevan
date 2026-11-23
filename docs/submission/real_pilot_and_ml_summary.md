# RentWise Yerevan — Real Data Pilot, Governance & ML Evaluation Summary

**Author:** Vane Sargsyan  
**Review & Pilot Execution Date:** 2026-11-23 (Asia/Yerevan)  
**Target Submission Deadline:** 2026-12-01  

---

## 1. Data Source Governance & Provenance

### A. WSE.AM Official Market Index (CC-BY-4.0)
* **Source URL:** `https://wse.am/en/indeks-arendy-erevana/2026-11`
* **Initial Publication Date:** `2026-11-01` (confirmed by WSE.AM representative via official Telegram channel `@WSEManager`, Message ID `88018`, `2026-11-23T12:25:00+04:00`; monthly editions publish automatically on the 1st of each month).
* **Page Update Date:** `2026-11-09` (addition of apartment sale/purchase index tables).
* **Local Processed Artifacts:** `data/processed/wse_rent_index_2026_11.csv` and `data/processed/yerevanestate_rent_index_2026_11.csv`.

### B. Bounded WSE.AM Listing Catalog Pilot
* **Authorization Basis:** Explicit scoped permission confirmed via `@WSEManager` (Message ID `88018`, SHA-256 `120679b81e0180ea0e536d4166ac4a147c635f8faa900ed72972659e6e42fc2d`) and recorded in private operator authority (`decision_id: wse-pilot-auth-2026-11-23-001`).
* **Strict Operational Bounds:** Sequential HTTP collection (`max_catalog_requests=2`, `max_detail_requests=30`, $\ge 2.0\text{s}$ delay between requests), zero personal contact details (`personal_contacts=false`), zero redistribution (`redistribution=false`), no unattended scheduling (`unattended_scheduling=false`).
* **Pilot Ingestion Result (`run_id: wse-yerevan-initial-pilot`):**
  * Discovered links: `38` across 2 catalog pages (`57` duplicate links deduplicated).
  * Stored in private SQLite staging (`rentwise-wse-stage-initial.sqlite3`): `28` verified real apartments (`25` quoted in AMD, `3` quoted in USD pending FX provenance), `2` quarantined (`detail_scope_unverified`, `district_unverified`).
  * **PII / Privacy Audit:** `0` phone numbers, owner names, or exact street addresses stored.

---

## 2. Combined Real Analytical Dataset ($N = 35$ AMD Listings)

Combined clean dataset saved to `data/processed/yerevan_rentals_real_combined.csv` (`25` WSE.AM + `10` List.am unique AMD apartment listings across 8 administrative districts of Yerevan):

| District (ՀՀ վարչական շրջան) | Listings ($n$) | Median Monthly Rent (AMD) | Median Price / $\text{m}^2$ (AMD) |
| :--- | :---: | :---: | :---: |
| **Կենտրոն (Kentron)** | 10 | 730,000 | 7,279 |
| **Դավթաշեն (Davtashen)** | 4 | 370,000 | 4,914 |
| **Քանաքեռ-Զեյթուն (Kanaker-Zeytun)** | 4 | 360,000 | 6,391 |
| **Աջափնյակ (Ajapnyak)** | 2 | 350,000 | 6,797 |
| **Արաբկիր (Arabkir)** | 9 | 350,000 | 5,472 |
| **Մալաթիա-Սեբաստիա (Malatia-Sebastia)** | 1 | 340,000 | 7,391 |
| **Էրեբունի (Erebuni)** | 2 | 325,000 | 4,563 |
| **Ավան (Avan)** | 3 | 300,000 | 4,941 |

---

## 3. Statistical Price Anomaly Detection (Leave-One-Out MAD)

Using robust district-scoped Median Absolute Deviation ($\text{score} = \frac{x - \text{median}}{1.4826 \times \text{MAD}}$), the pipeline flagged 4 statistically elevated asking prices ($|z| > 2.5$) for human review without making automated fraud accusations:

1. **`wse-17478` (Դավթաշեն):** `650,000 AMD` for `92 m²` (`7,065 AMD/m²` vs. peer median `3,827 AMD/m²`, $z = +6.68$)
2. **`wse-17464` (Դավթաշեն):** `390,000 AMD` for `65 m²` (`6,000 AMD/m²` vs. peer median `3,827 AMD/m²`, $z = +4.48$)
3. **`wse-17496` (Քանաքեռ-Զեյթուն):** `320,000 AMD` for `40 m²` (`8,000 AMD/m²` vs. peer median `5,781 AMD/m²`, $z = +2.68$)
4. **`wse-17483` (Կենտրոն):** `780,000 AMD` for `70 m²` (`11,143 AMD/m²` vs. peer median `7,059 AMD/m²`, $z = +2.60$)

---

## 4. Machine Learning Evaluation on Real Data (5-Fold Cross-Validation)

Features used: `district` (One-Hot Encoded), `area_sqm`, `rooms`, `floor`, `total_floors` (StandardScaler + Median Imputer).

| Model | MAE (AMD) | RMSE (AMD) | $R^2$ | Improvement vs. Baseline (MAE) |
| :--- | :---: | :---: | :---: | :---: |
| **Median Baseline** | 170,234 | 260,148 | -0.236 | — |
| **Linear Regression** | **111,770** | **166,318** | **0.495** | **-34.3%** |
| **Random Forest Regressor** | 115,734 | 178,936 | 0.415 | -32.0% |

*Key finding:* On a compact real-world cohort ($N = 35$), regularized linear regression outperforms tree ensembles in out-of-fold generalization ($R^2 = 0.495$), reducing mean absolute error by over `58,400 AMD/month` compared to the median baseline.

---

## 5. System Verification Status

* **Backend Automated Test Suite (`run_offline_tests.py --suite all`):** `1,025` passed, `0` failed.
* **Frontend Automated Test Suite (`node --test`):** `273` passed, `0` failed.
* **Production Bundle (`vite build`):** Verified clean build (`frontend/dist`).
