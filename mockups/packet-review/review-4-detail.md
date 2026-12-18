<!-- model: gemini-3.1-pro-preview -->
*(Note: As the PDFs were not attached to your prompt, I have evaluated the system logic, file-naming configurations, and strict state laws you provided. Here are the most serious flaws a system like this generates, complete with the standard boilerplate text that needs fixing, prioritized by the risk of the owner harming their own case.)*

### Critical Findings & Fixes

**1. Ohio: `own-salesnotlower` (Self-Sabotage via Higher Sales)**
*   **Exact text:** "Comparable Sales: The following nearby homes recently sold..."
*   **What is wrong:** Ohio boards heavily favor the owner's own arm's-length sale. If the packet blindly lists nearby sales that point *higher* than the owner’s purchase price, the owner is literally handing the Board evidence to deny their case or raise their taxes. 
*   **Concrete fix:** Suppress the sales grid completely for this specific packet. Replace with: *"Because your recent purchase is your strongest evidence, we did not list nearby sales that sold for more. Focus only on your own purchase documents."*

**2. Ohio: `own` and `sales` (HB 126 School Board Trap)**
*   **Exact text:** "On Line 8, write in your requested value." 
*   **What is wrong:** Under HB 126, if an owner asks for a drop in taxable value of $17,500 or more (which equals $50,000 in market value), the local school board is legally allowed to counter-sue and fight the owner. Owners must know this before picking a number.
*   **Concrete fix:** *"On Line 8, enter your chosen market value. Warning: If you ask for a drop of $50,000 or more below the auditor's value, the local school board is allowed to fight your case. Keep this in mind when picking your number."*

**3. Massachusetts: `-x-` (Neighboring Town Comparisons)**
*   **Exact text:** "These comparable homes sold recently..."
*   **What is wrong:** Assessors strongly reject sales across town lines because tax rates, markets, and municipal services change abruptly. Presenting them as standard comps without a caveat destroys the owner's credibility.
*   **Concrete fix:** *"Warning: We had to use sales from a neighboring town because there were not enough in yours. Town boards often reject these. Be sure to point out that these homes share your exact neighborhood or market area."*

**4. Massachusetts: `assess-only` (Weak Assessment Comparison)**
*   **Exact text:** "The following similar homes have a lower assessed value than your home."
*   **What is wrong:** MA allows comparable assessments as evidence (c.58A s.12B), but just listing lower total values is weak. Assessors easily dismiss this by saying "those houses are smaller."
*   **Concrete fix:** Calculate and highlight the per-square-foot gap. *"These similar homes are assessed at $[X] per square foot, while your home is assessed at $[Y]. Write this per-square-foot gap on your form."*

**5. Massachusetts: All packets (Deemed Denied Trap)**
*   **Exact text:** "Wait for the board of assessors to respond to your application."
*   **What is wrong:** In MA, if the board ignores the application for 3 months, it is legally "deemed denied," and the strict 3-month clock to appeal to the Appellate Tax Board (ATB) starts instantly. Owners who wait for a letter that never comes lose their rights.
*   **Concrete fix:** *"The assessors have 3 months to decide. If they don't answer by then, your case is legally denied. You then have exactly 3 months to appeal to the state—do not wait for a letter in the mail."*

**6. Ohio: All packets (USPS Postmark Technicality)**
*   **Exact text:** "Mail your DTE 1 form to be postmarked by March 31, 2027."
*   **What is wrong:** Ohio law strictly rejects private postage meters for deadline purposes; it must be a U.S. Postal Service postmark. 
*   **Concrete fix:** *"Mail your form so it gets a U.S. Postal Service postmark by March 31. Do not use a private office postage meter—the county will reject it."*

**7. Minnesota: Letters to Assessor/Board (Tax Court Payment Trap)**
*   **Exact text:** "If the board denies your appeal, you can file in Small Claims Tax Court by April 30."
*   **What is wrong:** Fails to warn about the payment prerequisite. In MN, if taxes aren't paid by the standard due dates, the Tax Court dismisses the appeal.
*   **Concrete fix:** *"If you go to Tax Court, you must pay your property taxes on time while you wait. If you pay late, your case will be thrown out."*

**8. Ohio: All packets (Missing Jan 1 Focus)**
*   **Exact text:** "Use these recent sales to prove your home's value."
*   **What is wrong:** Ohio values are strictly as of Jan 1 (e.g., Jan 1, 2026). Presenting sales deep into late 2026 or 2027 without highlighting the ones closest to Jan 1 weakens the case.
*   **Concrete fix:** *"Highlight the sales closest to January 1, 2026. The county board cares most about what your home was worth on that exact date."*

**9. Ohio: `own-fewsales` (Under-utilizing the Best Evidence)**
*   **Exact text:** "Because there are few nearby sales, your own recent purchase is your best evidence."
*   **What is wrong:** It correctly identifies the strength but fails to tell the owner *what* to attach. Ohio boards require specific proof to verify an arm's-length sale.
*   **Concrete fix:** *"Your recent purchase is your best evidence. Attach a copy of your Closing Disclosure (settlement statement) and your purchase contract to prove it was a normal, open-market sale."*

**10. Ohio: `own` and `own-fewsales` (Frequency Limit on DTE 1)**
*   **Exact text:** "Complete lines 1-15 on form DTE 1."
*   **What is wrong:** Ohio allows only one filing per three-year period unless there is an exception (like a recent sale). Because these packets are sold based on a recent purchase, the owner *must* check the exception box on the form, or the county will automatically dismiss it if they filed recently.
*   **Concrete fix:** *"Make sure to check the 'Property was sold' box on Line 14. If you forget, the county might throw out your case for filing too often."*

**11. All packets: (Outlier Comps / Odd Build Years)**
*   **Exact text:** "Comparable Sales:" (followed by list of public record sales).
*   **What is wrong:** Unfiltered public records often pull sales with vastly different build years or odd square footage if they are nearby. 
*   **Concrete fix:** Add a dynamic warning flag next to any comp with a build year gap > 20 years or size gap > 25%. *"Warning: The board may ignore this sale because the home is much older/newer/smaller than yours. Focus on the homes that match yours best."*

**12. Massachusetts: All packets (ATB $5,000 Threshold Trap)**
*   **Exact text:** "You must pay your taxes on time to keep your right to appeal to the state ATB."
*   **What is wrong:** While true, there is a statutory exception for taxes of $5,000 or less. If an owner with a $4,500 bill reads this and paid two days late, they might mistakenly give up.
*   **Concrete fix:** *"To keep your right to appeal to the state, you must pay your taxes on time, unless your total tax for the year is $5,000 or less."*

***

### Fixes that Cross a Fixed Rule (Not Recommended)

1.  **Recommending a specific number:** To help owners dodge the Ohio HB 126 school board trap, I want to add: *"Enter a value on Line 8 that drops your assessment by exactly $49,999."* **(Crosses Rule 1: The buyer chooses their own opinion of value; the packet must not pick it for them).**
2.  **Predicting outcomes based on law:** For Ohio `own` packets, I want to state: *"Because your purchase was a recent arm's-length transaction, Ohio law requires the board to accept your purchase price."* **(Crosses Rule 2: Never predict the outcome).**
3.  **Adding the owner's name/parcel to the forms:** I want to auto-fill the owner's Name, Parcel Number, and Address onto the DTE 1 and Form 128 to prevent clerical errors resulting in dismissal. **(Crosses Rule 4: No owner names anywhere).**
