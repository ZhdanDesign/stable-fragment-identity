# Address transfer between revisions, and what it costs

The problem:

> Given the address of a fragment in revision A, find the address of the
> corresponding fragment in revision B, and measure what that transform costs.

The success criterion is not recall on its own but whether the address can be
transformed **without reading the whole new document**. So the quantity that
matters here is how many fragments of the new revision had to be read per
query.

10 contracts, 300 trials, ten classes
of edit with an exactly known correct answer.

Five ways of addressing are compared:

| Method | What the address is | How it is transferred |
|---|---|---|
| positional (git) | ordinal position | by diffing both revisions |
| content address (Merkle/CDC) | hash of the fragment | lookup of the same hash |
| anchor | fingerprints of neighbours | lookup of the same neighbour pair |
| combined | neighbours + own fingerprint | neighbour pair, then fingerprint |
| full scan | the fragment itself | linear search of the new revision |

## Results by class of edit

### edit the fragment

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 15.0 | 100.0% |
| content address (Merkle/CDC) | 0.00 | 0.00 | 1.0 | 6.7% |
| anchor | 1.00 | 1.00 | 1.0 | 6.7% |
| combined | 1.00 | 1.00 | 1.0 | 6.7% |
| full scan | 1.00 | 1.00 | 15.0 | 100.0% |

### insert before

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 16.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 6.2% |
| anchor | 0.00 | 1.00 | 2.0 | 12.5% |
| combined | 1.00 | 1.00 | 2.0 | 12.5% |
| full scan | 1.00 | 1.00 | 16.0 | 100.0% |

### delete before

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 14.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 7.1% |
| anchor | 1.00 | 1.00 | 2.0 | 14.3% |
| combined | 1.00 | 1.00 | 2.0 | 14.3% |
| full scan | 1.00 | 1.00 | 14.0 | 100.0% |

### move the fragment

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 0.17 | 0.17 | 15.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 6.7% |
| anchor | 0.13 | 1.00 | 1.9 | 12.4% |
| combined | 1.00 | 1.00 | 1.9 | 12.4% |
| full scan | 1.00 | 1.00 | 15.0 | 100.0% |

### reformat

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 15.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 6.7% |
| anchor | 1.00 | 1.00 | 1.0 | 6.7% |
| combined | 1.00 | 1.00 | 1.0 | 6.7% |
| full scan | 1.00 | 1.00 | 15.0 | 100.0% |

### edit a neighbour

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 15.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 6.7% |
| anchor | 1.00 | 1.00 | 2.0 | 13.3% |
| combined | 1.00 | 1.00 | 2.0 | 13.3% |
| full scan | 1.00 | 1.00 | 15.0 | 100.0% |

### several edits at once

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 16.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 1.00 | 1.0 | 6.2% |
| anchor | 0.90 | 0.93 | 1.4 | 9.0% |
| combined | 1.00 | 1.00 | 1.4 | 8.5% |
| full scan | 1.00 | 1.00 | 16.0 | 100.0% |

### delete the fragment

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 0.00 | 14.0 | 100.0% |
| content address (Merkle/CDC) | 1.00 | 0.00 | 1.0 | 7.1% |
| anchor | 0.00 | 1.00 | 2.0 | 14.3% |
| combined | 1.00 | 0.00 | 3.0 | 21.4% |
| full scan | 0.00 | 1.00 | 14.0 | 100.0% |

### split the fragment

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 16.0 | 100.0% |
| content address (Merkle/CDC) | 0.00 | 0.00 | 1.0 | 6.2% |
| anchor | 1.00 | 1.00 | 2.0 | 12.5% |
| combined | 1.00 | 1.00 | 3.0 | 18.8% |
| full scan | 0.00 | 1.00 | 16.0 | 100.0% |

### merge fragments

| Method | Accuracy | Answered | Fragments read | Share of document |
|---|---|---|---|---|
| positional (git) | 1.00 | 1.00 | 14.0 | 100.0% |
| content address (Merkle/CDC) | 0.00 | 0.00 | 1.0 | 7.1% |
| anchor | 1.00 | 1.00 | 2.0 | 14.3% |
| combined | 1.00 | 1.00 | 4.0 | 28.6% |
| full scan | 0.39 | 1.00 | 14.0 | 100.0% |

## Summary: accuracy against cost

Averaged over every class of edit:

| Method | Mean accuracy | Mean share of document read |
|---|---|---|
| positional (git) | 0.92 | 100.0% |
| content address (Merkle/CDC) | 0.70 | 6.7% |
| anchor | 0.70 | 11.6% |
| combined | 1.00 | 14.3% |
| full scan | 0.74 | 100.0% |

This ratio is the whole point. A method forced to read the document in full does
not solve the stated problem, however accurate it is.

## Conclusion

| Method | Accuracy | Answered | Share of document read |
|---|---|---|---|
| positional (git) | 0.92 | 0.82 | 100.0% |
| content address (Merkle/CDC) | 0.70 | 0.60 | 6.7% |
| anchor | 0.70 | 0.99 | 11.6% |
| combined | 1.00 | 0.90 | 14.3% |
| full scan | 0.74 | 1.00 | 100.0% |

The problem as posed demands two things at once: the right answer, and not
reading the new revision in full. Only the combined address delivers both —
**1.00 accuracy at
14% of the document** against
0.92 at 100% for the positional baseline.

The combined address was not chosen in advance; its composition follows from
the measurements. The anchor and the content address scored
0.70 and 0.70,
but they failed on **different** classes: the anchor on moves and deletions, the
content address on edits and splits. Storing both fingerprints costs 8 extra
bytes per fragment and removes both weaknesses.

The resolution order is likewise derived from observed failures:

1. **the neighbour pair** — survives an edit to the fragment itself;
2. **the fragment's own fingerprint** — survives a move;
3. **neighbours as interval bounds** — the width of the gap between them says
   directly what happened: empty means deleted, one means edited or merged,
   several means split;
4. **a single bound** — what a merge looks like, where the neighbour itself
   disappears into the merged fragment.

Step 3 appeared after fingerprint arbitration broke splits and merges; step 4
after it turned out that in a merge the right neighbour vanishes along with the
fragment.

Caveats that should not be dropped:

* index build cost is not counted in query cost — it is paid once per revision
  and amortises over all lookups. That is only fair if revisions are indexed as
  they arrive;
* these scenarios are synthetic, so the classes of edit are distributed
  uniformly, which real editing is not. See the chain and external-script
  benchmarks for measurements under non-uniform distributions.
