# Anchor-or-Drop

Source-grounded extraction and Basel event-type classification of operational-risk loss
narratives with small local language models.

Code, data and raw model replies for a study written for the GRAD501 Graduate Seminar,
Istanbul Okan University, Fall 2026-27. Author: Syed Khizar Rayaz.

## The question

A bank records every operational loss event: when it happened, when it was found, how much
was lost and recovered, in which business line, why, and which of the seven Basel Level-1
event types it belongs to. What staff write is a short paragraph of free text. A language
model can fill the record from it, but in a regulated register an invented value is worse
than an empty field, and loss data cannot leave the bank, so the model has to be small and
local.

**Anchor-or-drop** is a rule for that situation. The model must give, for every value, a
quote from the narrative that supports it. The value is kept only if the quote appears in
the narrative word for word. Everything else is dropped and goes back to a person.

    narrative   "... Gross loss booked: USD 125,000. The approved limit for the unit is USD 250,000."

    model       gross_loss_amount = 125000, quote = "Gross loss booked: USD 125,000"   -> kept
    model       gross_loss_amount = 250000, quote = "loss of USD 250,000"              -> dropped

The study measures what this rule gains and what it costs:

1. How accurately do small local models extract loss-event fields and classify the event type?
2. What does anchor-or-drop gain in precision and lose in recall?
3. How do schema-constrained output, model size and sampling temperature change that trade-off?

## Results

<!-- results:start -->
Models with all eight settings finished: Qwen2.5 3B, Gemma 3 4B, Qwen2.5 7B, Llama 3.1 8B. Seeds run: 42, 7. Held-out narratives per setting: 112.

**Field extraction, schema-constrained output, temperature 0**

| Model | Rule | Precision | Recall | F1 | Invented | Unstated filled | Dropped |
|---|---|---|---|---|---|---|---|
| Qwen2.5 3B | off | 0.87 | 0.89 | 0.88 | 0.6% | 13.7% |  |
| Qwen2.5 3B | quotes only | 0.92 | 0.79 | 0.85 | 0.3% | 9.8% |  |
| Qwen2.5 3B | on | 0.93 | 0.78 | 0.85 | 0.4% | 7.9% | 2.3% |
| Gemma 3 4B | off | 0.80 | 0.85 | 0.82 | 0.0% | 27.2% |  |
| Gemma 3 4B | quotes only | 0.82 | 0.85 | 0.83 | 0.0% | 24.2% |  |
| Gemma 3 4B | on | 0.85 | 0.71 | 0.77 | 0.0% | 15.0% | 20.8% |
| Qwen2.5 7B | off | 0.90 | 0.87 | 0.89 | 0.0% | 1.9% |  |
| Qwen2.5 7B | quotes only | 0.91 | 0.86 | 0.88 | 0.0% | 1.9% |  |
| Qwen2.5 7B | on | 0.96 | 0.81 | 0.88 | 0.0% | 1.9% | 10.5% |
| Llama 3.1 8B | off | 0.86 | 0.88 | 0.87 | 0.0% | 12.8% |  |
| Llama 3.1 8B | quotes only | 0.84 | 0.87 | 0.86 | 0.0% | 15.6% |  |
| Llama 3.1 8B | on | 0.86 | 0.85 | 0.85 | 0.0% | 10.4% | 4.5% |

Rule: off = plain values; quotes only = quotes requested, rule not applied; on = rule applied. Invented = dates and amounts not written anywhere in the narrative, share of those emitted. Unstated filled = share of fields the narrative does not state that received a value.

**What the rule drops, by output format (both temperatures)**

| Model | Dropped, free-form | Dropped, schema | Dropped values that were correct, schema | Schema failures, free-form, rule off |
|---|---|---|---|---|
| Qwen2.5 3B | 7.9% | 2.8% | 56.7% | 12.1% |
| Gemma 3 4B | 100.0% | 21.6% | 67.4% | 29.5% |
| Qwen2.5 7B | 49.4% | 10.8% | 48.8% | 0.4% |
| Llama 3.1 8B | 6.1% | 4.9% | 57.8% | 14.3% |

**Event type (macro-F1 on held-out scenarios) and time per narrative**

| System | Macro-F1, rule off | Macro-F1, rule on | Median seconds, rule off | Median seconds, rule on |
|---|---|---|---|---|
| TF-IDF + linear SVM | 0.62 | | | |
| TF-IDF + naive Bayes | 0.53 | | | |
| Qwen2.5 3B | 0.74 | 0.67 | 16 | 28 |
| Gemma 3 4B | 0.73 | 0.72 | 33 | 48 |
| Qwen2.5 7B | 0.73 | 0.78 | 35 | 64 |
| Llama 3.1 8B | 0.74 | 0.71 | 34 | 62 |

Macro-F1 of the models is the mean of the four format and temperature settings. Seconds are for schema-constrained output on a laptop CPU.

