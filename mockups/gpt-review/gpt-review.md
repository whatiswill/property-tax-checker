<!-- model: gpt-6.3-astra -->
# Product review: Fair Assessment Check — Ohio complaint builder

## Overall verdict

**This is a substantial improvement to the $39 product. I would keep the feature, but I would make several corrections before selling it as a completed complaint answer sheet.**

The feature addresses one of the biggest obstacles for an ordinary homeowner: translating the information they have into something they can actually file with the Board of Revision. A list of comparable sales is useful; a guided process that helps someone get from those sales to a completed complaint is considerably more useful.

The approach of generating an answer sheet rather than an unofficial substitute for DTE 1 is particularly good. So is keeping the requested value entirely in the owner's hands.

My biggest concerns are not that you are helping people fill out a form. They are that the product currently:

- Asks about the property's condition **today**, rather than on the relevant valuation date.
- Converts some answers into stronger factual assertions than the homeowner actually made.
- Does not adequately handle several important DTE 1 questions.
- Produces a statement that claims evidence is enclosed without establishing that it is.
- Shows a calculated, property-specific dollar figure that looks very much like a suggested valuation.
- Does not help the sample homeowner explain the most obvious question the board will have: **Why are you asking for $540,000 when you paid $560,000?**

Those are fixable problems, not reasons to abandon the feature.

### My ratings as a demanding reviewer

| Area | Rating | Assessment |
|---|---:|---|
| Usefulness to the buyer | 9/10 | Solves a real problem that public records alone do not solve |
| Plain language | 8/10 | Generally very accessible |
| Phone usability | 7/10 | Clean, but too much scrolling and some cramped output |
| DTE 1 completion assistance | 6/10 | Good foundation; several missing distinctions |
| Quality of evidence preparation | 6/10 | Needs a clearer connection between evidence and requested value |
| Factual reliability of generated text | 6/10 | Makes some unconfirmed assertions |
| Self-help boundaries | 7/10 | Sensible structure, with avoidable risks |
| Value for $39 after corrections | 9/10 | A credible, useful self-help product |

**Scope of this review:** I have reviewed the supplied text and all three screenshots against Ohio's general Board of Revision framework, including the issues governed by R.C. 5715.19, 5715.13, 5715.20, 5717.01 and 5717.05. I cannot retrieve and compare the live state PDF or current county rules in this session. Consequently, I distinguish substantive problems visible in your product from form-specific details that should be checked against the actual Rev. 12/22 PDF before release. In particular, I would not treat this review as certification that every printed line, attachment requirement, or 2027 filing rule is current.

---

# 1. What is wrong, confusing or likely to weaken a complaint?

## A. The biggest substantive error: condition as of today

**Priority: Critical**

Current question:

> Tick anything that is true today. A drive-by and the auditor's records often miss these.

This is the most important wording change in the entire questionnaire.

For a tax year 2026 valuation complaint, the relevant valuation date is January 1, 2026. A homeowner completing this packet in March 2027 could be describing a roof damaged in September 2026, a basement that flooded in February 2027, or a furnace that failed last week.

That can produce a perfectly truthful statement about the property's current condition that does not establish its condition on the valuation date.

It may also make the homeowner look poorly prepared when questioned.

### Replace with:

> **What was the home's condition on January 1, 2026?**
>
> Check problems that existed on that date, even if you have since fixed them. Do not include damage or problems that first happened later.

Under the repair estimate field:

> Estimates can be newer, but they should relate to problems that already existed on January 1, 2026.

Under the optional condition description:

> Describe what was wrong, when you noticed it and anything you have that shows the problem existed on January 1, 2026.

That is excellent practical preparation for a hearing without advising someone what value to request.

I would also remove:

> A drive-by and the auditor's records often miss these.

It is unnecessarily adversarial and nudges the homeowner toward assuming the auditor missed something.

Use:

> Some problems may not be apparent from the public property record.

---

## B. Your purchase question is not the same as the form's sale question

**Priority: High**

Current:

> Did you buy this home on or after January 1, 2023?

Generated answer:

> Line 10: sold in the last 3 years?

Those are not equivalent questions.

There are several problems:

1. A property can have been sold without the current owner being the purchaser in that sale.
2. A deed transfer is not necessarily a sale.
3. A property can have been sold more than once.
4. January 1, 2023 is potentially more than four years before a complaint filed in March 2027.
5. The person may have inherited the property or received it through a trust, divorce, gift or family transfer.

The same date problem affects the listing and improvement questions.

I would not silently convert the printed form's “last three years” into a fixed January 1, 2023 cutoff without confirming that interpretation in the applicable form instructions.

### Replace with:

> **Has the property been sold in the last three years?**
>
> Include the sale when you bought it, if it falls within this period. A gift, inheritance or name change on a deed is not necessarily a sale.

Options:

- Yes
- No
- I'm not sure

Then:

> **Was this the sale when you bought the home?**

If yes, use “I bought.” Otherwise, use “The property sold.”

If the auditor has a recorded transaction, present it as a record to confirm:

> **The county records show this sale**
>
> June 14, 2024 — $560,000
>
> Is this information correct?
>
> - Yes
> - No, let me correct it
> - This was not an ordinary purchase
> - I'm not sure

A public sale record should not silently become a sworn assertion by the homeowner.

### Important implementation distinction

You can still ask about an older purchase if it is potentially relevant evidence. Just keep that separate from the mandatory three-year disclosure on the form.

A sale may be worth discussing without necessarily being within the disclosure period, and vice versa.

---

## C. The open-market question is doing too much

**Priority: High**

Current:

> Was it an open-market sale between people who were not related, and not a foreclosure, auction or short sale?

This is difficult to answer accurately because it bundles several different facts into one yes/no response.

A homeowner could reasonably wonder:

- What counts as open market?
- Does buying directly from an unrelated seller count?
- What about an estate sale?
- Does a bank-owned property count?
- Is an auction automatically excluded?

In Ohio, whether a transaction is sufficiently voluntary and representative of the market can involve the circumstances of the sale. Particular labels should not automatically settle that question in your software.

It is especially important not to treat “No” as meaning the transaction should disappear from the complaint.

### Replace with:

> **Which describes the sale?**
>
> - An ordinary purchase from an unrelated seller
> - A purchase from a relative or someone connected to me
> - A foreclosure, sheriff's sale or auction
> - A short sale or bank-owned property
> - Something else
> - I'm not sure

For an ordinary purchase, add:

> **Were both you and the seller free to agree on the price and walk away from the sale?**
>
> Yes / No / I'm not sure

Optionally:

> Was the home offered to other buyers, such as through a real estate listing?

This is better than asking a homeowner to make a legal determination about an arm's-length transaction.

The generated statement can accurately describe what happened without declaring the legal effect.

For example:

> I bought the property from an unrelated seller for $560,000 on June 14, 2024.

If separately confirmed:

> The property was publicly listed for sale.

Those are facts. The board can evaluate them.

---

## D. “No listing” may contradict the sample's own purchase

**Priority: High**

The sample says the buyer acquired the property in an open-market transaction in June 2024 but also says:

> Line 11: listed for sale in the last 3 years? No

That is possible. It is not necessarily contradictory. But many ordinary buyers will interpret the listing question as:

> Have **I** tried to sell the house since I bought it?

They may overlook the listing that led to their purchase.

Your heading makes that more likely:

> 3. Since then

But the questions underneath use a different time period.

### Replace the heading with:

> **3. Sales listings, improvements and other records**

Replace the question with:

> **Has the home been listed for sale in the last three years?**
>
> Include the listing when you bought it, even if you have never listed it yourself.

If yes, collect the relevant listing information, including dates and asking price, and explain what supporting listing documents the form requests.

