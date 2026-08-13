# Externally authored documents and edit scripts

8 contracts and 101 edit operations
produced by an outside model that knows nothing about the addressing scheme or
what would be measured.

**Why this is not just another synthetic run.** The edits arrived as *a list of
operations, not as finished revisions*: they were applied by this code, through
the same functions the random generator uses. What became external is **what**
gets edited and in what order; **where** each fragment went is still known by
construction. So accuracy is measured against truth here, not agreement against
a reference.

**What this data does not replace.** A language model is not a lawyer, and its
notion of revising a contract remains a notion. The value is that it was formed
**independently** of the assumption being tested, not that it is correct.

## Sources

| Document | Type | Fragments | Revisions | Indices clamped | Operations skipped |
|---|---|---|---|---|---|
| b1-c1 | оказание услуг | 30→33 | 12 | 0 | 0 |
| b1-c2 | подряд | 45→46 | 13 | 1 | 0 |
| b1-c3 | поставка товара | 42→43 | 13 | 0 | 0 |
| b1-c4 | техническое обслуживание | 42→44 | 13 | 0 | 0 |
| b2-c1 | аренда помещения | 31→33 | 12 | 0 | 0 |
| b2-c2 | лицензионный договор | 36→38 | 13 | 0 | 0 |
| b2-c3 | соглашение о конфиденциальности | 31→33 | 12 | 0 | 0 |
| b2-c4 | агентский договор | 36→38 | 13 | 0 | 0 |

An external script does not track how indices shift after insertions and
deletions, so out-of-range indices were clamped. That happened
1 times out of 101 operations, with
0 skipped as inapplicable. The script was executed almost
literally.

## Distribution of edit classes

The chain report calls its edit distribution an assumption rather than a
measurement. Here is an independent estimate of the same distribution.

| Class | Assumed | Externally authored | Difference |
|---|---|---|---|
| edit | 46.0% | 54.5% | +8.5% |
| insert | 18.0% | 22.8% | +4.8% |
| delete | 12.0% | 6.9% | -5.1% |
| merge | 7.0% | 5.9% | -1.1% |
| move | 5.0% | 5.0% | -0.0% |
| split | 7.0% | 5.0% | -2.0% |
| reformat | 5.0% | 0.0% | -5.0% |

Total divergence between the two distributions is
**13.2%** of probability mass. The order of the three most frequent classes matches.

## Accuracy of the combined address by depth

| Depth | Cases | Fragment deleted | Stepwise | Direct | Routes disagree |
|---|---|---|---|---|---|
| 1 | 148 | 0.0% | 1.000 | 1.000 | 0.000 |
| 2 | 148 | 0.0% | 1.000 | 1.000 | 0.000 |
| 3 | 148 | 0.7% | 1.000 | 1.000 | 0.000 |
| 5 | 148 | 3.4% | 1.000 | 1.000 | 0.000 |
| 8 | 148 | 3.4% | 1.000 | 0.966 | 0.034 |
| 12 | 148 | 3.4% | 1.000 | 0.932 | 0.068 |

"Stepwise" carries the address from revision to revision; "direct" transfers it
from the first revision to the target one in a single jump.

## All methods

Accuracy of stepwise transfer at depth:

| Method | 1 | 2 | 3 | 5 | 8 | 12 |
|---|---|---|---|---|---|---|
| positional (git) | 1.000 | 1.000 | 1.000 | 0.993 | 0.980 | 0.973 |
| content address | 0.966 | 0.939 | 0.932 | 0.912 | 0.865 | 0.784 |
| anchor | 1.000 | 0.993 | 0.980 | 0.939 | 0.892 | 0.858 |
| combined | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| full scan | 0.966 | 0.953 | 0.939 | 0.899 | 0.851 | 0.797 |

## Address survival

Among fragments that still exist at that depth:

| Depth | Fragments alive | Address resolved | Address correct |
|---|---|---|---|
| 1 | 148 | 1.000 | 1.000 |
| 2 | 148 | 1.000 | 1.000 |
| 3 | 147 | 1.000 | 1.000 |
| 5 | 143 | 1.000 | 1.000 |
| 8 | 143 | 1.000 | 1.000 |
| 12 | 143 | 1.000 | 1.000 |

## Comparison with home-grown chains

Accuracy of stepwise transfer. "Control" means own documents and own edit
distribution at the **same intensity** (one edit per revision) and the same
depth; that is the correct basis for comparison.

| Depth | External | Control | Chain run | External − control |
|---|---|---|---|---|
| 1 | 1.000 | 1.000 | 0.996 | +0.000 |
| 2 | 1.000 | 1.000 | 0.992 | +0.000 |
| 3 | 1.000 | 1.000 | 0.988 | +0.000 |
| 5 | 1.000 | 1.000 | 0.965 | +0.000 |
| 8 | 1.000 | 1.000 | 0.961 | +0.000 |
| 12 | 1.000 | 1.000 | 0.945 | +0.000 |

The difference is zero at every depth — but that cannot be read as
confirmation: both groups are pinned at the ceiling of 1.000, and a measurement
in that regime distinguishes nothing. The discriminating check is in the next
section.

The "chain run" column is included for completeness, but **it is not what
to compare against**: there, one to three edits landed in each revision, two to
three times more change for the same depth.

## Batched mode: 3 edits per revision

The previous section hit the ceiling: at one edit per revision both the external
chains and the control score exactly 1.000, so the measurement distinguishes
nothing. To give the comparison some resolution, the same script operations are
packed 3 to a revision — as many as the
generator puts there.

| Depth | External | Control | Difference |
|---|---|---|---|
| 1 | 1.000 | 1.000 | +0.000 |
| 2 | 1.000 | 0.990 | +0.010 |
| 3 | 0.986 | 0.990 | -0.004 |
| 5 | 0.980 | 0.968 | +0.012 |

Largest difference: 0.012.

## Conclusion

On documents and edits of outside origin the combined address scores
**1.000** at depth 1 and **1.000** at depth
12 when carried stepwise — but at one edit per revision this is too
easy a regime, and both compared groups sit at the ceiling. Only what the
batched run shows is informative.

Direct transfer at depth 12 gives 0.932 against
1.000 stepwise, reproducing the chain result: an address must be carried
revision by revision rather than jumped across the whole history.

### What this changes about the earlier results

The edit distribution is no longer only the author's. An
independent estimate diverged from it by
13.2% of probability mass, while accuracy
against the control moved by at most **0.012** — including the depths
where both groups have come off the ceiling (depth
3, 5). The result is therefore robust to
how edit classes are distributed, which is a stronger statement than the
distributions agreeing.

### What it still does not show

The document content was produced by a model rather than by practice: no
tables, no appendices, no numbering broken by an edit mid-document. Batched mode
groups edits mechanically, three in a row, whereas a real batch is assembled
around one disputed clause and hits its neighbours. And the distribution of edit
classes here is a model's notion of a lawyer's work — independent of the
author's, but no more authoritative.
