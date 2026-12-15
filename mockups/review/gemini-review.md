<!-- model: gemini-3.1-pro-preview -->
Here is a critical review of Fair Assessment Check, tailored to your audience of mobile homeowners and structured exactly to your rules. 

### 1. CONSISTENCY
1. **Fake packet advertisement in non-packet states** 
   * **Screenshot/Quote:** `tx-harris`, `fl-broward` / Source HTML `id="packet"`
   * **What is wrong:** In states where no packet is sold (like TX, FL, IL, NC, VA), the reminder block at the bottom still displays the hardcoded heading `<h2>Your appeal packet</h2>` and a bulleted list of features (e.g., `<li>Printable home comparison</li>`). Offering an "appeal packet" when the user can only sign up for a reminder email is contradictory and deceptive.
   * **Concrete fix:** Give the heading an ID (e.g., `id="pMainHead"`) and the list `id="pList"`. In JS, adjust based on the offer: `$('pMainHead').textContent = r.price ? 'Your appeal packet' : 'Free deadline reminder';` and `$('pList').hidden = !r.price;`.
2. **Sticky buy-bar exposes a phantom $39 offer**
   * **Screenshot/Quote:** `il-cook`, `tx-harris` / `<a class="stickybuy off" id="stickyBuy"...><span>A $39 packet is ready for this home</span><b>See it</b></a>`
   * **What is wrong:** The text for the sticky "$39 packet" banner is hardcoded in the HTML. Even though JavaScript toggles the `off` class, screen readers and slow-loading mobile browsers will announce/display "A $39 packet is ready" on every home—even in states where you don't sell one.
   * **Concrete fix:** Remove the hardcoded text from the HTML: `<a class="stickybuy off" id="stickyBuy" href="#buy" aria-hidden="true" tabindex="-1"></a>`. Inject it via JS only if a packet is offered: `if(offer) $('stickyBuy').innerHTML = '<span>A $39 packet is ready for this home</span><b>See it</b>';`.
3. **Advertising the packet on homes that don't qualify**
   * **Screenshot/Quote:** `oh-cuyahoga-fine` / `OHIO · ON SALE NOW ... Your appeal packet ... $39 one-time payment`
   * **What is wrong:** The check for this Cuyahoga home resulted in "TOO FEW RECENT SALES TO TELL," meaning `offer = false` at the top of the page. However, because Cuyahoga is in the `SELL_IN` array, the reminder box at the bottom *still* advertises the $39 packet. 
   * **Concrete fix:** In `render()`, only trigger the Ohio sales reminder if the specific home qualifies: change `FAC.SELL_IN.includes(cs)?'OHSELL':'OH'` to `(offer && FAC.SELL_IN.includes(cs)) ? 'OHSELL' : 'OH'`.
4. **County vs. Town nomenclature**
   * **Screenshot/Quote:** `ct-bridgeport` / `<li>County steps and deadlines</li>`
   * **What is wrong:** The bullet point in the reminder box hardcodes the word "County." Connecticut handles assessments strictly by town/city, and Massachusetts handles them by city/town. 
   * **Concrete fix:** Add `id="pSteps"` to that HTML `<li>`. In `setReminder()`, add: `$('pSteps').textContent = (state==='CT' || state==='MA') ? 'Town steps and deadlines' : 'County steps and deadlines';`.
5. **Redundant "My county isn't listed" button**
   * **Screenshot/Quote:** `mn-dakota-over` / `<button type="button" class="linkbtn" id="otherBtn"...>My county isn't listed</button>`
   * **What is wrong:** This button stays visible right beneath the search box even after the user successfully checks a home in a supported county, creating a contradictory UI.
   * **Concrete fix:** Hide it once a result is rendered. Inside `render()`, add: `$('otherBtn').hidden = true;`.

### 2. CREATIVE AND POLISH
1. **Wordy MA and CT step-by-step instructions**
   * **Screenshot/Quote:** `ma-quincy-over` / `File a free abatement application by your actual bill's due date. State Tax Form 128, to the Quincy assessors, postmarked by that date. Quincy bills quarterly, so that is usually February 1, 2027. If the bill was mailed after December 31...`
   * **What is wrong:** It reads like a dense government handbook, breaking your rule to keep a clean "calculator feel" for phone users. 
   * **Concrete fix:** Condense it: `<li><b>File a free abatement application (Form 128).</b> Mail it to the assessors by the deadline on your actual bill (usually February 1, 2027). <a href="...">State guide</a>.</li>`