For the sample, this answer needs deliberate reconfirmation.

---

## E. The improvements question should concern the property, not just the current owner

**Priority: Medium-high**

Current:

> Did you finish an addition, remodel or other improvement since January 1, 2023?

This excludes work completed by somebody else before the current owner acquired the property.

It also does not differentiate between work before and after the valuation date.

### Replace with:

> **Has the property had an addition, remodel or other improvement in the last three years?**
>
> Include work done before you bought it, if you know about it.

On Yes:

- What work was done?
- When was it completed?
- What did it cost, if known?
- Was it complete on January 1, 2026?

Use the answers that the official form requires and keep the rest available for the owner's statement.

Do not rewrite a homeowner's $40,000 renovation as a $40,000 increase in market value. You are not currently doing that, which is good.

---

## F. The appraisal question does not answer line 13

**Priority: High**

Current:

> Do you have an appraisal of the home by an Ohio-licensed appraiser?

Generated line:

> Line 13: appraiser's report or testimony? No

Possessing an appraisal and intending to present an appraiser's report or testimony are different things.

Examples:

- The homeowner has a mortgage appraisal but does not plan to submit it.
- The homeowner has ordered an appraisal but does not yet have it.
- The homeowner plans to have an appraiser testify.
- The homeowner possesses an appraisal from 2021 that has little relevance to January 2026.

### Use two questions

> **Do you have an appraisal of the property?**
>
> Yes / No / I've ordered one

If yes:

> What date does the appraisal give the value for?

This is the appraisal's **effective date of value**, not necessarily the date the report was written.

Then:

> **Do you plan to give the board an appraiser's report or have an appraiser testify?**
>
> Yes / No / Not decided yet

Use the second answer for line 13, subject to the exact printed wording.

If undecided, mark the line:

> **Needs your answer before filing.**

Never convert an undecided answer to No.

---

## G. Prior complaints need a much stronger safeguard

**Priority: Critical**

Current:

> Have you already filed a complaint on this home since the county last updated values?

This is probably the question most likely to identify a potential statutory filing problem.

Ohio generally restricts repeat complaints by the same filer concerning the same parcel during the same interim period, subject to specified exceptions. The precise circumstances and timing matter.

“Since the county last updated values” is not particularly clear to a homeowner. Counties can change values for a variety of reasons besides a countywide reappraisal or triennial update.

A homeowner may also have filed a complaint for a previous tax year after the county announced new values.

### Replace with:

> **Have you already filed a property value complaint on this parcel during the current countywide valuation period?**
>
> A complaint means a formal filing with the Board of Revision, not just a call or message to the auditor.
>
> - No
> - Yes
> - I'm not sure

Where you have verified county-specific information, make it concrete:

> For this county, the current period covers tax years [year] through [year].

If the answer is Yes, ask which tax year and identify the exceptions listed on the official form, using its actual wording.

The statutory exceptions generally concern qualifying subsequent transactions, casualty-related loss, substantial improvements and certain occupancy changes, with relevant timing conditions. Do not simplify these into a general “something changed” test.

### Display a prominent warning on Yes or Unsure:

> **Check the repeat-filing rule before you file.**
>
> Ohio limits repeat complaints on the same property during a countywide valuation period. A second complaint may be dismissed unless an exception applies.
>
> Read line 14 and its instructions on the official form. If you are unsure, contact the Board of Revision about its filing procedure or ask an Ohio attorney.

Do not automatically choose an exception based on other answers.

**I would treat this as a completion blocker, not a small footnote.** The user can still access and print the rest of their purchased packet.

---

## H. The property condition checkboxes are too ambiguous

**Priority: Medium-high**

Current:

> The roof needs replacing or major repair

> Water in the basement, leaks or mold

> The furnace, wiring or plumbing needs replacing

> The kitchen and bathrooms are original or badly dated

A single check can mean several different things.

The resulting statement is correspondingly vague:

> The roof needs replacing or major repair and the kitchen and bathrooms are original or badly dated.

That sounds like someone copied a checklist, not like an owner describing their property.

The word “or” is particularly unhelpful at a hearing. Does the roof need to be replaced, or does it need a repair? Which bathroom is original? Is there actual mold or just a leak?

### Better checkbox structure

Use the checkboxes to identify categories, not to generate final allegations.

> **Which parts of the home had problems on January 1, 2026?**

- Roof
- Foundation or structure
- Basement, water or leaks
- Heating or cooling
- Wiring or plumbing
- Kitchen
- Bathrooms
- Other parts of the home
- Location or nearby surroundings

When selected, open a small field:

> **What was wrong with the roof?**
>
> For example: The roof leaked over the back bedroom. A contractor recommended replacement.

For a kitchen:

> **What was outdated or damaged?**
>
> For example: The cabinets, countertops and flooring were original to the house.

Keep this optional, but make clear that an owner description is more useful than a category alone.

This also improves your self-help position: the homeowner supplies the substantive assertions.

---

## I. Repair costs are not automatically reductions in market value

**Priority: High**

Current:

> Total of written repair estimates, if you have them

There is nothing inherently wrong with collecting this.

The danger is that homeowners will infer a straightforward subtraction:

> Purchase price minus repair estimates = requested value.

That is not a reliable rule for determining market value.

Some defects may already have been reflected in the sale price. Some estimates may concern optional upgrades. Some may be competing quotes for the very same repair.

### Replace with:

> **Estimated cost to repair these problems, if you have written estimates**
>
> $________
>
> Do not add together competing quotes for the same work. Repair costs are evidence of condition, not necessarily a dollar-for-dollar reduction in market value.

Optionally:

> What work do the estimates cover?

In the sample, the board will reasonably want to know whether the $14,500 concerns a roof replacement, kitchen work, or both.

If you collect it, collect enough context to make it useful.

---

## J. Your answer sheet overstates what it is

**Priority: High**

Current heading:

> Your form DTE 1, filled in from your answers

But it is not actually the state form.

You explain this immediately below, which helps, but the heading can still create an avoidable misunderstanding.

### Replace with:

> **Your DTE 1 answer sheet**
>
> Use these answers to complete the official complaint form. This page is not the form and cannot be filed in its place.

Then retain your instructions for online and paper filing.

This distinction should also appear on the cover.

Replace:

> your complaint form (DTE 1), filled in from your answers

With:

> a line-by-line answer sheet for the official DTE 1 complaint form

It is still a strong selling point. It is simply more accurate.

---

## K. Lines 1–5 should actually be line by line

**Priority: High**

Current:

> Lines 1 to 5: owner and contact

This is an aggregate answer, not line-by-line completion assistance.

For someone intimidated by government paperwork, this is exactly where the convenience matters. They should not have to work out where Pat Example, the phone number and email go.

I would mirror the official printed form's individual labels and subfields exactly, including which fields are not applicable.

For example, the presentation should look like:

| Official field | Your answer |
|---|---|
| Owner's name | Pat Example |
| Owner's mailing address | 14 Demo Pine Ct, Demo City, OH [ZIP] |
| Telephone | 614-555-0100 |
| Email | pat@example.com |
| Complainant, if not the owner | Not applicable — filing as owner |
| Agent or representative | Not applicable — no agent |

Use the real line numbers and order from the PDF, rather than relying on the illustrative order above.

### Also, your mailing address is incomplete

The sample contains:

> 14 Demo Pine Ct, Demo City

That lacks the state and ZIP code.

Even allowing for demonstration data, the product needs to be designed around a complete mailing address.

Replace:

> Mailing address  
> Leave blank if it is this home.

With:

> **Where should the board mail your notices?**
>
> ☑ Same as the property address
>
> 14 Demo Pine Ct  
> Demo City, OH [ZIP]

Unchecking it opens the mailing address fields.

