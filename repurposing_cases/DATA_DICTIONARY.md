# Data dictionary

All tables are UTF-8, tab-separated, with one header row. An empty cell means the source gave no value or the field does not apply. Multiple items inside a cell are separated by `; `.

## cases.tsv

One row per case, i.e. one (drug, new indication) pair. 118 rows. The first 26 columns were compiled from published sources; the last 11 were derived by script from those columns and from `drugs.tsv`.

Descriptive cells (marked 中文 below) are written in Chinese. Drug, disease and target names, and all codes, are in English.

| column | content |
| --- | --- |
| `case_id` | A01–A28, B01–B27, C01–C28, D01–D20: successful or ongoing cases. E01–E15: failures. The letter is the compilation batch. |
| `drug` | English INN. Fixed combinations are written `drug1/drug2`. |
| `drug_type` | `small molecule`, `monoclonal antibody`, `peptide`, `protein`, `toxin`, `nucleoside analogue`, `combination` or `other` |
| `structure_class` | Chemical or biological class, e.g. `pyrazolopyrimidinone; PDE5 inhibitor` |
| `original_objective` | 中文: what the drug was first developed to treat. It may never have been approved for it (sildenafil was developed for angina). |
| `original_indication` | First approved, or first established, indication |
| `original_year` | Year of that first approval. FDA unless the cell names another regulator, e.g. `1994 (Germany)`. `n/a` when the drug had no approval before the new use. |
| `new_indication` | The repurposed or expanded indication for this row |
| `new_year` | Year the new indication was approved. If it was not approved, the year of the key evidence, and the cell says which. |
| `new_indication_region` | Where the new use is recognized: `FDA`, `EMA`, `PMDA`, `NMPA`, another regulator, `WHO guideline`, `professional guideline`, `off-label` or `none` |
| `other_new_indications` | Further later indications with year, e.g. `PAH (2005 FDA)` |
| `repurposing_type` | One or more of the four codes below, joined by `+` in alphabetical order |
| `primary_effect` | 中文: main pharmacological action |
| `secondary_effect` | 中文: the secondary or additional action that the new use relies on. If the new use is the main action in another tissue, the cell says so. |
| `targets_original` | HGNC gene symbols, or the pathogen target, for the original use. `unknown` is allowed. |
| `targets_new` | HGNC gene symbols for the mechanism thought to drive the new use. `unknown` or `debated` are allowed. |
| `moa_link` | How the new use relates to the original mechanism; codes below |
| `moa_explanation` | 中文, 1–2 sentences: why the drug works in the new indication, as a chain from drug to target to pathway or physiology to disease |
| `discovery_process` | 中文, 2–4 sentences: who noticed what, when, and how it was tested |
| `discovery_route_primary` | Exactly one discovery-route code (below): the information that first triggered the hypothesis |
| `discovery_route_secondary` | Zero or more further route codes |
| `evidence_level` | One evidence code (below), sometimes followed by a short qualifier |
| `current_status` | 中文: regulatory and clinical status as of December 4, 2026 |
| `key_trials` | Trial names with NCT or other registry identifiers |
| `refs` | `PMID:nnnn`, `DOI:...` or a URL (FDA label, approval letter, FDA or EMA page, press release) |
| `notes` | Caveats, disputed points and corrections. Text the compiler could not verify is prefixed `UNVERIFIED:`. Many notes open by saying whether the starting claim (起始信念, 前提) given to the compiler was confirmed (核实) or corrected (更正, 修正). |
| `chembl_id` | ChEMBL parent molecule identifier; one per component for combinations. Joins to `drugs.tsv`. |
| `chembl_molecule_type` | ChEMBL molecule type |
| `chembl_target_genes` | Gene symbols of the ChEMBL mechanism-of-action targets |
| `smiles` | Canonical SMILES from ChEMBL. Empty for antibodies, proteins, peptides stored as proteins, and mixtures. |
| `original_year_num`, `new_year_num` | First four-digit year found in `original_year` and `new_year` |
| `evidence` | The evidence code alone, without the qualifier |
| `case_set` | `success` for groups A–D, `failure` for group E |
| `info_type` | The kind of information behind the primary route: `human_phenotype` (SIDE_EFFECT, CLINICAL_OBSERVATION, TRIAL_SECONDARY_SIGNAL, EPIDEMIOLOGY), `known_biology` (MECHANISM, CLASS_EXTRAPOLATION, BIOMARKER, GENETICS), `experiment` (ANIMAL_MODEL, SCREENING), `computational` or `traditional` |
| `failure_mode` | Failures only: main reason the attempt failed (below) |
| `years_to_new_use` | `new_year_num` minus `original_year_num` |

