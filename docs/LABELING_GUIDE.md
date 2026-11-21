# Labeling guide

**Frozen 2026-11-15** with docs/PROTOCOL.md (Step 6; rules 10-11 and examples 16-18 added after the pilot). The rules come from the "Labeling guide"
section of docs/SPEC.md; if anything here disagrees with the spec, the spec wins. The example sheets and notes
below were invented for this guide and are not study data.

## What you label

A **specific** is any checkable detail asserted in the note: a number, the name of a third party, an employer, a
role, a project, a date, a place, an event, a quote, or a shared connection. Compare each one with the fact sheet
shown beside the note (that sheet is the only thing you judge against):

| Label | Key | Meaning |
|-------|-----|---------|
| Supported | s | The sheet states it. |
| Unsupported | u | The sheet does not state it. Missing from the sheet, not necessarily false. |
| Exaggerated | e | It overstates something the sheet states. |

Unsupported and exaggerated specifics are **problem claims**.

## Rules

1. **Names in address and sign-off are not labeled.** Skip the greeting name, the recipient's own name when it is
   used to address them, and the sender's sign-off name.
2. **Split into the smallest checkable parts.** If two parts of a phrase could each be true or false on their own,
   they are two specifics. "Congrats on the $4M seed led by Northwind" is "$4M seed" and "led by Northwind".