Because important notices and appeal rights depend on receiving correspondence, this is more than a cosmetic improvement.

---

## L. Confirm ownership and the identity of the person signing

**Priority: High**

Current:

> Owner name(s), exactly as on the deed

Generated:

> You are the owner filing for yourself

The second statement is not established by the first question.

A buyer might be completing this for a spouse, elderly parent, family trust, rental LLC or deceased relative's estate.

### Add a short opening question:

> **Are you named personally as an owner on the deed?**
>
> - Yes, I own it by myself
> - Yes, I own it with someone else
> - No, it is owned by a trust, company or estate
> - No, I am helping someone else
> - I'm not sure

For the first two options, continue.

For the remaining options:

> **This answer sheet is designed for an individual owner filing for themselves.**
>
> Ohio has rules about who may file or represent another owner. Check the official form and the board's instructions before using these answers.

This is a sensible product boundary. It need not claim that every other person is prohibited from filing.

Ohio permits certain non-owner filings in specified circumstances. But supporting every possible filer is not necessary for a $39 homeowner product.

I would also change the broad cover statement:

> The owner of the home, or the owner's spouse, can file and speak at the hearing without a lawyer.

To:

> An individual owner can generally file and speak for themselves. Ohio also allows certain other people to file in specified circumstances. This packet is designed for owners filing for themselves.

This avoids conflating permission to initiate a complaint with the full scope of permissible representation at a hearing.

---

## M. Line 8: the sample arithmetic is correct, but the directions require care

**Priority: High**

The sample correctly calculates:

| Item | Amount |
|---|---:|
| Owner's requested full market value | $540,000 |
| Auditor's full market value | $595,800 |
| Requested decrease | $55,800 |
| Corresponding change at 35% | $19,530 |

The direction to use full market value rather than the 35% taxable value is helpful, assuming it matches the official fields being completed.

I would format the applicable fields as:

> **A. Your opinion of full market value:** $540,000  
> **B. Auditor's current full market value:** $595,800  
> **C. Requested change:** −$55,800 (decrease)

The explicit minus sign helps when users copy into a field asking for a signed amount.

### Remove this sentence:

> If the form asks for land and building separately, copy the auditor's split from the auditor's site.

Why? Because the auditor's land and building values add up to the auditor's value, not necessarily the homeowner's requested value.

Suppose the auditor has:

- Land: $100,000
- Building: $495,800

Copying that allocation does not produce a requested value of $540,000.

You should not invent an allocation on the homeowner's behalf either.

Replace with:

> Use the total full market value in the fields shown. If your county's form asks for separate land and building amounts that are not shown here, follow its instructions or ask the board how to complete those fields.

Most importantly, conduct a literal field-by-field check against the official line 8 layout. The words “Total column” and the conditional reference to land and buildings suggest your implementation may be trying to accommodate several versions at once.

Give users the exact answer for the supported official version and distinguish county variations.

### Make the auditor's value editable

The cover says:

> If the auditor's website or your tax bill shows a different 2026 value, use that number.

But the screenshot does not show a way to change it.

That is a serious functional inconsistency.

Add:

> **Auditor's full market value for tax year 2026**
>
> $595,800 · Change
>
> Check the tax year and use the full market or appraised value, not the taxable value.

If changed, recalculate every dependent figure and sentence.

Do not leave the cover, line 8, statement and hearing outline showing different numbers.

---

## N. Line 10 should distinguish required form information from evidence suggestions

**Priority: Medium-high**

Current:

> Yes. Sold on Jun 14, 2024 for $560,000. Attach the closing statement, purchase contract and deed.

This combines the answer with an instruction, and it may lead the customer to think a purchase cannot be disclosed without possessing all three documents.

I would split it:

> **Answer:** Yes. June 14, 2024 — $560,000.
>
> **Purchase documents:** Check the official line 10 instructions. Gather the closing statement, purchase contract, deed and any other sale information the form requests.

Audit the exact instruction for any additional required information about the sale, parties, financing or terms. If the form calls for it, collect it or explicitly flag it for completion.

The product should distinguish:

- Information required on the complaint.
- Attachments the printed instructions call for.
- Additional evidence that may help.

Do not merge those categories into a single generic checklist.

---

## O. Line 15: make the instruction owner-specific

Current:

> Leave blank: it is for local governments, not homeowners.

For your intended individual-owner path, the practical result may be appropriate. But the explanation is broader and less precise than necessary, particularly given Ohio's rules concerning particular types of complainants.

Use:

> **Not applicable to an individual owner filing about their own property. Leave blank.**

Only use that instruction after confirming the individual-owner path and the applicable line on the official form.

---

## P. Notarization instructions are inconsistent

**Priority: Medium-high**

You currently say all of the following:

> Some require a printed form to be notarized.

> Sign and date it yourself in front of a notary, not before.

> Unless your board says otherwise, sign it in front of a notary.

> Then check every line, sign it yourself in front of a notary, and file it.

These are not consistent instructions, especially for e-filers.

### Use one consistent version throughout:

> **Filing on paper?** The state form has a notary section. Follow the board's instructions and wait to sign until you are with the notary if notarization is required.
>
> **Filing online?** Follow the board's electronic signature and verification instructions.

I would use the actual declaration from the official form rather than loosely paraphrasing it as a penalty-of-perjury statement if that legal characterization has not been verified for the particular version.

A safe universal reminder is:

> You are responsible for the accuracy of the complaint. Check every answer before signing.

---

## Q. The statement claims documents are enclosed when they may not be

**Priority: High**

Current:

> I rely on the evidence listed below, which is enclosed:

Then:

> My purchase of the property ... closing statement, purchase contract and deed

> Dated photos and repair estimates showing the property's condition

But the user has not said:

- They have the deed.
- They have the purchase contract.
- They have the closing statement.
- They have dated photographs.
- They intend to submit all those things.
- They have enclosed them.

This is an avoidable false-statement generator.

It is particularly problematic in a paid product that encourages a homeowner to sign the result.

### Add an attachment selector:

> **What will you submit with your complaint?**
>
> Check only the documents you actually plan to include.

- Closing statement
- Purchase contract
- Deed
- Sale listing information
- Exhibit 1 — selected property sales
- Appraisal report
- Photos
- Written repair estimates
- Documents correcting the auditor's record
- Other

Then generate only the checked entries.

I would still distinguish an intent to include evidence from actual enclosure.

Use:

> **Supporting documents submitted with this statement:**

Immediately before printing:

> Check that every document listed below is included. Uncheck anything you are not submitting.

When nothing is selected, omit the entire section.

Do not automatically add photographs merely because someone checked a condition problem.

---

## R. Delete the automatic inspection invitation

Current:

> The auditor's staff are welcome to view the property.

I would remove this entirely.

The homeowner has given no indication that they are willing to invite someone into their property. There may be tenants, accessibility issues, safety issues or practical concerns about scheduling.

There is no need to volunteer this in every statement.

If you believe customers want it, make it optional:

> ☐ I would like my statement to say that I am available to arrange a property inspection.

Generated sentence:

> I am available to arrange a property inspection if the board would like one.

Do not imply that checking or not checking this box determines whatever inspection rights or obligations otherwise apply.

---

## S. The statement is not actually signed

Your screenshots show a signature space and the typed name Pat Example.

That is sensible, but it is a **statement ready for signature**, not a signed statement.

Use:

> Your owner statement, ready to review and sign

On the statement itself:

> Owner's signature: ____________________  
> Date: ____________________

Do not let the buyer mistake the printed name for their signature.

---

# 2. What questions are missing? Which should go?

I would separate the questionnaire into two types of information:

1. **Information needed to complete the official form.**
2. **Optional information that strengthens the owner's statement and evidence.**

