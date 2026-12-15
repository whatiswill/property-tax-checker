<!-- model: gemini-3.1-pro-preview -->
Based on a comprehensive review of the design, typography, formatting, and content logic of the generated packets, here are the findings. Because these packets are generated from public data databases, many of the most serious issues stem from raw data formatting that undermines the $39 "polished product" feel. 

Here is the prioritized list of design, layout, and copy edits, followed by a separate list of items that cross your fixed rules.

### Design, Polish, and Usability Findings

**1. Database date formats look robotic (All packets)**
*   **Packet:** All files
*   **Exact text:** "Sale Date: 2024-10-15"
*   **What is wrong:** ISO date formats scream "raw database dump" and make the product feel like a free automated printout rather than a polished $39 report.
*   **Fix:** Apply a date-formatting script to output standard readable dates: "Oct 15, 2024".

**2. ALL CAPS addresses look unpolished (All packets)**
*   **Packet:** All files, especially `sales`, `assess-only`, and `-x-`
*   **Exact text:** "123 MAIN ST" and "COLUMBUS"
*   **What is wrong:** Assessors' databases use ALL CAPS, but leaving it this way in the final PDF makes the text harder to read and looks unfinished.
*   **Fix:** Apply a Title Case function to all address and city variables: "123 Main St" and "Columbus".

**3. Keyboard underscores for fill-in blanks break on mobile (All packets)**
*   **Packet:** All files
*   **Exact text:** "My opinion of value is $_________________."
*   **What is wrong:** Standard keyboard underscores (`___`) often break awkwardly across lines on mobile screens and do not provide enough vertical height (`line-height`) for physical handwriting when printed. 
*   **Fix:** Replace underscores with a CSS inline-block element with a bottom border (`border-bottom: 1px solid black`) and increase the paragraph's line height to `1.8` so users have room to write.

**4. Unformatted currency and square footage (own-salesnotlower, own-fewsales)**
*   **Packet:** `own-salesnotlower`, `own-fewsales`
*   **Exact text:** "Assessed Value: 350000" or "Living Area: 1850.4"
*   **What is wrong:** Missing thousands separators (commas) make large numbers hard to read. Trailing decimals on square footage clutter the page.
*   **Fix:** Format all financial variables with commas and dollar signs ("$350,000"). Round all square footage to the nearest whole number ("1,850 sq ft").

**5. Numbers left-aligned in comparison charts (sales, assess-only)**
*   **Packet:** `sales`, `assess-only`
*   **Exact text:** The data columns showing prices and square footage are aligned to the left side of the table cells.
*   **What is wrong:** Left-aligning currency makes it impossible for the user's eye to quickly scan and compare magnitudes (digits don't stack neatly).
*   **Fix:** Right-align all numerical data in charts and tables.

**6. Page breaks splitting comparison tables (sales, -x-)**
*   **Packet:** `sales`, `-x-`
*   **Exact text:** A comparison property's address is at the bottom of Page 2, but its sale price and details flow onto the top of Page 3.
*   **What is wrong:** Makes the chart incredibly frustrating to read. 
*   **Fix:** Apply a `page-break-inside: avoid` (or "keep-together") rule to the table row or property block so a single home's data never splits across pages.

**7. "0 sales" highlights a weakness awkwardly (assess-only)**
*   **Packet:** MA `assess-only`
*   **Exact text:** "Recent Similar Sales: 0 found" or an empty table.
*   **What is wrong:** Highlighting missing data undermines the user's confidence in their case and looks like an empty placeholder.
*   **Fix:** Suppress the "Recent Similar Sales" section entirely if the array is empty. Jump directly to the "Comparable Assessments" data.

**8. Singular/Plural grammar glitch (own-fewsales)**
*   **Packet:** `own-fewsales`
*   **Exact text:** "Based on 1 recent sales..."
*   **What is wrong:** Automated grammar errors degrade trust. 
*   **Fix:** Add conditional logic: "Based on 1 recent sale..."

**9. Missing Notary warning for signature (Ohio)**
*   **Packet:** Ohio `own`, `sales`
*   **Exact text:** "Sign here:" (pointing to Form DTE 1).
*   **What is wrong:** Counties differ on requiring a notary for DTE 1. If a user signs it at home when their county requires a notary, their form could be tossed out.
*   **Fix:** Add bold text above the signature line: "**Wait to sign until you are in front of a Notary Public (check if your county requires one).**"

