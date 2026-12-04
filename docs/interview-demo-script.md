# Three-Minute Interview Demonstration

## 0:00–0:30 — Business problem

“Surplus supply is inherently uncertain. The podcast explains that the logistics partner may not know whether one or four pallets will arrive until physical intake. I therefore designed ParcelFlow so expected supply supports provisional planning, but only confirmed and validated warehouse intake can authorize production.”

## 0:30–1:10 — Ingestion and reliability

“Here the provider promised 800 biscuit units and reported 500. Before applying any rule, I preserve the original file under its checksum. A versioned YAML contract maps the provider schema into a canonical receipt model. One 450-unit line passes; a 50-unit line without a best-before date is quarantined with a reason code. The structural batch remains usable, so valid stock is not unnecessarily blocked.”

## 1:10–1:45 — Idempotency and modeling

“I use two deterministic identities. The composite business key identifies the logical receipt line for merge semantics; the canonical payload hash tells me whether its content changed. Replaying this exact file creates another audit run but does not duplicate the 450 units. dbt then reconciles 800 expected, 500 confirmed, 50 quarantined and 450 validated.”

## 1:45–2:25 — Planning decision

“The provisional request is 400 parcels, with a BOM of two biscuit units per parcel. Validated inventory supports only floor of 450 divided by two, which is 225. Capacity allows 500, so inventory is the binding constraint. The plan reserves exactly 450 units and leaves zero allocatable units, preventing oversubscription. The output explains the calculation rather than presenting a black-box recommendation.”

## 2:25–3:00 — Senior judgment and experience

“This maps closely to my Johnson & Johnson experience: packaging hierarchies, warehouse-specific semantics, incremental merge patterns, quarantine, reconciliation, returns and cost-to-deliver. I deliberately kept Airflow responsible for orchestration and dbt responsible for business transformations. I did not introduce OR-Tools for a one-component calculation; I would add it when several parcel types compete for shared stock and capacity. The local DuckDB implementation preserves boundaries that can move to S3, Redshift and managed orchestration.”

