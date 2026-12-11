# Early Oncology Trial Data

This dataset links the recruitment criteria of an early oncology trial, its publicly reported aggregate results, and the recruitment criteria of a separate follow-up trial studying the same drug.

## Data files

| File | Contents |
| --- | --- |
| [Early trials](data/early_trials.tsv.gz) | 9,066 registry records with eligibility features, planned or actual enrollment when reported, dates, and sources. |
| [Trial results](data/trial_results.tsv.gz) | 50,865 participant-flow rows and 346,673 outcome-measure rows, with reported groups and denominators. There are no individual patient records. |
| [Follow-up candidates](data/followups.tsv.gz) | 5,388 potential same-drug pairs, with the follow-up trial's current registry eligibility and enrollment information. |
| [Verified history](data/verified_history.tsv.gz) | 20 oncology pairs with documented original recruitment plans and specific aggregate results published before the follow-up plan became public. |

## Historical verification status

As of November 27, 2026 (US Central time), **20 oncology pairs have verified historical evidence, and 5,320 priority candidates have not yet undergone pair-level historical review.** A pair consists of an early trial and a separate same-drug follow-up trial.

- **Original review: 51 pairs.** These were chosen in three targeted batches of 25, 16, and 10, not randomly sampled from the priority list. The review established 20 oncology pairs and one separately classified NF1 pair not included in the verified-history table. The other 30 were initially unresolved (26) or excluded (4).
- **Priority list: 5,388 pairs across 1,045 early trials.** This list was generated separately from registry screening. It overlaps the original 51 by eight pairs, including four of the 20 verified oncology pairs.
- **Latest source-review round: 86 pairs, no new verified historical pairs.** Of 26 reopened cases, one was ruled out and 25 remained unresolved. Of 60 new candidates, five were outside the intended scope or trial design, and 55 lacked sufficient historical evidence. For 39 of the 60, the review located a specific early aggregate result published before a provisional screening date. That date is not necessarily when the follow-up recruitment plan first became public.
- **Remaining first-time reviews: 5,320 pairs.** This is 5,388 minus the eight overlapping pairs and the 60 newly reviewed candidates. It excludes pairs already reviewed but still unresolved.

To verify a historical pair, the review must establish the same investigated drug, separate trials, the original early recruitment criteria, and the earliest public follow-up recruitment plan. At least one specific early aggregate observation must have been publicly reported before that plan. The main gap is access to the original recruitment text; current registry pages cannot establish what an earlier version said. The ratio of 20 to 5,388 is not a verification rate.

## Example: Mogamulizumab

| Who the early trial planned to enroll | What was publicly reported | What changed in the follow-up plan |
| --- | --- | --- |
| `NCT00355472` included patients with ATLL or PTCL. | A 2007 report described six treated participants: five with ATLL and one with PTCL. This is cohort composition, not an efficacy result. | The 2009 initial registration of `NCT00888927` excluded ATLL. |

This record establishes the order of the public evidence and the recruitment plan. It does not show that the early result caused the change.

## Format and validation

The files are gzip-compressed UTF-8 TSVs. Join them by NCT identifier. An empty field means that the source did not supply the information or that the field does not apply. Registry first posting, actual trial start, and first public disclosure of the recruitment plan are distinct events. See the [data dictionary](DATA_DICTIONARY.md) and [ClinicalTrials.gov terms of use](https://clinicaltrials.gov/about-site/terms-conditions). Third-party sources retain their own terms.

Run the offline checks from the repository root with Python 3.10 or later:

```sh
python3 -B scripts/validate.py
shasum -a 256 -c SHA256SUMS
```

These checks validate the release files and table relationships. They do not perform new source reviews.

## Drug repurposing cases

- [`repurposing_cases/`](repurposing_cases/README.md): 118 cases in which an existing drug gained, or was tested for, a new indication (103 successful or ongoing, 15 failures), with ChEMBL identifiers, structures and indication records, and Drugs@FDA new-indication counts. Status as of December 4, 2026. It has its own validator.
