# Stable Fragment Identity

Can a paragraph of a document keep its identity when the document is edited —
and what does it cost to find it again?

This repository is a **finished measurement**, not a maintained library. It
contains a mechanism, a benchmark harness with exact ground truth, and the
numbers that came out. It is published because the negative results are as
useful as the positive ones, and because the harness may save someone else the
same three weeks.

**Status: closed.** No roadmap, no releases planned. Issues and forks welcome.

---

## The question

A comment, a legal remark, a citation, or an AI-generated answer points at a
specific paragraph. The document is then edited. The paragraph may have been
reworded, moved, split, merged, or deleted.

> Given the address of a fragment in revision A, find the address of the
> corresponding fragment in revision B — **without reading all of revision B**.

The last clause is what makes it a problem. Finding the fragment is easy if you
are allowed to scan the whole document; the question is whether identity can be
carried at a cost that does not grow with the document.

Everything here works on **plain consecutive snapshots**: no stable IDs
embedded in the file, no changelog, no control over the editor.

## What was confirmed

**A three-part address transfers identity at 1–14% of the cost of reading the
document.** The address is `(hash of left neighbour, hash of the fragment, hash
of right neighbour)`, resolved in a fixed order.

Across 10 classes of edit — reword, insert before, delete before, move, reformat,
edit a neighbour, several at once, delete the fragment, split, merge — over 300
cases on 10 documents:

| Method | Accuracy | Answered | Document read per query |
|---|---|---|---|
| positional (git-style diff) | 0.917 | 0.82 | 100% |
| content address (Merkle/CDC) | 0.700 | 0.60 | 6.7% |
| anchor (neighbours only) | 0.703 | 0.99 | 11.6% |
| **combined** | **1.000** | 0.90 | 14.3% |
| full scan | 0.739 | 1.00 | 100% |

Accuracy counts a refusal as correct when the fragment really was deleted. The
combined address answers in 90% of cases and is right every time it answers, on
this corpus.

**Identity survives a chain of revisions, but only if carried forward.** On 20
chains of 12 revisions each, with one to three edits per revision:

| Depth | Carried revision by revision | Transferred in one jump | Paths disagree |
|---|---|---|---|
| 1 | 0.996 | 0.996 | 0.000 |
| 3 | 0.988 | 0.976 | 0.024 |
| 5 | 0.965 | 0.913 | 0.075 |
| 12 | **0.945** | **0.724** | 0.260 |

This is the operationally important result. An address is not absolute: you
cannot skip revisions and re-derive it later. Miss enough intermediate states
and accuracy decays badly — 0.724 after twelve.

**The result does not depend on who wrote the edits.** The edit-class
distribution used by the generator was an assumption. To test it, a separate
model produced 8 contracts and 101 edit operations, with no knowledge of what
was being measured. Crucially it emitted *operations, not finished revisions*,
so the same code applied them and ground truth stayed exact.

The external distribution differed from the assumed one by 13.2% of probability
mass (more rewording, less deletion), while accuracy moved by at most **0.012**
against a control group with matched edit intensity. The measurement is
insensitive to how edit classes are distributed — a stronger statement than the
distributions agreeing.

**The identity layer is small.** 4-byte fingerprints, 16 bytes per fragment —
**0.102×** the size of the corpus, down from 4.21× in the first implementation
of this project. The overhead law is `bytes_per_fragment / mean_fragment_size`,
independent of corpus size. Fingerprint width is chosen by capacity rather than
by accuracy on any one corpus: 4 bytes covers roughly 9,000 fragments in a
search scope at 1% collision risk.

**Canonicalisation is the stabiliser, and aggressive is free.** Normalising
Unicode form, line endings, whitespace runs, and quotation marks costs nothing
in distinguishability and removes three whole classes of cosmetic churn.

## What was disproved

**Identity is per-document, not global.** On 40 contracts built from one
template, 76.4% of paragraphs appear verbatim in more than one document.
Indexing per document leaves **0.000** of fragments indistinguishable; indexing
the whole corpus as a single space leaves **0.764**. Coverage drops accordingly
— the address answers 0.90 of queries per document against 0.44 globally — while
precision stays at 1.000 in both modes, because the scheme refuses rather than
guessing. There is no single global address space for this kind of data.

**A one-sided anchor is unsafe on its own.** When something is inserted just
before the target, the surviving left neighbour now precedes the *inserted*
fragment. The one-sided step is only sound after the fragment's own fingerprint
has been checked — which is why the resolution order in `Combined` is fixed and
not an implementation detail.

**Content addressing alone cannot do this job.** It is exact when it answers,
but it answers only 60% of the time: an edited fragment has a new address by
construction. Merkle trees and content-defined chunking are the wrong primitive
for identity under editing, however good they are at deduplication.

**Several rounds of a more elaborate construction produced nothing.** Earlier
iterations built increasingly complex state machines over the byte stream. Each
was measured and each was discarded: they reduced either to a polynomial
rolling fingerprint (Karp–Rabin) or to a system with a single effective degree
of freedom. The mechanism that survived is the simple one above. Those branches
are not included here; the finding is that added machinery bought nothing.