2. **Repetitive tooltip wording under the tax figure**
   * **Screenshot/Quote:** `ma-quincy-over` / `About $751/year. Estimated tax difference, not guaranteed savings.`
   * **What is wrong:** Saying "Estimated" and "not guaranteed" back-to-back is redundant and makes the visual block under the big number too bulky.
   * **Concrete fix:** Replace wording with: `Est. $751/year difference. Not guaranteed.`
3. **Repetitive legend text**
   * **Screenshot/Quote:** `id="legend"` vs `id="why"` / `Each house is one of the 25 nearest similar homes, placed by county value per sq ft.` immediately followed by `This is the comparison a county review looks at. A higher number isn't proof of an error.`
   * **What is wrong:** The duplication stalls the user's reading flow on a small screen. 
   * **Concrete fix:** Combine them into one crisp explanation in `id="why"`: `This comparison of similar homes by value per sq ft is what a review board looks at. A higher number is evidence, not proof of an error.` (And leave the map legend as just instructions on reading the dots).
4. **"No spam" looks amateurish**
   * **Screenshot/Quote:** Footer reminder form / `One email before your county's deadline. No spam.`
   * **What is wrong:** Repeating "No spam" on every page feels spammy in itself and cheapens the tool. 
   * **Concrete fix:** Replace "No spam." with "We'll never share your email."
5. **Alarming privacy alert**
   * **Screenshot/Quote:** `ct-westhartford-rv` / `Nothing you type is stored or sent anywhere.`
   * **What is wrong:** The phrasing sounds like a sudden security warning rather than a reassuring product feature. 
   * **Concrete fix:** Replace with: `Calculated privately on your device. Not stored or sent.`

### 3. LEGALITY
1. **Unauthorized Practice of Law (UPL) via "Ready-to-sign" forms**
   * **Screenshot/Quote:** `mn-dakota-over`, `oh-franklin-over` / `Ready-to-sign assessor and review board letters` and `Board of Revision complaint worksheet and owner statement`
   * **What is wrong:** Providing "ready-to-sign" legal or complaint documents specifically generated for a user's individual property disputes crosses the line into the unauthorized practice of law in many states. Only a licensed attorney can guarantee a customized legal argument is sufficient for a specific homeowner.
   * **Concrete fix:** Replace "Ready-to-sign" with "Template letters to complete yourself" and "owner statement" with "owner statement template".
2. **Deceptive tax savings figures due to state caps**
   * **Screenshot/Quote:** `fl-broward` / `About $344/year. Estimated tax difference, not guaranteed savings.`
   * **What is wrong:** Multiplying the market value gap by the tax rate without disclosing statutory caps (like Florida's Save Our Homes or Texas's homestead cap) risks FTC scrutiny for deceptive advertising, as the user's actual tax bill may not drop a single cent if their assessed value is artificially capped far below market value.
   * **Concrete fix:** Adjust the text string: `Est. $344/year difference before exemptions. Not guaranteed.` 
3. **Refund policy ambiguity**
   * **Screenshot/Quote:** `home-phone` / `30-day refund. You file it yourself.`
   * **What is wrong:** FTC consumer protection guidelines require clear terms for refunds. "30-day refund" is ambiguous (does it require a rejection from the board? A specific reason?). 
   * **Concrete fix:** Replace with standard, unambiguous language: `30-day money-back guarantee.`
4. **Missing privacy consent on email forms**
   * **Screenshot/Quote:** `id="other"` / `<button type="submit">Tell me</button>`
   * **What is wrong:** There is no affirmative consent or link to your privacy policy at the point of email collection, which violates best practices for CCPA/privacy compliance.
   * **Concrete fix:** Add `<p class="note">By signing up, you agree to our <a href="#faq">Privacy policy</a>.</p>` directly beneath the email inputs.
5. **Borderline legal advice in MN steps**
   * **Screenshot/Quote:** `mn-dakota-over` / `Taxes you pay in 2027 can only change through Minnesota Tax Court, by April 30, 2027.`
   * **What is wrong:** Saying "can only change through" is dispensing definitive procedural legal advice.
   * **Concrete fix:** Change to: `Minnesota Tax Court appeals for 2027 taxes are due April 30, 2027.`

### 4. DETAIL AND ACCURACY
1. **Texas protest deadline calculation is legally inaccurate**
   * **Screenshot/Quote:** `tx-harris` / `or within 30 days of the date your notice was mailed if that is later.`
   * **What is wrong:** Texas Property Tax Code § 41.44 requires protests to be filed by May 15 or 30 days after the notice is *delivered* to the property owner, not mailed. This single word difference can cause a user to miss their statutory window.
   * **Concrete fix:** Replace "mailed" with "delivered" in `txSteps` and in `REMIND['TX'].note`.