**Baseline, event-type macro-F1, mean over three seeds**

| Classifier | Shared scenarios (5-fold CV) | Held-out scenarios |
|---|---|---|
| TF-IDF + linear SVM | 0.999 | 0.614 |
| TF-IDF + naive Bayes | 0.994 | 0.474 |

**Real regulator notices, schema-constrained output, temperature 0**

| Model | Rule | Notices | Precision | Recall | F1 | Unstated filled | Dropped | Event-type accuracy |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5 3B | off | 110 | 0.59 | 0.76 | 0.66 | 34.2% |  | 0.14 |
| Qwen2.5 3B | on | 110 | 0.86 | 0.59 | 0.70 | 6.2% | 9.9% | 0.19 |
| Gemma 3 4B | off | 110 | 0.46 | 0.72 | 0.56 | 63.6% |  | 0.35 |
| Gemma 3 4B | on | 110 | 0.55 | 0.24 | 0.34 | 7.5% | 70.8% | 0.48 |
| Qwen2.5 7B | off | 110 | 0.73 | 0.42 | 0.53 | 2.4% |  | 0.63 |
| Qwen2.5 7B | on | 110 | 0.80 | 0.55 | 0.65 | 1.9% | 13.7% | 0.42 |
| Llama 3.1 8B | off | 110 | 0.55 | 0.53 | 0.54 | 21.0% |  | 0.87 |
| Llama 3.1 8B | on | 110 | 0.55 | 0.70 | 0.62 | 36.4% | 6.1% | 0.85 |

Per-setting tables are in `results/tables/`, raw replies in `results/runs/`.
<!-- results:end -->

## What is in this repository

    aod/taxonomy.py     Basel event types, business lines, departments, field list
    aod/scenarios.py    42 scenarios (6 per event type, 2 of each held out)
    aod/generator.py    seeded template generator and the evaluation subset
    aod/prompts.py      the two prompt families and their JSON schemas
    aod/llm.py          Ollama client (standard library only)
    aod/parse.py        reads a model reply, records schema problems
    aod/anchor.py       the anchor-or-drop rule
    aod/normalise.py    dates, amounts, currencies, labels, text overlap
    aod/evaluate.py     all metrics
    aod/config.py       seeds, sizes, models, the 2 x 2 x 2 settings grid
    scripts/            command-line entry points (see Run order)
    tests/              19 unit tests on the generator, the rule and the scorer
    data/synthetic/     generated narratives and the data card with file hashes
    data/real/          regulator notices, label sheets, labelling guide, labelled test set
    results/            raw replies (runs/), scores, tables, figures

## Setup

