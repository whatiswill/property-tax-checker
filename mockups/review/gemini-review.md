<!-- model: gemini-3.1-pro-preview -->
Here is a thorough, critical review of Fair Assessment Check, organized by your requested sections and ordered from most to least serious. 

### 1. CONSISTENCY
1. **False advertising of the packet in non-sale states:** The HTML source hardcodes the sticky mobile banner text to advertise a $39 packet, even in states where no packet is sold (like Texas, Florida, and Connecticut). While JavaScript hides the banner if `offer` is false, any loading delay or JS failure will display a promise to sell a product that doesn’t exist.
   * **Quote:** `<a class="stickybuy off" id="stickyBuy"...><span>A $39 packet is ready for this home</span><b>See it</b></a>` (from `index.html`)
   * **Fix:** Leave the span empty in the HTML and inject the wording via JavaScript only when an offer is actually active: `$('stickyBuy').innerHTML = '<span>A $39 packet is ready for this home</span><b>See it</b>';`
2. **Wrong government level (New England):** In Massachusetts and Connecticut, property assessments are handled by cities and towns, not counties. Yet the packet’s bullet points promise "County steps and deadlines." 
   * **Quote:** `<li>County steps and deadlines</li>` (in `ma-quincy-over` and `ct-bridgeport`).
   * **Fix:** Change the HTML in `index.html` to: `<li id="pSteps">Local steps and deadlines</li>`
3. **Wrong government level (Texas):** Texas uses standalone Appraisal Districts (like the Harris Central Appraisal District), not county assessor offices, to set values. 
   * **Quote:** "Your county value" and "Each house is one of the 25 nearest similar homes, placed by county value per sq ft." (`tx-harris`)
   * **Fix:** In `compare.js`, dynamically swap this term for Texas: `"Your appraisal district value"` and `"placed by appraisal district value per sq ft."`
4. **Outdated date phrasing:** Hamilton County’s specific note relies on relative time that reads poorly. Today is December 15, 2026.
   * **Quote:** "(expected in December)" (`oh-hamilton`)
   * **Fix:** "(expected this month)"

### 2. CREATIVE AND POLISH
1. **Wall of text on Ohio results:** The explanation of Ohio’s evidentiary rules in the result card is a massive, intimidating paragraph on mobile screens. It violates the "too wordy" rule.
   * **Quote:** "Only 1 similar home near you sold in the last two years, too few to say what sales suggest. Ohio boards decide on sales or an appraisal, and can raise a value as well as lower it. An appraisal or your own recent purchase would be the evidence to bring. Most of these homes are in Seven Hills, next to yours. Lot size, zoning and schools can differ across a town line, and value per sq ft doesn't see that." (`oh-cuyahoga-fine`)
   * **Fix:** Break this into easily scannable chunks. In `compare.js`'s `ohWhy` function, insert a `<br><br>` before "Ohio boards decide..." and before "Most of these homes...". 
2. **Awkward phrasing for MA deadlines:** "Due with" sounds as if the homeowner must mail the abatement application in the same envelope as their tax payment. Applications go to the assessors; payments go to the collector.
   * **Quote:** "Massachusetts abatement applications are due with the first actual tax bill..." (`ma-quincy-over`)
   * **Fix:** "Massachusetts abatement applications are due by the deadline of the first actual tax bill..."
3. **Choppy repetition:** The Ohio packet box feels robotic due to the repetition of "reminder" and "no spam" in tight proximity.
   * **Quote:** "Not ready yet? Get one reminder / Remind me / One email before March 31. No spam." (`oh-franklin-over`)
   * **Fix:** "Not ready yet? Get a reminder / One email before March 31. No spam."
4. **Awkward sentence flow:** The Florida deadline explanation is slightly disjointed.
   * **Quote:** "2026 values came on the TRIM notice mailed in August, with 25 days to file." (`fl-broward`)
   * **Fix:** "2026 values came on the TRIM notice mailed in August, giving you 25 days to file."

### 3. LEGALITY
*(Note: Only a licensed attorney can definitively settle questions of Unauthorized Practice of Law and advertising compliance.)*

1. **Misleading tax estimates on capped homes (Consumer Protection risk):** Florida (Save Our Homes) and Texas (Homestead limit) strictly cap how much a homestead's *taxable* value can increase annually. If a home's market value is $500k but its capped assessed value is $300k, an appeal lowering the market value to $450k changes the tax bill by exactly $0. Presenting a specific dollar savings estimate based on market value alone is highly misleading in these states.
   * **Quote:** "About $344/year. Estimated tax difference, not guaranteed savings." (`fl-broward`, `tx-harris`)
   * **Fix:** For FL and TX, remove the dollar estimate entirely, or change the text to: "Estimated tax difference (if no exemption caps apply), not guaranteed savings."
