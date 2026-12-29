<!-- model: gemini-3.1-pro-preview -->
Here is a thorough, critical review of Fair Assessment Check, tailored to your audience of mobile homeowners and structured exactly to your rules. 

### 1. CONSISTENCY
1. **False advertising of the packet in non-sale counties:** In `oh-hamilton`, the site does not sell the packet (Hamilton is not in your `SELL_IN` code). However, the page still displays a section titled "Your appeal packet" featuring a bulleted list ("Printable home comparison", "Board of Revision complaint worksheet and letter"). It shows this list alongside the email reminder signup, promising a product that the user cannot actually buy.
   *Fix:* In `compare.js`, hide the `p-copy` list entirely if `offer` is false. Replace the header wording: `<h2 id="pHead">Get a deadline reminder</h2>` (removing the "Your appeal packet" text entirely when not selling).
2. **Contradictory Florida tax estimates:** In `fl-broward`, the result displays "About $344/year. Estimated tax difference, not guaranteed savings." However, the text further down accurately states: "If your home has a homestead exemption, its taxable value can rise only 3% a year, so a lower market value may not lower your bill right away." It contradicts itself by quoting a yearly cash savings that the cap likely wipes out.
   *Fix:* For Florida results only, remove the dollar figure completely and replace the subtext: *"Tax savings vary; Florida's 3% cap means a lower market value may not immediately lower your bill."*
3. **Mismatched local terminology:** On the Massachusetts results (e.g., `ma-cambridge`) and Connecticut results (`ct-bridgeport`), the search bar contains a button reading "My county isn't listed." Massachusetts and Connecticut assess property at the city/town level, not the county level. 
   *Fix:* Update the button text and the resulting popup header globally to: *"My county or town isn't listed"*.
4. **Privacy disclosure contradiction:** In `ct-westhartford-rv`, the text says: *"Nothing you type is stored or sent anywhere."* However, your site's JavaScript `fetch('/api/lookup'...)` automatically sends the searched address, PIN, verdict, and gap data to your server on every search. 
   *Fix:* Change the CT text to: *"The value you type is only used to generate this page and is not added to our public database."*
5. **Form placeholder vs. Button mismatch:** On `home-phone`, the search input placeholder is *"e.g. 123 Main St"*, but the label above it is *"ENTER YOUR ADDRESS"* and the button is *"Check my home"*. It feels fragmented.
   *Fix:* Unify the capitalization and phrasing. Label: *"Enter your address"*. Button: *"Compare my home"*.

### 2. CREATIVE AND POLISH
1. **Intrusive, spammy sticky banner:** The code injects a sticky bottom banner (`<a class="stickybuy off" id="stickyBuy"...>`) on mobile phones that reads *"A $39 packet is ready for this home / See it"*. The owner wants a "calculator" feel, but sticky purchase overlays mimic cheap ad spam and detract from the objective data vibe. 
   *Fix:* Delete the sticky overlay (`id="stickyBuy"`) entirely. Rely on the inline purchase block (`id="buy"`), which is already placed high in the visual hierarchy.
2. **Overly wordy legal disclaimers:** In `mn-hennepin` and others, the text says *"About $416/year. Estimated tax difference, not guaranteed savings."* This is clunky and reads like a legal handbook.
   *Fix:* Streamline to: *"About $416/year est. tax difference (savings not guaranteed)."*
3. **Casual verdict phrasing:** The verdict label *"A LITTLE ON THE HIGH SIDE"* (in `mn-dakota-over`) sounds like a casual opinion, which conflicts with the strict "we don't say what a home is worth" rule and the desired calculator vibe.
   *Fix:* Use neutral, data-driven phrasing: *"ABOVE TYPICAL NEARBY HOMES"*.
4. **Repetitive footer text:** The exact phrase *"Not an appraisal or legal advice"* appears in the packet box (`#pNote`), the purchase box (`#buyDue`), and the site footer (`.f-main`).
   *Fix:* Remove it from the email reminder/packet box. Keep it exclusively near the checkout link (`id="buyDue"`) and in the global site footer.
5. **Cluttered mobile search area:** On `home-phone`, the top section is stuffed with the headline, lede, input, "22,039,450 homes covered", and the "My county isn't listed" button, pushing the actual search results below the fold.
   *Fix:* Move *"22,039,450 homes covered · updated Dec 15"* and the *"My county or town isn't listed"* button *below* the example result card. 

### 3. LEGALITY
*(Note: These flag potential Unauthorized Practice of Law (UPL) and FTC advertising guidelines. Only a licensed attorney can provide definitive legal clearance.)*
1. **UPL: Advising on specific legal grounds:** In `tx-harris`, the site states: *"You can name both 'value is over market value' and 'value is unequal compared with other properties'."* Telling a user exactly which legal arguments to select on a government form is giving legal advice.
   *Fix:* Change to: *"Common reasons homeowners select on the form include 'value is over market value' and 'value is unequal compared with other properties'."*
