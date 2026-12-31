<!-- model: gemini-3.1-pro-preview -->
Here is the legal, regulatory, and consumer-protection review of the Fair Assessment Check packets and business model as described. 

*(Note: Because no physical PDFs were attached, this review evaluates the file names, case strategies, legal facts, and processes explicitly detailed in your prompt.)*

### Critical Findings & Fixes

**1. Ohio: Notary requirement is not optional (High Risk / Case Dismissal)**
*   **Packet/Text:** Ohio facts state *"counties differ on whether they demand notarization."*
*   **What is wrong:** Under Ohio law (R.C. 5715.19) and established Supreme Court precedent, an unsworn DTE 1 complaint is a jurisdictional defect. If a homeowner files without a notary because your packet suggested it might be okay, the Board of Revision (BOR) can and will dismiss the case entirely. 
*   **Concrete fix:** Remove the "counties differ" language. Say: *"You MUST sign this form in front of a notary before filing, or the county will throw out your case."*

**2. Ohio: Entity ownership UPL trap (High Risk / Unauthorized Practice of Law)**
*   **Packet/Text:** Ohio overview states *"the owner files form DTE 1"*
*   **What is wrong:** In Ohio, if a property is held in an LLC, corporation, or sometimes certain trusts, a non-attorney cannot file the DTE 1 on behalf of the entity. Doing so constitutes the unauthorized practice of law, and the BOR will dismiss the complaint. 
*   **Concrete fix:** Add a clear warning: *"If your home is owned by an LLC or corporation, Ohio law usually requires a licensed attorney to file the DTE 1. Filing it yourself may get the case dismissed."*

**3. Massachusetts: The "Deemed Denied" silent trap (High Risk / Loss of Appeal Rights)**
*   **Packet/Text:** Massachusetts facts state *"assessors have 3 months, then deemed denied; ATB appeal within 3 months"*
*   **What is wrong:** Homeowners often wait for a denial letter that never comes. If the assessors do nothing for 3 months, the application is deemed denied automatically. The 3-month clock to appeal to the Appellate Tax Board (ATB) starts ticking that exact day. If the owner waits for a notice, they will miss the hard deadline and lose their rights.
*   **Concrete fix:** Add a bold warning: *"If the assessors do not answer within exactly 3 months, your case is 'deemed denied.' You will not get a notice. You have exactly 3 months from that day to appeal to the state, or you lose your right to appeal forever."*

**4. Unauthorized Practice of Law (UPL) in pre-written arguments (Medium-High Risk)**
*   **Packet/Text:** File name *"own-salesnotlower = own purchase lower but nearby sales point HIGHER"*
*   **What is wrong:** Providing a blank form with data is safe. However, drafting a pre-written legal argument that specifically reconciles bad facts (higher sales) with good facts (lower purchase price) for a specific user borders on providing tailored legal counsel. 
*   **Concrete fix:** Ensure the packet uses neutral, fill-in-the-blank phrasing for facts, rather than drafting the argumentative logic. Say: *"My purchase price was $___ on [Date]. Recent nearby sales averaged $___."* Let the user make the argument. 

**5. Ohio: The risk of increased taxes (Consumer Protection)**
*   **Packet/Text:** Ohio facts state *"The board can raise values."*
*   **What is wrong:** If a user pays $39 to file a complaint and ends up with a *higher* tax bill, they will likely file a chargeback or consumer complaint against your company unless they were explicitly warned before buying/filing.
*   **Concrete fix:** Add a prominent disclaimer to the Ohio packet and checkout page: *"Warning: The Board of Revision can raise your property value as well as lower it. If you file a complaint, your taxes could go up."*