2. **Florida Homestead Cap is misstated**
   * **Screenshot/Quote:** `fl-broward` / `If your home has a homestead exemption, its taxable value can rise only 3% a year...`
   * **What is wrong:** Florida's Save Our Homes cap restricts assessment increases to 3% OR the percentage change in the Consumer Price Index (CPI), *whichever is lower*.
   * **Concrete fix:** Replace "can rise only 3% a year" with "is capped at a maximum 3% increase per year".
3. **Connecticut appeal scope is misstated**
   * **Screenshot/Quote:** `ct-bridgeport` / `An appeal says that value was too high as of that revaluation date.`
   * **What is wrong:** While CT values are pegged to revaluation date market conditions, a taxpayer legally appeals the assessment for the *current* grand list (e.g., Oct 1, 2026), not the historical revaluation date.
   * **Concrete fix:** Replace "An appeal says that value was too high as of that revaluation date." with "Appeals challenge the value for the current tax year."
4. **Calculated tax math vs Cook County assessment levels**
   * **Screenshot/Quote:** `compare.js` / `yearly = Math.max(r.gap,0) * r.rate`
   * **What is wrong:** If `r.rate` relies on a nominal tax rate but is being multiplied against a *market value* gap (`r.gap`), this will overestimate Cook County IL tax savings by 10x (since Cook assesses residential at 10%). 
   * **Concrete fix:** Ensure the wording explicitly flags this assumption by replacing the subtext with: `Est. tax difference (based on effective rate). Not guaranteed.`
5. **Virginia frequency of revaluation**
   * **Screenshot/Quote:** `va-fairfax` / `Some Virginia counties reassess every year and others every two to six years.`
   * **What is wrong:** The facts are accurate, but checking the specific dates: "Values: Fairfax County... 2026 assessment (taxes payable 2026)". In VA, assessments set Jan 1, 2026 are indeed payable in 2026. This data is correct, but ensure the deadline (which ranges from Feb-May depending on the county) defaults to pointing the user directly to the notice. 
   * **Concrete fix:** No change strictly needed for VA, but ensure `vaSteps` keeps the emphasis on: `the deadline on your notice is the one that counts.` (This is already present, validating the tool's accuracy).

### 5. PROFESSIONALISM
1. **Missing corporate entity**
   * **Screenshot/Quote:** Footer / `hello@fairassessmentcheck.com`
   * **What is wrong:** While you strictly prohibit owner names, operating a site processing financial transactions ($39) without listing an LLC, Inc., or business mailing address severely damages credibility.
   * **Concrete fix:** Add `© 2026 Fair Assessment Check LLC` (or your chosen corporate entity name) to the footer beneath the contact link. 
2. **Aggressive formatting of verdicts**
   * **Screenshot/Quote:** `oh-franklin-over` / `TOO FEW RECENT SALES TO TELL`
   * **What is wrong:** Using all-caps for borderline/informational verdicts creates unnecessary alarm and breaks the calm "calculator" aesthetic.
   * **Concrete fix:** Shift verdicts to Title Case: `Too Few Recent Sales to Tell` and `Take a Closer Look`.
3. **Hyperbolic product descriptions**
   * **Screenshot/Quote:** `buy` section / `A printable packet made for this home:`
   * **What is wrong:** Saying it is "made for this home" borders on spammy marketing speak, given that it's an automated data mapping tool. 
   * **Concrete fix:** Change to: `A printable customized packet:`
4. **Colloquialism in data reports**
   * **Screenshot/Quote:** `local-franklin-sales-phone` / `If yours looks high too, you can ask for a review yourself, for free.`
   * **What is wrong:** "looks high too" is too informal for a statistics report detailing thousands of property records.
   * **Concrete fix:** Change to: `If your home appears overvalued, you can request a free review.`
5. **Strict adherence to the Brand Color rule**
   * **Screenshot/Quote:** Hard Rules / `brick red for "Take a closer look"`
   * **What is wrong:** While the CSS isn't fully visible in the dump, the HTML applies `<div class="badge over">` to "Take a closer look". 
   * **Concrete fix:** You must verify your CSS rule for `.badge.over` explicitly uses brick red (`#AA4A44` or similar) and does not inherit the general coral (`#ef4b3f`) accent color defined in your brand guidelines.
