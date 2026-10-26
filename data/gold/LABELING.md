# Gold slice: how to label (50 pairs, about 30-60 minutes)

`gold_slice.csv` holds 50 `(query, list_name)` pairs drawn from the **test** set: 35 that the generator treats as the same entity and 15 that it treats as different. You are the only labeller. The generator's category and label are hidden from the file on purpose.

**For each row, fill `owner_label`** (and `owner_note` if you like) with one of:

| owner_label | Meaning |
|---|---|
| `same` | The query is plausibly a way of writing, spelling, mistyping, transliterating, shortening or renaming the listed name: the same person or organization. |
| `different` | It reads as a different person or organization. |
| `unsure` | You cannot tell from the two names. Use it freely; unsure rows are counted but left out of the agreement. |

**Ask yourself:** "If a screening analyst saw this query, would it be reasonable to check it against this listed entity?" Judge from the two names alone.

**Please do not:**
- look anything up, run the code, or open `data/pairs/test_*.csv` while labelling (they carry the categories and labels);
- edit the `query` or `list_name` columns, or reorder rows;
- go back and change labels after you see the report.

**Then** save the file (same name, same columns) and commit it, or send it to me. `python scripts/gold_report.py` prints agreement with the generator per group, with 95% Wilson intervals, and lists every disagreement.

**What it is for:** a sanity check of label noise in the generated pairs. With 50 pairs the overall agreement has an interval about 14 points wide, so it cannot prove the sets are clean. A pair you mark `different` stays in the test set (nothing is edited); it is reported as label noise. The slice is never used for tuning or selection (D-007).