**6. Minnesota: Mixing Assessment Year and Payable Year (Medium Risk / Procedural)**
*   **Packet/Text:** Minnesota facts state *"letters to the assessor, local board/open book, county board"* and *"April 30 of the payable year; serve the county auditor"*
*   **What is wrong:** The administrative steps (local board/county board) happen in the spring of the *Assessment Year* (to fix taxes payable the *next* year). The Tax Court deadline (April 30) is for the *Payable Year* (taxes you are paying *this* year). Pro se taxpayers easily confuse these two timelines.
*   **Concrete fix:** Separate the instructions by year. Say: *"Spring meetings (assessor/local board) are to fix NEXT year's taxes. The April 30 Tax Court deadline is to fight the tax bill you are paying THIS year."*

**7. Massachusetts: Tax payment threshold trap (Medium Risk / Jurisdictional)**
*   **Packet/Text:** Massachusetts facts state *"taxes must be paid on time to keep ATB rights unless the tax is $5,000 or less"*
*   **What is wrong:** While G.L. c. 59 § 64 contains a threshold exception (the 3-year average rule), assessors can still deny the initial local abatement if taxes aren't paid timely. Advising a pro se taxpayer they can skip paying taxes is incredibly risky and often results in lost appeal rights due to miscalculated averages.
*   **Concrete fix:** Remove the exception language. Say: *"You MUST pay all property tax bills on time. If you pay late, you will likely lose your right to appeal."*

**8. All States: Using "Cross-Town" comparables (Medium Risk / Evidence Weight)**
*   **Packet/Text:** File name *"-x- = some comparison homes are in a neighbouring town"*
*   **What is wrong:** While technically admissible for market value, cross-town sales are heavily scrutinized because different towns have different tax rates, schools, and markets. An unadjusted cross-town comparison in a self-help packet will likely be dismissed by a board as irrelevant.
*   **Concrete fix:** Add a strong caution to the "-x-" packets: *"Using sales from a different town is risky. Boards strongly prefer sales from your own town or school district. Be prepared to explain to the board why you had to look outside your town."*

**9. Ohio: Using other assessments as evidence (Medium Risk / Evidence Rule)**
*   **Packet/Text:** File name *"assess-only"* is noted for MA, but if Ohio users attempt to argue their neighbor's taxes are lower, they will fail.
*   **What is wrong:** The prompt correctly notes "other homes' auditor values are generally not evidence" in Ohio. The Ohio Supreme Court strictly rejects using neighboring assessments to prove market value. 
*   **Concrete fix:** Explicitly state in the Ohio packet: *"Do not use your neighbors' property tax assessments as evidence of your home's value. Ohio law requires you to show market value (recent sales), not just that your neighbor's tax bill is lower."*

***

### Fixes that Cross a Fixed Rule (Flagged as Requested)

*   **Conflict with Rule 1 & 2:** I would strongly prefer to fix the *"own-salesnotlower"* and *"own-fewsales"* packets by providing the user with specific, calculated percentage adjustments (e.g., "Deduct 5% from the neighbor's sale price because they have a finished basement") to help them prove a lower value. 
    *   *Why it conflicts:* This violates **Rule 1** (The buyer chooses their own opinion of value; the packet must not pick it for them) and **Rule 2** (Never say what a home is worth). You must leave the math and final value conclusion entirely blank.

***

### Questions Only a Licensed Attorney in the Respective State Could Settle

1.  **The Exact Boundary of UPL in Document Assembly:** Only state-specific bar associations or courts can definitively rule whether generating a case-specific form (like "own-salesnotlower") based on an algorithm constitutes the unauthorized practice of law in OH, MA, or MN.
2.  **Fiduciary / Entity Filing Allowances:** Only an Ohio attorney can advise exactly which types of Trusts allow a trustee to file a DTE 1 pro se without it being thrown out for UPL. 
3.  **Massachusetts Specific ATB Exemptions:** Only a MA attorney can interpret exactly how the $5,000 threshold and 3-year average payment rule under G.L. c. 59 § 64 applies to a specific taxpayer's delinquency history. 
4.  **Sufficiency of Service in MN:** Only a MN attorney can verify if a specific method of serving the county auditor for Tax Court (e.g., certified mail vs. personal service) meets the current judicial standard for pro se filers.