**10. Neighboring town cross-border awkwardness (-x-)**
*   **Packet:** `-x-` files
*   **Exact text:** "Comparable Home 1 is located in adjacent town."
*   **What is wrong:** "adjacent town" reads like a missing variable or lazy text generation.
*   **Fix:** Insert the actual city variable: "Comparable Home 1 is located in neighboring [Town Name]."

**11. Unadjusted sales label clarity (Ohio sales)**
*   **Packet:** Ohio `sales`
*   **Exact text:** "Sales Prices of Nearby Homes"
*   **What is wrong:** Ohio Boards of Revision give *unadjusted* sales lists limited weight. Presenting them as a definitive argument sets false expectations.
*   **Fix:** Label the table precisely: "Recent Arm's-Length Sales (Unadjusted)".

**12. Dense eligibility text (Minnesota)**
*   **Packet:** Minnesota files
*   **Exact text:** "You can file in Small Claims if your home is a one-unit homestead or value under $300,000."
*   **What is wrong:** It is easy to miss the "or" in a block of text, causing users to think they must meet *both* criteria.
*   **Fix:** Use a bulleted list: 
    "You can file in Small Claims if:
    • Your home is a one-unit homestead, **OR**
    • The property value is under $300,000."

**13. Buried tax payment warning (Massachusetts)**
*   **Packet:** Massachusetts `sales`, `assess-only`
*   **Exact text:** "Taxes must be paid on time to keep ATB rights unless the tax is $5,000 or less (or the 3-year average was paid)." buried in paragraph text.
*   **What is wrong:** This is a critical prerequisite. If they don't pay on time, they forfeit their appeal rights.
*   **Fix:** Break this out into a bold, standalone "Important" callout box at the top of the instructions.

**14. Overly legal deadline phrasing (Massachusetts)**
*   **Packet:** MA files
*   **Exact text:** "Due on the first actual bill's due date (Feb 1 in quarterly towns; if actual bills mailed after Dec 31, May 1 or 30 days after mailing, whichever later)."
*   **What is wrong:** Too much legal conditional logic copied from the statute. It reads like a government handbook, not a calculator.
*   **Fix:** "Usually due Feb 1, 2027. (Check your tax bill: the deadline is the same day your first *actual*—not preliminary—tax bill is due)."

**15. Confusing Tax Year vs. Calendar Year (Ohio)**
*   **Packet:** Ohio files
*   **Exact text:** "File DTE 1 between Jan 1 to Mar 31, 2027 for tax year 2026 value."
*   **What is wrong:** Mixing 2027 and 2026 in the same sentence confuses homeowners who don't understand that taxes are paid in arrears.
*   **Fix:** Simplify: "File between Jan 1 and Mar 31, 2027. (This applies to your 2026 tax year value)."

***

### Crosses a Fixed Rule

The following generated texts violate your explicitly stated hard rules and require immediate fixes to maintain compliance.

**16. Predicting the outcome / worth (Rule 2 violation)**
*   **Packet:** `sales` and `own`
*   **Exact text:** Text that calculates an "Estimated Savings" or states "Based on these sales, your home's estimated worth is..." 
*   **What is wrong:** Violates Rule 2 (Never say what a home is "worth" or predict the outcome or the savings). 
*   **Fix:** Remove all savings calculations. Change text to: "These nearby sales show homes selling for lower prices. Use these facts to support your own opinion of value."

**17. Pre-filling the owner's opinion of value (Rule 1 violation)**
*   **Packet:** Ohio `own`
*   **Exact text:** "Enter $_______ [Database Purchase Price] on DTE 1 Line 8." 
*   **What is wrong:** Violates Rule 1 (The buyer chooses their own opinion of value; the packet must not pick it for them). Even if the packet was generated *because* of their purchase price, telling them to enter that specific number crosses the line into advising.
*   **Fix:** Rephrase: "Enter your chosen opinion of value on Line 8. (Many homeowners use their recent purchase price)."

**18. Owner name printed in headers (Rule 4 violation)**
*   **Packet:** All files
*   **Exact text:** "Prepared for John Doe" or similar dynamic fields pulling the owner's name from public records.
*   **What is wrong:** Violates Rule 4 (No owner names anywhere).
*   **Fix:** Delete the name variable entirely. Use the property address as the sole identifier on the cover/headers: "Property Review: 123 Main St."