Python 3.12 or later and, for the model runs, a local [Ollama](https://ollama.com) server.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    ollama pull qwen2.5:3b
    ollama pull gemma3:4b
    ollama pull qwen2.5:7b
    ollama pull llama3.1:8b

The scores can be recomputed without Ollama and without the models: the raw replies are
stored, and `scripts/summarise.py` only reads them.

## Run order

    python scripts/make_data.py                      # 3 x 600 narratives, data card
    python scripts/check_data_hashes.py              # the seeds reproduce the stored files
    python -m unittest discover -s tests             # 19 checks on data, rule and scorer
    python scripts/run_baseline.py                   # TF-IDF + SVM / naive Bayes
    python scripts/run_llm.py --model qwen2.5:3b     # all 8 settings, 3 seeds (resumable)
    python scripts/summarise.py --tag main           # tables and figures in results/
    python scripts/update_readme.py                  # refresh the results section above

A model run can be stopped and started again. Finished narratives are skipped, and a call
that failed is not stored, so it is tried again.

Real-data subset (public FCA and OCC enforcement notices):

    python scripts/build_real_subset.py              # notice texts from the stored regulator pages
    python scripts/make_hand_sheet.py                # empty sheet data/real/hand_labels.xlsx
    # label every row of hand_labels.xlsx by hand, following data/real/Labelling_Guide.pdf
    python scripts/prelabel_real.py                  # second opinion: labels by an AI assistant
    python scripts/compare_labels.py                 # agreement per field, list of disagreements
    # or, instead of labelling by hand: check the assistant's labels row by row, in random order
    python scripts/check_labels.py make              # data/real/check_sheet.xlsx, random order (seed 42)
    python scripts/check_labels.py apply             # corrections into the label sheet, check_report.json
    python scripts/import_real_labels.py             # checks the labels, writes the test set
    python scripts/run_llm.py --model qwen2.5:3b --dataset real --seeds 42 --settings fmt-schema_anc-off_t-0 fmt-schema_anc-on_t-0
    python scripts/summarise.py --tag real

## Reproducibility

Every random draw is seeded. The three study seeds are **42, 7 and 2026**.

| Where randomness enters | How it is fixed |
|---|---|
| Synthetic narratives | one `random.Random(seed)` per data set (`aod/generator.py`) |
| Evaluation subset for the model runs | `random.Random(seed * 1000 + 17)` (`eval_subset`) |
| Linear SVM in the baseline | `random_state=seed` |
| Cross-validation folds | `StratifiedKFold(shuffle=True, random_state=seed)` |
| Model sampling (temperature 0.7) | Ollama option `seed` = data seed |

`data/synthetic/data_card.json` stores the SHA-256 of each generated file. Running
`scripts/make_data.py` again gives byte-identical files, and `scripts/check_data_hashes.py`
checks this. Each model run stores the model digest, quantisation, Ollama version, prompt
hash, seed and setting in `run_meta.json` and next to every reply.

No language model wrote any test narrative. No employer or client data is used.

## Data

**Synthetic narratives.** `scripts/make_data.py` writes 600 narratives per seed (1,800 in
total), balanced over the seven event types. Each narrative is assembled from sentence
templates. Amounts, currencies, dates, departments, causes, abbreviations, distractor
figures and the fields that are deliberately left out are all drawn from the seeded
generator, so the answer key is exact.

* **Distractors.** A narrative may also mention an approved limit, an estimated exposure,
  an earlier loss, an insurance deductible, a ticket number, the date it was logged, the
  last audit date or the next meeting date. None of these is the answer.
* **Unstated fields.** A field can be missing on purpose (for example no discovery date).
  The right answer is then "no value".
* **Business line.** The text names a department (for example Cards Operations), never
  the Basel business line. The line has to be inferred.
* **Held-out scenarios.** Two of the six scenarios of every event type never appear in
  the training split. The baseline is tested on them, and the model runs use a stratified
  sample of them (eight per event type and seed, 56 narratives per seed), because the
  machine has no GPU.

**Real notices.** 110 public enforcement notices: 88 rows of the FCA fines tables for 2022
to 2025 and 22 OCC news releases from 2020 to 2025. Each text is the regulator's own short
summary. `data/real/Labelling_Guide.pdf` fixes how every field is decided from the text
alone. `data/real/label_report.json` records which sheet the test set was built from and
who made the labels, and `scripts/import_real_labels.py` rejects any label whose date or
amount is not written in the text.

## Settings

Three switches, each with two levels, give eight settings per model.

| Switch | Levels |
|---|---|
| Output format | `free`: the prompt asks for JSON, decoding is unconstrained. `schema`: Ollama structured output with a JSON schema. |
| Anchor-or-drop | `off`: the model returns plain values. `on`: each value comes with a quote and the rule is applied. |
| Temperature | 0 and 0.7 |

For the `on` settings the same replies are also scored without applying the rule
(`quotes_only` in the tables). This separates the effect of asking for quotes from the
effect of dropping unanchored values.

## Metrics

| Metric | Definition |
|---|---|
| Precision | correct values / values emitted |
| Recall | correct values / fields stated in the narrative |
| Hallucination rate | dates and amounts emitted that are not written anywhere in the narrative / dates and amounts emitted |
| False-fill rate | values emitted for fields the narrative does not state / unstated fields |
| Drop rate | values removed by the rule / values the model proposed |
| Event-type macro-F1 | unweighted mean F1 over the seven Basel Level-1 types |
| Schema failure rate | replies that are not valid JSON, miss a key, have the wrong shape or use a label outside the lists |
| Seconds per narrative | median wall-clock time of the model call |

Matching rules: dates are compared as calendar dates, amounts as numbers, currency as ISO
code, business line and event type as category names. The cause counts as correct when its
token-overlap F1 with the gold phrase is at least 0.6. A recovery of 0 is treated as no
value. The currency is not scored when the narrative states no loss amount.

The rule is applied in its strict form (spacing and letter case forgiven, nothing else).
The scorer also records whether a dropped quote would have passed a lenient matcher that
strips wrapping quotation marks and trailing punctuation, and whether a kept quote
actually contains the value it is meant to support.

## Baseline

TF-IDF (word 1-2 grams, sublinear TF, minimum document frequency 2) with a linear SVM
(C = 1) and multinomial naive Bayes (alpha = 1), following Pakhchanyan et al. (2022).
Two evaluations: held-out scenarios, and 5-fold cross-validation with shared scenarios.

## Hardware used

Intel Core i5-1235U, 16 GB RAM, no GPU. Models run on CPU through Ollama with 4-bit
quantisation (Q4_K_M).

## Limits

The narratives are synthetic and templated, so they are tidier than what bank staff write.
The model runs use 56 held-out narratives per seed. Each prompt family has one prompt and
it was not tuned. The models have at most 8 billion parameters.

## Citation and licence

Citation data is in `CITATION.cff`. The code is released under the MIT licence (`LICENSE`).
The FCA texts are reused under the Open Government Licence v3.0. The OCC texts are works of
the United States Government.
