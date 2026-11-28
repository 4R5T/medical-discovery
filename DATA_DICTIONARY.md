# Data Dictionary

Join tables by NCT identifier. The pair tables use the combination of `start_nct` and `later_nct` as a key. Fields are left blank when source information is missing or does not apply.

| Table | Key fields and interpretation |
| --- | --- |
| `early_trials` | `nct_id` identifies the early trial. `snapshot_plan_n`, `snapshot_actual_n`, and `snapshot_untyped_n` hold planned, actual, and unspecified enrollment counts. Eligibility features are extracted from inclusion, exclusion, or unsectioned registry text. `source_url` and `snapshot_as_of` identify the source and snapshot date. |
| `trial_results` | `result_type` is `participant_flow` or `outcome_measure`. Rows are keyed by `nct_id`, `result_type`, and `row_in_trial`. Flow rows report periods, milestones, and participant or unit counts. Outcome rows preserve the reported value, statistic, unit, group, limits, and denominator. `outcome_denominators_by_unit` maps reported units to lists of denominators in JSON. |
| `followups` | `shared_agent` is a normalized drug name or development code. `candidate_basis` indicates registry screening or review of the current records. `eligibility_basis` identifies the current registry snapshot. `later_first_post_date` records registry first posting; trial start and its date type are separate. `later_registry_url` and `later_registry_history_url` point to the source record and its history. |
| `verified_history` | `first_public_plan_date` and `first_public_plan_url` identify the earliest public follow-up plan found in the review. `early_eligibility_json` and `later_eligibility_json` preserve original recruitment information and source links. `reported_results_json` contains aggregate observations published before that plan, with group, metric, reported value, denominator when available, publication date, and source link. |

Eligibility features are summaries extracted from registry text. Study results, publication dates, and registry posting dates come from different sources; consult the relevant fields and links. The earliest public recruitment plan may appear outside the trial registry.
