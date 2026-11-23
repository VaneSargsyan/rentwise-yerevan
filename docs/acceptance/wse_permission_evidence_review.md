# Step 15 — owner-provided WSE permission evidence review

Review date: **2026-11-21**, Asia/Yerevan. Deadline: December 1, 2026.
Evidence source: the project owner's Step 15 message. The original correspondence,
headers, sender identity/capacity and correspondence dates were **not provided or
independently authenticated**. This document is a review, not a signed permission,
authenticated issuer record, legal certification or operational approval.

## Telegram export validation — November 22, 2026 (Asia/Yerevan)

The supplied original `result.json` parses as a Telegram personal-chat export.
Its four message IDs are unique and ordered. All supplied date and edit timestamp
pairs agree when the Unix timestamps are converted to Asia/Yerevan.

| Message ID | Timestamp in Asia/Yerevan | Finding |
| --- | --- | --- |
| 87382 | 2026-11-11 23:01:37 | The original request names the educational project and asks about automated acquisition by the public API or another permitted method, SQLite storage, analysis and ML training, and attributed educational presentation. It excludes personal contact data. |
| 87384 | 2026-11-12 09:50:13, edited 09:51:24 | The exported reply affirms educational use of the website and presented data. The export contains the edited version. The sender ID matches the chat peer ID, and the sender display name carries WSE branding. |
| 87385 | 2026-11-12 10:39:04, edited 10:43:21 | The requester acknowledges the reply. |
| 87946 | 2026-11-21 16:37:53 | The requester asks for the aggregate publication date. The supplied export contains no answer to that question. |

The corrected `wse_permission.json` parses as strict JSON. Its chat envelope and
all three selected message objects (87382, 87384, 87385) match the original export
field for field. The original export's SHA-256 matches the previous review.
The previous selected copy failed JSON validation. The hash below identifies the
corrected file. Both files remained unchanged during this check. These fingerprints
identify the supplied bytes and provide a reference for future integrity checks.

| File | SHA-256 |
| --- | --- |
| `result.json` | `e1d12d0c9e1d2c1bc833670c596cca27ecd8036967ab86b1b8cd088325efb760` |
| `wse_permission.json` | `9db804ddcbb22fd79b3a241971fa9e15f8db0dba6066281a2d7f8283ef96c049` |