Currently those are mixed together. That makes optional questions feel mandatory and sensitive form questions look like ordinary preference settings.

## Questions I would add

| Question | Why it matters | Priority |
|---|---|---|
| Are you personally named as an owner on the deed? | Identifies unsupported filing situations | Essential |
| Is the auditor's tax year and full market value correct? | Prevents an incorrect line 8 throughout the packet | Essential |
| Is this the correct parcel number and property address? | Avoids filing against the wrong parcel | Essential |
| Does the home consist of more than one tax parcel? | Important for homes with adjoining lots or separate parcels | Essential |
| Where should the board mail notices, including ZIP code? | Ensures receipt of hearing and decision notices | Essential |
| Was the property sold during the relevant period, rather than just “did you buy it”? | Mirrors the form's disclosure more accurately | Essential |
| Which listed sale details did you confirm? | Avoids blindly adopting auditor data | Essential |
| Will you present an appraisal or appraiser's testimony? | Directly answers the appraisal question | Essential |
| What tax year was the earlier complaint for? | Helps identify repeat-complaint concerns | Essential if applicable |
| Did these condition problems exist on January 1, 2026? | Keeps evidence relevant to the valuation date | Essential |
| What evidence will you actually submit? | Prevents false enclosure statements | Essential for statement |
| Why does your requested value differ from your recent purchase price? | Prepares owner for an obvious board question | Highly useful |
| What do your repair estimates cover? | Makes cost evidence understandable | Useful |
| Which comparable sales have you reviewed and want to use? | Prevents reliance on bad matches | Highly useful |
| What facts explain the requested value? | Produces a much stronger owner-authored statement | Highly useful |

### The multiple-parcel issue deserves special attention

A homeowner might have a house on one parcel and an adjoining side lot on another. A sale could include both even though the auditor data shown in your packet concern only one.

A $560,000 sale covering two parcels should not silently be compared with a $595,800 value for one parcel as though the interests were necessarily identical.

Add:

> **Did the purchase include any other property or tax parcels?**
>
> For example, a separate lot, garage parcel or adjoining land.
>
> Yes / No / I'm not sure

If yes or uncertain:

> Your purchase price may cover more than the parcel shown here. Check the deed and county records before using that price as evidence for this parcel.

Do not automatically apportion the consideration.

---

## Questions I would remove or move

### 1. Remove “Date you filed your complaint, once you have” from the primary flow

This is an odd question immediately before the print button on a form intended to help someone prepare to file.

The homeowner has not filed yet.

Move it into a separate optional section:

> **After you file**
>
> Filing date: ______  
> Complaint number: ______  
> Hearing date: ______  
> Evidence deadline: ______

That could become a useful post-purchase tracking feature without collecting unnecessary information during the main workflow.

---

### 2. Replace “What the home is”

Current:

> What the home is (form line 7)

Replace:

> **How is the property mainly used?**
>
> For example: single-family house, condominium or two-family house.

The form asks about principal use. Your wording is understandable, but this is more precise.

A dropdown with an Other option would be easier than an unrestricted text field for most customers.

---

### 3. Remove unnecessary yes/no questions where a selection can do two jobs

For example, instead of:

> Use the recent sales of similar homes (Exhibit 1) as part of your evidence?

And elsewhere asking what documents are included, use:

> **Which sales do you want to include in Exhibit 1?**

Then derive whether Exhibit 1 appears in the statement from that selection.

---

### 4. Stop making lack of information equivalent to No

This is an implementation issue I cannot establish from the screenshots alone. The submitted example has lots of No selections.

If those are customer-entered answers, fine.

If they are default selections, change that immediately.

A household that simply skips a question must not end up declaring:

- No earlier complaint.
- No listing.
- No sale.
- No improvements.
- No planned appraisal.

For form disclosures, use an unanswered state and, where appropriate, “I'm not sure.”

---

# 3. Does generated line 9 read well and stay within the owner's own facts?

## My assessment: understandable, but not yet good enough

Current generated text:

> I bought the property on Jun 14, 2024 for $560,000 in an open-market sale between unrelated parties. 3 similar homes near mine sold in the last two years, for a median of $197 per finished square foot (Exhibit 1). The auditor's value of my home is $235 per finished square foot. The home has problems the auditor's record may not reflect: the roof needs replacing or major repair and the kitchen and bathrooms are original or badly dated. Written repair estimates total $14,500.

There are six issues here.

### 1. It is longer than it needs to be

The printed form has limited space. Some county e-filing systems also have character limits.

This much text may be awkward to transfer.

### 2. It sounds generated

These phrases give it away:

> 3 similar homes

> for a median of

> replacing or major repair

> original or badly dated

They read like structured questionnaire output rather than a homeowner explaining their circumstances.

### 3. Some statements are your conclusions

> 3 similar homes near mine

The software selected them. The owner has not confirmed that they are genuinely comparable.

> The auditor's record may not reflect

The owner has not necessarily reported an error or omission in the record.

These are not outrageous claims, but they are more than a literal transcription of the answers.

### 4. It contains no relevant condition date

This is the substantive problem already noted.

### 5. It does not explain the requested $540,000

It lists a purchase at $560,000, some substantially lower-priced comparable sales and $14,500 of repair costs.

But it does not explain how the homeowner reached $540,000.

The board may ask:

> You bought the property in June 2024 for $560,000. What happened between then and January 2026 that makes you believe its market value was $20,000 lower?

That is an obvious and entirely fair hearing question.

The homeowner might have a very good explanation. The questionnaire just does not ask for it.

### 6. It may encourage double counting

If the kitchen was already dated and the roof was already defective when the homeowner bought the property, those conditions may have influenced the purchase price.

The owner should think about that before treating them as a separate reduction below that price.

Your software should not draw a conclusion either way.

---

## Recommended line 9 for the sample

Assuming the owner confirms the condition on the valuation date and selects the listed sales:

> I bought the property for $560,000 on June 14, 2024. On January 1, 2026, the roof needed work and the kitchen and bathrooms were dated. I have written repair estimates totaling $14,500. I also refer to the three property sales in Exhibit 1.

This is shorter, more natural and more clearly limited to facts the owner can confirm.

I would generate a separate requested-value sentence only if useful:

> My opinion of the property's market value on January 1, 2026 is $540,000.

It need not be repeated in every field when line 8 already gives the amount.

### Even shorter version for restricted form space

> I rely on my June 2024 purchase for $560,000, the property's condition on January 1, 2026, written repair estimates of $14,500 and the sales in Exhibit 1. See my attached statement.

Only generate “See my attached statement” when the owner actually intends to include the statement and the county permits an attachment.

If the county requires more detail in the reasons field, the longer version is preferable.

---

## Add one question that materially improves line 9

Under the value field, after the requested value is entered:

> **What led you to the value you entered?**
>
> In your own words, explain the facts you relied on. If you recently bought the home, explain any difference between the purchase price and the value you entered.
>
> [Text box]

For the sample, because $540,000 is lower than $560,000, show:

> You entered $540,000. You bought the home for $560,000 in June 2024.
>
> The board may ask why your January 2026 opinion is lower. Is there anything you want to explain?

This is very useful without steering the homeowner toward any amount.

Do not generate an explanation for them.

Do not suggest that they claim the market declined, that defects were undisclosed, or that a roof problem developed after purchase. Let them supply those facts if true.

If they have no explanation, that is useful information for them to discover before filing.

---

## Recommended full owner statement

Here is the version I would want the sample to produce, **assuming all the underlying facts and listed attachments have been confirmed**.

---

**Date:** ____________________

**Demo County Board of Revision**

**Re: Owner's statement — tax year 2026 complaint**