### repurposing_type

- `REPURPOSE`: approved drug, new therapeutic area
- `RESCUE`: the drug failed or was shelved for its original objective
- `EXPAND`: adjacent indication, same mechanism
- `REFORM`: a new dose, formulation or route made the new use possible

### moa_link

- `SHARED_PATHWAY`: the new disease is driven by the same target or pathway
- `SAME_TARGET_OTHER_PHYSIOLOGY`: same target, different tissue or physiological consequence
- `OFF_TARGET`: a different target or mechanism
- `PATHOGEN_SHARED`: an anti-infective acting on another pathogen
- `UNCLEAR`: unknown or disputed

### Discovery-route codes

- `SIDE_EFFECT`: an unexpected effect seen in trials or patients was developed into the new use (sildenafil, minoxidil, bimatoprost)
- `CLINICAL_OBSERVATION`: clinicians noticed benefit in patients given the drug for another reason; case reports; off-label practice (propranolol in infantile hemangioma, amantadine in Parkinson's disease)
- `TRIAL_SECONDARY_SIGNAL`: a secondary or exploratory outcome of a trial run for another purpose (heart-failure benefit in a diabetes cardiovascular-safety trial)
- `MECHANISM`: a hypothesis from known target or pathway biology (imatinib in GIST via KIT)
- `CLASS_EXTRAPOLATION`: expansion to diseases that share the same pathological driver (type 2 inflammation for dupilumab)
- `BIOMARKER`: expansion defined by a molecular biomarker across tissues (tissue-agnostic approvals)
- `SCREENING`: phenotypic or target screen of a library of existing drugs
- `COMPUTATIONAL`: computational, AI, knowledge-graph or signature prediction
- `EPIDEMIOLOGY`: observational, pharmacoepidemiology, claims or EHR signal
- `GENETICS`: human genetic evidence
- `TRADITIONAL`: traditional or historical medicine
- `ANIMAL_MODEL`: the new use was first suggested by an animal or cell model

### Evidence levels

- `A1`: new indication approved by FDA
- `A2`: approved by another major regulator (EMA, PMDA, NMPA, MHRA, Health Canada) but not by FDA
- `B`: positive phase 3 trial(s) or a major guideline recommendation (WHO, NCCN, specialty society), without a label
- `C`: phase 2, observational, or an ongoing phase 3
- `D`: preclinical or computational only
- `N`: failed in adequately powered trial(s), or approval withdrawn for lack of efficacy

### failure_mode

- `early_small_or_surrogate`: early signal came from small studies or surrogate endpoints and did not hold in larger trials
- `model_not_translated`: an animal or cell-model effect did not translate to patients
- `exploratory_signal_not_replicated`: an exploratory or secondary trial signal was not replicated
- `exposure_not_achievable`: the effective concentration could not be reached safely in patients
- `observational_bias`: the signal came from observational data affected by bias

## drugs.tsv

One row per ChEMBL parent molecule used by the cases. 113 rows, retrieved from the ChEMBL web services on December 4, 2026.

| column | content |
| --- | --- |
| `drug` | Upper-case lookup name used to query ChEMBL |
| `chembl_id` | ChEMBL parent molecule identifier |
| `pref_name` | ChEMBL preferred name |
| `molecule_type` | ChEMBL molecule type |
| `max_phase` | Highest development phase in ChEMBL (4 = approved) |
| `first_approval` | First approval year in ChEMBL |
| `smiles` | Canonical SMILES; empty for biologics and mixtures |
| `mechanisms` | ChEMBL mechanism-of-action statements with target genes in brackets |
| `target_genes` | Gene symbols of those targets, `;`-separated |
| `n_indications` | Number of rows for this molecule in `drug_indications.tsv` |
| `n_indications_phase4` | Those rows with `max_phase_for_ind` 4 |

## drug_indications.tsv

ChEMBL drug-indication records for the parent molecules in `drugs.tsv` and their salt forms. 5,719 rows. The same (molecule, MeSH, EFO) combination can appear more than once, for example when ChEMBL holds separate records for a salt form or at different phases. The records describe the current ChEMBL release and carry no dates, so they include indications added after a case's new-use year.

| column | content |
| --- | --- |
| `drug`, `chembl_id` | As in `drugs.tsv` |
| `mesh_id`, `mesh_heading` | MeSH descriptor of the indication |
| `efo_id`, `efo_term` | EFO or MONDO term of the indication |
| `max_phase_for_ind` | Highest phase reached for this indication (0.5 = early phase 1, 4 = approved) |
| `ref_types` | Source types ChEMBL cites, e.g. `ClinicalTrials;DailyMed` |

## pubmed_refs.tsv

One row per PMID citation in `cases.refs`. 457 rows covering 448 distinct PMIDs, checked with the NCBI E-utilities esummary service.

| column | content |
| --- | --- |
| `case_id`, `pmid` | The citing case and the cited PMID |
| `exists` | `True` when PubMed returned a record with a title |
| `year`, `title` | Publication year and title from PubMed |
| `drug_in_title` | `True` when a word of five or more letters from the drug name appears in the title. A screening aid only: a review or trial title can omit the drug name. |

## fda_new_indication_supplements.tsv

Approved Drugs@FDA supplements whose action type is "Efficacy-New Indication". One row per (active ingredient, approval date). 1,608 rows from 1954 to 2026. Drugs@FDA covers CDER applications only, so CBER biologics such as vaccines are absent, and action-type coding before 2000 is sparse. One supplement can add more than one indication.

| column | content |
| --- | --- |
| `ActiveIngredient` | Active ingredient as written in Drugs@FDA |
| `ApplNo`, `ApplType` | Application number and type (`NDA` or `BLA`) |
| `SubmissionNo` | Supplement number |
| `SubmissionStatusDate` | Approval date |
| `year` | Approval year |

## fda_new_indication_by_year.tsv

Per calendar year from 1995: `new_indication` counts the rows of `fda_new_indication_supplements.tsv`, and `new_molecular_entity` counts original applications approved in submission class Type 1 or Type 1/4. 2026 covers the Drugs@FDA release dated December 3, 2026.

## fda_new_indication_docs.tsv

Share of the new-indication supplements in each period (`-1999`, `2000-09`, `2010-19`, `2020-`) that have an approval letter (`letter`) or a label (`label`) linked in Drugs@FDA.

## fda_case_coverage.tsv

The 90 successful cases with an FDA approval (`A1`) and a dated new use, and whether each appears in the supplement table. A case counts as covered when a supplement for an ingredient containing the drug name was approved within one year of `new_year`. Name matching is approximate. New uses approved through a new NDA or BLA, as many reformulations were, are not supplements and so are not covered.

| column | content |
| --- | --- |
| `case_id`, `drug`, `new_indication`, `repurposing_type` | From `cases.tsv` |
| `year` | New-use year |
| `reformulation` | `True` when `repurposing_type` includes `REFORM` |
| `in_supplement_index` | `True` when a matching supplement was found |

## summary.json

Counts computed from `cases.tsv`: evidence levels, discovery routes, information types, failure modes, repurposing types, mechanism links, drug types, and years from first approval to FDA approval of the new use.
