# Quarterly reporting guide

## Reference hierarchy and shape

Use the report the user identifies as the primary reference. When several prior fiscal-year manager summaries and a current-year summary are supplied, preserve their common first-person sections and use the more recent report for current conventions. Earlier-period dollars and accomplishments remain historical.

The established Markdown pattern uses the filename as the title:

```text
FY<yy> Q<q> Summary - <report owner>.md
```

Start with `## Go To Market` and an explicit reporting-period line. Match the prior reports' heading levels when editing. The following is a fallback outline, not a requirement to add every section:

```markdown
## Go To Market

Reporting period: <start>–<end> — <quarter or quarter-to-date>.

<First-person overview of priorities, contributions, and outcomes.>

### Team Engagement

<Relevant coverage and account-transition context; optional source-record metrics.>

### Strategic Go-To-Market Motions

<Evidence-backed patterns and personal contribution.>

#### Closed Deals/Revenue

<Clearly typed financial table with participation and inline citations.>

##### Active Pipeline and Revenue Signals — Not Closed

<Current status, contribution, next decision, and open dependencies.>

### Customer Health, QBRs, and In-Person Engagement

<Completed interactions separated from planned meetings.>

#### Corporate Citizenship

<Mentoring, team enablement, reusable tools, and support beyond mapping.>

#### Creating Raving Fans

##### <Account>

<Customer need → my work → supported outcome or remaining issue.>

### Development Areas and Next-Quarter Priorities

<Concrete learning and follow-through, not unsupported certification claims.>

### Source Coverage and Data Quality

<Exact cutoff, searched scope, format references, and material evidence gaps.>
```

Preserve an existing named-team heading when it is present in the user's report; do not require that same team name for another user or fiscal year. If the quarter is still open, label it quarter-to-date and use remainder-of-quarter priorities rather than claiming full-quarter completion.

## Deal table and reconciliation

Adapt the table to the available evidence. Useful fields are customer, opportunity ID, SR, revenue type, confirmed/reported closed value, workload credit if separately established, and Participation. Missing IDs stay missing; a registry match alone does not prove the linked opportunity closed.

Use one reconciliation row per opportunity/transaction, not one row per alias or note. Maintain separate states for:

- user-confirmed or booking-system-confirmed close;
- meeting-reported signed/closed agreement, pending reconciliation;
- proposal, budget, forecast, intended renewal, or consumption estimate;
- material cancellation/collection/retention risk.

An unlabeled “six-thousand-dollar expansion” in an internal conversation cannot be assigned to a customer merely because another account has a similar estimate. A signed renewal does not close a separate larger modernization pursuit for the same company. A POC credit grant is not purchased revenue.

Label a mixed new-plus-renewal subtotal as total closed contract value, not net-new revenue. If only reported agreements are available, label the subtotal accordingly and separate it from verified personal credit. An unknown total is not zero. If final close dates or credit attribution are unavailable, say what is missing rather than silently selecting a fiscal period.

## Account-contribution answer

For “Customer X closed for <amount>; what did I do?”:

1. Use the user's transaction fact as given, without assuming an unstated revenue type, final purchased configuration, or personal credit split.
2. Search verified customer aliases, relevant account-team notes, and earlier fiscal years when needed. Keep the requested activity window visible.
3. Return a short contribution summary and a few dated, cited bullets. Separate the report owner's role from specialist demonstrations, partner implementation, or customer-built POCs.
4. Offer a concise Participation paragraph suitable for the existing table. It should synthesize the same cited evidence, not introduce additional achievements.
5. Label pre-period contribution and any missing deployment/POC outcome. Do not edit the quarterly file unless asked.

## Completion checks

- Period and fiscal label agree, or the discrepancy is explicit; a refresh uses the new cutoff.
- All real customer claims resolve to readable source evidence; no ambiguous links or invented IDs.
- Historical references are visibly separated from current activity and financial recognition.
- No double counting, accidental forecast-to-close promotion, or unsupported net-new/workload arithmetic.
- No attendance, demo, partner action, or customer success is misattributed to the report owner.
- Source records, meetings, opportunities, and customers are not interchangeable metrics.
- Existing user edits and confirmed transaction corrections survive a refresh.
- The saved destination and file content are verified; no unrelated source files were modified.
