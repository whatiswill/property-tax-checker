<!-- model: gemini-3.1-pro-preview -->
Here are the findings, ordered from most serious to least serious. None of these fixes conflict with the fixed rules; in fact, several enforce the rule to give the buyer the strongest honest facts.

**1. Exhibit 2 harms the owner's case (Massachusetts)**
* **Packet:** `ma-essex-ma-own-179-rosemont-st.pdf`
* **Text:** "Enclosed: Exhibit 1 (recent sales of similar homes), Exhibit 2 (assessed values of similar homes)" (Page 7) and "Gather ... The exhibits in this packet, two copies: one to file, one for you" (Page 8).
* **What is wrong:** Exhibit 2 shows the subject home is assessed *lower* per square foot than all 25 similar homes ("0 of 25"). Instructing the owner to file this exhibit actively undermines their claim that their home is overvalued compared to neighbors.
* **Fix:** Add logic to omit Exhibit 2 from the Statement's enclosures and the "Gather" checklist if the subject home is assessed lower per sq ft than the median of the comparison homes.

**2. Exhibit 1 harms the owner's case (Ohio)**
* **Packet:** `oh-franklin-own-salesnotlower-3622-backstretch-wy.pdf`
* **Text:** "[ ] Recent sales of similar homes (Exhibit 1)" (Page 9) and "2. Your strongest evidence first: your purchase, your appraisal, or the recent sales in Exhibit 1 and why those homes are like yours." (Page 11).
* **What is wrong:** Exhibit 1 shows recent sales pointing to a *higher* value ($246/sq ft) than the subject's assessed value ($210/sq ft). Telling the owner to submit these sales or argue based on them works against their request for a reduction.
* **Fix:** When nearby sales point to a higher value ("salesnotlower"), hide the Exhibit 1 checkbox on the Statement and remove the advice to use Exhibit 1 as evidence from the Checklists. 

**3. Incomplete signature instructions for notarized forms (Ohio)**
* **Packets:** `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf` and `oh-summit-sales-x-1525-massillon-rd.pdf`
* **Text:** "Line 15 is for local governments, not homeowners. Sign and date the form as it asks. You are declaring under penalty of perjury that it is true." (Page 7).
* **What is wrong:** Cuyahoga and Summit counties require the DTE 1 form to be notarized (as correctly noted on page 3). Instructing the user on the Worksheet simply to "Sign and date the form as it asks" may cause them to sign it at home without a notary, risking dismissal.
* **Fix:** For counties demanding notarization, change the instruction to: "Sign and date the form in front of a notary as it asks."

**4. Two separate letters printed on the same page (Ohio)**
* **Packets:** All Ohio packets (e.g., `oh-franklin-own-3675-kassidy-dr.pdf` page 9)
* **Text:** The "Statement of the owner" to the Board of Revision and the "Request to correct a property record" to the County Auditor share the same physical page.
* **What is wrong:** These are two distinct letters intended for different government offices. A user cannot mail them to separate locations without physically cutting the page in half. 
* **Fix:** Insert a page break immediately before the "Request to correct a property record" letter so it prints on its own separate sheet.

**5. Instructing users to attach a non-existent exhibit (Ohio)**
* **Packet:** `oh-medina-own-fewsales-530-marsh-way.pdf`
* **Text:** "[ ] Recent sales of similar homes (Exhibit 1)" (Page 8) and "Gather ... Exhibit 1, with the sales you checked and kept" (Page 10).
* **What is wrong:** This packet found zero recent sales, so Exhibit 1 was completely (and correctly) omitted from the document. However, the Statement and Checklist still instruct the user to attach and gather a non-existent exhibit.
* **Fix:** When there are zero sales and no Exhibit 1 is generated, remove all references to Exhibit 1 from the Statement checkboxes and the "Gather" checklist.

**6. Confusing blank line on the Worksheet (Ohio)**
* **Packets:** All Ohio packets (e.g., `oh-union-sales-12639-black-rd.pdf` page 7)
* **Text:** "Lines 1 to 5: owner and contact · ____________ . You are the owner filing for yourself, so the lines for an agent stay blank."
* **What is wrong:** The blank line appears to be a stripped variable (like the owner's name, omitted due to privacy rules). It leaves a confusing empty underscore with no instruction on what to write in that space.
* **Fix:** Replace the blank line with a clear instruction: "Write your name, address, phone and email. You are the owner filing for yourself..."

**7. Math logic error in Worksheet instructions (Ohio)**
* **Packets:** All Ohio packets (e.g., `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf` page 7)
* **Text:** "Column C, the change you ask for: Column A minus Column B."
* **What is wrong:** Column A is the proposed (lower) value and Column B is the current (higher) value. Subtracting B from A results in a negative number, which is mathematically confusing for a user trying to calculate their requested decrease.
* **Fix:** Change the text to: "Column C, the change you ask for: Column B minus Column A" or "The difference between Column B and Column A."

**8. Missing county value in the hearing script (Minnesota)**
* **Packets:** All Minnesota packets (e.g., `mn-dakota-mn-over-10240-175th-street-west.pdf` page 8)
* **Text:** "1. “I own 10240 175th Street West. My 2027 value is _________________.”"
* **What is wrong:** Unlike the Massachusetts and Ohio scripts which intelligently pre-fill this slot with the county's assessed value, this line is left blank. Because line 4 later asks for the owner's requested value, line 1 is ambiguous and confusing.
* **Fix:** Populate the blank with the county's value to match the structure of other states: "My 2027 value is $548,400."

**9. Broken section numbering across all states (All states)**
* **Packets:** All packets across all states
* **Text:** Section headings like "PART 1", "PART 3", "PART 4" appear in the headers. 
* **What is wrong:** The numbering is broken (e.g., skipping Part 2 in MA and MN, skipping Part 3 in OH) and directly contradicts the sequential 1-7 numbered Table of Contents on the cover page.
* **Fix:** Remove the "PART X" labels from the section headers entirely and just use the descriptive titles, or ensure the part numbers sequentially match the cover page list.

**10. Orphaned Table of Contents line (Ohio)**
* **Packet:** `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf`
* **Text:** "7. Checklists: what to check, gather and say" (Page 2).
* **What is wrong:** The Table of Contents spills over onto page 2, leaving a single line stranded on a page by itself before the actual content begins on page 3.
* **Fix:** Adjust the vertical spacing on the cover page so the entire contents list fits on page 1.
