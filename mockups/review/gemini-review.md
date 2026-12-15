<!-- model: gemini-3.1-pro-preview -->
Here is a critical review of Fair Assessment Check, ordered by severity within each of the five requested sections. 

### 1. CONSISTENCY

1. **Advertising a packet where none is sold (Serious):** In states/counties where the $39 packet is *not* offered (e.g., `oh-hamilton`, `ct-bridgeport`), the site hides the "$39" price but still displays the packet header and contents in the reminder box, which creates a false promise. 
   * **Quote:** `<h2>Your appeal packet</h2> ... <ul class="p-list"> <li>Printable home comparison</li> ...` (visible in the `oh-hamilton` screenshot).
   * **Fix:** In `index.html`, add an ID to the copy wrapper: `<div class="p-copy" id="pCopy">`. Then, in `compare.js` inside the `setReminder(state)` function, add: `$('pCopy').hidden = !r.price;`. This will hide the bulleted list entirely when no packet is for sale, leaving just the clean email signup box.
2. **Wrong local government terms:** Massachusetts and Connecticut use towns/cities, and Illinois uses townships, but the packet list and the missing-area button hardcode the word "county". 
   * **Quote 1 (Packet):** `<li>County steps and deadlines</li>` in `index.html`. 
   * **Fix 1:** Add an ID: `<li id="pSteps">County steps and deadlines</li>`. In `compare.js` inside `setReminder()`, add: `$('pSteps').textContent = (state === 'MA' || state === 'CT') ? 'Town steps and deadlines' : 'County steps and deadlines';`
   * **Quote 2 (Button):** `<button type="button" class="linkbtn" id="otherBtn"...>My county isn't listed</button>` and `<h3>Not covered yet? Tell us your county.</h3>` in `index.html`.
   * **Fix 2:** Change the HTML wording to be state-agnostic: `<button type="button" class="linkbtn" id="otherBtn" aria-expanded="false" aria-controls="other">My area isn't listed</button>` and `<h3>Not covered yet? Tell us where.</h3>`
3. **Dropdown menu mismatch:** When users click the button to request coverage in CT or MA, the dropdown asks for a county.
   * **Quote:** `<label class="f">Your county<select id="otherCounty" required><option value="">Choose a county</option></select></label>`
   * **Fix:** Update the HTML to: `<label class="f">Your area<select id="otherCounty" required><option value="">Choose your area</option></select></label>`

### 2. CREATIVE AND POLISH

1. **Wordy, confusing math on local pages:** The second statistic on the local sales pages reads like a dense math problem on mobile screens. 
   * **Quote:** "of 5,860 Cook County homes we sampled (1,176) are valued higher per square foot than at least 3 of 4 of the nearest similar homes, by $10,000 or more" (from `local-cook-county-phone`).
   * **Fix:** Simplify the phrasing significantly: "of 5,860 sampled Cook County homes are valued at least $10,000 higher than most similar nearby homes."
2. **Aggressive upsell text:** The reminder button under the result map pushes the price again, which feels spammy when they just want an email reminder.
   * **Quote:** `teaserBtn.textContent='Remind me about my $39 packet'` in `compare.js`.
   * **Fix:** Change the button text to: `Remind me when it's ready`
3. **Clunky input instructions:** In the Connecticut revaluation UI (`ct-westhartford-rv`), the instructions for the input box are overly verbose.
   * **Quote:** "Type the new appraised value from your revaluation notice (also called market value, the larger of the two numbers) and we'll compare it with recent sales of similar homes nearby."
   * **Fix:** "Type the new appraised value from your notice (often called market value) to compare it against recent sales nearby."
4. **Awkward phrasing in hero:** The landing page subheadline is slightly disjointed.
   * **Quote:** "Compare your home's assessed value with 25 similar nearby homes."
   * **Fix:** "Compare your home's assessed value against the 25 nearest similar homes."

### 3. LEGALITY

