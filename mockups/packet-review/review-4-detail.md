<!-- model: gemini-3.1-pro-preview -->
Here is the review of the packets, ordered from most serious (active harm to the homeowner’s case) to least. 

### Findings

**1. `ma-essex-ma-own-179-rosemont-st.pdf`**
*   **Exact text:** "The exhibits in this packet, two copies: one to file, one for you" (Page 8) and "Enclosed: Exhibit 1 (recent sales of similar homes), Exhibit 2 (assessed values of similar homes)" (Page 7).
*   **What is wrong:** The owner bought the home for $475k, but the 2 sales in Exhibit 1 ($665k and $709k) and the 25 assessments in Exhibit 2 all point to a value much *higher* than the subject's $486k assessment. Submitting these exhibits gives the assessors proof that the home is actually under-assessed, destroying the owner's case.
*   **Concrete fix:** When exhibits point higher than the assessment, conditionally drop them from the checklists and statement, and add a bold warning to Page 1: "The recent sales and assessed values in the exhibits point higher than your current assessment. Do not file Exhibits 1 and 2, as they will hurt your case. Rely only on your own recent purchase."

**2. `oh-franklin-own-salesnotlower-3622-backstretch-wy.pdf`**
*   **Exact text:** "2. Your strongest evidence first: your purchase, your appraisal, or the recent sales in Exhibit 1" (Page 11) and "Recent sales of similar homes (Exhibit 1)" (Page 9 checkbox).
*   **What is wrong:** Exhibit 1 yields a median value of $640,628, nearly $100,000 over the auditor's value. The boilerplate checklist encourages the owner to submit this as "strongest evidence," which undermines their $530,000 purchase case.
*   **Concrete fix:** Automatically remove the Exhibit 1 checkbox and checklist mentions when the sales point higher. Add a warning to Exhibit 1: "These recent sales point to a value higher than your assessment. Do not submit this list to the board."

**3. `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf`**
*   **Exact text:** "Recent sales of similar homes (Exhibit 1)" (Page 8 checkbox).
*   **What is wrong:** Exhibit 1 contains only a single sale for $240,000, which is higher than the auditor's $207,600 value. Recommending the owner include it hurts their case for a $150,000 value. 
*   **Concrete fix:** Remove the checkbox for Exhibit 1. Add a warning to the exhibit itself: "The only recent sale found points to a value higher than your assessment. Do not submit this exhibit."

**4. `ma-norfolk-ma-assess-only-10-seaport-dr-2616.pdf`**
*   **Exact text:** "10 Seaport Dr #2616 (subject) ... 2024-05-30 · $597,000" (Page 4 table).
*   **What is wrong:** The packet focuses entirely on similar assessments but ignores the fact that the owner bought the unit 18 months ago for $597,000, which is *higher* than the $568,200 assessed value. Assessors will immediately use this sale to deny the abatement, and the owner is not warned about their own harmful fact.
*   **Concrete fix:** Add a warning to Page 1: "Records show you bought this property in May 2024 for $597,000, which is higher than the assessed value. Assessors weigh your own recent purchase heavily, making this a very difficult case to win."

**5. `oh-summit-sales-x-1525-massillon-rd.pdf`**
*   **Exact text:** "820 Brown St 2026-05-22 $28,000 1,620 1887 $17" (Page 4).
*   **What is wrong:** The $28,000 sale is a massive outlier ($17/sq ft) compared to the others ($167k and $139k). It artificially drags the median down to $61/sq ft. Boards will easily spot this as a likely distressed sale, foreclosure, or tear-down, severely weakening the owner's credibility if they rely on it blindly.
*   **Concrete fix:** Flag the outlier below the table: "The $28,000 sale is unusually low. It may be a foreclosure or a home needing major repairs. The board will likely reject it unless you can prove it was a normal open-market sale."

**6. `oh-union-sales-12639-black-rd.pdf`**
*   **Exact text:** "16637 School St 2025-12-30 $56,000 943 1900 $59" (Page 4).
*   **What is wrong:** Similar to the Summit County packet, a $56,000 sale is a severe outlier against the $135k and $243k sales in the same table. 
*   **Concrete fix:** Flag the outlier below the table: "The $56,000 sale is much lower than the others. Check if it was a foreclosure or needs major repairs, as the board often dismisses extreme low sales."

**7. `oh-medina-own-fewsales-530-marsh-way.pdf`**
*   **Exact text:** "Exhibit 1, with the sales you checked and kept" (Page 10 checklist) and "Recent sales of similar homes (Exhibit 1)" (Page 8 checkbox).
*   **What is wrong:** The packet states on Page 1 that "Few recent sales were found near this home," and there is physically no Exhibit 1 generated. The boilerplate text confuses the owner by telling them to submit a missing page.
*   **Concrete fix:** Program the packet to hide all text referencing Exhibit 1 from the worksheet, statement, and checklists when the exhibit is not generated.

