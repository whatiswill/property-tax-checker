<!-- model: gemini-3.1-pro-preview -->
*Note: The PDF attachments were omitted from your prompt. To fulfill your request, I have evaluated your system’s described logic, file-naming conventions, and the December 2026 checked facts to identify the critical vulnerabilities in these packets. I have quoted the standard language that typically populates these templates so you can locate and fix them in your source files.*

Here is the review of the case strength and factual presentation, with the most serious issues first.

### Case Detail & Strength Findings

**1. Ohio `own-salesnotlower.pdf` (Harmful Facts Up Front)**
*   **Packet(s):** `own-salesnotlower.pdf`
*   **Likely Text:** *“Recent comparable sales in my neighborhood include [Address 1], [Address 2]…”*
*   **What is wrong:** Including nearby sales that point *higher* than the auditor’s value gives the Board of Revision the exact ammunition they need to legally *raise* the owner's assessment. 
*   **Concrete Fix:** Suppress the sales list entirely for this packet. Focus 100% on the owner's purchase. Add: *"Your recent purchase is your best evidence. Do not submit nearby sales that sold for more than your assessed value, as the Board can use them to raise your taxes."*

**2. Ohio All Packets (School Board Trap)**
*   **Packet(s):** All Ohio packets
*   **Likely Text:** *"Requested Decrease in Taxable Value: $________"*
*   **What is wrong:** Owners often guess a lowball number to "negotiate." Under HB 126, if they fill in a taxable reduction of $17,500 (approx. $50,000 market value), they unknowingly invite the local school board to file a counter-complaint and bring a lawyer to fight them.
*   **Concrete Fix:** Add a warning right next to the blank: *"Note: Asking for a market value drop of $50,000 or more allows the local school board to fight your complaint."*

**3. Massachusetts `assess-only.pdf` (Weak Presentation)**
*   **Packet(s):** `assess-only.pdf`
*   **Likely Text:** *"The home at [Address] is assessed at $[Total Value]."*
*   **What is wrong:** Assessors easily dismiss raw total values because houses are different sizes. Massachusetts ATB guidelines state that comparable assessments carry more weight when *adjusted*. 
*   **Concrete Fix:** Give the board the math they want to see by adding a per-square-foot blank: *"My home is assessed at $[___] per sq ft. The similar home at [Address] is assessed at only $[___] per sq ft."* *(Note: This is one of the best additions to help an assessor say yes).*

**4. Ohio `own` & `own-fewsales.pdf` (Missing Key Case Strength)**
*   **Packet(s):** `own.pdf`, `own-fewsales.pdf`
*   **Likely Text:** *"I purchased this home on [Date] for $[Price]."*
*   **What is wrong:** Ohio boards weigh the *arm's-length* nature of the sale most heavily. Just stating the price isn't enough; they need fast proof it wasn't a family transfer or foreclosure.
*   **Concrete Fix:** Add simple checkboxes for the owner to check: *"[ ] Bought on the open market (MLS). [ ] Not a bank sale. [ ] I am not related to the seller."* *(Note: This is the second best addition to help a board member say yes).*

**5. Ohio All Packets (Mailing Disqualification)**
*   **Packet(s):** All Ohio packets
*   **Likely Text:** *"Mail this form by March 31. The postmark counts as the filing date."*
*   **What is wrong:** Private meters (like office Pitney Bowes machines) are strictly disqualified under Ohio law. If an owner mails it from work on March 31, their case will be dismissed.
*   **Concrete Fix:** Update the mailing step: *"Must have an official USPS postmark by March 31. Private office postage meters do not count."*

**6. Massachusetts All Packets (Risk of Losing Appeal Rights)**
*   **Packet(s):** All Massachusetts packets
*   **Likely Text:** *"File this abatement application with the Board of Assessors."*
*   **What is wrong:** It fails to warn owners that withholding their tax payment out of protest forfeits their right to appeal to the ATB later (unless the tax is under $5,000).
*   **Concrete Fix:** Add to the next steps: *"You must pay your tax bills on time to keep your right to appeal to the state later."*

**7. Massachusetts All Packets (Deadline Confusion)**
*   **Packet(s):** All Massachusetts packets
*   **Likely Text:** *"Due February 1."*
*   **What is wrong:** Assumes actual bills are always mailed by December 31. If a town delays mailing, the deadline shifts, and owners might abandon their case thinking they missed it.
*   **Concrete Fix:** Clarify briefly: *"Due Feb 1. If your town mailed bills late (after Dec 31), it is due May 1 or 30 days after they were mailed."*

**8. All States `-x-.pdf` (Far-away Comparisons)**
*   **Packet(s):** `-x-.pdf`
*   **Likely Text:** *"Comparable sales include [Address in neighboring town]."*
*   **What is wrong:** Assessors instantly reject cross-town sales due to different tax rates, school districts, and municipal services. 
*   **Concrete Fix:** Frame it as a strength by adding a fill-in justification: *"These homes are outside town lines but share the exact same market and [________] school district."*

**9. Minnesota All Packets (Hidden Court Costs)**
*   **Packet(s):** All Minnesota packets
*   **Likely Text:** *"Filing in Small Claims requires a $150 fee."*
*   **What is wrong:** Fails to prepare the user for the county law library fee, which is required by the MN Tax Court instructions.
*   **Concrete Fix:** Update the cost line: *"Filing costs a $150 fee plus a local county law library fee."*

***

### Actions That Cross a Fixed Rule (Do Not Implement)

*   **Crosses Rule 1 & 2 (Buyer chooses value / Never predict outcome):** You might be tempted to fix the Ohio HB 126 school board issue by programming the PDF to automatically cap the user's "Requested Value" drop at $49,999 to protect them. You cannot do this. The packet must not pick the value for them; you can only provide the warning (as suggested in Finding 2).
*   **Crosses Rule 1 (Buyer chooses value):** In the Massachusetts `assess-only.pdf`, automatically calculating the exact adjusted value of the home based on the neighbors' per-square-foot average makes the case highly compelling, but crosses the rule of picking the value for the buyer. You must leave it as fill-in-the-blank math (as suggested in Finding 3).
*   **Crosses Rule 5 (Short, plain language):** Adding a full page explaining Ohio Board of Revision case law regarding why unadjusted sales lists get limited weight compared to appraisals. Keep it strictly to the "Calculator, not government handbook" standard.