2. **Unauthorized Practice of Law (UPL) risk:** Providing "ready-to-sign" letters tailored to a specific home walks a dangerous line. In many jurisdictions, drafting specific legal or administrative arguments for another person's property constitutes the practice of law.
   * **Quote:** "Ready-to-sign assessor and review board letters" (`mn-dakota-over`)
   * **Fix:** Frame it purely as a self-help template: "Fill-in-the-blank appeal letters".
3. **Incomplete Privacy Disclosure:** The footer discloses that Cloudflare and Google are used, but fails to mention MailerLite, the third-party service that actually collects and stores user email addresses for the reminder feature (`https://assets.mailerlite.com/jsonp/...`).
   * **Quote:** "the address you check and your email are never sent to Google. Visits are counted with Cloudflare..."
   * **Fix:** Add this sentence to the privacy details: "If you ask for a reminder, your email is stored securely with our email provider."
4. **Vague Refund Terms:** FTC guidelines require clear, conspicuous disclosure of return policies. "30-day refund" does not specify the conditions (e.g., do they have to prove they lost their appeal?). 
   * **Quote:** "30-day refund. You file it yourself; no reduction promised."
   * **Fix:** Clarify the policy to eliminate ambiguity: "30-day no-questions-asked refund." (Or state the exact condition).

### 4. DETAIL AND ACCURACY
1. **Connecticut math error:** Connecticut assesses homes at 70% of market value. The comparison uses "market value," but if the script multiplies the market value gap (`r.gap`) by the town's mill rate (`r.rate`), it will overestimate the estimated tax difference by ~42%.
   * **Quote:** "About $201/year. Estimated tax difference..." (`ct-bridgeport`)
   * **Fix:** In `compare.js`, ensure the calculation applies the assessment ratio for CT: `yearly = state === 'CT' ? Math.max(r.gap, 0) * 0.7 * r.rate : Math.max(r.gap, 0) * r.rate;`
2. **Illinois tax estimate inaccuracy:** Illinois has no statewide property tax rate. Local tax rates in Cook County vary wildly by municipality and school district, making a statewide estimate functionally useless. 
   * **Quote:** "Tax figure: a rough statewide estimate." (`il-cook`)
   * **Fix:** "Tax figure: a rough local estimate."
3. **Ohio complaint limits stated too absolutely:** Ohio law generally limits homeowners to one Board of Revision complaint per triennial cycle, but there are distinct statutory exceptions (e.g., the property was sold, casualty damage). 
   * **Quote:** "You usually get one complaint per home until the next county-wide update." (`oh-franklin-over`)
   * **Fix:** "You generally get one complaint per home per three-year cycle, unless it recently sold."
4. **Virginia tax year confusion:** Some Virginia counties bill taxes in the same year the assessment is set, while others operate differently. Stating "taxes payable 2026" universally for VA is risky.
   * **Quote:** "2026 assessment (taxes payable 2026)." (`va-fairfax`)
   * **Fix:** "2026 assessment." (Omit the payable year for VA).

### 5. PROFESSIONALISM
1. **Anonymous / "Faceless" operator:** Asking ordinary homeowners for a $39 credit card payment on a website with no "About" page, no company name, and only a generic `hello@` email address harms credibility and looks spammy. Since your rules prohibit owner names, you should still establish institutional trust.
   * **Quote:** "Fair Assessment Check / A comparison of public records..." (Footer)
   * **Fix:** Add a brief trust signal to the footer text: "Fair Assessment Check is built by an independent team of public data researchers."
2. **Missing map legend labels:** The map color codes dots to show homes valued higher or lower per square foot than the user's home, but the labels just say "Lower per sq ft" and "Higher". 
   * **Quote:** `<ul class="mapkey">...<li><i style="background:#0e7490"></i>Higher</li></ul>` (`index.html`)
   * **Fix:** Make the comparison clear: "Higher value per sq ft" and "Lower value per sq ft". 
3. **"Errors are the easiest fix" phrasing:** While true, this sounds slightly unprofessional and colloquial for a step-by-step guide.
   * **Quote:** "Errors are the easiest fix." (`oh-franklin-over`)
   * **Fix:** "Fixing a wrong record is the easiest way to lower a value."
