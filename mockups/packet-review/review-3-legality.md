<!-- model: gemini-3.1-pro-preview -->
Because actual PDFs cannot be attached in this interface, I have audited the legal premises, quoted rules, file structures, and business logic you provided. 

Here is the review of Fair Assessment Check’s legal facts, UPL (unauthorized practice of law) risks, and consumer protection basics, projected for the 2026/2027 tax year.

### Questions Only a Licensed Attorney in the State Could Settle
1. **Algorithmic UPL:** Whether your site’s logic—using a customer’s public data to algorithmically select specific legal theories (e.g., locking them out of a packet unless their own sale is $10k below value, or funneling them into an “own-salesnotlower” argument)—crosses the line from selling legal forms into the Unauthorized Practice of Law (giving tailored legal advice).
2. **Entity Representation:** Whether an owner of an LLC or trust can use these pro-se self-help packets to represent their entity at a board hearing, or if state law strictly requires a licensed attorney to represent a corporate entity in tax appeals.
3. **Evidence Admissibility:** The precise local enforcement of evidence rules (e.g., whether a specific Ohio Board of Revision will outright reject unadjusted comparable sales as hearsay without an appraiser present).

***

### Findings (Most Serious First)

**1. Fatal Flaw: Massachusetts appeal rights lost over incorrect tax threshold**
*   **File(s):** Massachusetts Form 128 / ATB instructions
*   **Exact text:** "...taxes must be paid on time to keep ATB rights unless the tax is $5,000 or less..."
*   **What is wrong:** The statutory threshold under MA G.L. c. 59, § 64 is **$3,000**, not $5,000. If an owner with a $4,000 tax bill reads your packet, skips paying their taxes, and tries to appeal to the ATB, their case will be dismissed for lack of jurisdiction. 
*   **Concrete fix:** "You must pay your taxes on time to keep your right to appeal, unless your total yearly tax is $3,000 or less."

**2. Fatal Flaw: Ohio dismissals for skipping the notary**
*   **File(s):** Ohio DTE 1
*   **Exact text:** "...counties differ on whether they demand notarization."
*   **What is wrong:** Under Ohio R.C. 5715.19 and Ohio Supreme Court precedent, complaints must be verified under oath. Suggesting the notary is optional is highly dangerous. If a user submits an unnotarized DTE 1, the Board of Revision can (and often will) dismiss it for being jurisdictionally defective. 
*   **Concrete fix:** "You must sign this form in front of a notary public. Do not sign it early."

**3. Fatal Flaw: Minnesota deadline mismatch (Administrative vs. Tax Court)**
*   **File(s):** Minnesota (letters to assessor, local board, county board)
*   **Exact text:** "...letters to the assessor, local board/open book, county board... file at district court by April 30 of the payable year..."
*   **What is wrong:** The April 30 deadline applies *only* to filing a petition in the MN Tax Court. The packet provides letters for the Local Board and County Board, which meet entirely in the Spring of the *assessment* year (a year prior). Mixing up the local board meetings with the Tax Court deadline will cause users to miss their administrative appeal window completely.
*   **Concrete fix:** "To appeal to your local or county board, you must attend meetings in Spring 2026 (dates are on your valuation notice). Or, you can appeal directly to Tax Court by April 30, 2027."

**4. UPL Risk: Pre-written legal arguments for complex facts**
*   **File(s):** `own-salesnotlower` and `own-fewsales` 
*   **Exact text:** (File naming logic implying pre-written statements explaining away bad comparables).
*   **What is wrong:** Providing pre-drafted text that explains why an owner's nearby higher sales shouldn't count is drafting specific legal advocacy. Even with fill-in-the-blanks, providing the *logic* of the argument crosses into legal representation.
*   **Concrete fix:** Replace pre-written arguments with a neutral prompt. "If nearby homes sold for more than yours, use the blank lines below to explain why they are different (like better condition or larger size)."

**5. Consumer Risk / False Hope: Massachusetts unadjusted assessments**
*   **File(s):** Massachusetts `assess-only`
*   **Exact text:** "...comparable assessments are admissible (G.L. c.58A s.12B) and count more when adjusted."
*   **What is wrong:** While admissible, the MA ATB routinely gives zero weight to raw, unadjusted assessments. Selling a packet based solely on raw assessment gaps gives the consumer a false sense of a strong case, risking chargebacks or consumer complaints when the ATB rejects it.
*   **Concrete fix:** Add a clear warning in the instructions: "The board will not lower your value just because a neighbor's is lower. You must use the blank lines to adjust for differences (like if their home is smaller or older than yours)."

**6. UPL Risk: Suggesting a valuation manipulation strategy**
*   **File(s):** Ohio DTE 1
*   **Exact text:** "...a school board may counter-complain only when the complaint seeks at least $17,500 in taxable value..."
*   **What is wrong:** Providing this specific threshold acts as tactical legal advice, implicitly encouraging users to ask for a $17,499 reduction to dodge the school board. 
*   **Concrete fix:** "Note: The local school board will be notified and may file a counter-complaint against you."

**7. Consumer Protection / Sales Basics: Missing refund and result disclaimers**
*   **File(s):** All packets (Terms / Disclaimers)
*   **Exact text:** (Currently missing from facts).
*   **What is wrong:** Selling digital legal forms based on public records requires clear consumer expectations. Without them, you invite merchant disputes.
*   **Concrete fix:** Add to the bottom of page 1: "All sales are final. We do not guarantee a tax reduction or that the board will accept your filing."

***

### Crosses a Fixed Rule
*   *I would normally recommend:* Having your software analyze the comparables, calculate the median adjusted price, and pre-print the requested "Fair Market Value" onto Line 8 of the Ohio DTE 1 or the MA Form 128 to prevent user math errors that ruin cases.
*   *Why I cannot suggest it:* This directly crosses **Rule #1** ("The buyer chooses their own opinion of value; the packet must not pick it for them") and **Rule #2** ("Never say what a home is worth"). Leaving the lines blank for the user, as you currently do, is the correct path to comply with your business rules and avoid UPL.
