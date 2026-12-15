<!-- model: gemini-3.1-pro-preview -->
Here is the design and editorial review of the packet formatting. Because these are generated from raw public records, the primary focus is removing the "database dump" feel so the buyer trusts their $39 investment. 

### Polish and Formatting Findings

**1. Raw database date formats**
*   **Files:** All packets (especially `*-sales` and `*-own`)
*   **Exact text:** "Sale date: 2024-10-15" (and similar dates in the comparison tables)
*   **What is wrong:** ISO date formats (YYYY-MM-DD) look robotic, hard to scan on mobile, and immediately signal an auto-generated document rather than a polished report.
*   **Concrete fix:** Format all dates into standard, plain-English styles: "Oct 15, 2024". 

**2. ALL CAPS addresses from public records**
*   **Files:** All packets
*   **Exact text:** "Property: 123 MAIN ST" or "Assessed to: 456 OAK AVE"
*   **What is wrong:** County assessor data is usually stored in all capital letters. Passing this straight through to the PDF looks visually aggressive and unfinished.
*   **Concrete fix:** Apply a Title Case function to all street strings before PDF generation: "123 Main St".

**3. Unformatted currency and decimals**
*   **Files:** All packets with comparison tables (`*-sales`, `*-assess-only`)
*   **Exact text:** "Price: 350000" and "Sqft: 2045.5"
*   **What is wrong:** Missing commas in large numbers makes them hard to read at a glance. Decimals on square footage add unnecessary clutter. 
*   **Concrete fix:** Add thousands separators to all money/metric values, add the dollar sign, and round square footage to whole numbers: "Price: $350,000" and "Sqft: 2,045".

**4. Floating fill-in lines**
*   **Files:** All packets 
*   **Exact text:** "My opinion of value is $_______ ."
*   **What is wrong:** Standard underscore characters often sit too low on the baseline, break awkwardly on mobile screens, and look like a cheap placeholder.
*   **Concrete fix:** Use a styled, fixed-width input box or a continuous dotted border with a subtle light-gray background so it looks like a deliberate form field: `[ $ ________________ ]`.

**5. Page break orphans**
*   **Files:** All packets with tables (`mass-assess-only`, `*-sales*`)
*   **Exact text:** N/A (Visual layout issue)
*   **What is wrong:** Headings like "Recent Similar Sales" sometimes appear at the very bottom of page 1, with the actual table pushed to page 2. In some cases, a 3-row table splits across two pages.
*   **Concrete fix:** Apply `page-break-after: avoid` to all section headers, and `page-break-inside: avoid` to all tables in the PDF generator so they stay intact.

**6. Empty tables in low-data scenarios**
*   **Files:** `*-own-fewsales` and `mass-assess-only`
*   **Exact text:** A table header with "Address | Sale Date | Price" followed by an empty white space or "0 found."
*   **What is wrong:** Displaying an empty table visually highlights a weakness in the data and looks like a software error. 
*   **Concrete fix:** If a variable returns zero comparison sales, hide the table entirely. Replace it with one plain sentence: "No recent sales of similar homes were found nearby."

**7. Clunky cross-jurisdiction formatting**
*   **Files:** `*-x-*` (neighboring town comparisons)
*   **Exact text:** "Comparison home at 789 PINE LN is in NEIGHBORING TOWN OF SPRINGFIELD."
*   **What is wrong:** Concatenating the raw town string makes it read like a robot wrote it, wasting space on mobile.
*   **Concrete fix:** Integrate the town naturally into the address string with an asterisk or badge: "789 Pine Ln, Springfield (neighboring town)".

**8. Table column crowding**
*   **Files:** `*-sales*` packets
*   **Exact text:** Columns for "Beds", "Baths", "SqFt", "Year Built"
*   **What is wrong:** Seven or eight distinct columns squish the PDF on a portrait mobile screen, causing text to stack awkwardly (e.g., "Sale\nPrice").
*   **Concrete fix:** Combine related property specs into a single column to save horizontal space. Merge beds, baths, and square footage into one "Specs" column: "3 Bed, 2 Bath\n2,045 sqft".

**9. Awkward presentation of unfavorable data**
*   **Files:** `*-own-salesnotlower`
*   **Exact text:** "Note: The average recent sale price is $425,000, which is HIGHER than your assessment."
*   **What is wrong:** Capitalizing "HIGHER" draws unnecessary visual attention to the weakest part of the buyer's case.
*   **Concrete fix:** Remove the editorializing and just state the math neutrally: "Note: The average recent sale price of these homes was $425,000."

**10. Blind line references**
*   **Files:** `ohio-*` packets
*   **Exact text:** "Put this number on DTE 1 Line 8."
*   **What is wrong:** Forcing the user to cross-reference a blank line number on the state form creates friction.
*   **Concrete fix:** Include the exact label of the form line so they know they are in the right spot: "Put this on DTE 1, Line 8 (Requested change in taxable value)."

**11. Disclaimer placement hierarchy**
*   **Files:** All packets
*   **Exact text:** "Not an appraisal, not legal advice, not affiliated with any county/city/government office."
*   **What is wrong:** Right now, this mandatory line blends into the body text. 
*   **Concrete fix:** Move this text to the footer of every page in a smaller, italicized, low-contrast gray font. It satisfies the legal/business requirement without cluttering the user's actionable steps.

### Fixes that cross a fixed rule (Do not implement)

*   **Crosses Rule 1 (Buyer chooses own value):** In the `ohio-own` packets, it would look much cleaner to auto-fill the form's "Requested Value" blank with the buyer's exact recent purchase price, rather than leaving a blank `[ $ ________ ]` line. However, we cannot fill this in for them; the buyer must choose and write their own opinion of value.
*   **Crosses Rule 2 (Predicting savings):** It would greatly improve the perceived value of the $39 packet to add a clean, bold chart at the top saying: *"If the county accepts your recent purchase price, your estimated tax savings is $X."* However, this explicitly violates the rule against predicting outcomes or savings.
*   **Crosses Rule 4 (No names):** To make the Minnesota letters feel more polished and formal, a traditional business letter format would auto-fill the sender's block at the top left with the homeowner's name and address. However, no owner names are allowed anywhere in the system.