2. **UPL: Instructing users on specific evidence:** In `oh-cuyahoga-fine`, the text says: *"An appraisal or your own recent purchase would be the evidence to bring."* Instructing a user on the specific evidence they *should* use crosses the line into legal strategy.
   *Fix:* Change to: *"Ohio boards typically look for recent sales or an appraisal as evidence."*
3. **UPL: Advising on errors:** In multiple states (e.g., `nc-meck`), the text says *"A wrong record is the easiest thing to fix."* 
   *Fix:* Change to: *"Check for errors. A wrong record is often the fastest issue to correct."*
4. **FTC: Inadequate Refund Disclosure:** The offer text (`mn-dakota-over`) just says *"30-day refund."* FTC guidelines require clear disclosure of the terms to obtain a refund (e.g., is there a catch? How do they get it?).
   *Fix:* Change to: *"30-day money-back guarantee. Email us for a full refund."*
5. **Privacy/CAN-SPAM disclosure:** The email signup in the reminder box (`mn-hennepin`) says *"One email when it's ready. No spam."* It collects an email address without referencing a privacy policy, which is an increasingly strict requirement under state privacy laws.
   *Fix:* Change the subtext to: *"One email when it's ready. No spam. See our <a href='#privacy'>Privacy Policy</a>."*

### 4. DETAIL AND ACCURACY
1. **Minnesota Dates Confusion:** In `mn-dakota-over`, the text mixes current-year tax appeals and next-year assessment reviews: *"Watch for your 2027 valuation notice in March. It sets taxes paid in 2028... Taxes you pay in 2027 can only change through Minnesota Tax Court, by April 30, 2027."* This is incredibly confusing for a layperson.
   *Fix:* Separate these thoughts clearly. *"Appealing your current 2027 tax bill? You must file in MN Tax Court by April 30, 2027. Checking your new 2027 value (for taxes paid in 2028)? Watch for your notice in March and ask the county for a free review."*
2. **Massachusetts "Usually Feb 1" Error:** In `ma-newton`, the text reads: *"Where bills come four times a year the date is usually February 1, 2027."* Under MA law, the abatement deadline is statutorily tied to the actual tax bill due date, which is by law Feb 1 for Q3 bills (unless the town mailed them late). Saying "usually" undermines the hard statutory deadline, risking users filing on Feb 2 thinking it's fine.
   *Fix:* Change to: *"In towns that bill four times a year, the state deadline is February 1, 2027 (unless your town mailed its actual bills late)."*
3. **Texas Weekend Deadline:** In `tx-harris`, the text states: *"Texas protests for 2027 values are due May 15, 2027..."*. In 2027, May 15 is a Saturday. Texas property tax code automatically extends weekend deadlines to the next business day (Monday, May 17, 2027). 
   *Fix:* Change to: *"Texas protests are generally due May 15 (or the next business day if it falls on a weekend), or within 30 days of your notice."*
4. **Cook County Assessment Ratios:** In `il-cook`, it says *"Cook County assesses homes at 10% of market value..."*. While this is true for standard residential (Class 2), it is not true for all properties (e.g., mixed-use or commercial). 
   *Fix:* Qualify this to be strictly accurate: *"Cook County assesses standard residential homes at 10% of market value..."*
5. **Connecticut Deadlines:** In `ct-bridgeport`, the site says *"A few towns extend to March 20."* The homeowner cannot request this extension; it only applies if the *assessor* requested a Grand List extension from the state. 
   *Fix:* Clarify this so users don't think they can just ask for an extension: *"If your town extended its official grand list deadline, appeals are due March 20. Check with your assessor."*

### 5. PROFESSIONALISM
1. **Anonymous Authorship:** The site completely lacks an "About Us" section or business entity disclosure. The footer just has a generic `hello@fairassessmentcheck.com` link. When asking users to pay $39 or trust a tool for property taxes, anonymity looks like a fly-by-night scam.
   *Fix:* Add a short "About" section in the footer explaining who operates the tool (complying with your rule of no owner names). Example: *"Fair Assessment Check is operated by [Your Corporate Entity], a team dedicated to open public data. [Physical Business Address]."*
2. **Deceptive "Ready" Wording:** The sticky banner and teaser say *"A $39 packet is ready for this home."* The word "ready" implies a human or system already custom-generated a document specifically for them before they paid, which feels like a deceptive marketing tactic (a "fake progress" dark pattern).
   *Fix:* Change to: *"Get a custom $39 appeal packet for this home."*
3. **Unprofessional Link Styling:** In the local index pages (e.g., `local-franklin-sales-phone`), the text says *"The board's filing page."* and *"How to file."* but they are styled exactly like standard body text, forcing the user to hunt for the teal `#0e7490` color.
   *Fix:* Give all external government links an explicit visual treatment (e.g., adding an external link icon or phrasing them as buttons) so they don't blend into the explanatory text.
4. **Footer Spacing:** In the `index.html` footer, the links *"Recent sales by place · Contact"* are crammed immediately above the *"Privacy and data"* dropdown, making them hard to tap on a phone.
   *Fix:* Add standard padding (`padding-bottom: 16px;`) between the `.f-links` row and the `<details class="f-more">` element.
