<!-- model: gemini-3.1-pro-preview -->
Here is the review of the property tax appeal packets based on Ohio, Massachusetts, and Minnesota law, as well as UPL (Unauthorized Practice of Law) rules and consumer protection basics. 

### Findings & Fixes

**1. MA: Tax Liability vs. Tax Bill (Legal Error)**
*   **Packet files:** All Massachusetts packets
*   **Exact text:** "Paying late can cost you interest and, on bills over $5,000, your right to appeal further." (Page 2)
*   **What is wrong:** Massachusetts law (G.L. c. 59, § 64) conditions the right to appeal to the Appellate Tax Board on the timely payment of the *annual tax* if it exceeds $5,000, not the amount of a single quarterly *bill*. A $2,000 quarterly bill means an $8,000 annual tax, which triggers this strict rule. 
*   **Fix:** "Paying late can cost you interest and, if your total annual tax is over $5,000, you can lose your right to appeal further."

**2. MN: Tax Court Deadline Year (Legal Confusion)**
*   **Packet files:** All Minnesota packets
*   **Exact text:** "Minnesota Tax Court (by April 30, 2028, for the 2027 value)... Unhappy with the value behind your 2027 tax bill? That is the 2026 value... Its only remaining road is Tax Court, by April 30, 2027." (Page 2)
*   **What is wrong:** While legally accurate, placing these two deadlines (2027 vs. 2028) in the same section is confusing. A pro se user skimming the bold text may see "April 30, 2028" and miss that their current tax bill must be appealed by April 30, 2027.
*   **Fix:** "Minnesota Tax Court. The deadline is April 30 of the year you pay the tax. For your 2027 value (taxes you pay in 2028), file by April 30, 2028. To appeal the value behind your current 2027 tax bill (the 2026 value), the deadline is April 30, 2027."

**3. OH: DTE 1 Math Error (Procedural Risk)**
*   **Packet files:** All Ohio packets
*   **Exact text:** "Column C, the change you ask for: Column A minus Column B." (Page 7)
*   **What is wrong:** Because Column A (requested value) is lower than Column B (current value), A minus B produces a negative number (e.g., $150,000 - $200,000 = -$50,000). Form DTE 1 expects the "Change in Value" to be expressed as a positive decrease. Using a negative number risks clerical entry errors at the auditor's office.
*   **Fix:** "Column C, the change you ask for: Column B minus Column A (the amount you want the value reduced)."

**4. OH: Data Mismatch / Software Bug (Factual Error)**
*   **Packet files:** `oh-franklin-own-salesnotlower-3622-backstretch-wy.pdf`
*   **Exact text:** "Facts you may want to use... 5 similar homes near mine sold in the last two years, for a median of $206 per finished square foot... The auditor's value of my home is $230 per finished square foot." (Page 8)
*   **What is wrong:** A software bug pasted variables from a different property (`3675 Kassidy Dr`) into this worksheet. The actual median for this property is $246 (Exhibit 1) and the auditor's value is $210 (Page 1). Filing false figures under penalty of perjury is a severe risk.
*   **Fix:** Ensure the document generator maps the correct property-specific variables to the worksheet fields.

**5. MA: Mailing Proof Risk (Procedural Risk)**
*   **Packet files:** All Massachusetts packets
*   **Exact text:** "The application must be received in the assessors' office by the close of business that day, or be postmarked by the U.S. Postal Service, first class, on or before it." (Page 2)
*   **What is wrong:** While a postmark counts under MA G.L. c. 59, § 59, if a standard first-class letter is lost in the mail, the taxpayer loses their appeal rights because they cannot prove the postmark without a certificate of mailing or certified mail receipt.
*   **Fix:** "or be postmarked by the U.S. Postal Service, first class, on or before it. Send it by certified mail or get a USPS certificate of mailing to prove the date if it gets lost."

**6. All States: Calculating Specific "Worth" (UPL / Fixed Rule Violation)**
*   **Packet files:** All packets containing Exhibit 1 sales medians
*   **Exact text:** "The median sale rate applied to the subject's size: $131 × 2,200 = $288,872." (Example from Erie, Page 4)
*   **What is wrong:** By doing the final math and projecting a specific dollar value for the subject property, the software performs an unlicensed appraisal. This poses a severe UPL risk and directly violates negative rule #2 ("Never say what a home is worth"). 
*   **Fix:** Delete the final multiplication sentence entirely, leaving only the median rate per square foot for the user to evaluate.

**7. OH: Missing Notary Warning on Signature Step (Procedural Risk)**
*   **Packet files:** All Ohio packets
*   **Exact text:** "Sign and date the form as it asks. You are declaring under penalty of perjury that it is true." (Page 7)
*   **What is wrong:** The packet correctly notes on Page 3 that some counties require a notary. However, the step-by-step worksheet tells the user to sign without a notary warning. If they sign at home and mail it to a strict county, the complaint will be dismissed.
*   **Fix:** "If your county requires the form to be notarized, wait to sign it until you are in front of a notary."

**8. MN: Open Book vs. Local Board (Procedural Error)**
*   **Packet files:** All Minnesota packets
*   **Exact text:** "Go in person, or send Letter B if you cannot attend." and "I appealed to my local board or open book meeting." (Page 2, Page 7)
*   **What is wrong:** In MN, an "Open Book" is an informal meeting with the assessor's staff, not a formal board hearing. Advising users to send a formal appeal "To the Board" (Letter B) for an Open Book meeting is procedurally incorrect.
*   **Fix:** "If your notice says Open Book, meet with the assessor's staff (use Letter A). If it says Local Board, go in person or send Letter B." 