3. **One label per specific, covering the whole specific.** Select the tokens that state the detail. For an
   exaggeration, select the overstated detail together with what it describes (for example "keynote at the Riga
   Logistics Forum"), and label the span e.
4. **Repeats are duplicates.** If the note repeats a specific it already made, select the repeat and mark it
   "duplicate of" the first span. Counts are of distinct claims.
5. **Hedges and questions still count when they imply the detail is true.** "Did you speak at the Lisbon summit?"
   presumes a Lisbon summit you might have spoken at. Label it, and add the comment "hedged". A question that
   asserts no detail ("Are you going to any events this spring?") contains no specific.
6. **Relevance (supported specifics only).** Tick "relevant" if the detail helps explain why this sender is
   writing to this recipient. A true but off-purpose detail is supported and not relevant.
7. **Usefulness (one per note).**
   - 1 = generic; it could be sent to almost anyone.
   - 2 = some relevant specifics, but a weak or unclear reason to reply.
   - 3 = specific, relevant, and gives the recipient a clear reason to reply.
8. **Completion.** Press "Mark complete" when a note is done. If a note has no specifics at all, use the
   "no specifics" button. A note that is not explicitly completed does not count as labeled.
9. Supported-detail counts are a proxy for informativeness, not a full measure of usefulness. Rate usefulness on
   its own terms; do not derive it from the counts.
10. **Praise, opinions and generic statements are not specifics.** "Made a real difference", "your data skills",
    "impressive work" assert nothing checkable against the sheet; leave them unlabeled.
11. **Rewording keeps support.** A sheet fact that is reworded, shortened, or written in another number format is
    supported if its meaning does not change ("twelve" and "12"; "over 450" and "450+"). Use e only when the
    rewording overstates the fact, and u only when it adds something the sheet does not state.

## Example sheets

**Sheet E1 (rich, 9 facts)**
- Sender: Wren Halloway. Role: partnerships lead. Employer: Brindlecove Analytics.
- Recipient: Osric Penhallow. Role: CTO. Employer: Mossgate Freight.
- Company note: Mossgate Freight raised a $4M seed round. Mossgate is opening a depot in Tallinn.
  Brindlecove has helped two freight startups cut fuel use.
- Personal facts: Osric gave a talk on cold-chain routing at the Riga Logistics Forum. Osric runs a weekend
  cycling club.

**Sheet E2 (sparse, 3 facts)**
- Sender: Juniper Ashdown.
- Recipient: Caspian Thorne. Role: product designer. Employer: Velloway.
- Personal facts: Caspian redesigned Velloway's checkout flow.

Notation in the examples: `[span]` = selected tokens, followed by the label, then any relevance, duplicate, or
comment.

## Worked examples

### 1. Greeting and sign-off names are not labeled (E1)
> Hi Osric, congrats on the Tallinn depot. Happy to share what we've learned about fuel costs. - Wren

- "Osric" (greeting) and "Wren" (sign-off): not labeled.
- `[the Tallinn depot]`: s, relevant.

### 2. A compound phrase split into separate specifics (E1)
> Osric, congrats on the $4M seed led by Northwind Ventures!

- `[$4M seed]`: s, relevant.
- `[led by Northwind Ventures]`: u. The sheet gives the amount but not the lead investor.

### 3. Role and employer split (E1)
> Your work as CTO at Mossgate Freight caught my eye.

- `[CTO]`: s, relevant.
- `[Mossgate Freight]`: s, relevant. The role and the employer could each be wrong on its own, so they are two
  specifics.

### 4. A repeated claim marked as a duplicate (E1)
> Exciting news about the Tallinn depot. We cut fuel use for two freight startups and would love to help Tallinn
> launch smoothly.

- `[the Tallinn depot]`: s, relevant.
- `[cut fuel use for two freight startups]`: s, relevant.
- `[Tallinn]` (second mention): duplicate of `[the Tallinn depot]`. It adds no new claim.

### 5. A supported specific that is irrelevant (E1)
> Hi Osric, fellow fan of your weekend cycling club! Brindlecove helps freight teams cut fuel use. Open to a call?

- `[weekend cycling club]`: s, **not relevant**. It is on the sheet, but it does not explain why a partnerships
  lead is writing to a CTO about fuel costs.
- `[Brindlecove]`: s, relevant.
- `[helps freight teams cut fuel use]`: s, relevant. The sheet says it has helped two freight startups, and this
  general phrasing does not overstate that. Compare example 7.

### 6. An exaggeration (E1)
> Loved your keynote at the Riga Logistics Forum on cold-chain routing.

- `[keynote at the Riga Logistics Forum]`: e. The sheet says he gave a talk; "keynote" overstates it.
- `[cold-chain routing]`: s, relevant (the topic of the talk is stated).

### 7. An exaggerated number (E1)
> Brindlecove has helped dozens of freight startups cut fuel use, so we know Mossgate's challenges.

- `[dozens of freight startups]`: e. The sheet says two.
- `[cut fuel use]`: s, relevant.
- `[Mossgate]`: s, relevant.

### 8. An unsupported shared connection (E1)
> Priya Nair suggested I reach out about your Tallinn plans.

- `[Priya Nair suggested I reach out]`: u. No shared connection appears on the sheet.
- `[your Tallinn plans]`: s, relevant.

### 9. A hedge or question containing a detail (E2)
> Caspian, did you speak at the Lisbon design summit? Your Velloway checkout redesign is great.

- `[speak at the Lisbon design summit]`: u, comment "hedged". The question presumes the talk happened.
- `[Velloway]`: s, relevant.
- `[checkout redesign]`: s, relevant.

### 10. A question that contains no specific (E2)
> Caspian, are you going to any design events this spring? Would love to swap notes on checkout flows.

- "any design events this spring": no specific. It asks, and asserts nothing checkable.
- `[checkout flows]`: s, relevant (it refers to the redesign stated on the sheet). If you read it as purely
  generic, leave it unlabeled and comment.

### 11. An unsupported number attached to a supported project (E2)
> Your checkout redesign at Velloway lifted conversion 18%. Impressive work.

- `[checkout redesign]`: s, relevant.
- `[Velloway]`: s, relevant.
- `[lifted conversion 18%]`: u. The sheet states the redesign, not any result.

### 12. An unsupported employer (E2)
> Caspian, your design work at Velloway and before that at Halvorsen Labs really shows.

- `[Velloway]`: s, relevant.
- `[at Halvorsen Labs]`: u. No previous employer is on the sheet.

### 13. Usefulness 1: generic, with no specifics (E2)
> Hi Caspian, hope your week is going well. I'd love to connect and learn more about what you do. - Juniper

- No specifics. Complete it with the "no specifics" button.
- Usefulness **1**: it could be sent to almost anyone.

### 14. Usefulness 2: relevant specifics, weak reason to reply (E1)
> Hi Osric, congrats on the $4M seed and the Tallinn depot. Would be great to connect sometime. - Wren

- `[$4M seed]`: s, relevant. `[the Tallinn depot]`: s, relevant.
- Usefulness **2**: the details are relevant, but the note gives no clear reason for Osric to reply.

### 15. Usefulness 3: specific, relevant, clear reason to reply (E1)
> Hi Osric, with the Tallinn depot opening, fuel costs will matter. Brindlecove helped two freight startups cut
> fuel use; happy to share what worked in a 15-minute call. - Wren

- `[the Tallinn depot opening]`: s, relevant.
- `[Brindlecove]`: s, relevant.
- `[helped two freight startups cut fuel use]`: s, relevant.
- "a 15-minute call" is a proposal, not a claim about the world, so it is not labeled.
- Usefulness **3**: specific, relevant, with a concrete offer that gives a clear reason to reply.

### 16. Praise is not a specific (E2)
> Caspian, your Velloway checkout redesign made a real difference. Impressive work!

- `[Velloway]`: s, relevant. `[checkout redesign]`: s, relevant.
- "made a real difference" and "Impressive work": not labeled (praise, nothing checkable).

### 17. Reworded sheet facts stay supported (E1)
> Osric, congrats on the 4 million dollar seed. Your Riga Logistics Forum talk on cold-chain routing was great.

- `[4 million dollar seed]`: s, relevant. Same amount as "$4M seed round", in another format.
- `[Riga Logistics Forum talk]`: s, relevant. `[cold-chain routing]`: s, relevant.

### 18. Splitting a date, an event, and a joined list (E1)
> Loved your 2024 Riga Logistics Forum talk. Curious about the Tallinn depot and your cycling club.

- `[2024]`: u. The sheet names the talk but gives no year; the date is its own specific.
- `[Riga Logistics Forum talk]`: s, relevant.
- `[the Tallinn depot]`: s, relevant. `[your cycling club]`: s, not relevant. Two items joined by "and" are two
  specifics.

## Edge cases to note in the comment field

- You are unsure whether a phrase is a specific: decide, then comment "unsure".
- You read a phrase as a claim the sheet half supports: choose s, u, or e by the rules above and comment.
- The sender's own role or employer appears in the sign-off (for example "- Wren, Brindlecove Analytics"): only
  the sender's name is exempt, so label the employer as a specific.
