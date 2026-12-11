# Drug Repurposing and Indication-Expansion Cases

This dataset describes 118 cases in which an existing drug gained, or was tested for, a new indication. Each case is one drug paired with one new indication. It records where the drug started, how the new use was found, the mechanism behind it, and how far the evidence got.

- **103 successful or ongoing cases** (groups A–D). 95 of them reached clinical-grade evidence: FDA approval, approval by another major regulator, a positive phase 3 trial, or a guideline recommendation.
- **15 failures** (group E). Each had a plausible rationale or an early positive signal, then failed in adequate trials or lost its approval.

The cases cover 111 drugs or fixed combinations, which map to 113 ChEMBL molecules. Regulatory status was checked as of December 4, 2026. Case B19 (dapagliflozin) was revised on December 10, 2026.

## Data files

| File | Contents |
| --- | --- |
| [Cases](data/cases.tsv) | 118 cases with 37 fields: original and new indication with years, pharmacology, targets, mechanism, discovery process, discovery route, evidence level, current status, key trials, references, notes, plus ChEMBL identifiers and structures |
| [Drugs](data/drugs.tsv) | 113 ChEMBL molecules: type, SMILES, mechanisms, targets, first approval |
| [Drug indications](data/drug_indications.tsv) | 5,719 ChEMBL indication records for these molecules, with MeSH and EFO codes and the highest phase reached |
| [PubMed references](data/pubmed_refs.tsv) | 457 PMID citations from the cases (448 distinct PMIDs), each with its PubMed title and year |
| [FDA new-indication supplements](data/fda_new_indication_supplements.tsv) | 1,608 approved Drugs@FDA supplements of type "Efficacy-New Indication", 1954–2026 |
| [FDA counts by year](data/fda_new_indication_by_year.tsv) | New-indication supplements vs. new molecular entities per year, 1995–2026 |
| [FDA document coverage](data/fda_new_indication_docs.tsv) | Share of those supplements with an approval letter or label online, by period |
| [FDA case coverage](data/fda_case_coverage.tsv) | Whether each FDA-approved case appears among the supplements |
| [Summary](data/summary.json) | Counts computed from the case table |

Field definitions and codes are in the [data dictionary](DATA_DICTIONARY.md). Descriptive fields in the case table are written in Chinese. Drug, disease and target names, and all codes, are in English.

## Example

| Field | A01 | E02 |
| --- | --- | --- |
| Drug | sildenafil | ivermectin |
| Started as | Angina programme; never approved for it | Antiparasitic, FDA 1996 |
| New indication | Erectile dysfunction, FDA 1998 | COVID-19 outpatient treatment |
| Primary discovery route | `SIDE_EFFECT` | `ANIMAL_MODEL` (cell culture) |
| Mechanism link | `SAME_TARGET_OTHER_PHYSIOLOGY` (PDE5A) | `PATHOGEN_SHARED` (target debated) |
| Evidence | `A1` | `N`: negative in TOGETHER, ACTIV-6 and COVID-OUT |

## What the cases show

Evidence levels by group:

| Group | A1 FDA approval | A2 other regulator | B phase 3 or guideline | C phase 2 or observational | D preclinical or computational | N failed or withdrawn |
| --- | --- | --- | --- | --- | --- | --- |
| Successful or ongoing (103) | 90 | 1 | 4 | 6 | 2 | 0 |
| Failure (15) | 0 | 0 | 0 | 0 | 1 | 14 |

Primary discovery route of the 95 successful cases with clinical-grade evidence (A1, A2 or B):

| Route | Cases |
| --- | --- |
| Known mechanism (`MECHANISM`) | 42 |
| Clinical observation (`CLINICAL_OBSERVATION`) | 18 |
| Animal or cell model (`ANIMAL_MODEL`) | 13 |
| Side effect (`SIDE_EFFECT`) | 6 |
| Trial secondary signal (`TRIAL_SECONDARY_SIGNAL`) | 5 |
| Class extrapolation (`CLASS_EXTRAPOLATION`) | 3 |
| Genetics, biomarker, screening | 2 each |
| Computational, traditional medicine | 1 each |

