# Address transfer along chains of revisions

Everything measured before this was a pair of revisions, A→B. A chain asks the
question a pair cannot: **does error accumulate**. An address can survive every
individual edit and still drift away over ten revisions.

20 chains of 13 revisions,
26 fragments in the source document. Ground truth
comes from construction: every edit recorded where each fragment went, so the
reference is exact rather than heuristic.

Edits actually applied:

| Class of edit | Count | Share |
|---|---|---|
| edit | 211 | 44.8% |
| insert | 93 | 19.7% |
| delete | 61 | 13.0% |
| merge | 32 | 6.8% |
| reformat | 31 | 6.6% |
| move | 24 | 5.1% |
| split | 19 | 4.0% |

The distribution is fixed by the experiment (weights in
`chains.EDIT_WEIGHTS`): the overwhelming majority of edits reword individual
paragraphs. **This is an assumption, not a measurement** — under a different
distribution the numbers move, which is exactly why the weights are a named
constant. See the external-script benchmark for an independent estimate of the
same distribution.

## Drift with the depth of the chain

### positional (git)

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
| 1 | 0.969 | 0.969 | 0.984 | 0.016 |
| 2 | 0.965 | 0.972 | 0.972 | 0.028 |
| 3 | 0.890 | 0.965 | 0.961 | 0.035 |
| 5 | 0.642 | 0.933 | 0.937 | 0.063 |
| 8 | 0.465 | 0.819 | 0.906 | 0.083 |
| 12 | 0.370 | 0.740 | 0.925 | 0.126 |

### content address

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
| 1 | 0.953 | 0.953 | 0.937 | 0.016 |
| 2 | 0.921 | 0.921 | 0.894 | 0.028 |
| 3 | 0.874 | 0.874 | 0.839 | 0.035 |
| 5 | 0.807 | 0.811 | 0.752 | 0.063 |
| 8 | 0.717 | 0.717 | 0.634 | 0.083 |
| 12 | 0.614 | 0.618 | 0.496 | 0.126 |

### anchor

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
| 1 | 0.965 | 0.965 | 1.000 | 0.016 |
| 2 | 0.933 | 0.941 | 0.984 | 0.028 |
| 3 | 0.902 | 0.921 | 0.965 | 0.035 |
| 5 | 0.787 | 0.839 | 0.937 | 0.063 |
| 8 | 0.661 | 0.764 | 0.882 | 0.083 |
| 12 | 0.547 | 0.657 | 0.776 | 0.126 |

### combined

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
| 1 | 0.996 | 0.996 | 0.984 | 0.016 |
| 2 | 0.992 | 0.992 | 0.980 | 0.028 |
| 3 | 0.976 | 0.988 | 0.976 | 0.035 |
| 5 | 0.913 | 0.965 | 0.953 | 0.063 |
| 8 | 0.835 | 0.961 | 0.921 | 0.083 |
| 12 | 0.724 | 0.945 | 0.850 | 0.126 |

### full scan

| Depth | Accuracy (direct) | Accuracy (stepwise) | Answered | Deleted by construction |
|---|---|---|---|---|
| 1 | 0.976 | 0.976 | 1.000 | 0.016 |
| 2 | 0.945 | 0.945 | 1.000 | 0.028 |
| 3 | 0.909 | 0.913 | 1.000 | 0.035 |
| 5 | 0.858 | 0.862 | 1.000 | 0.063 |
| 8 | 0.780 | 0.791 | 1.000 | 0.083 |
| 12 | 0.709 | 0.728 | 1.000 | 0.126 |

## Stepwise transfer against direct

Share of cases where the two routes gave **different** answers. This is
accumulated error in its purest form: were the transfer exact, the routes would
always agree.

| Method | 1 | 2 | 3 | 5 | 8 | 12 |
|---|---|---|---|---|---|---|
| positional (git) | — | — | — | — | — | — |
| content address | — | — | — | — | — | — |
| anchor | — | — | — | — | — | — |
| combined | — | — | — | — | — | — |
| full scan | — | — | — | — | — | — |

## Address survival (combined)

Only fragments that **still exist** at that depth — there is nothing to expect
from the address of a deleted fragment.

| Depth | Fragments alive | Address resolved | Address correct |
|---|---|---|---|
| 1 | 250 | 1.000 | 0.996 |
| 2 | 247 | 1.000 | 0.996 |
| 3 | 245 | 1.000 | 0.992 |
| 5 | 238 | 0.992 | 0.975 |
| 8 | 233 | 0.991 | 0.974 |
| 12 | 222 | 0.986 | 0.964 |

## Conclusion

| Method | Accuracy at depth 1 | Accuracy at depth 12 (direct) | Routes disagree |
|---|---|---|---|
| positional (git) | 0.969 | 0.370 | 0.618 |
| content address | 0.953 | 0.614 | 0.004 |
| anchor | 0.965 | 0.547 | 0.303 |
| combined | 0.996 | 0.724 | 0.260 |
| full scan | 0.976 | 0.709 | 0.071 |

### The main result: an address must be carried forward, not jumped

This is what a pair of revisions could not show.

| Depth | Direct A→Z | Stepwise A→B→…→Z | Gap |
|---|---|---|---|
| 1 | 0.996 | 0.996 | +0.000 |
| 2 | 0.992 | 0.992 | +0.000 |
| 3 | 0.976 | 0.988 | +0.012 |
| 5 | 0.913 | 0.965 | +0.051 |
| 8 | 0.835 | 0.961 | +0.126 |
| 12 | 0.724 | 0.945 | +0.220 |

Transferring directly across 12 revisions gives
0.724; carrying the address revision by revision
gives 0.945. The gap of +0.22 grows with
depth: at one step the routes coincide, by 12 revisions they disagree
on 26.0% of cases.

The reason follows from how the address is built. It rests on the neighbours
and on its own fingerprint, and across a dozen revisions both change several
times. Stepwise transfer sees each change separately — each one small — while
direct transfer sees only the cumulative result, in which nothing of the
original context may remain.

**Practical consequence: the address must be updated as each new revision
arrives, rather than jumped from an old revision to the current one.**

### Survival

Among fragments that reach the last revision, the address resolves in
98.6% of cases and is correct in
96.4%. Carried stepwise, the address stays
usable along the whole chain, not only near its start.

### What this does not show

The edit distribution is fixed by construction rather than measured on real
documents; a different distribution moves the numbers. The chains were built
from one template, so "the fragment was deleted" occurs in
13% of cases by the last revision — on more
aggressively edited data that share will be higher, and with it the importance
of correct refusals.
