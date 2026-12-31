<!-- model: gemini-3.1-pro-preview -->
Based on the formatting clues, file descriptions, and database-to-PDF generation artifacts described in your brief, here is a design and editorial review of the packets. 

The focus is on removing the "auto-generated" feel so the $39 price tag feels justified by a highly polished, trustworthy, and visually clean product.

### Design, Formatting & Polish Findings

**1. Awkward Page Breaks in Tables (sales, assess-only, -x-)**
*   **The Issue:** Comparison tables split randomly across pages, leaving the table header on page 2 and the data rows on page 3. This looks like a raw database dump.
*   **Exact Text/Element:** *Table grid splitting mid-row.*
*   **The Fix:** Apply a CSS/PDF `page-break-inside: avoid` rule to all comparison tables and charts. If a table won't fit on the remaining page space, push the entire table to the next page.

**2. Robotic Date Formats (All packets)**
*   **The Issue:** Raw ISO date outputs look unfinished and technical.
*   **Exact Text:** "The property was purchased on 2024-10-15."
*   **The Fix:** Reformat via your generation script to standard plain English: "The property was purchased on October 15, 2024."

**3. Database Capitalization of Addresses (All packets)**
*   **The Issue:** Public property records usually store addresses in ALL CAPS. Printing this directly screams "auto-generated."
*   **Exact Text:** "Subject Property: 123 MAIN ST" or "456 ELM STREET"
*   **The Fix:** Run all address variables through a Title Case script before generating the PDF: "123 Main St".

**4. Misaligned/Wrapping Fill-in Lines (All packets)**
*   **The Issue:** Underscores used for fill-in-the-blanks (e.g., `_________`) break awkwardly across lines on mobile screens and look jagged in print if a proportional font is used.
*   **Exact Text:** "My requested value is $_______" (where the line breaks midway).
*   **The Fix:** Replace underscore strings with a fixed-width, light-gray underline border or a subtle light-gray box (`background-color: #f3f4f6; border-bottom: 1px solid #000;`). It looks intentional, modern, and never line-wraps awkwardly.

**5. Pluralization/Grammar Errors on Dynamic Counts (own-fewsales, assess-only)**
*   **The Issue:** Hardcoded text wrapping around dynamic integer variables results in bad grammar when the variable is "1".
*   **Exact Text:** "Based on 1 recent sales in the neighborhood..."
*   **The Fix:** Add a conditional pluralization check in the code. "Based on 1 recent sale..."

**6. Clunky Variable Handling for Neighboring Towns (-x- packets)**
*   **The Issue:** Dropping the raw jurisdiction name into the sentence reads poorly.
*   **Exact Text:** "Comparison properties are located in neighboring CITY OF NEWTON."
*   **The Fix:** Force Title Case and add the proper article: "Comparison properties are located in the neighboring city of Newton."

**7. "Null" or Blank Database Fields (own, own-fewsales)**
*   **The Issue:** When a comparison home lacks data (like a missing prior sale date), the script outputs a blank space or a raw zero, causing the table to look broken.
*   **Exact Text:** "Prior Sale Date: " or "Prior Sale Date: 0"
*   **The Fix:** If the variable is empty, gracefully output "N/A" or "No recent sale" so the space looks purposefully filled.

**8. Clunky Table Headers (sales, assess-only)**
*   **The Issue:** Headers use raw database shorthand. 
*   **Exact Text:** "sq_ft", "sale_price", "yr_blt"
*   **The Fix:** Use clean, spaced typography: "Sq Ft", "Sale Price", "Year Built".

**9. Confusing Framing (own-salesnotlower)**
*   **The Issue:** The text explaining why the owner's purchase matters more than nearby sales is clunky and sounds defensive. 
*   **Exact Text:** "Even though nearby sales point higher, my own purchase was lower."
*   **The Fix:** State the fact firmly and plainly: "Recent nearby sales were higher, but my actual purchase price of $_______ is the best indicator of this property's market value."

**10. Visual Hierarchy of Instructions (All packets)**
*   **The Issue:** The instructions for filing read as a single wall of text. Mobile readers will skim and miss deadlines.
*   **Exact Text:** "File this by March 31, 2027. You must send it to the Board of Revision. USPS postmarks count..."
*   **The Fix:** Use bold bullet points for critical logistics. 
    *   **Deadline:** March 31, 2027 (USPS postmark counts; private meters do not).
    *   **Where:** County Board of Revision.

**11. Notary Ambiguity (Ohio packets)**
*   **The Issue:** Because counties differ on requiring a notary for DTE 1, the current warning is easily missed. 
*   **Exact Text:** "Note: check if your county requires a notary."
*   **The Fix:** Put this in a callout box (light colored background). "Important: Counties differ on notary rules. Call your county auditor to ask if Form DTE 1 must be notarized before you sign it."

**12. Unfriendly Chart Labels (sales)**
*   **The Issue:** Bar charts use appraisal industry jargon.
*   **Exact Text:** "Subject vs. Comps"
*   **The Fix:** Plain language: "Your Home vs. Similar Sales." 

**13. Intimidating Legal Jargon (Minnesota packets)**
*   **The Issue:** Describing the Tax Court fees sounds like an invoice.
*   **Exact Text:** "Cost is $150 fee plus law library fee."
*   **The Fix:** Soften the phrasing: "Filing in Small Claims requires a $150 fee, plus a small local law library fee."

**14. Overly Complex Deadline Explanation (Massachusetts packets)**
*   **The Issue:** The rule for quarterly towns is accurate but reads like a math problem.
*   **Exact Text:** "Due on the first actual bill's due date (Feb 1; if actual bills mailed after Dec 31, May 1 or 30 days after mailing, whichever is later)."
*   **The Fix:** Use a clean "If/Then" bullet format:
    *   **Usually:** Due February 1, 2027.
    *   **Exception:** If your town mailed the actual bills after December 31, it is due May 1 (or 30 days after they were mailed, whichever is later).

**15. ATB Tax Payment Disclaimer (Massachusetts packets)**
*   **The Issue:** The phrasing on preserving appeal rights is a bit cramped.
*   **Exact Text:** "Taxes must be paid on time to keep ATB rights unless tax is $5,000 or less."
*   **The Fix:** "To protect your right to appeal later, you must pay your property taxes on time (unless your total tax is $5,000 or less)."

---

### Fixes that Cross a Fixed Rule (Do Not Implement)

As requested, here are improvements a designer or editor would normally make to boost the "premium" feel of a $39 product, but which **must not be used** because they violate your strict business rules:

*   **Violates Rule 1 (Buyer chooses own value):** Pre-filling the "Requested Value" line on the final forms by automatically calculating a 10% reduction or matching the lowest comparable sale. *Reason: The packet must not pick the value for them.*
*   **Violates Rule 2 (Never predict savings):** Adding a "Projected Tax Savings" column to the comparison tables using the town's current millage rate. *Reason: You cannot predict the outcome or savings.*
*   **Violates Rule 4 (No owner names):** Pulling the deed owner's name from the public record to generate a personalized cover letter (e.g., "Prepared for John Doe"). *Reason: No owner names anywhere.*
*   **Violates Rule 3 (Not an appraisal/legal advice):** Rebranding the output packet as a "Mini-Appraisal Report" or "Legal Appeal Kit" to make it sound more authoritative. *Reason: Must maintain the strict disclaimer that this is self-help, not an appraisal or legal advice.*
