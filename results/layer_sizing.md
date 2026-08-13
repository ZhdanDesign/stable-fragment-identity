# Layer size and the cost of canonicalisation

Two questions that cannot be separated: how many bytes a fingerprint needs, and
how wide the stabiliser should be. Both end up against distinguishability.

10 documents, 150 fragments, 23556 bytes
of corpus.

## Fingerprint size at `aggressive-quotes`

| Bytes | Accuracy | Hash collisions | Layer / corpus |
|---|---|---|---|
| 2 | 1.000 | 0.0000 | 0.064 |
| 3 | 1.000 | 0.0000 | 0.083 |
| 4 | 1.000 | 0.0000 | 0.102 |
| 6 | 1.000 | 0.0000 | 0.140 |
| 8 | 1.000 | 0.0000 | 0.178 |
| 16 | 1.000 | 0.0000 | 0.331 |

The layer stores three fingerprints plus a pointer per fragment. Overhead is
`bytes_per_fragment / mean_fragment_size` and does not depend on corpus size.

## Survival of cosmetic edits by canonicalisation level

Share of addresses surviving when the edit is applied to every fragment.

| Level | whitespace | rewrap | quotes |
|---|---|---|---|
| none | 0.133 | 1.000 | 1.000 |
| base | 1.000 | 1.000 | 1.000 |
| aggressive | 1.000 | 1.000 | 1.000 |
| aggressive-quotes | 1.000 | 1.000 | 1.000 |
| maximal | 1.000 | 1.000 | 1.000 |

Each rule widens the stabiliser: the address survives more churn but separates
fragments less well. The table shows where that trade stops paying off.
