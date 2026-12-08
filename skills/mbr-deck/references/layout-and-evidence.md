# MBR layout and evidence guide

## Reference inspection contract

Before writing slides, inventory:

- slide count, size/aspect ratio, and the example slide to duplicate;
- slide/master/layout relationships and inherited date, page-number, logo, and confidentiality elements;
- title/subtitle formatting, theme colors, fonts, font sizes, paragraph/bullet levels, and line spacing;
- quadrant borders and native text-box positions, margins, paragraph counts, and usable space;
- notes or source-register conventions already present.

The recurring example used in this workflow was a single 16:9 corporate slide with four bordered quadrants, a Georgia title, Oracle Sans headings, compact body bullets, and an inherited confidentiality footer. These are recognition cues, not permission to rebuild it loosely or force those fonts onto a different reference. Inspect the currently supplied deck rather than hardcoding a prior slide's object IDs, exact fonts, or dimensions.

## Four boxes, five content categories

When the example supports the established mapping, use:

| Quadrant | Content |
| --- | --- |
| Upper left | Trends |
| Upper right | GtM opportunities/discussions |
| Lower left | Risks: opportunity, execution, or feature gap |
| Lower right | Innovation and Health checks, as separately labeled content |

Follow a different explicit user/reference order when provided. Preserve all five requested concepts. Do not equate all risks with lowlights or all innovation with closed revenue.

A useful executive bullet contains the customer/theme, material change, and current implication or next step. A list of product names is not a trend; a long transcript summary is not an executive MBR.

Fit the highest-value evidence first. Keep enough of the original wording to preserve status, customer attribution, and commercial meaning. Do not strip “planned,” “proposed,” “reported,” “pending,” or “unverified” to save space when it changes the claim. Reduce the number of claims instead.

## Inline citations and speaker notes

Use a consistent compact marker, for example:

```text
Customer A — Architecture review completed; deployment approval remains open. [A 10/16; S04]
```

This is a synthetic style example, not a factual account assertion. Resolve `S04` in speaker notes to:

```text
Source ID: S04
Account: Customer A
Record date: YYYY-MM-DD
Event date: YYYY-MM-DD, or not separately established
Exact note title and source path/URL: ...
Supports: architecture-review completion and pending deployment approval
Qualification: recommendations were discussed; implementation is not established
```

For a bullet spanning two customers, cite the respective sources for both. Split a bullet when its marker becomes ambiguous. Keep customer names beside the claims they identify; an account name only in the source appendix is not enough to establish attribution on the slide.

For user-supplied closes or corrections, label the transaction evidence as direct user confirmation and keep the activity-note citations for participation. Do not imply the notes contain a final amount or opportunity ID they do not contain. Do not treat credit grants as purchased contracts or sum incompatible proposal, ARR, renewal, and workload-credit values.

Speaker notes should hold detailed qualifications, an exact source register, the reviewed scope/window, and material source gaps. A local filesystem path is useful inside the user's private deck but is not a publicly accessible source URL. Do not publish private paths, customer notes, or source decks to a public repository to make citations “shareable.”

## Important interpretation checks

- Use recurring customer aliases only when corroborated; distinguish similarly named accounts and separate opportunities at the same company.
- Compare a generated summary with its transcript when dates, identity, pricing, or completion status matter. Mixed-account internal meetings need claim-level attribution.
- A customer's planned target date is not the date the task happened. Internal prep and no-shows do not establish a completed customer interaction.
- Do not infer current legal/security findings or company-wide policy from an internal opinion. Keep sensitive risks neutral, attributed, and limited to what the source establishes.
- Missing evidence for a completed QBR or onsite is a coverage gap, not proof that the team did none. A previously mentioned onsite without a date cannot be assigned to the requested month.
- Keep current-month evidence distinct from earlier history and later developments, even when a report is prepared after month-end.

## Final artifact acceptance

Check the exported PPTX, not only an editor preview:

1. Render every final slide and inspect it at readable scale against the rendered reference.
2. Confirm borders, titles, body boxes, footer, and confidentiality text remain on-canvas and unclipped. A slightly wider inherited footer may be necessary to preserve its original wording if export changes wrapping; record any necessary deviation.
3. Check bullet geometry and header/body separation, citation contrast and font size, and actual font substitution in the render.
4. Verify file/package integrity and editable structure with the current presentation tools when available. If edits are limited to existing native text boxes, preserve native text rather than rasterizing the slide.
5. Resolve all source markers, confirm the selected month and source scope, and check that every status/amount is supported.
6. Save the final render/QA result locally. Deliver the final PPTX link; mention an unresolved source or render limitation explicitly rather than claiming a verified result.