WSE.AM publishes [@WSEManager on its official contact page](https://wse.am/contact).
The project owner attests that opening [the published Telegram account](https://t.me/WSEManager)
leads to the exact conversation exported in `result.json`. This linkage is
owner-attested and has yet to be independently verified. The exported sender
fields supply a WSE-branded display name and an account ID matching the chat peer.
The export has no username field. The operator still needs to confirm the
representative's capacity and obtain explicit permission for the bounded HTML
pilot. The correspondence supplies no explicit pilot caps or validity window.

### Operational decision

The earlier signed-grant preflight returned **DENY**, and the current operator
record workflow continues to require explicit scope evidence. No HTTP requests
or staging writes occurred during the evidence review. See the
[private operator record procedure](../submission/wse_catalog_pilot.md#configure-the-private-operator-record)
for the requirements and the command to use after WSE confirms them.

## Historical Step 15 review

## Actual correspondence supplied by the owner

The owner reports requesting: (1) automated public rental-listing collection,
(2) local SQLite storage, (3) statistical analysis and ML training, and
(4) attributed educational web-app presentation. The owner supplies this reply:

> Բարև Ձեզ, Վանե ջան։ Իհարկե, կարող եք օգտվել մեր կայքից և այնտեղ ներկայացված տվյալներից՝ Ձեր աշխատանքում։ Մաղթում ենք հաջողություններ ուսումնական գործընթացում և լավագույն արդյունքներ Ձեր աշխատանքում։

Plain-language interpretation: a friendly affirmative response permitting use of the
website and its presented data in the student's work, with wishes for educational
success. It is meaningful affirmative general educational permission in the context
of the reported request. It is neither a refusal nor a purpose-by-purpose technical
approval. No sender name, signature, timestamp, rate limit, validity period or evidence
hash has been invented. The review date above is **not** the reply date.

The checked-in [Step 13 draft](wse_permission_request.md) remains a historical,
unsent-by-agent template. It is **not established as the exact request the owner sent**.
Its proposed 100-record cap, retention period and excluded uses must not be attributed
to the actual correspondence. No message has been sent by this agent.

## Scope interpretation

| Evidence category | Finding | Operational consequence |
| --- | --- | --- |
| Explicit in reply | General use of website/presented data in the owner's educational work | Record affirmative evidence; do not invent separately enumerated rights. |
| Reasonably suggested by request/reply context | Collection, SQLite storage, statistical analysis/ML and attributed educational presentation as reported in the owner's four-part request | Substantive contextual support, pending issuer/scope review and separate use decisions. Not automatic activation or a claim that consent is absent. |
| Clarification required | Approved endpoint/export and method; request/concurrency limits; pagination; first bounded collection size; weekly/repeated automation; retention/deletion; expiry/review and withdrawal process | Automated listing acquisition stays DENY. No assumed schedule or inherited limits. |
| Not separately established | Raw listing redistribution; unrestricted bulk collection; public internet model serving; commercial use; rights to third-party content | Remain unapproved. Educational app presentation is not unrestricted dataset redistribution. |
| Technical conditions unverified | Current API/CSV schema, completeness/removals, source IDs, long-term period semantics, coordinates/CRS, FX origin, publisher authority over upstream material | Validate only under a separately approved bounded access scope. No real-data readiness claim. |

Published aggregate CC BY evidence is a **separate** basis, documented in the
[Step 14 register](real_dataset_license_evidence.md). It does not derive from this
reply and does not extend its own scope to underlying listing scraping. No network
requests or license re-fetches were made during Step 15. Earlier evidence remains
dated evidence, not an assertion of a new live check.

## Separate future decisions — no inheritance

| Operation | Evidence / decision required before execution | Current state |
| --- | --- | --- |
| One published aggregate CSV download | Review scoped CC BY evidence and exact URL; approve one bounded retrieval with host/redirect/size/MIME rules and acquisition receipt | Not executed; network acquisition DENY |
| Local aggregate validation/import | Identify exact file/hash, lawful acquisition receipt, publication-date evidence, schema/mapping version and local purpose; approve preview first, then separate explicit persistence decision | Constructed-fixture preview implemented; real-file gate unresolved; no writer |
| Listing-level collection | Authenticate actual request/reply and sender capacity; approve method/endpoint, scope, fields and bounds | DENY |
| Listing-level storage | Independently approve retained fields, access controls, period, deletion/backups and observation provenance | Not registered/activated |
| ML training | Explicitly review contextual training consent, approved exact cohort, verification/build membership, retention/withdrawal and model lifecycle | Not activated; aggregate medians cannot become apartment samples |
| Recurring weekly acquisition | Separately approve frequency, quotas, duration, completeness/failure/removal semantics and safety controls | DENY; no scheduler |
| Public presentation | Distinguish attributed aggregates, individual records, experimental predictions, public serving and redistribution; retain license/source/limitations | No new presentation or deployment approval |

Owner action: retain the actual request/reply privately, supply reviewable origin/date
and representative-capacity evidence without committing private headers/contact data;
obtain the missing method/rate/frequency and scope clarifications. An authenticated
reviewer and current evidence resolver must bind decisions to source, purpose, dataset,
run/file hash, scope and validity. Withdrawal/suspension must invalidate affected
downstream eligibility; no automatic regrant or retrospective mutation of audit history.
CC BY compliance/termination for licensed aggregates is distinct from project safety
suspension or withdrawal of a separate discretionary listing permission.

**R02 remains BLOCKED**, not COMPLETE. Documentary evidence has improved; no provider,
permission record, verification decision, authorization or operational allow was created.
Real-world ML accuracy, property identity and all 34 real coordinate verifications
remain unestablished.
