# Distinguishability on a same-template corpus

40 contracts built from one template, 999 paragraphs,
of which **76.4%** appear verbatim in more than one
document. This is deliberately the least favourable data for any addressing
scheme based on content.

The addressing algorithm is unchanged here; only the data is hostile.

## Two indexing modes

| Mode | Canonical duplicates | Hash collisions |
|---|---|---|
| per document | **0.000** | 0.0000 |
| global over the corpus | 0.764 | 0.0000 |

This is the central result of the whole stress test. Indexing per document
keeps fragments distinguishable; collapsing the corpus into one address space
destroys that, because two thirds of the paragraphs are shared boilerplate.

**There is no single global address space for this kind of data.**

## Address transfer in both modes

| Mode | Answered | Precision when answered |
|---|---|---|
| per document | 0.900 | 1.000 |
| global | 0.440 | 1.000 |

In global mode coverage falls sharply — which is the desired behaviour. Faced
with genuine ambiguity the scheme refuses rather than guessing, and the number
of answers that land in the wrong document stays at
0.

## Does neighbour context rescue repeated paragraphs

| Scope | Repeated fragments | Resolved by context |
|---|---|---|
| within the document | 763 | 1.000 |
| across the corpus | 763 | 0.215 |

Within a document, context resolves nearly everything: a repeated clause has
different neighbours. Across the corpus it does not, because in a template the
surroundings repeat along with the fragment.