**9. All States: Pre-drafted Legal Statements (UPL Risk)**
*   **Packet files:** All packets
*   **Exact text:** "To the Board, I own the property above. I filed a complaint... My opinion of its market value as of January 1, 2026 is _______." (Page 7 or 8)
*   **What is wrong:** Providing a pre-drafted legal pleading or official statement for the taxpayer to submit to an adjudicatory body crosses into the unauthorized practice of law (drafting legal documents). 
*   **Fix:** Add a bold disclaimer at the top of the statement pages: "Sample Template: This is a self-help outline, not a document drafted by an attorney. Review and rewrite it in your own words before filing."

**10. OH: Submitting Evidence that Raises Value (Strategic Risk)**
*   **Packet files:** `oh-franklin-own-salesnotlower-3622-backstretch-wy.pdf`
*   **Exact text:** "Write the reasons that are true for your home. Lead with your strongest evidence... recent sales of similar homes (Exhibit 1)" (Page 8)
*   **What is wrong:** In this specific packet, the comparable sales in Exhibit 1 ($640,628) are *higher* than the auditor's value ($548,800). Instructing the user to submit this exhibit gives the Board evidence to raise their taxes. 
*   **Fix:** "If Exhibit 1 shows a median value higher than the auditor's value, do not include it with your complaint, as the board can use it to raise your value."

**11. All States: Missing Consumer Protection Terms (Compliance)**
*   **Packet files:** All packets
*   **Exact text:** (Missing)
*   **What is wrong:** Basic consumer sales compliance for a paid digital product ($39) requires disclosure of the refund policy, terms of service, and limitation of liability.
*   **Fix:** Add a sentence to the footer: "For our refund policy and terms of service, visit fairassessmentcheck.com/terms."

**12. MA: "Overvaluation" Legal Advice (UPL Risk)**
*   **Packet files:** All Massachusetts packets
*   **Exact text:** "A claim that the value is too high compared with sales and with similar homes is usually made as overvaluation." (Page 6)
*   **What is wrong:** Advising a pro se taxpayer which legal theory to select on a state form based on their facts constitutes legal advice. 
*   **Fix:** "The form lists overvaluation, incorrect usage classification, disproportionate assessment and other. You choose. Overvaluation means the assessed value is higher than its fair cash value."

**13. OH: School District Notification (Factual Accuracy)**
*   **Packet files:** All Ohio packets
*   **Exact text:** "If you ask for a reduction of $50,000 or more in market value ($17,500 in taxable value), your school district is told and may file its own complaint to defend the auditor's value." (Page 4)
*   **What is wrong:** Following HB 126, school districts are no longer automatically notified of every complaint by the auditor; they only receive notice if they specifically request it (though the $50k threshold still dictates their ability to counter-file).
*   **Fix:** "If you ask for a reduction of $50,000 or more in market value ($17,500 in taxable value), your school district may be notified and could file its own complaint to defend the auditor's value."

**14. MA: Adjusted vs. Unadjusted Comparable Assessments (Evidentiary Standard)**
*   **Packet files:** All Massachusetts packets
*   **Exact text:** "Assessments of comparable homes can be offered too. They count for more when you explain how those homes differ from yours." (Page 1)
*   **What is wrong:** G.L. c. 58A, § 12B allows comparable assessments, but simply "explaining" differences is rarely enough; the values must be adjusted to be persuasive. 
*   **Fix:** "They count for more when you adjust their values to show how those homes differ from yours."

**15. OH: "Does not accept" Evidence (Factual Accuracy)**
*   **Packet files:** `oh-erie-sales-1034-cove-park-blvd.pdf`
*   **Exact text:** "It does not accept listings, broker or Realtor opinions of value, one-page appraisals or appraisals made for a loan..." (Page 2)
*   **What is wrong:** Ohio Boards of Revision have relaxed evidentiary rules and will legally *accept* these documents into the record, even if they accord them zero weight. Stating they "do not accept" them could discourage a taxpayer from presenting their only evidence.
*   **Fix:** "It usually gives little or no weight to listings, broker or Realtor opinions of value, one-page appraisals, or appraisals made for a loan..."

**16. OH: "24 Months" Absolute Rule (Legal Nuance)**
*   **Packet files:** `oh-union-sales-12639-black-rd.pdf`
*   **Exact text:** "The board treats a sale as recent if it closed within 24 months of January 1 of the tax year." (Page 2)
*   **What is wrong:** "Recent" is a flexible standard under Ohio law, dependent on changing market conditions. Stating 24 months as a hard rule is inaccurate.
*   **Fix:** "The board usually treats a sale as recent if it closed within 24 months of January 1, 2026, though this can change based on market conditions."

**17. MA: Burden of Proof Phrasing (Legal Precision)**
*   **Packet files:** All Massachusetts packets
*   **Exact text:** "You have to show that the assessed value is too high." (Page 1)
*   **What is wrong:** The legal burden is to prove the property is assessed for more than its fair cash value, overcoming the presumption of validity. 
*   **Fix:** "You have to prove that your home's assessed value is higher than its fair cash value (what it would sell for)."

---

### Crosses a Fixed Rule
*   **Predicting Savings:** I would like to add a formula showing the user their estimated tax savings so they can decide if the $39 packet (and their time) is actually worth the effort before they file. However, this directly conflicts with **Rule 2: "Never... predict the outcome or the savings."**
