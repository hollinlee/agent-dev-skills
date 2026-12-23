# Experimental results

## Choose the representation by the question

| Reader's question | Form | Check |
|---|---|---|
| Which method leads at each budget, and by how much? | Compact table or aligned dot plot | Include the strongest comparator and any reversals. |
| How does a metric vary with an ordered parameter? | Line plot with measured points | Keep the true horizontal spacing and mark log transforms. |
| How large are the absolute quantities? | Rectangular bars from zero | Switch to dots for small differences near a large baseline. |
| Which points trade cost for quality? | Scatter plot | Label cost units and desirable directions. Keep dominated points visible. |
| Where are errors concentrated? | Heatmap | Use a sequential scale for magnitude, a diverging scale around a meaningful reference, and a labeled color bar. |
| How stable are repeated runs? | Individual observations, intervals or distribution plot | Identify the sampling unit, run count and interval definition where supplied. |
| What changes in the outputs? | Matched input and output grid | Use the same input, crop and display scale, label methods and show relevant failures. |

Start line and scatter plots slightly wider than tall unless scale or
geometry dictates otherwise. Choose round tick intervals that retain the
useful range. Use faint dashed guides if they help read values. Preserve
series identity across panels with the same markers and colors. Avoid
giving one method extra visual weight when leadership changes.

## Typeset a comparison table

- Group only comparable settings. Show units, metric direction and
  evaluation conditions. Distinguish missing entries from zero and say
  what the missing marker means.
- Omit vertical rules by default. Use a few horizontal rules at meaningful
  group boundaries, enough row spacing, consistent widths for similar
  metrics and headers centered over their values. Align decimal places.
- Choose precision from measurement quality and the comparison. Compare
  underlying values before rounding. If rounding conceals a meaningful
  difference, show sufficient justified precision or explain it. Never
  imply a unique winner from indistinguishable displayed values.
- Emphasize only the best comparable entries in each metric, respecting
  whether lower or higher is better. Treat ties consistently. Leave
  descriptive columns unranked. Boldface alone carries no significance test.

### Worked example with illustrative data

| Method | Accuracy (%) ↑ | Latency (ms) ↓ |
|---|---:|---:|
| Full search | **84.0** | 46 |
| Shortlist | **84.0** | **21** |
| Early exit | 82.5 | **21** |

Caption for this example: “Shortlisting matches the highest reported
accuracy and ties early exit for the lowest latency on the test split.
All three methods ran on the same device at batch size one. Bold entries
mark the best observed values in each column, including ties.”

These conditions belong to this example only. With actual data, confirm
the setup before comparing latency, and distinguish equal reported
scores from a statistical equivalence claim.

## Reproduce the result

Generate tables and plots from the same recorded inputs. Keep the mapping
between method IDs and displayed names, precision, units, colors and
markers in one place. Before export, check a best value, a tie or exception
and a missing cell against the raw data where present. Recheck captions
and prose after any rerun.