1. **Misleading savings estimates (Florida & Texas):** Florida (Save Our Homes) and Texas have strict homestead caps. A lowered market value may not lower the capped taxable value by a single cent, making the estimated tax difference highly deceptive in those states, even with a light disclaimer. 
   * **Quote:** `<em>About $344/year. Estimated tax difference, not guaranteed savings.</em>` (from `fl-broward`).
   * **Fix:** Only a lawyer can determine exact tax liability under caps. In `compare.js` inside `render()`, adjust the ternary logic for `yearly`: `yearly >= 1 ? (cty.state === 'FL' || cty.state === 'TX' ? 'Tax caps may apply. A lower market value may not lower your current tax bill.' : 'About ' + money(yearly) + '/year. Estimated tax difference, not guaranteed savings.') : 'Little or no tax difference'`
2. **Unauthorized Practice of Law (Directing Evidence):** Telling a homeowner exactly what evidence to bring crosses the line from providing public data into offering specific legal strategy for their hearing.
   * **Quote:** "An appraisal or your own recent purchase would be the evidence to bring." (in `compare.js`, `ohWhy` and `ctWhy`).
   * **Fix:** "An appraisal or your own recent purchase are strong types of evidence to consider."
3. **Incomplete Privacy Disclosure:** The site collects email addresses for MailerLite reminders and records searched homes, but the Privacy section does not mention the email service. 
   * **Quote:** "We keep a record of which homes are checked here, to improve the tool, but not your name or IP address."
   * **Fix:** Update the HTML `<details class="f-more">` to add: "If you request a deadline reminder, your email is stored securely with our email provider to send that single message, and is never sold."

### 4. DETAIL AND ACCURACY

1. **Massachusetts late-bill deadlines (Statutory error):** MGL c. 59 § 59 states that if the actual tax bill is mailed after December 31, the deadline is May 1 (or 30 days after mailing if mailed after April 1). The tool's wording incorrectly states it is 30 days or May 1, *whichever is later*. 
   * **Quote:** "If the bill was mailed after December 31, the date is May 1 or 30 days after mailing, whichever is later." (in `compare.js`, `maSteps`).
   * **Fix:** "If the bill was mailed after December 31, the deadline is May 1 (or 30 days after mailing if mailed after April 1)."
2. **Connecticut court appeal deadline:** The site states appeals to Superior Court must happen within two months. CGS § 12-117a specifies the clock starts on the date the board's decision is *mailed*. 
   * **Quote:** "After that, Superior Court within two months." (in `compare.js`, `ctSteps`).
   * **Fix:** "After that, you have two months from the mailing of the board's decision to appeal to Superior Court."
3. **Ohio complaint limits:** The text states homeowners get one complaint until the next update. Ohio R.C. 5715.19 actually limits complaints to one per *three-year interim period*, not necessarily the next "county-wide update".
   * **Quote:** "You usually get one complaint per home until the next county-wide update." (in `compare.js`, `ohSteps`).
   * **Fix:** "Ohio law generally limits you to one complaint per home in a three-year period."

### 5. PROFESSIONALISM

1. **No identifiable operator:** For a site asking homeowners to trust it with their property data and a $39 credit card transaction, the lack of a business name, entity type (LLC/Inc), or physical location in the footer looks like a fly-by-night operation. 
   * **Quote:** `<footer>...<a href="mailto:hello@fairassessmentcheck.com">Contact</a>...</footer>`
   * **Fix:** Add an entity identifier to the footer HTML: `<p class="f-main">Operated by Fair Assessment Check LLC.</p>` (or the actual legal entity name).
2. **Refund policy lacks instructions:** The FTC requires clear terms for guarantees. The site says "30-day refund" but provides zero instruction on how to claim it. 
   * **Quote:** `30-day refund. You file it yourself. Not an appraisal or legal advice.` (multiple pages).
   * **Fix:** Change the string in `index.html` (under `#buyDue` and `#pNote`): `30-day money-back guarantee (email us to request). You file it yourself. Not an appraisal or legal advice.` 
3. **Colloquial advice tone:** The steps use a phrase that feels a bit too informal for a quasi-legal/financial tool.
   * **Quote:** "A wrong record is the easiest thing to fix." (multiple states in `compare.js`).
   * **Fix:** "A wrong record is the most common reason for a change."
