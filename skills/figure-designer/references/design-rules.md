# From editable figure to printed page

Treat the venue template and the scientific meaning as constraints.
Use the following defaults where the template leaves a choice.

## Check at the inserted width

- Size the canvas for its actual column. Estimate printed type as source
  type size × inserted width / exported width, using the same width units
  and measuring after cropping. A 12 pt tick on a 160 mm plot becomes
  6 pt at 80 mm. Reflow the legend or split panels before shrinking text.
- Inspect the compiled PDF at 100%. Compare the smallest ticks, subscripts,
  annotations and legend with the caption. Target a similar apparent size,
  usually around 8 pt or larger. Check the venue's minimum separately.
- Use a clear sans serif such as Arial or Helvetica for diagram and plot
  labels when free to choose. Keep math notation consistent with the paper.
  Use regular weight, sentence case, and strong text contrast.

## Make the comparison recoverable

- Give each series a direct label or an unambiguous legend key. Pair hue
  with markers, line style or position. Remove color and trace each
  series through crossings. Avoid a red/green distinction on its own.
- Label axes with quantities and units. Show the zero baseline for bars
  encoding magnitude. Label log axes and zooms. Align scales across
  panels or mark any change prominently. Include observed uncertainty
  when available and explain the statistic.
- Remove redundant titles, shadows, decorative gradients and 3D effects.
  Keep grid lines lighter than data. Use backgrounds only for grouping
  or quantitative encoding.
- For results, open the caption with the bounded finding. For a schematic,
  explain the operation and how to follow it. Define abbreviations or
  nonstandard marks locally. Mention the comparator, setting, sample
  selection or uncertainty when it changes interpretation.

## Check the whole page

- Give a central idea room across the available width. Pair panels only
  if reading them together answers one question. Include tick labels and
  titles when judging the central gap and alignment. Align the first
  lines of adjacent subcaptions.
- Follow the template for caption placement and size. The caption should
  sit visibly closer to its own figure or table than to unrelated prose.
  Check for clipped labels and unusually large gaps after typesetting.
- Locate a substantive text reference for each exhibit. Aim to keep
  results within about half a page of the first discussion when floats
  allow. A framing figure may lead the introduction. Scan neighboring
  pages for clumps of tables or examples separated from their discussion.

## Verify the export

Keep plots, diagrams and labels vector where supported. Export PDF
directly, or use the format the venue requires. For HTML/SVG print
directly to PDF and inspect the result for rasterized layers. Zoom in
and check text selection where applicable. A PDF suffix alone proves
nothing. Preserve original pixels in photographs, screenshots and model
outputs. Crop excess margins (for example, Matplotlib's
`bbox_inches="tight"`), then recheck width, arrowheads and outer ticks.
