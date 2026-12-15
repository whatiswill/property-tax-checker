<!-- model: gemini-3.1-pro-preview -->
Here is a thorough, critical review of Fair Assessment Check, tailored to your audience of mobile homeowners and ordered by severity within each of the five requested sections.

### 1. CONSISTENCY
1. **Packet offered before a search is even made.** 
   * **Where:** `home-phone` text and `home-phone-1.jpg`.
   * **What is wrong:** The homepage shows the "MADE FOR YOUR HOME / Your appeal packet / $39 one-time payment" block immediately below the search bar *before* the user has even entered an address. It is impossible to have a packet "made for your home" before knowing what the home is. This breaks the logical flow and feels like a trap.
   * **Fix:** Hide the entire `#packet` section on the landing page until a valid search successfully returns a home where `offer` is true.
2. **Sticky banner displayed for closed or non-packet states.** 
   * **Where:** `ct-bridgeport` and `ma-cambridge` text extracts.
   * **What is wrong:** The HTML includes `<a class="stickybuy off" id="stickyBuy"...><span>A $39 packet is ready for this home</span>...</a>`. Because this is in the DOM globally, text extracts (and screen readers) are picking up "A $39 packet is ready for this home" on Connecticut pages (where you don't sell a packet at all) and Cambridge pages (where the deadline has passed). Relying purely on CSS (`.off`) to hide this causes accessibility and consistency failures. 
   * **Fix:** Change the site code to only render the `#stickyBuy` element into the DOM if `const offer = FAC.sells(...)` evaluates to true.
3. **Contradictory Massachusetts deadlines.** 
   * **Where:** `ma-cambridge` text.
   * **What is wrong:** The section header says "MASSACHUSETTS HOMES · ABATEMENTS USUALLY DUE FEB 1". But the text immediately below it in "What to do" says "This year's deadline has passed. Cambridge took abatement applications for fiscal 2027 until November 18, 2026." 
   * **Fix:** Make the section header dynamic based on the deadline status. In `compare.js`, update the `REMIND` object tag logic for closed MA towns:  
     *Replacement wording:* `"CAMBRIDGE HOMES · DEADLINE PASSED"` (using the specific town name).
4. **"Town value" vs. "Market value" terminology mismatch.** 
   * **Where:** `ct-bridgeport` text and screenshot 1.
   * **What is wrong:** The main result box calls the number "Your town value" (`$313,629 Your town value... your assessment is 70% of it`). However, the table header below calls it "Market value". This forces the user to guess if they are the same thing. 
   * **Fix:** Use Connecticut's standard terminology consistently. Change the main result wording to match the table.  
     *Replacement wording:* `"Your market value on record"` instead of `"Your town value"`.

### 2. CREATIVE AND POLISH
1. **Massive, intimidating text blocks.** 
   * **Where:** `oh-cuyahoga-fine` text.
   * **What is wrong:** The explanation under the chart ("Only 1 similar home near you sold... value per sq ft doesn't see that.") is a dense, 5-sentence wall of small text. For a mobile user, this looks like a terms-and-conditions paragraph, not a helpful calculator result.
   * **Fix:** Break this into digestible pieces in `compare.js`. 
     *Replacement wording:*  
     `"Only 1 similar home near you sold in the last two years, too few to say what sales suggest.`  
     `<br><br>Ohio boards decide on sales or an appraisal, and can raise a value as well as lower it. An appraisal or your own recent purchase would be the evidence to bring.`  
     `<br><br>Note: Most of these homes are in Seven Hills, next to yours. Lot size, zoning and schools can differ across a town line, and value per sq ft doesn't see that."`
2. **Poor visual hierarchy obscures critical context.** 
   * **Where:** `ct-bridgeport-1.jpg` and `mn-dakota-over-1.jpg`.
   * **What is wrong:** The "$10,000" or "$12,500" gap is massive and bright red, which will panic a homeowner. The vital context grounding that number—"About $201/year. Estimated tax difference..."—is written in tiny, low-contrast grey text directly underneath. The owner wants it to feel like a calculator, but burying the actual financial impact feels like scare tactics to push the packet.
   * **Fix:** Increase the font size of the `em` tax difference line to match the size of "above the typical similar home" and change the color to your charcoal `#26282c` so it is easily readable on phones.
3. **Repetitive "No spam." phrasing.** 
   * **Where:** `home-phone`, `mn-dakota-over`, and footer forms.
   * **What is wrong:** Every single email sign-up box says "No spam." Repeating this phrase obsessively across the UI makes the site feel *more* spammy, as if it is protesting too much.
   * **Fix:** Change the microcopy under the email inputs.  
     *Replacement wording:* `"One email before the deadline. Unsubscribe anytime."`
4. **Table column clutter on mobile cards.** 
   * **Where:** `fl-broward-2.jpg` and `ct-bridgeport-2.jpg`.
   * **What is wrong:** On phones, the table breaks into vertical cards. The "Last sale" text strings together the date and price, but when a home hasn't sold, "none on record" wraps awkwardly across two or three lines, creating messy vertical gaps.
   * **Fix:** Shorten the fallback text in `compare.js`.  
     *Replacement wording:* Change `'none on record'` to `'None'`.

### 3. LEGALITY
*(Note: I am evaluating this against FTC guidelines and general UPL principles; only a licensed attorney in these specific jurisdictions can definitively settle UPL or state consumer protection compliance).*

1. **Misleading Tax Savings Estimates (Florida Caps).** 
   * **Where:** `fl-broward` text ("About $344/year. Estimated tax difference, not guaranteed savings.").
   * **What is wrong:** Showing a direct mathematical tax savings estimate based on the market value gap is highly dangerous in Florida due to the "Save Our Homes" cap. If a homeowner is heavily capped, a $38,300 reduction in the appraiser's market value will result in exactly $0 of tax savings. Displaying "$344/year" could be flagged by regulators as a deceptive practice because it implies a savings that legally cannot happen for many users.
   * **Fix:** Add a strict, visible disclaimer to the tax estimate string specifically for Florida in `compare.js`.  
     *Replacement wording:* `"About $344/year. A rough estimate. If your home has a Save Our Homes cap, lowering your market value may not lower your actual tax bill."`
2. **Inadequate Refund Policy Disclosure.** 
   * **Where:** In the buy box text (`mn-dakota-over`, etc.): "30-day refund. You file it yourself. Not an appraisal or legal advice."
   * **What is wrong:** FTC guidelines require clear and conspicuous disclosure of *how* a consumer can exercise a refund guarantee. Just saying "30-day refund" with no link to a policy or instructions on who to contact is non-compliant.
   * **Fix:** Provide instructions.  
     *Replacement wording:* `"30-day refund guarantee: email hello@fairassessmentcheck.com. You file it yourself. Not an appraisal or legal advice."`
3. **Undisclosed Third-Party Data Sharing (Privacy).** 
   * **Where:** `index.html` (Footer Privacy details) and `compare.js` (`SIGNUP_URL='https://assets.mailerlite.com/...'`).
   * **What is wrong:** The privacy policy explicitly states data is not sent to Google and mentions Cloudflare, but it completely fails to disclose that user email addresses are transmitted to and stored by a third party (MailerLite). You must disclose who processes PII (email addresses).
   * **Fix:** Update the footer privacy details.  
     *Replacement wording:* Add `"We use MailerLite to send reminders; your email is shared securely with them for this purpose only."`
4. **Predicting Outcomes (Unauthorized Practice of Law).** 
   * **Where:** `compare.js` (`ohWhy` and `ctWhy` outputs).
   * **What is wrong:** The site generates text saying "A complaint could backfire" (Ohio) and "An appeal is unlikely to lower it" (CT/MA fine results). Telling a consumer what a legal/administrative body is "unlikely" to do based on their specific facts crosses the line from providing public data into giving tailored legal advice regarding the viability of a case.
   * **Fix:** Remove outcome predictions and stick to objective facts about the rules.  
     *Replacement wording:* Change `"A complaint could backfire."` to `"Ohio boards can raise a value as well as lower it."`  
     Change `"An appeal is unlikely to lower it."` to `"With similar homes valued lower, a board may not see grounds for a reduction."`

### 4. DETAIL AND ACCURACY
1. **Dangerous mixing of tax years and deadlines.** 
   * **Where:** `mn-dakota-over` ("What to do if yours looks high").
   * **What is wrong:** The list intertwines two entirely different appeal years. Bullet 1 says "Watch for your 2027 valuation notice in March." Bullet 2 says "Ask for a free review...". But Bullet 4 says "Taxes you pay in 2027 can only change through Minnesota Tax Court, by April 30, 2027." To a layman, this reads as: *Get your notice in March, ask for a review, and if you don't like it, you must file in Tax Court by April 30.* This is false; the April 30 Tax Court deadline is for the *prior* year's (2026) assessment. A homeowner following this list will miss local boards and file in the wrong court for the wrong year. 
   * **Fix:** Separate these visually and contextually in `compare.js` (`mnSteps`).  
     *Replacement wording:*  
     `"1. For your 2027 value: Watch for your new notice in March. Ask the county for a free review. Still too high? Appeal to local boards in April or May.`  
     `2. For your 2026 value (taxes paid in 2027): This can only be appealed to the Minnesota Tax Court, by April 30, 2027."`
2. **Mischaracterizing evidence in Ohio.** 
   * **Where:** `oh-franklin-over` text.
   * **What is wrong:** "Recent sales of similar homes... an appraisal or repair estimates count most." In Ohio, Boards of Revision do not establish a property's value based on a stack of repair estimates alone; an owner must provide an appraisal or a cost-to-cure calculation that translates those repairs into a specific market value reduction. Stating repair estimates "count most" on equal footing with an appraisal is inaccurate and sets the homeowner up to fail.
   * **Fix:** Soften the claim regarding repairs in `ohSteps`.  
     *Replacement wording:* `"Recent sales of similar homes (listed above) or a professional appraisal count most. Evidence of severe, unrecorded condition issues can also help."`
3. **Stale sales data for Connecticut revaluations.** 
   * **Where:** `ct-bridgeport` list of similar homes.
   * **What is wrong:** The text accurately notes Bridgeport's revaluation was Oct 1, 2025, and says "Connecticut boards weigh sales near the revaluation date most." However, the displayed sales are from "Sep 2020" and "Feb 2019". In CT property tax appeals, sales that are 5-6 years prior to the revaluation date carry zero evidentiary weight. It is inaccurate to imply these specific sales will help the homeowner at a hearing.
   * **Fix:** Add a caveat to the Connecticut disclaimer regarding older sales.  
     *Replacement wording:* `"Connecticut boards weigh sales near the revaluation date most; sales more than two years old carry little weight."`

### 5. PROFESSIONALISM
1. **Total lack of Trust Signals.** 
   * **Where:** Site-wide (Footer, Homepage).
   * **What is wrong:** You are asking consumers to enter their home address, their email, and their credit card details for a $39 product. Yet, there is no company name, no physical address, no "About Us", and no phone number—only a "hello@" email address. This makes the tool look like a nameless, fly-by-night spam operation.
   * **Fix:** Add a clear "About" page or expand the footer to include the legal name of the entity operating the site and a physical mailing address or PO Box. 
2. **Missing year in the "Updated" timestamp.** 
   * **Where:** Under the search bar on all pages (`22,039,450 homes covered · updated Dec 15`).
   * **What is wrong:** Property taxes are entirely dependent on the specific year. Saying "updated Dec 15" without a year looks unfinished and leaves the user wondering if the data is from this year, last year, or three years ago.
   * **Fix:** Update the HTML strings to include the year.  
     *Replacement wording:* `"updated Dec 15, 2026"`.
3. **Sloppy invisible placeholder text.** 
   * **Where:** `ct-westhartford-rv-1.jpg` and `ctAsk` function in `compare.js`.
   * **What is wrong:** The manual input box relies exclusively on the placeholder `"For example 385,000"` to show users where to type. It lacks a visible, standard `<label>`, making the form look unfinished and breaking basic web accessibility standards (ARIA labels are present but a visible label is standard for professionalism).
   * **Fix:** Add a clear, bold label above the input box.  
     *Replacement wording (HTML):* `<label for="ctNew" style="display:block; font-weight:bold; margin-bottom:5px;">New Appraised Value</label><input id="ctNew"...>`
