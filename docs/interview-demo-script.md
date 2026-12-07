# Three-Minute Interview Demonstration

## 0:00–0:30 — Business problem

“Surplus supply is inherently uncertain. The podcast explains that the logistics partner may not know whether one or four pallets will arrive until physical intake. I therefore designed ParcelFlow so expected supply supports provisional planning, but only confirmed and validated warehouse intake can authorize production.”

## 0:30–1:05 — Configuration-driven ingestion

“Here Spring promised 800 biscuit units and reported 500. Before applying rules, I preserve the original file under its checksum. A versioned YAML contract maps its schema into a canonical receipt model. One 450-unit line passes and a 50-unit line without a best-before date is quarantined. To prove this is configuration-driven, Northstar uses different field names, a semicolon delimiter, different date formats and CASE units, but the same Python normalizer.”

## 1:05–1:35 — Replay, correction and schema evolution

“The composite business key identifies the logical receipt line, while the payload hash identifies an exact version. Exact replay leaves one current row and one history version. An additive v2 correction from 450 to 460 updates current state, retains two payload versions and creates only a +10 ledger movement. A late v1 payload is rejected so it cannot roll state backward.”

## 1:35–2:10 — Ledger, packaging and FEFO

“Inventory is derived from signed movements: receipt, correction, return, reservation, consumption, donation and physical adjustment. Reservation changes reserved stock without pretending goods have left the warehouse. Effective-dated rules convert five Northstar cases into 100 eaches. At batch level, category cutoffs remove ineligible stock and FEFO prioritizes the earliest eligible best-before date.”

## 2:10–2:35 — Planning decision

“The original request is 400 parcels with two biscuit units per parcel. The validated 450 units support 225 parcels, while capacity allows 500, so inventory is the binding constraint. I then extend this to two parcel types competing for biscuits and snacks. They are solved together—not sequentially—so the same stock cannot be promised twice. The recommendation is 83 mixed and 20 snack-heavy parcels; all 123 snacks are reserved by FEFO batch, making snacks the binding component.”

## 2:35–3:00 — Operations and senior judgment

“A successful task is not automatically correct data. Freshness, volume, quarantine and reconciliation thresholds sit between ingestion and publication. Airflow retries temporary failures but fails fast for deterministic contract or quality errors, and the gate blocks dbt and planning. This maps directly to my Johnson & Johnson experience with warehouse-specific packaging, incremental merge, quarantine, reconciliation and returns. DuckDB keeps the demonstration local while preserving boundaries that map to object storage, Redshift and managed orchestration.”

