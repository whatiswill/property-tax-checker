<!-- model: gemini-3.1-pro-preview -->
Here is the review of the assessment packets. The findings focus on small but important details—typography, layout, and conditional logic—that give the documents an auto-generated feel. Fixing these will make the packets look like a premium, finished product.

### Design and Editing Findings

1. **Database date formatting**
   * **Files:** All packets (e.g., `ma-essex-ma-own-179-rosemont-st.pdf` Page 1)
   * **Text:** "...sold on 2025-07-24 for $475,000..."
   * **What is wrong:** The ISO 8601 date format (YYYY-MM-DD) looks like a raw database export rather than a document written for a human.
   * **Fix:** Use standard US date formatting in all body text and letters (e.g., "July 24, 2025").

2. **Orphaned headings**
   * **Files:** `oh-franklin-own-3675-kassidy-dr.pdf` Pages 3 & 4
   * **Text:** "Things to know before you file."
   * **What is wrong:** The heading sits at the very bottom of Page 3, while the bullet points it introduces start on Page 4. 
   * **Fix:** Tie headings to the first item in their list so they automatically jump to the next page if there isn't room for the first bullet.

3. **Orphaned lines and extreme widowing**
   * **Files:** `mn-ramsey-mn-over-x-1540-english-st.pdf` Pages 8 & 9
   * **Text:** "...opinion of your home's value. Consider one if the difference is large, the home is unusual, or you / are going to Tax Court."
   * **What is wrong:** The paragraph breaks across the page in the worst possible way, leaving just five words stranded by themselves on Page 9. 
   * **Fix:** Apply widow/orphan control to the document styles to ensure at least two lines of a paragraph wrap to a new page together.

4. **Empty pages with just a footer**
   * **Files:** `oh-medina-own-fewsales-530-marsh-way.pdf` Page 2
   * **Text:** Page 2 contains absolutely no body text, only the generic disclaimer in the footer. 
   * **What is wrong:** It looks like a broken print job. The "What is in this packet" list fits perfectly on Page 1, causing Page 2 to generate as a blank artifact.
   * **Fix:** Adjust the page break logic for the "What is in this packet" section so it doesn't force a new page if there is no overflow text.

5. **Disclaimer breaking across pages**
   * **Files:** `oh-franklin-own-3675-kassidy-dr.pdf` Pages 1 & 2
   * **Text:** "...We do not file, appear or" (Page 1) / "speak for you..." (Page 2).
   * **What is wrong:** The legal disclaimer in the footer breaks mid-sentence across two pages. 
   * **Fix:** Keep the entire disclaimer text block bound together so it never splits.

6. **Improper capitalization of street addresses**
   * **Files:** `oh-stark-sales-x-4685-brunnerdale-ave-nw.pdf` and `oh-franklin-own-salesnotlower-3622-backstretch-wy.pdf`
   * **Text:** "4685 Brunnerdale Ave Nw" and "3622 Backstretch Wy"
   * **What is wrong:** Directional abbreviations like "Nw" should be fully capitalized, and "Wy" is an awkward abbreviation for "Way" (it looks like Wyoming). 
   * **Fix:** Use a script to capitalize directional suffixes ("NW", "SW") and expand tricky abbreviations ("Way").

7. **Pluralization grammar error**
   * **Files:** `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf` Page 1
   * **Text:** "1 Similar homes with a sale in the last 2 years"
   * **What is wrong:** Grammar error on the plural "homes" when the data returns exactly 1.
   * **Fix:** Add conditional logic to drop the "s" when the count is 1 ("1 Similar home").

8. **Chart text gets cut off**
   * **Files:** `oh-erie-sales-1034-cove-park-blvd.pdf` Page 4
   * **Text:** "This home $189 per sq f"
   * **What is wrong:** The 't' in "ft" is completely sliced off by the right margin of the page.
   * **Fix:** Add right-side padding to the chart or shift the label positioning slightly left so it cannot overflow the page boundaries.

9. **Disconnected punctuation on fill-in lines**
   * **Files:** `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf` Page 7
   * **Text:** "Column A, your opinion of full market value: ____________________ . You choose this number..."
   * **What is wrong:** The space before the period looks like a typo.
   * **Fix:** Attach the period directly to the end of the underline without a space.

