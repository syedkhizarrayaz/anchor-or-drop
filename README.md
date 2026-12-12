# Anchor-or-Drop

Source-grounded extraction and Basel event-type classification of operational-risk
loss narratives with small local language models.

GRAD501 Graduate Seminar, Istanbul Okan University, Fall 2026-27. Author: Syed Khizar Rayaz.

This folder holds everything needed to reproduce the numbers in the report: the data
generator, the anchor-or-drop rule, the scorer, the supervised baseline and the scripts
that call the local models.

## Status and first results (16 November 2026)

Finished: generator, rule, scorer, baseline, unit tests, real-data corpus (110 notices, not yet labelled) and
a pilot run with one model. The four-model sweep is scheduled for 21 November to 5 December.

**Baseline, event-type macro-F1, mean over three seeds**

| Classifier | Shared scenarios (5-fold CV) | Held-out scenarios |
|---|---|---|
| TF-IDF + linear SVM | 0.999 | 0.614 |
| TF-IDF + naive Bayes | 0.994 | 0.474 |

**Pilot: qwen2.5 3B (Q4_K_M), seed 42, 28 held-out narratives, 224 calls on CPU**

| Format | Rule | Temp. | P | R | F1 | Invented | Unstated filled | Dropped | Event-type F1 | Schema failures |
|---|---|---|---|---|---|---|---|---|---|---|
| free | off | 0 | 0.86 | 0.89 | 0.87 | 0.0% | 13.3% | - | 0.63 | 11% |
| free | off | 0.7 | 0.84 | 0.87 | 0.85 | 0.0% | 13.3% | - | 0.62 | 14% |
| free | on | 0 | 0.91 | 0.73 | 0.81 | 0.0% | 8.9% | 6.4% | 0.55 | 43% |
| free | on | 0.7 | 0.92 | 0.60 | 0.73 | 0.0% | 4.4% | 14.3% | 0.52 | 50% |
| schema | off | 0 | 0.87 | 0.90 | 0.89 | 0.0% | 13.3% | - | 0.68 | 0% |
| schema | off | 0.7 | 0.86 | 0.89 | 0.87 | 0.0% | 13.3% | - | 0.66 | 0% |
| schema | on | 0 | 0.92 | 0.77 | 0.84 | 0.0% | 8.9% | 2.4% | 0.56 | 0% |
| schema | on | 0.7 | 0.94 | 0.74 | 0.83 | 0.0% | 4.4% | 5.0% | 0.52 | 0% |

Invented = dates and amounts not written anywhere in the narrative. These are pilot numbers from one model,
one seed and 28 narratives. They show that the pipeline runs end to end, nothing more.

## What the study measures

A bank loss narrative is a short free-text note. The task is to fill a loss-event record
from it: event date, discovery date, gross loss, currency, recovery, business line, cause
(seven extracted fields) and the Basel Level-1 event type (one classified field).

The anchor-or-drop rule keeps an extracted value only if the model also gives a quote
that appears word for word in the narrative. Everything else is dropped. The study
measures what the rule gains (fewer invented values) and what it costs (dropped values).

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
`scripts/make_data.py` again gives byte-identical files. Each model run stores the model
digest, quantisation, Ollama version, prompt hash, seed and setting in `run_meta.json`
and next to every reply.

No language model is used to write any test narrative. No employer or client data is used.

## Setup

Python 3.12 or later and, for the model runs, a local [Ollama](https://ollama.com) server.

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    ollama pull qwen2.5:3b
    ollama pull qwen2.5:7b
    ollama pull llama3.1:8b
    ollama pull gemma3:4b

## Run order

    python scripts/make_data.py                      # 3 x 600 narratives, data card
    python scripts/check_data_hashes.py              # the seeds reproduce the stored files
    python -m unittest discover -s tests             # 19 checks on data, rule and scorer
    python scripts/run_baseline.py                   # TF-IDF + SVM / naive Bayes
    python scripts/run_llm.py --model qwen2.5:3b     # all 8 settings, 3 seeds (resumable)
    python scripts/summarise.py --tag main           # tables and figures in results/

Real-data subset (public FCA and OCC enforcement notices):

    python scripts/build_real_subset.py              # text units + annotation sheet
    python scripts/prelabel_real.py                  # AI-assisted pre-labels (proposals, marked as such)
    # check every row of data/real/annotation_sheet.xlsx against Labelling_Guide.pdf,
    # correct it where needed and put Y in the column author_checked
    python scripts/import_real_labels.py             # checks the labels, writes the test set
    python scripts/run_llm.py --model qwen2.5:3b --dataset real
    python scripts/summarise.py --tag real

## Layout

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
    scripts/            command-line entry points
    tests/              unit tests
    data/synthetic/     generated narratives and data card
    data/real/          regulator text, annotation sheet, labelled test set
    results/            raw replies (runs/), scores, tables, figures, logs

## Data

`scripts/make_data.py` writes 600 narratives per seed (1,800 in total), balanced over the
seven event types. Each narrative is assembled from sentence templates. Amounts,
currencies, dates, departments, causes, abbreviations, distractor figures and the fields
that are deliberately left out are all drawn from the seeded generator, so the answer key
is exact.

* **Distractors.** A narrative may also mention an approved limit, an estimated exposure,
  an earlier loss, an insurance deductible, a ticket number, the date it was logged, the
  last audit date or the next meeting date. None of these is the answer.
* **Unstated fields.** A field can be missing on purpose (for example no discovery date).
  The right answer is then "no value".
* **Business line.** The text names a department (for example Cards Operations), never
  the Basel business line. The line has to be inferred.
* **Held-out scenarios.** Two of the six scenarios of every event type never appear in
  the training split. The baseline is tested on them, and the model runs use a stratified
  sample of them (`EVAL_PER_TYPE` per event type and seed), because the machine has no GPU.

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
strips wrapping quotation marks and trailing punctuation.

## Baseline

TF-IDF (word 1-2 grams, sublinear TF, minimum document frequency 2) with a linear SVM
(C = 1) and multinomial naive Bayes (alpha = 1), following Pakhchanyan et al. (2022).
Two evaluations: held-out scenarios, and 5-fold cross-validation with shared scenarios.

## Hardware used

Intel Core i5-1235U, 16 GB RAM, no GPU. Models run on CPU through Ollama.