- **Same target, new tissue.** For 46 of those 95 cases, the new use comes from the original target acting in another tissue or physiological process. Examples are PDE5 in erectile tissue and SGLT2 inhibition in the heart and kidney. Only 11 rely on a different target.
- **Time to approval.** For the 82 cases with an FDA-approved new use and both years known, the median time from first approval to the new approval is 10.5 years (interquartile range 6–23).
- **Failures.** Eight of the 15 failures started from small studies or surrogate endpoints that did not hold in larger trials. Three came from animal or cell models that did not translate to patients.

These counts describe this collection, not drug repurposing in general.

## How the cases were compiled

- **Selection.** The cases were chosen to cover well-documented textbook examples, recent approvals through 2026, and instructive failures. Five batches had different themes: side-effect classics (A), neurology and cardiometabolic (B), oncology and rare disease (C), immunology, AI-proposed and trial-derived uses (D), and failed attempts (E). They are not a random or complete sample.
- **Compilation.** Claude research agents filled in the rows against the schema in the data dictionary. They were instructed to check every fact against an FDA label, Drugs@FDA, an FDA or EMA page, or the PubMed record, and never to invent an identifier. Anything they could not confirm is marked `UNVERIFIED:` in `notes`. 40 cases contain at least one such mark.
- **Automated checks.** All 448 cited PMIDs resolve in PubMed. Every code is valid, and every drug matched a ChEMBL record.
- **Coding.** One annotator assigned the discovery routes, mechanism links and repurposing types, following the coding rules. The failure modes are our classification from each case's status and notes. No second annotator or clinical expert has reviewed the coding yet.

## Use and limitations

- **A development set, not a held-out test.** The outcomes are known and the cases are well publicized, so large language models have probably seen most of them. Use the set to build and stress-test methods, not to measure predictive accuracy.
- **Approval is not efficacy.** Evidence levels follow regulatory and trial status. An effective use without a commercial sponsor may never be approved.
- **The ChEMBL records are current, not historical.** The indication records come from the ChEMBL release available on December 4, 2026, and carry no dates. They include indications added after a case's new-use year, so they cannot serve as a pre-cutoff label set without reconstruction.
- **Drugs@FDA has gaps.** It covers CDER applications only, and its action-type coding before 2000 is sparse. Only 31 of the 90 FDA-approved cases appear among the new-indication supplements. Many new uses, especially new formulations, were approved as new applications instead.
- **Some years are missing.** Nine cases have no numeric year for the original indication. In five, the drug had no approval before the new use. In four, the year could not be verified.

## Sources and terms

- **Case narratives** cite their sources in the `refs` column: FDA labels and approval letters, Drugs@FDA, EMA pages, PubMed records and company announcements.
- **ChEMBL** data were retrieved from the [ChEMBL web services](https://www.ebi.ac.uk/chembl/) (EMBL-EBI) on December 4, 2026. ChEMBL is licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). `drugs.tsv`, `drug_indications.tsv` and the ChEMBL-derived columns of `cases.tsv` are shared under the same license.
- **Drugs@FDA** data files come from the [U.S. Food and Drug Administration](https://www.fda.gov/drugs/drug-approvals-and-databases/drugsfda-data-files), release dated December 3, 2026.
- **PubMed** titles and years were retrieved through the NCBI E-utilities esummary service.

Third-party sources retain their own terms.

## Validation

Run the offline checks from the repository root with Python 3.10 or later:

```sh
python3 -B repurposing_cases/scripts/validate.py
(cd repurposing_cases && shasum -a 256 -c SHA256SUMS)
```

These checks validate the files, codes, counts and cross-table links. They do not re-check the sources.