10. **Stray bullet point on Worksheet 1**
    * **Files:** `oh-franklin-own-3675-kassidy-dr.pdf` Page 8
    * **Text:** "Lines 1 to 5: owner and contact · . You are the owner filing for yourself..."
    * **What is wrong:** The bullet point followed by a period (`· .`) looks like an artifact from a missing variable. 
    * **Fix:** Remove the bullet and dot, leaving a clean instruction: "Lines 1 to 5: owner and contact ____________________. You are..."

11. **Stray bullet point on Worksheet 2**
    * **Files:** `ma-bristol-ma-sales-16-oaklawn-st.pdf` Page 6
    * **Text:** "C. Applicant's opinion of value ____________________ · your own figure. We cannot choose it for you."
    * **What is wrong:** Using a bullet point inline as a separator looks sloppy.
    * **Fix:** Use parentheses for the instruction instead: "____________________ (your own figure. We cannot choose it for you.)"

12. **Stray bullets on single lines**
    * **Files:** `ma-essex-ma-own-179-rosemont-st.pdf` Page 3
    * **Text:** "• Fewer than three sales: too few for a median."
    * **What is wrong:** A single bullet point with no other list items looks like a formatting error.
    * **Fix:** Remove the bullet point and present this as a standard sentence. 

13. **Awkward text wrapping on letters**
    * **Files:** `oh-franklin-own-3675-kassidy-dr.pdf` Page 9
    * **Text:** "[ ] My purchase of the property on ____________________ for ____________________ (closing statement, \n purchase contract and deed)"
    * **What is wrong:** Splitting the parenthetical text across two lines makes it hard to read.
    * **Fix:** Move the line break before the opening parenthesis so the entire phrase stays together on the second line.

14. **Robotic "0 of 25" phrasing**
    * **Files:** `ma-essex-ma-own-179-rosemont-st.pdf` Page 5
    * **Text:** "The subject is assessed higher per sq ft than 0 of 25 of them."
    * **What is wrong:** While factually true, phrasing it as "higher than 0" sounds like auto-generated machine text.
    * **Fix:** Add conditional logic for zero: "The subject is assessed lower per sq ft than all 25 of them."

15. **Orphaned fill-in lines**
    * **Files:** `mn-dakota-mn-over-10240-175th-street-west.pdf` Page 5
    * **Text:** "...review its 2027 estimated market value of \n ____________________."
    * **What is wrong:** Dropping the blank line entirely to a new row by itself looks clumsy.
    * **Fix:** Keep the fill-in line on the same line as the preceding text, or pull a few words down to anchor it.

16. **Letter splits the prompt from the blank space**
    * **Files:** `oh-cuyahoga-own-fewsales-17413-milburn-ave.pdf` Pages 8 & 9
    * **Text:** Page 8 ends with "...Some of the facts you hold appear to be wrong:" and Page 9 starts with the blank lines.
    * **What is wrong:** Splitting the setup sentence and the fill-in blanks across two pages ruins the flow of the letter.
    * **Fix:** Keep the setup sentence ("Your record for my home lists...") bound to the blank lines so they move to the next page together.

17. **Template text feels unedited**
    * **Files:** `mn-ramsey-mn-over-x-1540-english-st.pdf` Page 6
    * **Text:** "Local Board of Appeal and Equalization or Open Book meeting"
    * **What is wrong:** Addressing a formal letter with "or" makes it look like an unfinished template the user forgot to fill out. 
    * **Fix:** Use a slash to make it look like a standard joint department header ("Local Board of Appeal and Equalization / Open Book meeting") or insert a blank line with a small instruction to write the correct meeting name from their notice.

***

### Fixes that cross a fixed rule (Do not implement)

If the goal is to make the product feel as premium and effortless as possible, the instinct is to do the math for the user. However, these conflict with your strict guardrails:
* **Pre-filling the requested value:** It would look much more polished to pre-fill the applicant's opinion of value on the worksheets and letters by automatically multiplying the median price per square foot by the home's square footage. *(Crosses Rule 1: The buyer chooses their own opinion of value; the packet must not pick it for them).*
* **Calculating tax savings:** Adding a line that says "If you win this appeal, your estimated tax savings is $X" would make the $39 price tag feel instantly worth it. *(Crosses Rule 2: Never predict the outcome or the savings).* 
* **Providing the mailing envelopes/direct filing:** Suggesting an upgrade where Fair Assessment Check mails the forms to the county for them. *(Crosses Rule 1: Self-help only. The company never files).*