**8. `mn-dakota-mn-over-10240-175th-street-west.pdf`**
*   **Exact text:** "Similar homes above with a recorded sale in the last 24 months: 2." (Page 4).
*   **What is wrong:** Minnesota tax courts and boards rely heavily on actual market sales, but the packet buries two very strong market sales ($474k and $400k—both well below the $548k subject value) in a table dedicated to county *assessed* values. 
*   **Concrete fix:** Pull the two sold homes into a separate "Exhibit 2: Recent sales of similar homes". Sales are the best evidence and should not be buried as a footnote in an assessed-values table.

**9. `mn-ramsey-mn-over-x-1540-english-st.pdf`**
*   **Exact text:** "2977 Rice St, Roseville ... 4.2 mi" and "1761 Englewood Ave ... 6.5 mi" (Page 3).
*   **What is wrong:** Using homes 4 to 6.5 miles away across different cities (Roseville vs. St. Paul) is terrible evidence for an appeal in a dense urban/suburban area. 
*   **Concrete fix:** Add a warning to the exhibit: "These comparison homes are several miles away and in different cities. Assessors give the most weight to homes in your own neighborhood and may ignore distant sales."

**10. `oh-stark-sales-x-4685-brunnerdale-ave-nw.pdf`**
*   **Exact text:** "7160 Strausser St Nw, North Canton ... 3.2 mi" (Page 4).
*   **What is wrong:** The comparable sales are roughly 3 miles away. Using homes from far neighborhoods is very weak evidence for a Board of Revision hearing, but the owner isn't warned.
*   **Concrete fix:** Add a warning to the exhibit: "These sales are about 3 miles from your home. The board prefers comparison homes in your immediate neighborhood, so they may give these limited weight."

**11. `ma-bristol-ma-sales-16-oaklawn-st.pdf`**
*   **Exact text:** "61 Capitol St 1,342 1922 2025-07-30 $475,000 $354" (Page 3).
*   **What is wrong:** The subject is assessed at $341 per sq ft. This comp sold for $354 per sq ft, which points to a *higher* value than the assessment and dilutes the owner's case.
*   **Concrete fix:** Add a warning under Exhibit 1: "Note that 61 Capitol St sold for more per square foot than your assessment. Assessors may use it against you, so be ready to explain why your home is worth less."

**12. `oh-franklin-own-3675-kassidy-dr.pdf`**
*   **Exact text:** "3636 Beulah Park Dr 2025-06-11 $806,500 2,497 2025 $323" and "3692 Kassidy Dr ... $430,000 ... $156" (Page 5).
*   **What is wrong:** The sales prices range extremely widely from $430k to $806k. The $806k sale is much higher than the owner's $605k purchase, which could easily be used by the board to defend the $681k auditor value.
*   **Concrete fix:** Add a note under Exhibit 1: "These sales prices vary widely. The highest sales point to a value above your purchase price, so be ready to explain why they sold for more than your home."

**13. All Ohio Packets (e.g., `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf`)**
*   **Exact text:** "The board's rules say a printed complaint must be signed in front of a notary." (Page 3) vs "Sign and date the form as it asks." (Page 7).
*   **What is wrong:** Form DTE 1 contains a jurat block. If the instructions on Page 7 just say "Sign and date the form," the owner might sign it at home before taking it to a notary, which invalidates the notarization.
*   **Concrete fix:** Change Page 7 signature instructions to: "Do not sign the form until you are in front of a notary, as required by the board."

**14. All Ohio Packets (e.g., `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf`)**
*   **Exact text:** "Column B, current full market value: $207,600 in our data..." (Page 7).
*   **What is wrong:** Form DTE 1 asks for "True Value (Fair Market Value)" in one column and "Taxable Value" (35%) in another. "Current full market value" isn't the exact DTE 1 phrasing and might lead owners to copy the 35% taxable value shown on their tax bill by mistake.
*   **Concrete fix:** Change the text to exactly match the DTE 1 form: "Column B, current True Value (Fair Market Value): $207,600 in our data. Do not use the 35% taxable value."

**15. `mn-dakota-mn-over-10240-175th-street-west.pdf`**
*   **Exact text:** "A homestead with one home, or any home valued under $300,000, can use the court's simpler Small Claims Division." (Page 2).
*   **What is wrong:** The property is valued at $548,400. If it is not a homestead, it does not qualify for Small Claims. The text correctly states the rule, but doesn't explicitly warn the owner to verify their specific status given their high home value.
*   **Concrete fix:** Change to: "Because your value is over $300,000, you can only use Small Claims if the home is classified as your homestead. Check your tax bill to confirm your homestead status."

### Fixed Rules Conflict
*(No suggested fixes conflict with the fixed rules. Hiding harmful exhibits or warning owners not to submit data that points to a higher valuation is standard self-help advocacy and does not violate the rule against picking the owner's value).*