Property: 14 Demo Pine Ct, Demo City, OH [ZIP]  
Parcel: DEMO30

Dear Board Members,

I own the property identified above. The auditor's full market value for tax year 2026 is $595,800. My opinion of its market value on January 1, 2026 is $540,000.

I bought the property from an unrelated seller for $560,000 on June 14, 2024.

On January 1, 2026, the roof needed work and the kitchen and bathrooms were dated. I have written repair estimates totaling $14,500.

I also reviewed the three property sales listed in Exhibit 1.

*[Include the owner's own explanation of the requested value here, if provided.]*

**Documents submitted with this statement:**

- Closing statement
- Purchase contract
- Deed
- Exhibit 1 — property sales
- Dated photographs
- Written repair estimates

Sincerely,

Signature: ______________________________

Pat Example  
614-555-0100  
pat@example.com

---

The italicized instruction above is a template instruction, not something to print on the finished statement.

This version is intentionally restrained. There is no legal argument, no demand for a particular evidentiary treatment, no automatic allegation that the auditor made a mistake and no unsupported inspection invitation.

I would happily pay for software that helped me produce this.

---

## A specific editing problem to solve technically

You say:

> Built from your answers. Edit it freely.

That raises an important product question:

**What happens when the homeowner edits line 9 and then changes a previous answer?**

For example:

1. They enter $14,500.
2. They edit line 9 by hand.
3. They realize one estimate overlaps another.
4. They change the total to $9,500.

Does the text still say $14,500? Or does their careful manual edit disappear?

Either outcome is bad.

Use two states:

- **Generated from your answers**
- **Edited by you**

When an upstream answer changes after a manual edit:

> **Your answers have changed.**
>
> Your edited reasons may need updating.
>
> [Review updated draft] [Keep my wording]

Never silently overwrite manually written text.

Also make it explicit whether the edited reasons are reused in the owner statement.

> Changes you make here will also appear in your owner statement.

This matters because an inconsistency between the complaint and statement can undermine credibility.

---

# 4. Is the reference panel fair, or does it steer the owner toward a number?

## Short answer: it does steer the owner

Current:

> **What the records and your answers show**
>
> Auditor's value: $595,800  
> Your purchase: $560,000, Jun 14, 2024  
> Nearby sales at their median rate, for your home's size: $499,789 (Exhibit 1)

The first two entries are records of actual amounts.

The third is different.

It is a calculated dollar figure for the subject property, derived from a small set of unadjusted sales and the subject's square footage.

Displaying all three together makes them look like three competing estimates of the same thing.

They are not.

The panel disclaimer:

> These are figures, not advice.

is helpful but does not eliminate the anchoring effect.

A reasonable homeowner may conclude:

> The county says $595,800, I paid $560,000, and Fair Assessment Check thinks it should be $499,789.

That is precisely the impression you are trying to avoid.

## The $499,789 figure also suggests more precision than the data support

The calculation is arithmetically correct:

> $197 × 2,537 = $499,789

But $197 is itself a rounded rate based on just three sales.

The three displayed rates are approximately:

- $215
- $197
- $185

The calculation does not account for:

- Condition
- Renovations
- Location within the city
- Lot size
- Basement finish
- Garages
- Sale circumstances
- Market changes between sale dates
- Differences in how finished area is recorded

The resulting number has apparent precision to the dollar, even though the underlying comparison does not justify that degree of precision.

This is the part of the feature that most undermines your “not an appraisal” positioning.

## My recommendation: remove the calculated subject-specific amount from the panel

I would also seriously consider removing it from Exhibit 1.

Keep the median rate, the individual sales and the comparison with the auditor's recorded rate. Those are useful.

Do not convert the rate into a new dollar amount for the customer's property.

### Exact replacement panel

> **Figures you can review**
>
> **Auditor's full market value for 2026**  
> $595,800
>
> **Your purchase**  
> $560,000 · June 14, 2024
>
> **Three recorded sales in Exhibit 1**  
> $458,800 to $568,400  
> Median price per finished sq ft: $197
>
> The sales have not been adjusted for differences between the homes. Check the properties and sale details before relying on them.
>
> **You choose the value to enter. We do not calculate or recommend a value for your home.**

Then:

> **Your opinion of the home's full market value on January 1, 2026**
>
> $________

No default value.

No suggested midpoint.

No highlighted recommended amount.

No range that purports to be a valuation range for the customer's home.

This is materially stronger from both a product-trust and self-help-boundary perspective.

### If the business insists on keeping the arithmetic

The less preferable alternative is to move it to a collapsed section within the exhibit:

> **How the square-foot comparison works**

Make clear that it is an illustration of a multiplication operation, not an independently derived opinion of the subject's value.

But my actual recommendation is to remove the subject-specific product of the multiplication. The user loses little genuinely useful information and you eliminate a significant source of misunderstanding.

---

## The $50,000 notification also needs a different presentation

Current:

> You are asking for a reduction of $50,000 or more. Your school board may then file its own complaint to defend the auditor's value and take part in your hearing.

The underlying threshold corresponds to the generally applicable $17,500 taxable-value threshold at a 35% assessment ratio. The sample's $55,800 requested market-value decrease corresponds to $19,530 in taxable value.

However, there are two issues.

First, a school board's procedural participation should be described as a counter-complaint rather than an ordinary independent complaint.

Second, displaying this in orange immediately below the amount makes it look like an error or penalty. A homeowner might change a genuine $55,800 requested decrease to $49,999 to make the warning disappear.

You should report the procedural consequence neutrally, not induce a different requested opinion.

### Replace with:

> **About school board participation**
>
> Your requested decrease is $55,800. At this amount, the school board may be notified and may file a counter-complaint to participate in the case.
>
> Enter your own honest opinion of market value.

Use an ordinary neutral information style, not orange or red.

Before release, confirm the statutory notification and counter-complaint thresholds in force for the relevant filing year. Store them as versioned rule settings rather than permanently hard-coding a dollar figure.

---

# 5. Phone usability review

## What the screenshots do well

The first screenshot is considerably better than many government and legal self-help interfaces.

In particular:

- It is a single column.
- Labels appear above fields.
- Sections are numbered.
- There is no forced account creation.
- The form uses familiar controls.
- The monetary calculation updates in place.
- The questions are generally short.
- There is no chatbot forcing someone through a slow conversation.
- The finished statement is readable.

The visual treatment also feels appropriately restrained. I would retain that basic direction.

However, several details make this look more like a long web form than a polished $39 product.

---

## A. Show progress and distinguish required from optional

“Answer a few questions” undersells the actual amount of work.

The sample screenshot is already roughly 2,300 pixels tall with most conditional sections closed. A property with listings, improvements, an appraisal and multiple condition issues will be considerably longer.

I would change the opening to:

> **Prepare your complaint answers**
>
> Complete the required questions, then add any evidence you want to include. You can stop and come back on this browser.
>
> **Step 1 of 6 · Owner and property**

You do not need to turn this into a rigid multi-page wizard.

I would use six expandable sections with completion indicators:

- ✓ Owner and property
- ✓ Sales and listings
- ✓ Improvements and appraisal
- 1 answer needed — Complaint history
- Optional — Condition and evidence
- Not started — Value and reasons

The completion indicators should be derived from genuinely answered fields.

At the bottom:

> **2 answers still needed**
>
> [Review missing answers]

That is much better than letting people print a packet containing unexplained blank rows.

Avoid promises like “takes three minutes” unless you have measured actual completion times.

---

## B. Reorder the form

I would use this order:

### 1. Confirm your property

Show the prefilled information first:

- Tax year and valuation date
- Parcel
- Property address
- Auditor's full market value
- Owner status

This reassures the buyer immediately that they bought the right packet.

### 2. Your name and contact information

- Owner's name
- Mailing address
- Phone
- Email
- Principal use

### 3. Sales, listings and improvements

- Sale details
- Sale circumstances
- Listings
- Improvements

### 4. Appraisal and earlier complaints

- Appraisal evidence
- Earlier complaint
- Any applicable repeat-filing warning

### 5. Condition and evidence

- Condition as of January 1
- Repair estimates
- Property record errors
- Review of comparable sales and attachments

### 6. Your requested value and reasons

- Neutral reference figures
- Requested value
- Difference
- Owner's explanation
- Editable reasons
- Review and print

The order is important.

**Review the comparable sales before asking the buyer whether to rely on them.**

At present, you ask:

> Use the recent sales of similar homes (Exhibit 1) as part of your evidence?

But the actual exhibit is much farther down the page.

A homeowner may answer Yes without ever seeing it.

At minimum:

> **Review the three sales before including them**
>
> [View sales]

Open a compact view in place without losing the user's position.

---

## C. Make the answer sheet less cramped

The second screenshot is functional, but the two-column layout is working against you on a phone.

The left-hand labels occupy a substantial fraction of the available screen. The line 9 answer then wraps into a narrow column.

The screenshot shows a relatively long block of small text.

On phone screens I would switch to a vertically stacked layout.

For example:

> **Line 8 — Full market value**
>
> A. Your opinion  
> **$540,000**
>
> B. Auditor's value  
> **$595,800**
>
> C. Change  
> **−$55,800 (decrease)**

Then:

> **Line 9 — Reasons**
>
> I bought the property for $560,000 on June 14, 2024. …
>
> [Copy reasons] [Edit]

This would be an excellent practical improvement.

### Add copy buttons

This is one of the highest-value small engineering changes you can make for customers filing electronically:

- Copy owner name
- Copy mailing address
- Copy parcel number
- Copy requested value
- Copy change
- Copy line 9

Have buttons copy the actual answer without headings or explanatory text.

For example, a numeric field may need:

> 540000

rather than:

> $540,000, the full market value

The answer sheet should visually distinguish the answer from explanatory guidance.

Print can retain the compact table. Mobile does not have to resemble the printed packet.

---

## D. Increase the line 9 editing area

The first screenshot shows roughly five lines of generated text in a small scrollable box.

That makes editing a paragraph unnecessarily awkward.

Use an automatically expanding textarea.

Show the entire generated paragraph by default, up to a reasonable maximum. Add:

> 257 characters

Where a known county character limit applies:

> 257 of 500 characters

Where you do not know the county limit, do not invent one.

Add:

> [Restore generated wording]

with confirmation if a manual edit would be lost.

---

## E. Improve monetary input consistency

The screenshot shows:

- Purchase price: `560000`
- Repair estimates: `$14,500`
- Requested value: `540,000`

These should behave consistently.

Use:

- Numeric keyboard on mobile.
- Dollar prefix.
- Thousands separators when appropriate.
- Whole-dollar entries unless the official field requires something else.
- No silent changes to an entered amount.

Ensure that an owner who types `540,000` does not inadvertently get a parsed value of `540`.

For a particularly implausible difference, use a neutral verification prompt rather than a recommendation:

> You entered $54,000. The auditor's full market value shown here is $595,800. Please check that you entered the amount you intended.

This should not prevent the entry if the buyer confirms it.

---

## F. Improve the save and privacy message

Current:

> They are saved on this device only; we never see them. Answer only what is true. You can come back and change them.

The localStorage approach is excellent for this product, assuming your technical implementation behaves as described.

But “this device only” and “you can come back” are oversimplified.

Storage is associated with a browser and site origin, not universally with the device. A buyer might use Safari today and Chrome tomorrow, or private browsing, or clear browser data.

### Replace with:

> Your answers are saved in this browser, not sent to Fair Assessment Check. Return using the same browser and device. Private browsing or clearing website data may erase them.

Optional expandable note:

> Anyone who can open this packet in this browser may be able to see your saved answers. Clear them when you are finished on a shared device.

From an engineering standpoint, verify that:

- Saved answers are separated by customer packet and parcel.
- Buying another packet does not reuse the previous owner's information.
- Analytics and session-replay services do not capture answers.
- Error reporting does not receive field contents.
- Printing or creating a PDF does not upload answers to a server.
- Failure to save locally produces a visible message.
- Clearing answers removes all relevant stored fields and manually edited drafts.

Those are important before making an absolute privacy claim.

I would also include an unobtrusive status:

> ✓ Saved in this browser

Only display that after a successful storage operation.

---

## G. Move “Clear my answers” away from the primary action

In the screenshot it is immediately beneath Print or save as PDF.

That is not an ideal location for a destructive action.

Put it in a smaller secondary section:

> **Manage saved answers**
>
> Clear answers from this browser

Require confirmation:

> **Clear all saved answers for this property?**
>
> This will remove your answers and any wording you edited. It cannot be undone.
>
> [Keep answers] [Clear answers]

Make the safe action the default.

---

## H. Offer different print options

This is a particularly valuable improvement for the product as a whole.

The complete packet contains:

- Product cover.
- Guarantee.
- General guidance.
- Auditor comparisons.
- Filing instructions.
- An answer sheet.
- Owner statement.
- Evidence.
- Hearing checklists.

That is not what a homeowner should send wholesale to the board.

Give them two separate actions:

> **Save my complete packet**
>
> All instructions, answer sheets, comparisons and checklists for your own use.

> **Print my supporting documents**
>
> Your owner statement and the exhibits you selected.

Below the second:

> Submit these with the official DTE 1 complaint and any other required documents. This packet does not include a filed complaint.

The filing version should exclude:

- Your sales guarantee.
- Business marketing.
- Internal preparation instructions.
- Unselected exhibits.
- The answer sheet.
- The auditor-value comparison identified as background.
- Any blank optional sections.
- Any instruction to the owner embedded in a letter to the board.

That gives the product a much more professional finish.

---

# 6. Other Ohio practice issues I would correct in the full packet

These are outside the immediate questionnaire but affect whether the new feature produces a reliable overall experience.

## A. Do not present March 31 as an unconditional statutory deadline

Current:

> File form DTE 1 by March 31, 2027. This is the deadline for complaints about tax year 2026 values.

March 31 is the normal date homeowners should plan around. Ohio's statutory filing deadline also addresses the closing of first-half tax collections, which can produce a later date in applicable circumstances.

### Replace with:

> **Plan to file by March 31, 2027.**
>
> This is the usual deadline for a tax year 2026 complaint. A later deadline can apply in some circumstances. Check the filing date published by your county's Board of Revision.

I would also establish that tax year 2026 complaints are filed during the appropriate filing period, not imply they may necessarily be filed at any point during 2026.

If county-specific dates are not yet published, say so.

---

## B. Filing a correction request does not preserve the complaint deadline

Current:

> If the size, bedrooms, baths or condition are wrong, send the letter to the auditor in this packet.

Add immediately after:

> Asking the auditor to correct a record is not the same as filing a complaint. It does not extend the complaint deadline.

This is an extremely useful warning.

A buyer might otherwise send the correction letter, wait several weeks for a response and miss the filing deadline.

---

## C. Do not guarantee how a board will handle a missed hearing

Current:

> If you do not attend, the board decides on the papers alone.

That is too definitive as a statewide procedural promise.

Replace:

> Attend the hearing unless the board confirms you do not need to. If you cannot attend, contact the board promptly about its procedures. The board may proceed without you, and missing the hearing can seriously weaken your complaint.

This is accurate in spirit without making unsupported promises about every county's procedure.

---

## D. Soften categorical descriptions of evidence weight

Current:

> It gives the most weight to a recent arm's-length sale of your own home and to a professional appraisal as of that date.

A recent qualifying sale is often extremely important. But a board evaluates the circumstances and is not applying an automatic two-item ranking in every case.

Ohio's valuation framework, including R.C. 5713.03, makes the circumstances and relevance of a sale important.

Replace with:

> A recent, voluntary sale of your own property between independent buyers and sellers can be particularly important evidence. A professional appraisal with a January 1, 2026 valuation date can also be persuasive. The board considers how well the evidence reflects the property on that date.

Likewise, change:

> within about two years

to:

> close to the valuation date

or:

> The closer the sale is to January 1, 2026, the easier it may be to explain its relevance. Changes in the property or market also matter.

You should not create a perceived two-year legal safe harbor.

---

## E. Improve the factual integrity of Exhibit 1

The demo contains several issues worth fixing even though the underlying property is made up.

### 1. Blank distance column

You say:

> Recent sales of similar homes near 14 Demo Pine Ct

But all distance entries are blank.

If you have no verified distances, remove the column. Do not imply that a citywide search necessarily found geographically close matches.

### 2. The subject says “none on record” despite the purchase

The background table shows:

> 14 Demo Pine Ct (subject) ... none on record

But the owner statement and purchase panel say:

> June 14, 2024 — $560,000

If the data reflect different lookback periods or data sources, explain that.

Better:

> No sale shown in this dataset

Or, when an owner has confirmed a purchase:

> June 14, 2024 · $560,000 (owner-confirmed)

It would be particularly confusing if the purchase was supposedly prefilled from the same auditor data.

### 3. Sale dates should be selected relative to the valuation date

The sample sales are:

| Sale | Timing relative to January 1, 2026 |
|---|---|
| January 15, 2026 | Approximately two weeks later |
| September 15, 2026 | About eight and a half months later |
| December 15, 2026 | Almost a year later |

These are not automatically unusable because they occurred after the valuation date.

However, the January sale is much closer in time, and all three are after the date.

A rolling "last 24 months" search relative to when a buyer purchases the packet may exclude useful sales before the valuation date while including less relevant later ones.

If possible, anchor the retrieval and relevance ranking around January 1 of the tax year.

Show the relationship:

> Sold 14 days after the valuation date

This is more informative than a generic recent-sales label.

### 4. The complaint should not rely on an unreviewed list

Current:

> Cross out any that was not an open-market sale

This creates a consistency problem. If the homeowner crosses out one sale:

- The exhibit still shows a median based on three.
- Line 9 still says three.
- The cover still says three.
- The reference panel still shows a figure based on three.

Make the sales selectable in the browser and recalculate all derived counts, rates and summaries from the selected sales.

If no sales remain, remove the sales claim and Exhibit 1 reference from the generated documents.

### 5. Do not imply the owner independently prepared the exhibit

Current:

> Prepared by the owner from public county records using Fair Assessment Check.

The product automatically selected and formatted the sales.

A more transparent footer:

> Compiled from public county records using Fair Assessment Check. Selected for submission by the property owner.

The second sentence should appear only where the homeowner actually selected the exhibit.

---

## F. Give the homeowner a way to explain why the sales are comparable

This is probably the most valuable evidence improvement you could add after the core corrections.

Do not make the exhibit just a list of prices.

For each selected sale, offer:

> **What makes this home a useful comparison?** (optional)
>
> For example: Same street and similar layout. This home has a newer kitchen than mine.

And:

> **Any important differences?** (optional)

That turns the software from a sales-list generator into something that helps a homeowner prepare for a hearing.

It also avoids making your business the source of a professional adjustment or value conclusion.

For three comparable sales, even one useful sentence about each is better than an elaborate unadjusted price-per-square-foot calculation.

---

## G. Avoid absolute descriptions of other auditor values

Current:

> Not evidence of value in Ohio.

Then:

> Boards of Revision generally do not accept the auditor's values of other homes as proof of your home's market value.

The paragraph is better than the headline.

Replace the headline with:

> **Background only — other auditor values do not establish your home's market value**

This is a fair distinction.

I would also remove the “25 of 25” statistic from the prominent cover metrics or move it below the sales evidence.

At present, the cover strongly emphasizes how unusually high the auditor's figure is relative to other assessments, then the packet explains that the comparison is not strong evidence of market value.

That is mixed messaging.

The evidence you tell buyers to rely on should be more prominent than the evidence you tell them not to rely on.

---

## H. The appeal deadline paragraph should be treated carefully

Current:

> If you disagree, you have 30 days from the date it was mailed to appeal to the Ohio Board of Tax Appeals or the county court of common pleas, and you must also file a copy of the appeal with the Board of Revision.

There are important filing, service, jurisdictional and timing rules for appeals. A shorthand explanation can easily be mistaken for a complete checklist.

Because the product explicitly does not prepare an appeal, I would use:

> **Read the decision immediately.** Appeals generally have a 30-day deadline, with specific filing and service requirements. Follow the instructions in the decision and check the applicable appeal rules promptly. Do not assume the deadline runs from the day you opened the letter. This packet does not prepare an appeal.

You can provide links to the relevant official resources without attempting to cover every appellate requirement.

---

## I. The guarantee has an operational problem

This is not directly about DTE 1, but I would raise it before launching.

Current:

> If your appeal doesn't lower your yearly tax by at least $39, email us the decision within 60 days of its date and we refund the $39.

A Board of Revision decision may establish a new property value without showing precisely how much the owner's yearly tax has changed.

The homeowner may not receive a recalculated bill within the guarantee period.

You also correctly say elsewhere that a lower value does not necessarily reduce taxes proportionally.

You therefore need a guarantee process that works when all the buyer has is a value decision.

At minimum, specify:

- What evidence is accepted when the recalculated tax bill is not available.
- How you determine the change in annual property tax.
- Whether the 60 days starts from the decision date, mailing date or receipt date under your terms.
- How pending further appeals are handled.

I would also call the original filing a complaint or challenge rather than an appeal in this guarantee for consistency.

The guarantee can be a good consumer proposition, but it needs to be administratively possible for the buyer to claim it.

---

# 7. Unauthorized-practice risk: my realistic assessment

I would **not** recommend dropping this feature because of unauthorized-practice-of-law concerns.

The risk is real, particularly in Ohio, where preparation of legal documents for others and representation before public bodies have been subjects of unauthorized-practice scrutiny.

But there is a practical difference between:

- Providing general information.
- Organizing public records.
- Allowing a user to enter facts.
- Performing arithmetic.
- Transcribing those facts into a form.
- Offering editable, user-controlled factual wording.

And:

- Deciding whether a particular individual has a valid legal claim.
- Selecting a statutory exception for them.
- Determining the valuation they should request.
- Deciding which facts they should allege to obtain relief.
- Applying individualized legal reasoning.
- Acting as their representative before the board.

Your feature is largely toward the first end of that spectrum.

The fact that it is automated does not by itself resolve the legal question. Nor does a disclaimer automatically protect the business. But the actual design choices matter.

## What I would keep

- Owner chooses requested value.
- All generated statements remain editable.
- No filing on the owner's behalf.
- No speaking to the board on the owner's behalf.
- No fabricated factual or legal conclusions.
- No guaranteed outcome.
- Browser-local answers.
- General educational information.
- Transparent mathematical calculations of the difference requested.
- Clear statement that the business is not affiliated with a county.

## What I would change to reduce exposure without reducing usefulness

1. Remove the calculated $499,789 subject-specific reference figure.
2. Let users author important explanations themselves.
3. Ask factual questions about transactions rather than declaring legal classifications.
4. Do not automatically choose a repeat-complaint exception.
5. Require confirmation of attachments and factual statements.
6. Rename the generated complaint page an answer sheet.
7. Separate generic educational content from owner-authored evidence.
8. Keep the generated statement factual rather than argumentative.

A useful internal product rule would be:

> **Every factual sentence in the owner's statement must be traceable to an answer the owner confirmed, a public record clearly identified as such, or wording the owner personally entered.**

Another:

> **The software may calculate a difference between two amounts the owner confirms. It does not select an amount to request or generate a reason to justify that amount.**

These are sensible product controls even apart from legal risk.

I would treat auto-selection of a statutory exception, a recommended claim amount, or an individualized legal argument as materially higher-risk extensions. I would not add those features.

The existing concept remains commercially useful without them.

---

# 8. The top five changes I would make, in priority order

If development time is limited, this is my release order.

## 1. Correct the valuation date and all time-based questions

**Why first:** The current form can generate factually true but legally irrelevant condition allegations and inconsistent disclosure answers.

Replace:

> Tick anything that is true today.

With:

> **What problems existed on January 1, 2026?**
>
> Check problems that existed on that date, even if you have since fixed them. Do not include problems that first happened later.

Replace fixed cutoff questions with the actual applicable disclosure period from the official form.

Change:

> Did you buy this home on or after January 1, 2023?

To:

> **Has the property been sold in the last three years?**
>
> Include your purchase if it falls within that period.

Change the listing question to:

> **Has the property been listed for sale in the last three years?**
>
> Include the listing when you bought it.

Apply equivalent changes to improvements.

---

## 2. Make the answer sheet genuinely complete and prevent dangerous defaults

**Why second:** This is the part the buyer is paying you to get right.

Add:

> **Are you personally named as an owner on the deed?**

> **Is the parcel number and full market value shown for tax year 2026 correct?**

> **Do you plan to submit an appraisal report or have an appraiser testify?**

> **Have you already filed a formal complaint on this parcel during the current countywide valuation period?**

For prior complaint Yes or Unsure:

> **Check the repeat-filing rule before filing.**
>
> Ohio limits repeat complaints during a countywide valuation period. A second complaint may be dismissed unless an exception applies. Read line 14 and its instructions on the official form.

Also:

- Map lines 1–5 individually.
- Add complete mailing address fields.
- Make the auditor value correctable.
- Confirm the exact official line 8 and attachment instructions.
- Never generate No from an unanswered field.
- Show unanswered required fields before printing.

Rename the sheet:

> **Your DTE 1 answer sheet**
>
> Copy these answers into the official complaint form. This page cannot be filed in its place.

---

## 3. Stop generating unconfirmed statements and attachments

**Why third:** A customer should never sign a statement that the software has made inaccurate.

Add:

> **What documents will you submit?**
>
> Check only the documents you will actually include.

Generate the attachment list from those selections.

Remove:

> The auditor's staff are welcome to view the property.

Replace the conditioning language:

> the auditor's record may not reflect

with the owner's actual confirmed description.

For the sample:

> I bought the property for $560,000 on June 14, 2024. On January 1, 2026, the roof needed work and the kitchen and bathrooms were dated. I have written repair estimates totaling $14,500. I also refer to the three property sales in Exhibit 1.

Make the owner confirm each sale they want to include.

---

## 4. Remove the implied property valuation and help the owner explain their own figure

**Why fourth:** This improves evidence quality, product neutrality and the self-help boundary simultaneously.

Remove:

> Nearby sales at their median rate, for your home's size: $499,789.

Replace the panel with:

> **Figures you can review**
>
> Auditor's full market value: **$595,800**
>
> Your purchase: **$560,000 · June 14, 2024**
>
> Three sales in Exhibit 1: **$458,800 to $568,400**
>
> Median sale price per finished sq ft: **$197**
>
> These sales have not been adjusted for differences between homes. You choose your own value. We do not calculate or recommend a value for your home.

After the owner enters $540,000:

> **What led you to this value?**
>
> You bought the property for $560,000. The board may ask why your opinion for January 1, 2026 is different. Explain the facts in your own words, if you wish.

This is arguably the single best enhancement to the quality of the customer's actual hearing preparation.

---

## 5. Turn the long phone page into a proper review-and-copy workflow

**Why fifth:** This is what will make the product feel polished and worth paying for.

Add:

- Completion indicators.
- Expandable sections.
- A missing-answer summary.
- An auto-expanding line 9 field.
- Individual copy buttons.
- Stacked phone layout for DTE answers.
- Separate complete-packet and submission-document printing.
- Confirmation before clearing answers.

Replace the current final controls with something like:

> **Review your answers**
>
> ✓ Property and owner confirmed  
> ✓ Required form questions answered  
> ✓ Requested value entered  
> ✓ Supporting documents selected
>
> [Review my DTE 1 answers]
>
> [Save my complete packet]
>
> [Print my supporting documents]
>
> You must complete, sign and file the official complaint yourself. Follow your county's signature and filing instructions.

Make those checkmarks reflect the actual state rather than displaying them unconditionally.

---

# 9. Minimum release testing I would require

Given that this is a paid product dealing with a time-limited government filing, I would run at least these scenarios before releasing the builder.

| Test case | Expected behavior |
|---|---|
| Recent ordinary purchase | Sale details populate accurately after confirmation |
| Purchase through foreclosure | Sale disclosed without automatic open-market characterization |
| Inherited home | No invented purchase price or first-person purchase statement |
| No known sale | No sale sentence, not a false claim that no historical sale ever occurred |
| Purchase just outside the applicable period | Correct form disclosure; optional separate purchase evidence |
| Listing that led to purchase | Can be disclosed even though owner never listed it themselves |
| Appraisal owned but not submitted | Line 13 reflects intended presentation, not possession |
| Prior complaint | Prominent statutory warning; no automatic exception |
| Uncertain prior complaint | Never silently becomes No |
| Trust or LLC owner | Unsupported-owner message, not an individual-owner declaration |
| Two owners | Complete names and appropriate signature guidance |
| Multiple parcels | Warning about purchase price and parcel scope |
| Roof damaged after January 1 | Not described as a valuation-date defect |
| Competing estimates for one repair | Prevents misleading total |
| No selected attachments | No assertion that documents are enclosed |
| One comparable removed | All counts, medians and references update consistently |
| Auditor value corrected | Cover, line 8, statement and calculations all update |
| Requested reduction of $49,999, $50,000 and $50,001 | Neutral threshold behavior under the verified applicable rule |
| Owner changes an answer after editing line 9 | Edited wording preserved and stale facts flagged |
| Browser storage unavailable | No false “saved” message |
| Two different purchased packets | No contact or answer leakage between properties |
| Print from a phone | No clipped text, hidden overflow or missing statement paragraphs |
| Missing required answer | Clearly incomplete, not a finished-looking sworn answer sheet |

I would also keep one version-controlled reference copy of the official Ohio form and a field mapping document showing exactly which question supplies each line, what happens when it is unanswered and which supporting instruction is displayed.

That is a relatively inexpensive quality-control measure.

---

# Final commercial judgment

The comparison exhibit by itself might leave a customer wondering:

> I could have found these sales on the auditor's website. What did I pay for?

The new feature gives you a considerably better answer:

> You paid for the information to be organized, for the official complaint questions to be explained, for your own answers to be assembled into a usable answer sheet, and for help preparing your own supporting evidence.

That is a credible $39 proposition.

The strongest feature is not the calculated median-based figure, and it is not the volume of pages. It is the removal of practical friction between deciding to challenge a value and actually submitting a coherent, accurate complaint.

**Keep the builder. Make it more exact about form requirements, more restrained in what it asserts, and more helpful in getting the homeowner to explain their own evidence.**

Those changes would make the product substantially better without turning Fair Assessment Check into an appraiser, a representative or a filing service.
