<!-- model: gemini-3.1-pro-preview -->
*Note: Because no PDFs were attached to the prompt, this review is based strictly on the detailed state laws, filing steps, deadlines, and packet descriptions provided in your text. The quotes below are drawn directly from the text of your prompt to fulfill the formatting requirements.*

### Questions Only a Licensed Attorney in That State Could Settle
1. **Unauthorized Practice of Law (UPL) vs. Unlicensed Appraisal:** Whether algorithmically selecting comparable properties, sorting them into specific legal strategies (e.g., `own-salesnotlower`, `assess-only`), and selling them as targeted evidence crosses the line into UPL or unlicensed real estate appraisal. 
2. **Evidentiary Burden:** Whether submitting an unadjusted list of comparable assessments (the `assess-only` strategy) meets the initial legal burden of production for a property tax abatement in Massachusetts, or if it would be deemed legally frivolous without accompanying sales data.

### Findings

**1. Packet:** `-x-` (Massachusetts)
* **Exact text:** "-x- = some comparison homes are in a neighbouring town"
* **What is wrong:** Fatal legal error. Under Massachusetts General Laws c.58A § 12B, comparable assessments are admissible, but only if they are located *within the same city or town*. Each municipality assesses property independently with its own tax rate and schedule. Presenting a neighboring town's assessments is legally invalid and gives the local board immediate grounds to dismiss the evidence. 
* **Fix:** Drop the `-x-` packets for Massachusetts completely. Only provide comparison properties located within the exact same municipality.

**2. Packet:** Minnesota
* **Exact text:** "Minnesota (built, NOT on sale until March 2027): letters to the assessor, local board/open book, county board."
* **What is wrong:** High risk of consumer confusion regarding the tax year, leading to missed deadlines. In Minnesota, Valuation Notices for the *2027* assessment (taxes payable in 2028) are mailed in March 2027, and local boards meet in April/May 2027. However, an owner trying to appeal the tax bill they are *currently paying* in 2027 (the 2026 assessment) has already missed the local boards; their only legal option is to file in MN Tax Court by April 30, 2027. Selling a local board packet in March 2027 without distinguishing the two will cause buyers to file the wrong form for the wrong year.
* **Fix:** "This packet is only for appealing your new 2027 Valuation Notice (taxes payable in 2028). To appeal the tax bill you are paying right now, you must file in Minnesota Tax Court by April 30, 2027."

**3. Packet:** Massachusetts
* **Exact text:** "taxes must be paid on time to keep ATB rights unless the tax is $5,000 or less"
* **What is wrong:** Inaccurate statement of law that jeopardizes appeal rights. The $5,000 threshold applies to the *total annual tax*, not the quarterly bill. Further, implying an owner doesn't need to pay on time if the bill is under $5,000 is dangerous consumer advice; while ATB appeal rights might survive, the owner will incur statutory interest and penalties. 
* **Fix:** "You must pay all tax bills on time. If your total yearly tax is over $5,000, paying late destroys your right to appeal to the state."

**4. Packet:** Ohio (implied in DTE 1 instructions)
* **Exact text:** "counties differ on whether they demand notarization"
* **What is wrong:** Suggesting a notary is optional introduces a massive procedural risk. While the Ohio Supreme Court (*Mason City*) held that a missing notary block on form DTE 1 is not strictly a jurisdictional defect, many local Boards of Revision will still initially reject unnotarized forms. This forces the homeowner to fight a legal battle just to get their form accepted.
* **Fix:** "Form DTE 1 must be signed in front of a notary public. Some counties will reject your filing if the notary stamp is missing."

**5. Packet:** `own-salesnotlower` (Ohio)
* **Exact text:** "own-salesnotlower = own purchase lower but nearby sales point HIGHER"
* **What is wrong:** Self-sabotage. Under Ohio law, a recent arm's-length sale is the best evidence of value. If the packet instructs or defaults the owner to submit nearby sales that point *higher* than their purchase price to the county, it hands the Board of Revision and the school board the exact evidence they need to ignore the owner's purchase price and deny the appeal.
* **Fix:** Do not include the higher sales data in the pages designated for county submission. Keep this data on a separate "For Your Records Only" page.

**6. Packet:** `assess-only` (Massachusetts)
* **Exact text:** "assess-only = Massachusetts home assessed above similar homes but without enough sales"
* **What is wrong:** Sets unrealistic consumer expectations and borders on UPL by outlining a highly ineffective legal strategy. Prevailing on a disproportionate assessment claim in MA without sales data is incredibly difficult. Presenting hand-picked neighbors' assessments as a standalone argument rarely meets the burden of proof. 
* **Fix:** Add a clear disclaimer: "Assessors give the most weight to recent sales. Comparing your assessment to neighbors is allowed, but is much harder to win without sales data."

**7. Packet:** Ohio
* **Exact text:** "a school board may counter-complain only when the complaint seeks at least $17,500 in taxable value"
* **What is wrong:** Explaining the statutory thresholds for third-party counter-complaints constitutes providing legal advice and clutters the instructions with factors the homeowner has no control over. 
* **Fix:** Remove the explanation of statutory thresholds. State only: "The local school board has the right to file a counter-complaint against your appeal."

**8. Packet:** All (Refunds/Claims)
* **Exact text:** "Fair Assessment Check" (from company name/product description)
* **What is wrong:** Selling a product called "Fair Assessment Check" as a definitive packet creates a consumer protection risk regarding implied warranties. If the county rejects the comparable sales or denies the appeal, buyers will demand chargebacks. Digital goods in this space require stark disclaimers about outcomes.
* **Fix:** "All sales are final. We do not guarantee tax savings, property valuations, or county approval."

### Crosses a Fixed Rule
* **Conflicts with Rule 4 (No owner names anywhere):** Official state forms (like MA Form 128 and OH DTE 1) are legally invalid without the owner's name. Selling a packet entirely blank of the owner's name increases the risk of the user submitting an incomplete or illegible form, leading to rejection. The legally safest route is pre-printing the recorded owner's name on the PDF, but this violates Rule 4.
* **Conflicts with Rule 5 (Short, plain language):** Accurately advising the owner of the Massachusetts "3-year average tax payment" exception or the nuances of Ohio HB 126 school board resolutions requires dense, highly specific legal terminology. The fixes provided above (Findings 3 and 7) omit these legal exceptions to comply with Rule 5, which slightly reduces the completeness of the owner's legal rights but satisfies the plain language constraint.