## The mechanism

```python
from sfi import Combined

before = ["Section 1.", "The supplier shall deliver within 30 days.", "Section 2."]
after  = ["Section 1.", "Preamble added.", "The supplier shall deliver within 30 days.", "Section 2."]

method = Combined()
address = method.coordinate(before, position=1)   # the fragment we care about
answer  = method.transform(address, method.build(after))

answer.position     # 2 — shifted by the insertion
answer.confidence   # 'exact'
answer.reads        # 2 — fragments of `after` inspected, out of 4
```

Resolution order, each step justified by an observed failure of the one before:

1. **neighbour pair** — survives an edit to the fragment itself;
2. **own fingerprint** — survives a move;
3. **surviving neighbours as interval bounds** — survives insertion, deletion,
   merge and split. An empty gap between two surviving neighbours is a
   *confident* answer that the fragment was deleted, not a refusal;
4. **refuse** — `position is None`, `confidence == 'refused'`.

The refusal is the point. A system that silently points at the adjacent clause
of a contract is worse than one that says the anchor was lost.

### A known failure

Insert a fragment immediately before the target **and** edit the target in the
same revision, and the answer is wrong: both neighbours survive, so the interval
step fires, but the interval now holds two candidates — the inserted fragment
and the edited one. The first is taken, and the first is the insertion.

```python
before = ["Section 1.", "The supplier shall deliver within 30 days.", "Section 2."]
after  = ["Section 1.", "Preamble added.",
          "The supplier shall deliver within 45 days.", "Section 2."]
# answer.position == 1 → "Preamble added.", confidence 'probable'
```

Either edit alone is handled correctly; only the combination fails. The scenario
suite never applied both to the same fragment, which is exactly why the
benchmark reports 1.00 and this case still exists. It is recorded in
`tests/test_o2_benchmark.py` rather than fixed, because fixing it would mean
changing the resolution order and re-running every measurement in this
repository.

It also illustrates the general point: the confidence label is doing real work
here — the answer is `probable`, never `exact`. Anything acting on a `probable`
answer should treat it as a candidate, not a fact.

## Honest placement against prior art

**This is not a new algorithm.** The combined address is, in substance, the
classic quote-with-context anchor: exact content plus prefix and suffix, as
specified by the [W3C Web Annotation Data Model](https://www.w3.org/TR/annotation-model/)
and implemented in annotation tools for over a decade. It was re-derived here
from measurements rather than copied, which is not the same as being new. The
differences are whole-fragment hashes instead of text windows, and a fixed
resolution order with an explicit refusal.

**CRDT-based editors** (Yjs, Automerge, and the collaborative editors built on
them) solve fragment identity properly, because they observe the edits as they
happen. If you control the editor, use one of those. This work is for the case
where you receive snapshots — PDFs, exports, copies, documents from someone
else's system.

**OOXML already carries paragraph identifiers** (`w14:paraId`). Where they
survive, they are authoritative and should be preferred over any inference.

**Version-aware retrieval is a solved and published problem.**
[VersionRAG](https://arxiv.org/abs/2510.08109) models version sequences,
content and changes as a graph and reports 90% on its own benchmark. Note the
level though: its content nodes are chunks tagged with a version, and chunks of
different versions are not linked to each other. Fragment-level lineage —
`F42 → revision 2 → split → F42a, F42b` — is a level below what it models.

## Reproduce

```bash
pip install -e .
python -m pytest -q
```

Each benchmark writes a Markdown report and a JSON metrics file into `results/`:

```bash
sfi scenarios     # 10 edit classes, exact ground truth  → results/scenarios.md
sfi chains        # 20 chains of 12 revisions            → results/chains.md
sfi external      # externally authored edit scripts     → results/external_scripts.md
sfi sizing        # fingerprint size, canonicalisation   → results/layer_sizing.md
sfi stress        # same-template corpus                 → results/stress_template_corpus.md
```

Ground truth is exact by construction, never inferred: every edit operation
records where each fragment went, and those maps compose along the chain. This
is why the tables above say *accuracy* rather than *agreement with a reference*.

## What remains untested

- **Granularity other than a paragraph.** Legal reasoning happens at the level
  of clause `4.2.1`, which may be shorter or longer than a paragraph.
- **Tables, appendices, and numbering broken mid-document.**
- **Non-Latin scripts beyond Cyrillic**, and NFC edge cases in scripts where
  normalisation behaves differently.
- **Realistic edit batching.** Edits here are grouped mechanically; a real
  negotiation round clusters around one disputed clause and hits its
  neighbours.
- **Calibration.** Confidence is reported as `exact | probable | refused`, but
  whether those labels track actual correctness rates was never measured. For
  any use where a silent wrong answer is costly, measure this first.

## Data

- `data/contracts/` — 10 synthetic contracts used by the scenario benchmark.
- `data/edit_scripts/` — 8 contracts and 101 edit operations authored by a
  language model, as structured operations rather than finished revisions.

All documents are synthetic. Contracts, parties, amounts and identifiers are
invented; any resemblance to real entities is coincidental.

## License

MIT
