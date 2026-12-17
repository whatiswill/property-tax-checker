/* The packet itself. This code is not part of the public site: the function in functions/api/packet-code.js sends it to the
   browser only for the sample home or after Stripe confirms a payment, with the home fixed by the server.
   It must stay one self-contained function, because it is sent as text (packetApp.toString()). */
export function packetApp(FAC,cfg){
const $=id=>document.getElementById(id);
const {money,esc,toHome,demoCity,compare,compareNear,ownSaleGap}=FAC;
/* Year the packet is for. The value on the spring notice is as of January 2 and sets the next year's taxes. */
const YEAR=2027;
const DISCLAIMER='Fair Assessment Check gives you public county numbers and general self-help information so you can ask for a review yourself. It is not an appraisal, not an opinion of what your home is worth, and not legal advice. We do not file, appear or speak for you, and we are not affiliated with any county, city or government office. Deadlines and rules can change; check your valuation notice and your county. For advice about your situation, talk to a Minnesota attorney or a licensed appraiser.';
const CONTACT='<p class="small">Questions: hello@fairassessmentcheck.com. Money-back guarantee: if your appeal doesn\'t lower your yearly tax by at least $39, email us the decision within 60 days of its date and we refund the $39. Terms: fairassessmentcheck.com/guarantee</p>';
const EXHIBIT_NOTE='Prepared by the owner from public county records using Fair Assessment Check. This is a comparison of county numbers, not an appraisal and not an opinion of value. Differences can have good reasons, such as condition, updates, lot or view.';
/* The brand mark (site/brand/logo.svg), drawn inline so it prints. It goes on the cover only: the letters are the owner's own. */
const BRAND='<p style="display:flex;align-items:center;gap:10px;margin:0 0 14px;font-weight:700;font-size:15px;color:#26282c"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 28" width="34" height="30" aria-hidden="true"><path d="M3.5 12.5 16 3.5l12.5 9" fill="none" stroke="#26282c" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M7 17v7M25 17v7" stroke="#26282c" stroke-width="4.2" stroke-linecap="round"/><path d="M16 17v7" stroke="#ff5a4e" stroke-width="4.2" stroke-linecap="round"/></svg>Fair Assessment Check</p>';
const title=s=>String(s).toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase()).replace(/\b(Ne|Nw|Se|Sw)\b/g,x=>x.toUpperCase());
const day=d=>{const m=/^(\d{4})-(\d\d)-(\d\d)$/.exec(d||'');return m?new Date(+m[1],m[2]-1,+m[3]).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):esc(d||'')};
/* A sale far from that home's own county value (under 60% or over 167% of it) is often not an open-market sale. */
const odd=h=>h.emv>0&&(h.price<0.6*h.emv||h.price>1.67*h.emv);
const dist=h=>h.mi==null?'':h.mi<0.1?'under 0.1 mi':h.mi.toFixed(1)+' mi';
/* The comparison's basis (site/compare.js). On the building basis each home's land value is taken out before dividing
   by its size, and the subject's own land value is added back; lot-matched results only include lots from half to
   double the subject's. Older results without these fields read as the plain total value per sq ft. */
const bas=r=>r.basis==='building';
const perOf=(r,h)=>r.per?r.per(h):h.emv/h.sqft;
const saleRate=(r,h)=>r.salePer?r.salePer(h):h.price/h.sqft;
const atOf=(r,you,x)=>(bas(r)?you.land:0)+Math.round(x)*you.sqft;
const applied=(r,you,x)=>bas(r)?`${money(you.land)} land value + ${money(x)} × ${you.sqft.toLocaleString()} sq ft = <b>${money(atOf(r,you,x))}</b>`:`${money(x)} × ${you.sqft.toLocaleString()} = <b>${money(atOf(r,you,x))}</b>`;
const lotText=r=>r.acres<1?Math.round(r.acres*43560).toLocaleString()+' sq ft':r.acres.toFixed(2)+' acres';
const howNote=(r,you,who)=>(bas(r)?`<li>Land is left out of the rates: each home's ${who} land value is subtracted from its value (or sale price) before dividing by its size, and the subject's own land value, ${money(you.land)}, is added back.</li>`:'')+(r.lot?`<li>Only homes on lots from half to double the subject's lot (${lotText(r)}) are included.</li>`:'');
const perHead=r=>bas(r)?'Building value per sq ft':'Value per sq ft',saleHead=r=>bas(r)?'Price less land, per sq ft':'Price per sq ft';
/* A fill-in spot: shows what the owner typed, or a blank line to write on after printing. */
const f=(k,hint)=>`<span data-f="${k}" data-hint="${esc(hint||'')}"></span>`;
/* The year of the county values in our data (index.json value_year) next to the year the packet is about. Where they
   match, the letters quote the value from our data; where they don't, or the year is unknown, the owner copies the
   figure from the notice or the county's site and the comparison is labelled with its own year. */
function years(c,want){
  const vy=c.value_year||0,carried=c.carried_into===want&&vy!==want,match=vy===want||carried;
  const tag=carried?`carried into ${want}, no county-wide change that year`:vy?`${vy} assessment · taxes payable ${vy+1}`:'year not stated in the county data';
  const box=document.getElementById('curBox');if(box)box.hidden=match;
  return {vy:carried?want:vy,match,tag,say:carried?`value carried into ${want} (the county made no county-wide change that year)`:vy?`${vy} assessment (taxes payable ${vy+1})`:'',ofYear:vy?`${vy} `:''};
}
function bind(){
  const paint=()=>{const v={};document.querySelectorAll('[data-k]').forEach(i=>v[i.dataset.k]=i.value.trim());
    document.querySelectorAll('[data-f]').forEach(s=>{const x=v[s.dataset.f];
      if(x){s.className='';s.textContent=x}else{s.className='blank';s.innerHTML='&nbsp;';s.title=s.dataset.hint}});
    document.querySelectorAll('[data-if]').forEach(e=>e.hidden=!v[e.dataset.if]);
    document.querySelectorAll('[data-unless]').forEach(e=>e.hidden=!!v[e.dataset.unless])};
  $('fill').addEventListener('input',paint);paint();
}
function strip(r){
  const W=720,H=150,all=[...r.ps,r.yp],lo=Math.min(...all)*0.97,hi=Math.max(...all)*1.03,x=v=>16+(v-lo)/(hi-lo)*(W-32),y0=70;
  let g=`<line x1="16" x2="${W-16}" y1="${y0}" y2="${y0}" stroke="#e2e8f0" stroke-width="2"/>`;
  r.ps.forEach((v,i)=>{g+=`<circle cx="${x(v)}" cy="${y0+((i%5)-2)*7}" r="5" fill="#94a8c4"/>`});
  const mx=x(r.mid),yx=x(r.yp);
  g+=`<line x1="${mx}" x2="${mx}" y1="${y0-32}" y2="${y0+32}" stroke="#64748b" stroke-dasharray="3 4"/><text x="${Math.min(Math.max(mx,60),W-60)}" y="${y0+52}" text-anchor="middle" font-size="13" fill="#64748b">median ${money(r.mid)} per sq ft</text>`;
  g+=`<circle cx="${yx}" cy="${y0}" r="9" fill="#c2410c" stroke="#fff" stroke-width="3"/><text x="${Math.min(Math.max(yx,100),W-100)}" y="${y0-24}" text-anchor="middle" font-size="13" font-weight="700" fill="#c2410c">This home ${money(r.yp)} per sq ft</text>`;
  return `<div class="fig"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="County value per square foot of similar homes, with this home marked">${g}</svg></div>`;
}
function render(you,r,shown,c,cityName,built){
  const n=r.comps.length,below=r.ps.filter(x=>x<r.yp).length,county=esc(c.name)+' County';
  const addr=esc(title(you.addr))+', '+esc(cityName),data=money(you.emv),yr=years(c,YEAR);
  if(!yr.match&&document.querySelector('#curBox'))document.querySelector('#curBox').firstChild.textContent=`Your ${YEAR} value, from your valuation notice`;
  /* The value the letters quote: ours only when it is the same year as the notice. */
  const emv=yr.match?data:f('cur',`${YEAR} value from your notice`);
  const where=r.located?`nearest first, all within ${r.radius<0.15?'a few blocks':r.radius.toFixed(1)+' miles'}`:`in ${esc(cityName)}`;
  const head=to=>`<p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>${to}</p>
    <p><b>Re: ${YEAR} estimated market value</b><br>Property: ${addr}<br>Parcel ID: ${esc(you.pin)}</p>`;
  const sign=`<p class="sig">Sincerely,</p><p><br>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>`;
  const compLine=`${bas(r)?'Leaving land value out, the building part of my home is valued higher per finished square foot than':'Per finished square foot, my home is valued higher than'} ${below} of the ${n} similar homes ${r.located?'nearest to it':'in '+esc(cityName)}, using the county's own ${yr.ofYear}values (Exhibit 1). The median for those homes is ${money(r.mid)} per square foot, against ${money(r.yp)} for mine.`;
  const facts=`<p data-if="facts">${f('facts')}</p>`;

  $('cover').innerHTML=`${BRAND}<p class="kick">Review packet · ${YEAR} valuation</p><h1>${addr}</h1>
   <p class="small">${county} · Parcel ${esc(you.pin)} · ${you.sqft.toLocaleString()} finished sq ft · built ${you.year}</p>
   <div class="nums"><div><b>${data}</b><span>County value in our data · ${yr.tag}</span></div><div><b>${money(r.yp)}</b><span>${bas(r)?'Building value per sq ft (land left out)':'That value per sq ft'}</span></div>
   <div><b>${money(r.mid)}</b><span>Median per sq ft, ${n} similar homes</span></div><div><b>${below} of ${n}</b><span>Similar homes valued lower per sq ft</span></div></div>
   <p>At the median rate of the similar homes, ${you.sqft.toLocaleString()} sq ft comes to ${money(atOf(r,you,r.mid))}${bas(r)?' with its own land value added':''}. That is ${money(Math.abs(you.emv-atOf(r,you,r.mid)))} ${you.emv>=atOf(r,you,r.mid)?'below':'above'} the county value in our data.</p>
   ${yr.match?`<p><b>Check the value against your notice.</b> The county value above is the ${yr.say}, from public county data updated ${esc(built)}. If your ${YEAR} valuation notice shows a different number, use the notice's number in your letters.</p>`
   :`<p><b>Copy your ${YEAR} value from your notice.</b> The county value in our data is ${yr.vy?`the ${yr.say}`:`from public county data updated ${esc(built)}, and the county did not say which year it is for`}. Your letters are about the ${YEAR} value, so they leave a space for the figure on your valuation notice. The comparison compares ${yr.vy?yr.vy+' ':''}values with values of the same year.</p>`}
   <p><b>In this packet:</b> your steps and dates · Exhibit 1, the county's values for similar homes near you · Letter A, to the assessor · Letter B, to your local board or open book meeting · Letter C, to the county board · checklists.</p>
   ${CONTACT}<p class="foot">${DISCLAIMER}</p>`;

  $('steps').innerHTML=`<p class="kick">Part 1</p><h2>Your steps and dates</h2>
   <p>Take the steps in order. If your notice names a Local Board, you must appeal there before you can go to the county board. If it names an Open Book meeting, that step is optional. Tax Court is a separate road you can take instead. You do every step yourself.</p>
   <ol>
   <li><b>Read your ${YEAR} valuation notice (it arrives in March).</b> It shows the county's value as of January 2, ${YEAR}, used for the taxes you pay in ${YEAR+1}. It names your local meeting (a Local Board of Appeal and Equalization or an Open Book meeting), the county board dates, and whether you need an appointment.</li>
   <li><b>Call or write to your assessor first (March to April).</b> Most questions are settled this way, free. Use Letter A. Ask them to check the facts they hold for your home and offer to let them look inside. If an owner refuses to let the assessor inspect the home, the boards are not allowed to lower its value.</li>
   <li><b>Local board or open book meeting (between April 1 and May 31).</b> Go in person, or send Letter B if you cannot attend. Bring Exhibit 1. If your city or township has handed this step to the county, your notice calls it Open Book and gives the instructions.</li>
   <li><b>County board (in June).</b> After a Local Board, only if you went to it and still disagree. Where your area holds Open Book instead, you can go straight to the county board. Go in person or send Letter C. Follow any appointment rule on your notice. The board must finish by June 30.</li>
   <li><b>Minnesota Tax Court (by April 30, ${YEAR+1}, for the ${YEAR} value).</b> You can go here instead of steps 3 and 4, or after them. A homestead with one home, or any home valued under $300,000, can use the court's simpler Small Claims Division. You file at the district court in your county, serve the county auditor by hand (unless the auditor agrees to another way), file proof of that service, and pay a filing fee ($150 in Small Claims in 2026, plus a small law library fee). You must keep paying your property taxes on time while the case is open. A Small Claims decision is final. The court's forms and instructions are at mn.gov/tax-court. This packet does not prepare court papers.</li>
   </ol>
   <p><b>Unhappy with the value behind your ${YEAR} tax bill?</b> That is the ${YEAR-1} value. The county steps for it have closed. Its only remaining road is Tax Court, by April 30, ${YEAR}.</p>
   <p>You can appeal the value or the classification, not the tax amount itself. A lower value does not always lower the bill by the same share, because levies and other values change too.</p>
   <p class="foot">${DISCLAIMER}</p>`;

  const rows=[you,...shown];
  $('exhibit').innerHTML=`<p class="kick">Exhibit 1</p><h2>County values of similar homes near ${esc(title(you.addr))}</h2>
   <p class="small">${shown.length<n?`The ${shown.length} closest matches of the ${n} similar homes are listed. `:''}Source: ${county} public parcel data as published by the State of Minnesota, updated ${esc(built)}. Similar means the same property type, close in finished size and year built, ${where}. Values are the county's estimated market value${yr.vy?`, ${yr.tag}`:''}.</p>
   ${strip(r)}
   <div class="scroll"><table><thead><tr><th>Address</th><th class="n">Finished sq ft</th><th class="n">Built</th><th class="n">County value</th><th class="n">${perHead(r)}</th><th class="n">Last sale</th><th class="n">Distance</th></tr></thead><tbody>
   ${rows.map(h=>`<tr class="${h===you?'you':''}"><td>${esc(title(h.addr))}${h.town?', '+esc(h.town):''}${h===you?' (subject)':''}</td><td class="n">${h.sqft.toLocaleString()}</td><td class="n">${h.year}</td><td class="n">${money(h.emv)}</td><td class="n">${money(perOf(r,h))}</td><td class="n">${h.price?day(h.sale)+' · '+money(h.price):'none on record'}</td><td class="n">${h===you?'':dist(h)}</td></tr>`).join('')}
   </tbody></table></div>
   <ul>
   <li>Median county value per sq ft of the ${n} similar homes: <b>${money(r.mid)}</b>.</li>
   <li>The subject is valued higher per sq ft than <b>${below} of ${n}</b> of them${below===0?' (lower than all of them)':''}.</li>
   <li>The median rate applied to the subject's ${you.sqft.toLocaleString()} sq ft: ${applied(r,you,r.mid)}.</li>
   ${howNote(r,you,"county")}
   ${r.sold.length?`<li>Similar homes above with a recorded sale in the last 24 months: <b>${r.sold.length}</b>${r.saleMid?`, median sale price${bas(r)?' less land value':''} <b>${money(r.saleMid)}</b> per sq ft`:''}.</li>`:''}
   </ul>
   <p class="foot">${EXHIBIT_NOTE}</p>`;

  $('letterA').innerHTML=head(`${f('office','Assessor\'s office')}<br>${county}, Minnesota`)+`
   <p>Dear Assessor,</p>
   <p>I own the property above and I am asking you to review its ${YEAR} estimated market value of ${emv}.</p>
   <p>${compLine}</p>${facts}
   <p>Please check the facts you hold for my home, including its finished square feet, and let me know if you would like to look inside. I would like to know whether you will adjust the value before the local board or open book meeting<span data-if="meeting"> on ${f('meeting')}</span>.</p>
   ${sign}<p class="small">Enclosed: Exhibit 1 (comparison of county values)</p>`;

  const appeal=(to,extra)=>head(to)+`
   <p>To the Board,</p>
   <p>I own the property above and I am appealing its ${YEAR} estimated market value of ${emv}. Please consider this letter and the enclosed exhibit as my written appeal.</p>
   ${extra}
   <p>${compLine}</p>${facts}
   <p>I ask the board to reduce the value to ${f('ask','Value you ask for')}. The assessor is welcome to view the property.</p>
   ${sign}<p class="small">Enclosed: Exhibit 1 (comparison of county values)</p>`;
  $('letterB').innerHTML=appeal(`Local Board of Appeal and Equalization or Open Book meeting<br>${esc(cityName)}, ${county}, Minnesota`,
   `<p data-if="spoke">I spoke with the assessor's office on ${f('spoke')}.</p>`);
  $('letterC').innerHTML=appeal(`${county} Board of Appeal and Equalization<br>${county}, Minnesota`,
   `<p data-if="meeting">I raised this at my local board or open book meeting on ${f('meeting')}. The result was: <span class="blank" style="min-width:16em">&nbsp;</span></p>`);

  $('lists').innerHTML=`<p class="kick">Part 2</p><h2>Checklists</h2>
   <h3>Check your property record first</h3><p>Ask the assessor's office, or look on the county website, for the record of your home. Many high values come from simple errors.</p>
   <ul class="box"><li>Finished square feet, above ground and in the basement, match your home</li><li>Bedrooms, bathrooms, garage stalls and fireplaces are right</li><li>Year built and any remodel year are right</li><li>Quality and condition ratings look fair</li><li>Homestead is shown if you live there</li></ul>
   <h3>Gather</h3>
   <ul class="box"><li>Your ${YEAR} valuation notice</li><li>Exhibit 1, two copies: one to hand over, one for you</li><li>Any appraisal from the last 12 months, and your purchase papers if you bought in the last two years</li><li>Repair estimates for problems the county may not know about</li><li>Dated photos of problems a drive-by misses: roof, foundation, water damage, unfinished rooms, an outdated kitchen or baths, and outside problems such as a busy road</li><li>Signed Letter B or C if you are not going in person</li></ul>
   <h3>What to say in three minutes</h3>
   <ol><li>“I own ${esc(title(you.addr))}. My ${YEAR} value is ${emv}.”</li><li>“Per square foot, that is higher than ${below} of the ${n} similar homes nearby, using the county's own ${yr.ofYear}values. Here is the list.”</li><li>One or two facts about your home that the record may miss.</li><li>“I am asking you to lower it to ${f('ask','Value you ask for')}.”</li><li>Listen to the assessor's answer, write down any figure they give, and thank the board.</li></ol>
   <h3>After the meeting</h3><p>Write down the decision and the date, and keep the letter the board sends. You need it for the next step.</p>
   <h3>When to get more help</h3><p>A Minnesota attorney can advise you or represent you, and a licensed appraiser can give an opinion of your home's value. Consider one if the difference is large, the home is unusual, or you are going to Tax Court.</p>
   <p class="foot">${DISCLAIMER}</p>`;
  bind();
}
/* Ohio: one Board of Revision complaint (form DTE 1) instead of Minnesota's boards. Checked December 2026 against
   R.C. 5715.19 (version effective March 20, 2026), form DTE 1 (Rev. 12/22) and the Franklin County Board of Revision's
   filing instructions, FAQ, brochure and Rules of Practice. Recheck each filing season.
   Ohio boards decide market value from sales and appraisals. They generally do not accept other homes' auditor values
   as evidence, so the sales exhibit leads and the auditor comparison is labelled background.
   The packet explains the public form; it never fills it in or files it. */
const OH={'franklin-oh':{county:'Franklin County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://property.franklincountyauditor.com/',filing:'https://auditor.franklincountyohio.gov/Real-Estate/Board-of-Revision/Filing-Instructions',
  how:'The board prefers its online e-file. It also takes a signed printed form by email, fax, mail or in person. Franklin County does not require the form to be notarized.',
  evidence:'The board must receive your evidence at least 7 business days before your hearing. Sending it with your complaint can speed things up.',
  mediation:'Franklin County may offer a free mediation by phone with the auditor\'s staff. If you reach an agreement and the board approves it, you usually do not need a hearing. A mediated agreement gives up your right to appeal.'},
 /* Checked December 2026 against each board's own pages. These boards take complaints from January 1 to March 31. */
 'cuyahoga-oh':{county:'Cuyahoga County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://myplace.cuyahogacounty.gov/',filing:'https://www.cuyahogacounty.gov/bor',
  how:'The Cuyahoga County board takes complaints from January 1 to March 31, 2027. You can file through the board\'s online e-file, or bring or mail a printed form to 2079 East Ninth Street, 2nd Floor, Cleveland, OH 44115. The board\'s rules say a printed complaint must be signed in front of a notary.',
  evidence:'Send your evidence with your complaint, or as soon as you can after it. The board may refuse papers that arrive late, and it may not consider a document if the person who wrote it is not at the hearing to answer questions.',mediation:''},
 'summit-oh':{county:'Summit County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://propertyaccess.summitoh.net/search/commonsearch.aspx?mode=realprop',filing:'https://fiscaloffice.summitoh.net/index.php/board-of-revision-complaint',
  how:'The Summit County board takes complaints from January 1 to March 31, 2027. You can file online through the county\'s Smartfile, by U.S. mail, or in person at the Fiscal Office. A printed form must be signed, dated and notarized.',
  /* Evidence rules: the board's Rules of Procedure (fiscaloffice.summitoh.net/sites/default/files/docs/bor_rules_of_procedure.pdf), checked December 15, 2026. */
  evidence:'The board\'s rules say evidence must be in at least 10 days before your hearing. Documents and photos must be PDF files; CDs, thumb drives, zip files and links to websites are not accepted, so save this packet\'s pages as a PDF (Print, then Save as PDF) rather than sending a link. Black out account, loan and Social Security numbers and dates of birth first. The safest course is to upload everything with your complaint when you file online.',mediation:''},
 'stark-oh':{county:'Stark County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://realestate.starkcountyohio.gov/',filing:'https://starkcountyohio.gov/government/offices/auditor/relief_and_appeals/board_of_revision_property_value_complaint.php',
  how:'The Stark County board takes complaints from January 1 to March 31, 2027. You can file online through the county\'s Smartfile, or bring or mail a printed form to 110 Central Plaza South, Suite 220, Canton, OH 44702. It must be in the office by 4:30 PM on the deadline or postmarked by then. If you file on paper, the state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint if you can. The board lists recent arm\'s-length sales, a recent appraisal, a Realtor\'s market analysis and comparable sales with adjustments as evidence it looks at. Your hearing notice, sent at least ten days ahead, gives any later cut-off.',mediation:''},
 'union-oh':{county:'Union County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://beacon.schneidercorp.com/Application.aspx?App=UnionCountyOH&PageType=Search',filing:'https://www.unioncountyohio.gov/board-of-revision-bor',
  how:'The Union County board takes complaints after January 1 and on or before March 31, 2027. You can start one from your home\'s page on the county\'s property search (the "Petition to Board of Revision" button), or send a notarized form by email, fax or mail to the Auditor\'s Office, ATTN: Board of Revision, 233 W. 6th St., Marysville, OH 43040.',
  evidence:'Send your supporting papers with your complaint. For a recent purchase the county asks for the closing statement, purchase contract and deed. The board treats a sale as recent if it closed within 24 months of January 1 of the tax year.',mediation:''},
 'lorain-oh':{county:'Lorain County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://loraincountyauditor.gov/Search',filing:'https://loraincountyauditor.gov/board-of-revision',
  how:'The Lorain County board takes complaints after January 1 and until March 31, 2027. The printed form must be signed and notarized. Mail it to the Lorain County Auditor, 226 Middle Ave., Room 200, Elyria, OH 44035-5641, or bring it in. The postmark date counts as the filing date.',
  evidence:'Send your evidence with your complaint if you can. Your hearing notice gives any later cut-off.',mediation:'',
  carry:'Lorain County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'clark-oh':{county:'Clark County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://clarkcountyauditor.org/',filing:'https://clarkcountyauditor.org/Posts',
  how:'The Clark County board takes complaints from January 1 to March 31, 2027. Bring the printed form to the Auditor\'s Office, 31 N. Limestone Street (A.B. Graham Building), Springfield, or mail it; the postmark date counts. Fill in every line: the board can dismiss a form that is incomplete. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint. The county says evidence must be specific to your property, and that if you rely on an appraisal the appraiser should be able to testify. You get at least 20 days\' notice of your hearing.',mediation:'',
  carry:'Clark County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'erie-oh':{county:'Erie County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.eriecounty.oh.gov/Search',filing:'https://auditor.eriecounty.oh.gov/board-of-revision',
  how:'The Erie County board takes complaints after January 1; the form must be in the Auditor\'s office, 247 Columbus Ave., Room 210, Sandusky, OH 44870, by 4:00 PM on March 31, 2027, or carry a U.S. Postal Service postmark by that date. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'The board must have all your evidence at least 5 business days before your hearing. The board\'s rules say it does not accept listings, broker or Realtor opinions of value, one-page appraisals or appraisals made for a loan, and it does not count foreclosure, sheriff, auction, bank-owned or family sales. Check each sale in Exhibit 1 against that list before you use it.',mediation:'',
  carry:'Erie County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'muskingum-oh':{county:'Muskingum County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.muskingumcountyauditor.org/Search',filing:'https://www.muskingumcountyauditor.org/real-estate-board-of-revision',
  how:'The Muskingum County board takes complaints from January 1 to March 31, 2027. File the form with the County Auditor, 401 Main Street (County Courthouse), Zanesville. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call the office at (740) 455-7109 if you want to file another way.',
  evidence:'Send your evidence with your complaint if you can. The board says it can consider sales of similar properties, independent appraisals and repair estimates, and that it does not consider how much your taxes rose or the difference between your value and a neighbor\'s. You get at least ten days\' notice of your hearing.',mediation:'',
  carry:'Muskingum County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'ottawa-oh':{county:'Ottawa County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.ottawa.oh.us/Search',filing:'https://auditor.co.ottawa.oh.us/board-of-revision',
  how:'The Ottawa County board takes complaints from January 1 to March 31, 2027. File the form with the County Auditor, 315 Madison Street, Room 202, Port Clinton, OH 43452. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (419) 734-6740 if you want to file another way.',
  evidence:'The county asks for evidence that supports the value you put on the form, such as photos or an appraisal, when you file. At the hearing you may present recent appraisals or sales of similar properties.',mediation:'',
  carry:'Ottawa County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'carroll-oh':{county:'Carroll County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.carrollcountyauditor.us/Search',filing:'https://www.carrollcountyauditor.us/board-of-revision-board-of-revision-process-forms',
  how:'The Carroll County board takes complaints from January 1 to March 31, 2027. Bring or mail the printed form to the Auditor\'s Office, 119 South Lisbon Street, Suite 203, Carrollton, OH 44615. It must be in the office by 4:00 PM on the deadline or postmarked by then. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint. The board says it weighs a recent open-market sale of the home itself most heavily (within 24 months, with no changes since), then an appraisal as of January 1 of the tax year, and that it also considers recent nearby sales, photos of damage and repair estimates. It does not consider your taxes, hardship, or how your value changed compared with others. You get at least 10 days\' notice of your hearing.',mediation:'',
  carry:'Carroll County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'logan-oh':{county:'Logan County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://realestate.logancountyohio.gov/',filing:'https://www.logancountyohio.gov/board-of-revision.html',
  how:'The Logan County board takes complaints from January 1 to March 31, 2027. File the printed form with the County Auditor in Bellefontaine; call 937-599-7209 for where to send it. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint if you can. The county says owners may present recent appraisals or sales of similar properties at the hearing.',mediation:'',
  carry:'Logan County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'medina-oh':{county:'Medina County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.medinacountyauditor.org/',filing:'https://www.medinacountyauditor.org/board-of-revision.htm',
  how:'The Medina County board takes complaints from January 1, and the form must reach the Auditor\'s office no later than March 31, 2027. The board\'s page links the form; call or email the Auditor\'s office for where to send it. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint if you can. The county says the board uses recent sale values of properties in your area and will consider what is unique about your property, and that it does not deal with the appraised value of a neighbor\'s property.',mediation:'',
  carry:'Medina County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 /* Checked December 16, 2026 against each board's own pages. Lucas is on sale; the rest are ready ahead of time and
    go on sale (SELL_IN in site/compare.js) the day the county's tax year 2026 values are in our data. */
 'lucas-oh':{county:'Lucas County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.lucascountyohioauditor.gov/',filing:'https://www.lucascountyohioauditor.gov/bor',
  how:'The Lucas County board takes complaints from January 1 to March 31, 2027. You can file online through the county\'s SmartFile (linked on the board\'s page), by email to auditorbor@co.lucas.oh.us, or by mail to the Lucas County Auditor\'s Office, Attn: Board of Revision, One Government Center, Suite 670, Toledo, OH 43604. A postmark or the Auditor\'s date stamp by March 31 counts. The board says a paper form is filled out, notarized and mailed. Call 419-213-4406 with questions.',
  evidence:'The board asks for all evidence at least 5 days before your hearing. Its rules say that if you rely on sales of other homes you should bring the conveyance statement for each sale (the county\'s record of that sale), not just a list, and that how the Auditor valued nearby homes is generally not enough for a reduction. For your own purchase the board wants the recorded deed, closing statement and purchase contract. An appraisal counts only if the appraiser comes to the hearing.',mediation:'',
  carry:'Lucas County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'hamilton-oh':{county:'Hamilton County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://hcauditor.org/',filing:'https://hcauditor.org/bor.asp',
  how:'The Hamilton County board takes complaints from January 1 to March 31, 2027. Mail or bring the printed form to the Board of Revision, 138 E. Court Street, Cincinnati, OH 45202; it must be postmarked no later than March 31. The board does not take complaints by email. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (513) 946-4035 with questions.',
  evidence:'Send your evidence with your complaint. The board takes more up to 10 days before your hearing, and may not consider anything later. Bring paper copies: the board cannot consider evidence shown on a phone or laptop. It says a list of recently sold homes similar in size, type and age is evidence, and that comparing your value with neighbors that did not sell is not.',mediation:''},
 'delaware-oh':{county:'Delaware County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.delaware.oh.us/',filing:'https://auditor.co.delaware.oh.us/board-of-revision/',
  how:'The Delaware County board takes complaints from the start of January through March 31, 2027. Mail or bring the form to 145 N. Union St., 1st floor, Delaware, OH 43015 (postmarked no later than March 31), or send it by email to auditor@co.delaware.oh.us or by fax to 740-833-2899. Sign the form: an unsigned complaint is dismissed. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint. The board lists comparable sales of similar properties, a closing statement and purchase contract for a recent purchase, photos of condition and an independent appraisal as helpful. It says it cannot change a value based on the Auditor\'s values of neighboring homes.',mediation:''},
 'richland-oh':{county:'Richland County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.richlandcountyoh.gov/departments/auditor/BoardofRevision',filing:'https://www.richlandcountyoh.gov/departments/auditor/BoardofRevision',
  how:'The Richland County board takes complaints from the start of January through March 31, 2027. File the form at the Richland County Auditor, 50 Park Ave. East, Mansfield, OH 44902. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (419) 774-5501 if you want to file another way.',
  evidence:'File copies of your supporting papers with the complaint. The board says it can consider sales of similar properties, independent appraisals and itemized repair estimates. It does not treat sheriff, bank or short sales as valid comparisons, and the Auditor\'s value of a neighboring home is not a reason to change yours unless there are recent sales. You get at least 10 days\' notice of your hearing.',mediation:''},
 'clinton-oh':{county:'Clinton County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://clintoncountyauditor.org/',filing:'https://clintoncountyauditor.org/board-of-revision',
  how:'The Clinton County board takes complaints from January 1 to March 31, 2027. File the form with the Clinton County Auditor, 1850 Davids Drive, Suite 303, Wilmington, OH 45177. The county says the complaint must be signed in the presence of a notary, and that an incomplete form may be dismissed. Call (937) 382-2250 if you want to file another way.',
  evidence:'Send your evidence with your complaint. The board takes more up to 10 days before your hearing, and may not consider anything later. It lists a list of recent sales of nearby similar properties as evidence, and says comparing your value with neighbors that did not sell is not credible evidence.',mediation:''},
 'shelby-oh':{county:'Shelby County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://shelby-auditor-public.issg.io/',filing:'https://www.co.shelby.oh.us/198/Board-of-Revision',
  how:'The Shelby County board takes complaints from January 1 to March 31, 2027. Bring or mail the form to the Shelby County Auditor, County Annex Building, 3rd Floor, 129 E. Court Street, Sidney, OH 45365. A U.S. Postal Service postmark by March 31 counts; a private meter mark does not. The county also asks for its Residential Property Questionnaire with each complaint. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'File copies of your supporting papers with the complaint. The board says it can consider sales of similar properties, independent appraisals and itemized repair estimates. It does not treat sheriff, bank or short sales as valid comparisons, and the Auditor\'s value of a neighboring home is not a reason to change yours unless there are recent sales.',mediation:''},
 'ashtabula-oh':{county:'Ashtabula County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.ashtabulacounty.gov/',filing:'https://auditor.ashtabulacounty.gov/dnn/Real-Estate/Board-of-Revision',
  how:'The Ashtabula County board takes complaints from January 1 to March 31, 2027. Bring or mail the form to the Auditor\'s Office, 25 W. Jefferson St., Jefferson, OH, or use the board\'s E-Mail File form and send it to bor@ashtabulacounty.gov. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call 440-576-1484 with questions.',
  evidence:'Attach your supporting papers when you file. The board lists a closing statement and purchase contract for a recent purchase, independent appraisals and repair estimates, and says it does not consider how much your taxes rose or the difference between your value and a nearby home\'s. You get at least 10 days\' notice of a hearing.',mediation:''},
 'athens-oh':{county:'Athens County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.athenscountyauditor.org/',filing:'https://www.athenscountyauditor.org/dnn/Real-Estate/Board-of-Revision',
  how:'The Athens County board takes complaints from January 1 to March 31, 2027, in person or by mail to the County Auditor. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (740) 592-3223 for where to send it.',
  evidence:'Send your evidence with your complaint if you can. The county says owners may present recent appraisals or sales data for similar properties at the hearing.',mediation:''},
 'wayne-oh':{county:'Wayne County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://waynecountyauditor.org/',filing:'https://waynecountyauditor.org/Posts?category=Board%20of%20Revision%20(BOR)',
  how:'The Wayne County board takes complaints from January 1 to March 31, 2027. Mail the form to the Wayne County Auditor, 428 W. Liberty St., Wooster, OH 44691 (postmarked by March 31), or send it by fax to (330) 287-5436 or by the email link on the board\'s page by 11:59 PM that day, or bring it in. The county says complaints must be signed and notarized; staff can usually notarize a form you bring in. Call the board\'s clerk at 330-287-5433 with questions.',
  evidence:'Send your evidence with your complaint if you can, and read the board\'s Rules of Procedure, linked on its page, before you file. Your hearing notice gives any later cut-off.',mediation:''},
 'wood-oh':{county:'Wood County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.wood.oh.us/',filing:'https://auditor.co.wood.oh.us/forms/',
  how:'The Wood County board takes complaints from January 1 to March 31, 2027. Mail the form to the Wood County Auditor, PO Box 368, Bowling Green, OH 43402, or bring it to One Courthouse Square. Send one paper copy, letter size, not bound. Answer every question: an incomplete form may be dismissed. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint, or no later than 10 working days before your hearing. The board\'s rules say that if you rely on sales of other homes you should bring the conveyance statement for each sale (the county\'s record of that sale), and that it need not consider a document written by someone who is not at the hearing.',mediation:''}};
const OH_DISCLAIMER='Fair Assessment Check gives you public county numbers and general self-help information so you can ask for a review yourself. It is not an appraisal, not an opinion of what your home is worth, and not legal advice. We do not file, appear or speak for you, and we are not affiliated with any county, city or government office. Deadlines and rules can change; check the Board of Revision\'s instructions and the form itself. For advice about your situation, talk to an Ohio attorney or a licensed appraiser.';
const OH_SALES_NOTE='Prepared by the owner from public county records using Fair Assessment Check. This is a list of recorded sales, not an appraisal and not an opinion of value. The sales are not adjusted for differences between homes, such as condition, updates, lot or location.';
function renderOH(you,r,shown,c,cityName,built){
  const known=OH[c.slug],search=q=>'https://www.google.com/search?q='+encodeURIComponent(c.name+' County Ohio '+q);
  const o=known||{county:c.name+' County',year:2026,deadline:'March 31, 2027',auditor:search('auditor property search'),filing:search('board of revision complaint'),
    how:'Most boards take the form online, by mail or in person. Some require a printed form to be notarized. Follow your county\'s instructions.',
    evidence:'Your hearing notice says when your evidence is due. Many boards want it a week or more before the hearing.',mediation:''};
  const Y=o.year,n=r.comps.length,below=r.ps.filter(x=>x<r.yp).length,county=c.slug==='demo'?'Demo County':o.county;
  const addr=esc(title(you.addr))+', '+esc(cityName),data=money(you.emv),yr=years(c,Y);
  if(!yr.match&&document.querySelector('#curBox'))document.querySelector('#curBox').firstChild.textContent=`Your tax year ${Y} value, from the auditor's site`;
  /* The value the complaint and statement quote: ours only when it is the tax year the complaint is about. */
  const emv=yr.match?data:f('cur',`Tax year ${Y} value from the auditor's site`);
  const where=r.located?`nearest first, all within ${r.radius<0.15?'a few blocks':r.radius.toFixed(1)+' miles'}`:`in ${esc(cityName)}`;
  const sign=`<p class="sig">Sincerely,</p><p><br>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>`;
  const sold=r.sold.slice().sort((a,b)=>(b.sale||'').localeCompare(a.sale||''));
  const salesAt=r.saleMid?atOf(r,you,r.saleMid):0;
  const supports=salesAt>0&&salesAt<you.emv,own=ownSaleGap(you)>0;
  /* Own purchase lower, but the nearby sales point higher: say so, so the owner leads with the purchase alone. */
  const salesHigher=own&&(salesAt?salesAt>=you.emv:sold.length>0&&sold.every(h=>saleRate(r,h)>=r.yp));
  const oddNote=sold.some(odd)?(()=>{const keep=sold.filter(h=>!odd(h)),m=keep.length>=3?FAC.median(keep.map(h=>saleRate(r,h))):0;
    return `<p><b>‡ Check these sales first.</b> Their price is far from that home's own auditor's value, which often means a sale that was not on the open market (between relatives, a foreclosure, an auction, or a home bought to tear down or after a full renovation). Look them up before you use them.${m?` Without them, the median of the other ${keep.length} sales is ${money(m)} per sq ft, or ${money(atOf(r,you,m))} for your home's size.`:''}</p>`})():'';
  const ownLine=own?`The auditor's records show this property sold on ${day(you.sale)} for ${money(you.price)}${yr.match?`, which is ${money(you.emv-you.price)} below the auditor's value`:''}.`:'';
  const saleLine=supports?`${sold.length} similar homes near mine sold in the last two years${r.saleMid?`, for a median of ${money(r.saleMid)} per finished square foot${bas(r)?' after taking out each one\'s land value':''}`:''} (Exhibit 1).${yr.match?` The auditor's value of my home is ${money(r.yp)} per finished square foot.`:''}`:'';
  const facts=`<p data-if="facts">${f('facts')}</p>`;
  const tick='<span style="display:inline-block;width:.9em;height:.9em;border:1.5px solid #475569;margin-right:.5em;vertical-align:-.1em"></span>';
  /* The fill-in boxes above the packet were written for Minnesota: relabel or hide the ones Ohio doesn't use. */
  const box=k=>document.querySelector(`[data-k="${k}"]`),lab=k=>box(k)&&box(k).closest('label');
  ['office','spoke'].forEach(k=>{if(lab(k))lab(k).hidden=true});
  if(lab('meeting')){lab('meeting').firstChild.textContent='Date you filed your complaint (form DTE 1)';box('meeting').placeholder='Leave blank if not yet'}
  if(lab('ask'))lab('ask').firstChild.textContent='Your opinion of your home\'s market value (your choice)';
  $('letterC').hidden=true;

  $('cover').innerHTML=`${BRAND}<p class="kick">Review packet · Ohio · tax year ${Y} value</p><h1>${addr}</h1>
   <p class="small">${esc(county)}, Ohio · Parcel ${esc(you.pin)} · ${you.sqft.toLocaleString()} finished sq ft · built ${you.year}</p>
   <div class="nums"><div><b>${data}</b><span>Auditor's value in our data · ${yr.tag}</span></div><div><b>${money(r.yp)}</b><span>${bas(r)?'Building value per sq ft (land left out)':'That value per sq ft'}</span></div>
   ${r.saleMid?`<div><b>${money(r.saleMid)}</b><span>Median sale price per sq ft, ${sold.length} similar homes sold in 2 years</span></div>`:`<div><b>${sold.length}</b><span>Similar ${sold.length===1?'home':'homes'} with a sale in the last 2 years</span></div>`}
   <div><b>${below} of ${n}</b><span>Similar homes the auditor values lower per sq ft</span></div></div>
   <p><b>What counts in Ohio.</b> The Board of Revision decides what your home would have sold for on January 1, ${Y}. It gives the most weight to a recent arm's-length sale of your own home and to a professional appraisal as of that date. Recent sales of similar homes can support your case. Boards generally do not accept the auditor's values of other homes as evidence, so this packet leads with sales and treats the comparison of auditor's values as background.</p>
   ${you.price>you.emv&&you.sale>='2024-01-01'?`<p><b>Be ready for your own purchase.</b> The records show this property sold on ${day(you.sale)} for ${money(you.price)}, above the auditor's value. The board will see it. If you bought it, be ready to explain what changed since, such as condition or a falling market, with proof.</p>`:''}
   ${own?`<p><b>Your own purchase may be your best evidence.</b> ${ownLine} If that was your purchase in an open-market sale, the board gives it the most weight. You will need the closing statement, purchase contract and deed. A sale between relatives, a foreclosure or an auction usually does not count.</p>`:''}
   ${salesHigher?`<p><b>Caution: the nearby sales point higher.</b> ${salesAt?`At their median rate this home's size comes to ${money(salesAt)}, above the auditor's ${data}.`:`Each recent nearby sale sold for more per sq ft than the auditor's value of this home.`} Base your complaint on your own purchase. The board looks at sales too, and it can raise a value as well as lower it, so think about why those homes sold for more (size, updates, lot, a later date) before you file.</p>`:''}
   ${!own&&salesAt>=you.emv?`<p><b>Caution: the recent sales in our data do not point to a lower value.</b> At their median rate this home's size comes to ${money(salesAt)}, which is not below the auditor's ${data}. The board can raise a value as well as lower it. Unless you have stronger evidence of your own, such as a recent purchase, an appraisal or serious condition problems, think carefully before you file.</p>`:sold.length<3?`<p><b>Few recent sales were found near this home.</b> Without your own recent purchase, an appraisal or clear evidence of your home's condition, a complaint is hard to prove. Read Part 1 before you decide to file.</p>`:''}
   ${yr.match?`<p><b>Check the value against your records.</b> The value above is the auditor's ${yr.say}, from public data updated ${esc(built)}. If the auditor's website or your tax bill shows a different ${Y} value, use that number.</p>`
   :`<p><b>Copy your tax year ${Y} value from the auditor's site.</b> The value in our data is ${yr.vy?`the ${yr.say}`:`from public data updated ${esc(built)}, and the county did not say which year it is for`}. Your complaint is about the tax year ${Y} value, so the worksheet and statement leave a space for that figure.</p>`}
   <p><b>In this packet:</b> your steps and dates · ${sold.length?'Exhibit 1, recent sales of similar homes near you · ':''}background: the auditor's values for similar homes · a worksheet for the complaint form (DTE 1) · your written statement for the board · a letter to correct your home's record, if it is wrong · checklists.</p>
   ${CONTACT}<p class="foot">${OH_DISCLAIMER}</p>`;

  $('steps').innerHTML=`<p class="kick">Part 1</p><h2>Your steps and dates</h2>
   <p>In Ohio you ask the county Board of Revision to change your home's value by filing a complaint on form DTE 1. There is no filing fee. The owner of the home, or the owner's spouse, can file and speak at the hearing without a lawyer. If the home is owned by a company or a trust, talk to an Ohio attorney before filing, because a complaint filed by the wrong person can be dismissed.</p>
   <ol>
   <li><b>Check your home's record first.</b> Look your home up on the <a href="${o.auditor}">${esc(o.county)} Auditor's site</a>. If the size, bedrooms, baths or condition are wrong, send the letter to the auditor in this packet. A wrong record is the easiest thing to fix.${o.carry?' '+o.carry:''}</li>
   <li><b>Decide whether your evidence is strong enough.</b> You have to prove the value; the board does not have to disprove it. The strongest evidence is your own purchase of the home in an open-market sale within about two years of January 1, ${Y}, or an appraisal by an Ohio-licensed appraiser that gives the value as of January 1, ${Y}. Recent sales of similar homes${sold.length?' (Exhibit 1)':''}, dated photos and contractor repair estimates can support your case. A complaint that only says the value or the taxes went up too much, or that neighbors are valued lower, usually fails.</li>
   <li><b>File form DTE 1 by ${o.deadline}.</b> This is the deadline for complaints about tax year ${Y} values. ${o.how} If you mail it, a U.S. Postal Service postmark on or before the deadline counts; a private postage-meter date does not. Use the worksheet in this packet to prepare your answers. <a href="${o.filing}">The board's filing instructions</a>.</li>
   <li><b>Send all your evidence on time.</b> ${o.evidence}${/days? before your hearing/.test(o.evidence)?'':' Many boards\' written rules set a cut-off before the hearing (Summit\'s is 10 days, Franklin\'s 7 business days), and the hearing notice itself may come only 10 days ahead. So send your evidence with your complaint, ask the board for its Rules of Practice, and read your hearing notice the day it arrives.'} Give the board everything you want considered. Evidence you hold back usually cannot be used later in an appeal.</li>
   ${o.mediation?`<li><b>Consider mediation if it is offered.</b> ${o.mediation}</li>`:''}
   <li><b>Go to the hearing.</b> The board sends a notice at least 10 days ahead. Hearings are short, often 10 to 30 minutes, but formal: you speak under oath, present your evidence, and may be asked questions. If you do not attend, the board decides on the papers alone. Use the three-minute outline in the checklists.</li>
   <li><b>Read the decision.</b> The board sends its decision in writing. If you disagree, you have 30 days from the date it was mailed to appeal to the Ohio Board of Tax Appeals or the county court of common pleas, and you must also file a copy of the appeal with the Board of Revision. This packet does not prepare appeal papers.</li>
   </ol>
   <h3>Things to know before you file</h3>
   <ul>
   <li>The board can lower the value, leave it or raise it.</li>
   <li>You can generally file only one complaint on a home in each three-year period between county-wide updates, except in a few cases the form lists, such as a later sale or damage. Make this one count.</li>
   <li>If you ask for a reduction of $50,000 or more in market value ($17,500 in taxable value), your school board may file a counter-complaint to defend the auditor's value, and then takes part in your hearing.</li>
   <li>The complaint is about your home's value, not the tax amount. A lower value does not always lower the bill by the same share.</li>
   <li>Keep paying your property taxes on time while the complaint is open. If the value is lowered, the difference comes back as a refund or credit.</li>
   <li>You sign the form under penalty of perjury. Answer every question yourself and truthfully.</li>
   </ul>
   <p class="foot">${OH_DISCLAIMER}</p>`;

  const rows=[you,...shown];
  $('exhibit').innerHTML=`${sold.length?`<p class="kick">Exhibit 1</p><h2>Recent sales of similar homes near ${esc(title(you.addr))}</h2>
   <p class="small">Source: ${esc(county)} Auditor public parcel data, updated ${esc(built)}. Sales recorded in the last 24 months of homes of the same property type, close in finished size and year built, ${where.replace('nearest first','newest sale first')}.</p>
   <div class="scroll"><table><thead><tr><th>Address</th><th class="n">Sale date</th><th class="n">Sale price</th><th class="n">Finished sq ft</th><th class="n">Built</th><th class="n">${saleHead(r)}</th><th class="n">Distance</th></tr></thead><tbody>
   ${sold.map(h=>`<tr><td>${esc(title(h.addr))}${h.town?', '+esc(h.town):''}</td><td class="n">${day(h.sale)}</td><td class="n">${money(h.price)}${odd(h)?' ‡':''}</td><td class="n">${h.sqft.toLocaleString()}</td><td class="n">${h.year}</td><td class="n">${money(saleRate(r,h))}</td><td class="n">${dist(h)}</td></tr>`).join('')}
   </tbody></table></div>
   <ul>
   ${r.saleMid?`<li>Median sale price${bas(r)?' less land value,':''} per finished sq ft of these ${sold.length} sales: <b>${money(r.saleMid)}</b>.</li>
   <li>The subject, ${you.sqft.toLocaleString()} finished sq ft, is valued by the auditor at ${data}${yr.vy?`, the ${yr.say},`:''} or <b>${money(r.yp)}</b> per sq ft.</li>
   <li>The median sale rate applied to the subject's size: ${applied(r,you,r.saleMid)}.</li>${howNote(r,you,"auditor's")}`:`<li>There are too few sales here for a median. Use them one by one.</li>`}
   </ul>
   ${salesHigher?`<p><b>These sales point higher than the auditor's value.</b> Your own purchase is your evidence. If you include this list, be ready to explain why your home sold for less.</p>`:''}${oddNote}
   <p>The board values your home as of January 1, ${Y}: sales closest to that date say the most. <b>Before you rely on a sale, check it.</b> Look each one up on the auditor's site. Cross out any that was not an open-market sale, such as a sale between relatives, a foreclosure or sheriff's sale, or a sale of several parcels together. The board gives more weight to a few close matches you can explain than to a long list. It may give an unadjusted list little weight on its own.</p>
   <p class="foot">${OH_SALES_NOTE}</p><hr>`:''}
   <p class="kick">Background</p><h2>Auditor's values of similar homes near ${esc(title(you.addr))}</h2>
   <p><b>Not evidence of value in Ohio.</b> Boards of Revision generally do not accept the auditor's values of other homes as proof of your home's market value. Use this list to decide whether a complaint is worth your time and to spot errors in your home's record. Do not make it your main argument.</p>
   <p class="small">${shown.length<n?`The ${shown.length} closest matches of the ${n} similar homes are listed. `:''}Source: ${esc(county)} Auditor public parcel data, updated ${esc(built)}. Similar means the same property type, close in finished size and year built, ${where}. Values are the auditor's appraised value for tax year ${Y}.</p>
   ${strip(r)}
   <div class="scroll"><table><thead><tr><th>Address</th><th class="n">Finished sq ft</th><th class="n">Built</th><th class="n">Auditor's value</th><th class="n">${perHead(r)}</th><th class="n">Last sale</th><th class="n">Distance</th></tr></thead><tbody>
   ${rows.map(h=>`<tr class="${h===you?'you':''}"><td>${esc(title(h.addr))}${h.town?', '+esc(h.town):''}${h===you?' (subject)':''}</td><td class="n">${h.sqft.toLocaleString()}</td><td class="n">${h.year}</td><td class="n">${money(h.emv)}</td><td class="n">${money(perOf(r,h))}</td><td class="n">${h.price?day(h.sale)+' · '+money(h.price):'none on record'}</td><td class="n">${h===you?'':dist(h)}</td></tr>`).join('')}
   </tbody></table></div>
   <ul>
   <li>Median auditor's ${bas(r)?'building value (land left out)':'value'} per sq ft of the ${n} similar homes: <b>${money(r.mid)}</b>.</li>
   <li>The subject is valued higher per sq ft than <b>${below} of ${n}</b> of them${below===0?' (lower than all of them)':''}.</li>
   </ul>
   <p class="foot">${EXHIBIT_NOTE}</p>`;

  $('letterA').innerHTML=`<p class="kick">Part 2</p><h2>Worksheet for form DTE 1</h2>
   <p>Get the official form, "Complaint Against the Valuation of Real Property" (DTE 1), from <a href="${o.filing}">the board's filing page</a> and answer it yourself, in your own words. This worksheet collects what the form asks for; it is not the form. Line numbers follow the state's printed form (Rev. 12/22); an online version may order them differently.</p>
   <table class="kv"><tbody>
   <tr><th>Tax year</th><td>${Y}</td></tr>
   <tr><th>Lines 1 to 5: owner and contact</th><td>Your name as on the deed, your mailing address, phone and email. You are the owner filing for yourself, so the lines for an agent stay blank.</td></tr>
   <tr><th>Line 6: parcel and address</th><td>Parcel ${esc(you.pin)} · ${addr}</td></tr>
   <tr><th>Line 7: principal use</th><td>Describe your home in your own words, for example a single-family home you live in.</td></tr>
   <tr><th>Line 8: values</th><td><b>Column A</b>, your opinion of full market value: ${f('ask','Value you choose')}. You choose this number, and the board expects you to prove it.<br><b>Column B</b>, current full market value (not the 35% taxable value): ${yr.match?`${emv} in our data, the ${yr.say}. Copy the exact figure from the auditor's site.`:`${emv}, the tax year ${Y} figure from the auditor's site.`}<br><b>Column C</b>, the change you ask for: the difference between Column A and Column B, as a decrease.</td></tr>
   <tr><th>Line 9: your reasons</th><td>Write the reasons that are true for your home. Lead with your strongest evidence: your own recent purchase, an appraisal, recent sales of similar homes${sold.length&&!salesHigher?' (Exhibit 1)':''}, or the home's condition. ${salesHigher?'The nearby sales in Exhibit 1 point higher, so lead with your purchase. ':''}${ownLine||saleLine?'Facts you may want to use, if they are right: '+ownLine+' '+saleLine:'The recent sales in our data do not by themselves support a lower value, so rely on your own evidence.'}</td></tr>
   <tr><th>Lines 10 and 11: sale or listing</th><td>Whether the home was sold, or listed for sale, in the last three years. If it sold, the form asks for the date and price and for the purchase papers.</td></tr>
   <tr><th>Line 12: improvements</th><td>Any improvements finished in the last three years, with date and cost.</td></tr>
   <tr><th>Line 13: appraiser</th><td>Whether you plan to present an appraiser's report or testimony.</td></tr>
   <tr><th>Line 14: earlier complaints</th><td>Only if you already filed a complaint on this home since the last county-wide update. The form lists the reasons that allow a second one.</td></tr>
   </tbody></table>
   <p class="small">Line 15 is for local governments, not homeowners. If your board wants the form notarized, sign it in front of the notary, not before. You are declaring under penalty of perjury that it is true. ${known?'':'The state\'s printed form has a notary block; unless your board says otherwise, sign it in front of a notary.'}</p>`;

  $('letterB').innerHTML=`<p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>${esc(county)} Board of Revision</p>
   <p><b>Re: Tax year ${Y} value · statement of the owner</b><br>Property: ${addr}<br>Parcel ID: ${esc(you.pin)}</p>
   <p>To the Board,</p>
   <p>I own the property above. This statement goes with my complaint (form DTE 1)<span data-if="meeting">, filed on ${f('meeting')},</span> about its tax year ${Y} value of ${emv}. My opinion of its market value as of January 1, ${Y} is ${f('ask','Value you choose')}.</p>
   <p>I rely on the evidence marked below, which is enclosed:</p>
   <p>${tick}My purchase of the property on ${own?day(you.sale):'<span class="blank" style="min-width:7em">&nbsp;</span>'} for ${own?money(you.price):'<span class="blank" style="min-width:7em">&nbsp;</span>'}, an open-market sale between unrelated parties (closing statement, purchase contract and deed)<br>
   ${tick}An appraisal dated <span class="blank" style="min-width:7em">&nbsp;</span> giving the value as of January 1, ${Y}<br>
   ${sold.length&&!salesHigher?`${tick}Recent sales of similar homes (Exhibit 1)<br>`:''}${tick}Dated photos and repair estimates showing the property's condition<br>
   ${tick}Other: <span class="blank" style="min-width:14em">&nbsp;</span></p>
   ${ownLine?`<p>${ownLine}</p>`:''}${saleLine?`<p>${saleLine}</p>`:''}${facts}
   <p>The auditor's staff are welcome to view the property.</p>
   ${sign}
   <div style="break-before:page"></div><hr class="noprint">
   <p class="small help">Send this letter only if you know of a specific error in your home's record.</p><p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>${esc(county)} Auditor</p>
   <p><b>Re: Request to correct a property record</b><br>Property: ${addr}<br>Parcel ID: ${esc(you.pin)}</p>
   <p>Dear Auditor,</p>
   <p>Your record for my home lists ${you.sqft.toLocaleString()} finished square feet, built ${you.year}. I believe these facts in the record are wrong, and what they should say:</p>
   <p>${f('facts','What is wrong, and what is right')}</p>
   <p>Please correct the record and let me know whether it changes the value. I am happy to arrange an interior inspection.</p>
   ${sign}`;

  $('lists').innerHTML=`<p class="kick">Part 3</p><h2>Checklists</h2>
   <h3>Check your property record first</h3>
   <ul class="box"><li>Finished square feet above ground match your home</li><li>Bedrooms, bathrooms, garage and basement finish are right</li><li>Year built and condition look fair</li><li>Owner-occupancy credit is shown if you live there</li></ul>
   <h3>Gather</h3>
   <ul class="box"><li>Your filed DTE 1 complaint and the board's notices</li><li>If you bought the home recently: closing statement, purchase contract and deed</li><li>Any appraisal, as the full report, ideally giving the value as of January 1, ${Y}</li>${sold.length?'<li>Exhibit 1, with the sales you checked and kept</li>':''}<li>Dated photos of problems a drive-by misses, and written contractor estimates for the repairs</li><li>Your signed statement, with copies of everything for the board</li></ul>
   <h3>What to say in three minutes</h3>
   <ol><li>“I own ${esc(title(you.addr))}. The auditor's ${Y} value is ${emv}. I believe its market value on January 1, ${Y} was ${f('ask','Value you choose')}.”</li><li>Your strongest evidence first: your purchase, your appraisal${sold.length&&!salesHigher?', or the recent sales in Exhibit 1 and why those homes are like yours':''}.</li><li>One or two facts about your home's condition, with photos or estimates.</li><li>Answer questions plainly. If you do not know, say so.</li><li>Write down anything the board or the auditor's staff says about value.</li></ol>
   <h3>When to get more help</h3><p>An Ohio attorney can advise or represent you, and a licensed appraiser can give an opinion of your home's value. An appraisal is often the strongest evidence at the board. Consider one if the difference is large, the home is unusual, the home is owned by a company or trust, or the school district joins your case.</p>
   <p class="foot">${OH_DISCLAIMER}</p>`;
  bind();
}
/* Massachusetts: one abatement application (State Tax Form 128) to the city or town's board of assessors, due on the
   due date of the first actual tax bill of the fiscal year (February 1 where bills come quarterly). Checked December
   2026 against the Division of Local Services' abatement guide (chapter 6 of its assessors' course handbook) and
   State Tax Form 128 (Rev. 11/2016). Recheck each filing season.
   The question is fair cash value on January 1 before the fiscal year. Sales are the main evidence; assessments of
   comparable homes may be offered too (G.L. c. 58A, s. 12B), and count for more when differences are explained.
   The packet explains the public form; it never fills it in or files it. */
const MA_FY=2027,MA_DUE='February 1, 2027';
const MA_DISCLAIMER='Fair Assessment Check gives you public assessors\' numbers and general self-help information so you can apply for an abatement yourself. It is not an appraisal, not an opinion of what your home is worth, and not legal advice. We do not file, appear or speak for you, and we are not affiliated with any city, town or government office. Deadlines and rules can change; check your tax bill and your assessors\' office. For advice about your situation, talk to a Massachusetts attorney or a licensed appraiser.';
const MA_EXHIBIT='Prepared by the owner from public assessors\' records using Fair Assessment Check. This is a comparison of the assessors\' own numbers, not an appraisal and not an opinion of value. Differences can have good reasons, such as condition, updates, lot or view.';
function renderMA(you,r,shown,c,cityName,built){
  const FY=MA_FY,AY=FY-1,n=r.comps.length,below=r.ps.filter(x=>x<r.yp).length,town=c.slug==='demo'?'Demo Town':cityName;
  const addr=esc(title(you.addr))+', '+esc(town),data=money(you.emv),vy=c.value_year||0,match=vy===AY;
  const fyTag=vy?`fiscal ${vy+1} value, as of January 1, ${vy}`:'year not stated in the state file';
  const cur=document.getElementById('curBox');if(cur){cur.hidden=match;cur.firstChild.textContent=`Your fiscal ${FY} assessed value, from your tax bill`}
  /* The value the worksheet and statement quote: ours only when it is the fiscal year the application is about. */
  const emv=match?data:f('cur',`Fiscal ${FY} value from your bill`);
  const where=r.located?`nearest first, all within ${r.radius<0.15?'a few blocks':r.radius.toFixed(1)+' miles'}`:`in ${esc(town)}`;
  const sign=`<p class="sig">Sincerely,</p><p><br>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>`;
  const sold=r.sold.slice().sort((a,b)=>(b.sale||'').localeCompare(a.sale||''));
  const salesAt=r.saleMid?atOf(r,you,r.saleMid):0,supports=salesAt>0&&salesAt<you.emv,own=ownSaleGap(you)>0;
  const salesHigher=(salesAt?salesAt>=you.emv:sold.length>0&&sold.every(h=>saleRate(r,h)>=r.yp))&&(own||r.gap>0);
  const oddNote=sold.some(odd)?(()=>{const keep=sold.filter(h=>!odd(h)),m=keep.length>=3?FAC.median(keep.map(h=>saleRate(r,h))):0;
    return `<p><b>‡ Check these sales first.</b> Their price is far from that home's own assessed value, which often means a sale that was not on the open market (between relatives, a foreclosure, an auction, or a home bought to tear down or after a full renovation).${m?` Without them, the median of the other ${keep.length} sales is ${money(m)} per sq ft, or ${money(atOf(r,you,m))} for your home's size.`:''}</p>`})():'';
  const ownLine=own?`The assessors' records show this property sold on ${day(you.sale)} for ${money(you.price)}${match?`, which is ${money(you.emv-you.price)} below the assessed value`:''}.`:'';
  const compLine=`${bas(r)?'Leaving land value out, the building part of my home is assessed higher per square foot of living area than':'Per square foot of living area, my home is assessed higher than'} ${below} of the ${n} similar homes ${r.located?'nearest to it':'in '+esc(town)}, using the assessors' own ${vy?'fiscal '+(vy+1)+' ':''}values (Exhibit ${sold.length?2:1}). The median for those homes is ${money(r.mid)} per square foot, against ${money(r.yp)} for mine.`;
  const saleLine=supports?`${sold.length} similar homes near mine sold in the last two years, for a median of ${money(r.saleMid)} per square foot of living area${bas(r)?' after taking out each one\'s assessed land value':''} (Exhibit 1).${match?` My home is assessed at ${money(r.yp)} per square foot.`:''}`:'';
  const facts=`<p data-if="facts">${f('facts')}</p>`;
  const tick='<span style="display:inline-block;width:.9em;height:.9em;border:1.5px solid #475569;margin-right:.5em;vertical-align:-.1em"></span>';
  /* The fill-in boxes above the packet were written for Minnesota: relabel or hide the ones Massachusetts doesn't use. */
  const box=k=>document.querySelector(`[data-k="${k}"]`),lab=k=>box(k)&&box(k).closest('label');
  ['office','spoke','meeting'].forEach(k=>{if(lab(k))lab(k).hidden=true});
  if(lab('ask'))lab('ask').firstChild.textContent='Your opinion of your home\'s value (your choice)';
  if(lab('contact'))box('contact').placeholder='How the assessors can reach you';
  if(lab('facts'))lab('facts').firstChild.textContent='Facts about your home the assessors may not know (optional)';
  const hint=document.querySelector('#fill p.small');if(hint)hint.textContent='You choose your opinion of value. We show the assessors\' numbers; we cannot tell you what your home is worth.';
  $('letterC').hidden=true;
  const table=(rows,cols)=>`<div class="scroll"><table><thead><tr><th>Address</th><th class="n">Living area</th><th class="n">Built</th>${cols.map(x=>`<th class="n">${x[0]}</th>`).join('')}<th class="n">Distance</th></tr></thead><tbody>
   ${rows.map(h=>`<tr class="${h===you?'you':''}"><td>${esc(title(h.addr))}${h.town?', '+esc(h.town):''}${h===you?' (subject)':''}</td><td class="n">${h.sqft.toLocaleString()}</td><td class="n">${h.year}</td>${cols.map(x=>`<td class="n">${x[1](h)}</td>`).join('')}<td class="n">${h===you?'':dist(h)}</td></tr>`).join('')}
   </tbody></table></div>`;

  $('cover').innerHTML=`${BRAND}<p class="kick">Abatement packet · Massachusetts · fiscal ${FY}</p><h1>${addr}</h1>
   <p class="small">${esc(town)}, Massachusetts · Parcel ${esc(you.pin)} · ${you.sqft.toLocaleString()} sq ft living area · built ${you.year}</p>
   <div class="nums"><div><b>${data}</b><span>Assessed value in our data · ${fyTag}</span></div><div><b>${money(r.yp)}</b><span>${bas(r)?'Building value per sq ft (land left out)':'That value per sq ft'}</span></div>
   <div><b>${money(r.mid)}</b><span>Median assessed value per sq ft, ${n} similar homes</span></div>
   ${r.saleMid?`<div><b>${money(r.saleMid)}</b><span>Median sale price per sq ft, ${sold.length} similar homes sold in 2 years</span></div>`:`<div><b>${below} of ${n}</b><span>Similar homes assessed lower per sq ft</span></div>`}</div>
   <p><b>What counts in Massachusetts.</b> The assessors must value your home at its fair cash value, meaning what it would have sold for, on January 1, ${AY}. You have to show that the assessed value is too high. Recent sales of similar homes, and a recent open-market sale of your own home, are the strongest evidence. Assessments of comparable homes can be offered too. They count for more when you explain how those homes differ from yours.</p>
   ${you.price>you.emv&&you.sale>='2024-01-01'?`<p><b>Be ready for your own purchase.</b> The records show this property sold on ${day(you.sale)} for ${money(you.price)}, above the assessed value. The assessors will see it. If you bought it, be ready to explain what changed since, such as condition or a falling market, with proof.</p>`:''}
   ${own?`<p><b>Your own purchase may be your best evidence.</b> ${ownLine} A sale between relatives, a foreclosure or an auction usually does not count.</p>`:''}
   ${salesHigher?`<p><b>Note: the recent sales point higher.</b> ${salesAt?`At their median rate this home's size comes to ${money(salesAt)}, above its assessment.`:`Each recent nearby sale sold for more per sq ft than this home's assessment.`} Assessors weigh sales most, so lead with ${own?'your own purchase':'the comparison of assessments in Exhibit 2 and anything the record gets wrong'}, and be ready to explain why those homes sold for more.</p>`:''}
   ${!own&&salesAt>=you.emv&&r.gap<=0?`<p><b>Caution: the numbers in our data do not point to a lower value.</b> Neither the recent sales nor the assessments of similar homes sit below this home's assessed value. Unless you have stronger evidence of your own, such as a recent purchase, an appraisal, a mistake in your record or serious condition problems, an application is unlikely to succeed.</p>`:''}
   ${match?`<p><b>Check the value against your bill.</b> The assessed value above is the ${fyTag}, from the State of Massachusetts' parcel file as updated ${esc(built)}. If your fiscal ${FY} tax bill shows a different assessed value, use the bill's number.</p>`
   :`<p><b>Copy your fiscal ${FY} value from your tax bill.</b> The assessed value in our data is ${vy?`the ${fyTag}`:`from the state's file as updated ${esc(built)}, which does not say the year`}. Your application is about the fiscal ${FY} value, so the worksheet and statement leave a space for the figure on your bill. The comparison of assessments uses ${vy?'fiscal '+(vy+1)+' ':''}values for every home, so like is compared with like.</p>`}
   <p><b>In this packet:</b> your steps and dates · ${sold.length?'Exhibit 1, recent sales of similar homes near you · Exhibit 2':'Exhibit 1'}, the assessors' values for similar homes near you · a worksheet for the abatement application (State Tax Form 128) · your written statement, to attach to the form · checklists.</p>
   ${CONTACT}<p class="foot">${MA_DISCLAIMER}</p>`;

  $('steps').innerHTML=`<p class="kick">Part 1</p><h2>Your steps and dates</h2>
   <p>There is one application, to the ${esc(town)} board of assessors. You do every step yourself.</p>
   <ol>
   <li><b>Check your property record card.</b> Get it from the ${esc(town)} assessors' office or its website. If the living area, bedrooms, baths or condition are wrong, say so in your application. A wrong record is the easiest thing to fix.</li>
   <li><b>Wait for your actual tax bill.</b> You can apply only against the actual bill for fiscal ${FY}, not a preliminary one. Where bills come four times a year, the actual bill is usually the third-quarter bill, mailed in late December.</li>
   <li><b>File State Tax Form 128 with the assessors by the due date of that bill.</b> In towns that bill four times a year it is usually ${MA_DUE}, but if the actual bills were mailed after December 31 it is May 1 or 30 days after mailing, whichever is later. Check the date on your own bill. The application must be received in the assessors' office by the close of business that day, or be postmarked by the U.S. Postal Service, first class, on or before it. The assessors cannot extend or waive this deadline for any reason. Filing is free. Get the form from your assessors' office or website; many towns post their own copy for fiscal ${FY}.</li>
   <li><b>Pay your tax bill on time anyway.</b> Filing does not stop the bill. Paying late can cost you interest and, if the year's tax is over $5,000, your right to appeal further.</li>
   <li><b>Answer the assessors.</b> They may ask for information about the property or to inspect it. If you do not answer within 30 days, or refuse an inspection, you can lose your right to appeal.</li>
   <li><b>Wait for the decision.</b> The assessors have three months from the day they receive your application. If they grant it, you get an abatement certificate and a credit or refund. If you hear nothing in three months, the application counts as denied.</li>
   <li><b>If denied, you may appeal to the state Appellate Tax Board</b> within three months of the assessors' decision, or of the date the application counted as denied. The board charges a filing fee and has its own forms and rules at mass.gov/atb. This packet does not prepare that appeal.</li>
   </ol>
   <p>An abatement lowers the assessed value, and the tax follows from it. You cannot apply against the tax rate itself.</p>
   <p class="foot">${MA_DISCLAIMER}</p>`;

  const sources=`Source: ${esc(town)} assessors' records as published in the State of Massachusetts' parcel file (MassGIS), updated ${esc(built)}.`;
  $('exhibit').innerHTML=(sold.length?`<p class="kick">Exhibit 1</p><h2>Recent sales of similar homes near ${esc(title(you.addr))}</h2>
   <p class="small">${sources} Similar means the same property type, close in living area and year built, ${where.replace('nearest first','newest sale first')}. Each sale is the last sale in the assessors' records, within the last 24 months. Sales closest to January 1, ${AY} say the most about value on that date. The records do not say whether a sale was on the open market; check any sale you rely on.</p>
   ${table(sold,[['Sale date',h=>day(h.sale)],['Sale price',h=>money(h.price)+(odd(h)?' ‡':'')],[saleHead(r),h=>money(saleRate(r,h))]])}
   ${oddNote}<ul>${r.saleMid?`<li>Median sale price${bas(r)?' less land value,':''} per sq ft of these ${sold.length} homes: <b>${money(r.saleMid)}</b>.</li><li>That rate applied to the subject's ${you.sqft.toLocaleString()} sq ft: ${applied(r,you,r.saleMid)}.</li>${howNote(r,you,'assessed')}`:`<li>Each sale is listed on its own; there are too few for a median.</li>`}</ul>
   <p class="foot">${MA_EXHIBIT}</p><div style="break-after:page"></div>`:'')
   +`<p class="kick">Exhibit ${sold.length?2:1}</p><h2>Assessed values of similar homes near ${esc(title(you.addr))}</h2>
   <p class="small">${shown.length<n?`The ${shown.length} closest matches of the ${n} similar homes are listed. `:''}${sources} Similar means the same property type, close in living area and year built, ${where}. Values are assessed values${vy?`, fiscal ${vy+1} (as of January 1, ${vy})`:''}.</p>
   ${strip(r)}
   ${table([you,...shown],[['Assessed value',h=>money(h.emv)+(bas(r)?` (land ${money(h.land)})`:'')],[perHead(r),h=>money(perOf(r,h))],['Last sale',h=>h.price?day(h.sale)+' · '+money(h.price):'none on record']])}
   <ul>
   <li>Median assessed ${bas(r)?'building value (land left out)':'value'} per sq ft of the ${n} similar homes: <b>${money(r.mid)}</b>.</li>
   <li>The subject is assessed higher per sq ft than <b>${below} of ${n}</b> of them${below===0?' (lower than all of them)':''}.</li>
   <li>The median rate applied to the subject's ${you.sqft.toLocaleString()} sq ft: ${applied(r,you,r.mid)}.</li>
   ${howNote(r,you,'assessed')}
   </ul>
   <p class="foot">${MA_EXHIBIT}</p>`;

  $('letterA').className='page';
  $('letterA').innerHTML=`<p class="kick">Part 2</p><h2>Worksheet for State Tax Form 128</h2>
   <p>The official form is the "Application for Abatement of Real Property Tax". Get it from the ${esc(town)} assessors and fill it in yourself. This worksheet shows where the facts in this packet go. It is not the form and cannot be filed.</p>
   <div class="scroll"><table><thead><tr><th>On the form</th><th>What goes there</th></tr></thead><tbody>
   <tr><td>Fiscal year · city or town</td><td>${FY} · ${esc(town)}</td></tr>
   <tr><td>A. Taxpayer information</td><td>The assessed owner's name as printed on the tax bill, your mailing address and telephone, and the tax payments you have made with their dates</td></tr>
   <tr><td>B. Tax bill number</td><td>From your fiscal ${FY} actual tax bill</td></tr>
   <tr><td>B. Assessed valuation</td><td>${emv}${match?' (check it against your bill)':''}</td></tr>
   <tr><td>B. Location</td><td>${esc(title(you.addr))}</td></tr>
   <tr><td>B. Parcel identification, land area, class</td><td>Copy these from your tax bill or property record card. The parcel number in the state's file is ${esc(you.pin)}.</td></tr>
   <tr><td>C. Reason(s) abatement sought</td><td>The form lists overvaluation, incorrect usage classification, disproportionate assessment and other. You choose. Overvaluation means the value is above what the home would have sold for; disproportionate assessment means it is assessed at a higher share of its value than other homes.</td></tr>
   <tr><td>C. Applicant's opinion of value</td><td>${f('ask','Your opinion of value')} · your own figure. We cannot choose it for you.</td></tr>
   <tr><td>C. Explanation</td><td>You may write "See attached statement and exhibits" and attach the next page with the exhibits.</td></tr>
   <tr><td>D. Signature</td><td>You sign under the penalties of perjury, so check every figure first.</td></tr>
   </tbody></table></div>
   <p>Keep a copy of everything you file, and proof of the date: a stamped copy if you hand it in, or a certificate of mailing if you post it.</p>
   <p class="foot">${MA_DISCLAIMER}</p>`;

  $('letterB').innerHTML=`<p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>Board of Assessors<br>${esc(town)}, Massachusetts</p>
   <p><b>Re: Application for abatement, fiscal year ${FY} · statement of the applicant</b><br>Property: ${addr}<br>Parcel ID: ${esc(you.pin)}</p>
   <p>To the Board,</p>
   <p>I own the property above. This statement is attached to my application for abatement (State Tax Form 128) of its fiscal year ${FY} assessed value of ${emv}.</p>
   <p class="small help">Before you print: the boxed lines below are suggestions. Tick the ones that are true for you and cross out the rest.</p>
   ${own?`<p>${tick}${ownLine} It was an open-market sale between unrelated parties.</p>`:''}
   ${saleLine?`<p>${tick}${saleLine}</p>`:''}
   ${r.gap>0?`<p>${tick}${compLine}</p>`:''}
   ${facts}
   <p>${tick}The property record card for my home is wrong in these ways: <span class="blank" style="min-width:16em">&nbsp;</span></p>
   <p>In my opinion the fair cash value of the property on January 1, ${AY} was ${f('ask','Your opinion of value')}. The assessors are welcome to inspect the property.</p>
   ${sign}<p class="small">Enclosed: ${[own?'papers for my purchase (closing statement, deed)':'',sold.length&&!salesHigher?'Exhibit 1 (recent sales of similar homes)':'',r.gap>0?`Exhibit ${sold.length?2:1} (assessed values of similar homes)`:'','<span class="blank" style="min-width:12em">&nbsp;</span>'].filter(Boolean).join(', ')}</p>`;

  $('lists').innerHTML=`<p class="kick">Part 3</p><h2>Checklists</h2>
   <h3>Check your property record card first</h3>
   <ul class="box"><li>Living area matches your home</li><li>Bedrooms, bathrooms, garage and fireplaces are right</li><li>Year built and any remodel year are right</li><li>Grade and condition ratings look fair</li></ul>
   <h3>Gather</h3>
   <ul class="box"><li>Your fiscal ${FY} actual tax bill</li><li>The exhibits you rely on, two copies: one to file, one for you${r.gap<=0?`. Exhibit ${sold.length?2:1} shows your home assessed below most similar homes, so it does not help an overvaluation claim`:''}</li><li>Any appraisal from the last 12 months, and your closing papers if you bought in the last two years</li><li>Repair estimates for problems the assessors may not know about</li><li>Dated photos of problems a drive-by misses: roof, foundation, water damage, unfinished rooms, an outdated kitchen or baths, and outside problems such as a busy road</li></ul>
   <h3>Before you file</h3>
   <ul class="box"><li>The form is signed and every figure is checked against your bill</li><li>It will reach the assessors, or be postmarked, by the due date on your bill</li><li>You kept a copy and proof of the filing date</li></ul>
   <h3>If the assessors call or visit</h3>
   <ol><li>“My fiscal ${FY} assessed value is ${emv}.”</li>${saleLine?`<li>“Similar homes near mine sold for a median of ${money(r.saleMid)} per square foot${bas(r)?', after taking out their land value':''}. Here is the list.”</li>`:''}${r.gap>0?`<li>“${bas(r)?'Leaving land out, per square foot':'Per square foot'}, my home is assessed higher than ${below} of the ${n} similar homes nearby. Here is the list.”</li>`:''}<li>One or two facts about your home that the record may miss. Write down what they say and any figure they offer.</li></ol>
   <h3>When to get more help</h3><p>Consider a Massachusetts attorney or a licensed appraiser if the difference is large, the home is unusual, or you are going to the Appellate Tax Board. This packet is self-help information, not legal advice and not an appraisal.</p>`;
  bind();
}
async function load(){
  const fail=t=>{$('msg').innerHTML=t};
  let homes,c,cityName,built,you,near;const want=cfg.home;
  document.querySelector('.draft').textContent=cfg.label;
  try{
    if(want){
      const index=await (await fetch('data/index.json')).json();built=index.built;
      c=index.counties.find(x=>x.slug===want.county);const city=c&&c.cities.find(x=>x.file===want.file);
      if(!city)return fail('We could not find the county and city for this packet. Please email hello@fairassessmentcheck.com and we will sort it out.');
      cityName=city.name;if(c.state==='MA')c={...c,value_year:city.vy||0};
      /* The same files the checker used: the home's own town file, plus neighbouring files when the nearest similar homes cross a town line. */
      const files=new Map(),load=p=>{if(!files.has(p))files.set(p,fetch('data/'+p).then(x=>{if(!x.ok)throw new Error(p);return x.json()}).then(rows=>rows.map(toHome)));return files.get(p)};
      homes=await load(`${c.slug}/${city.file}`);
      you=homes.find(h=>String(h.pin)===String(want.pin));
      if(you)near=await compareNear(you,`${c.slug}/${city.file}`,homes,load,await fetch(`data/boxes/${c.slug}.json`).then(x=>x.ok?x.json():null).catch(()=>null));
    }else{
      /* The sample: a made-up home on a made-up street. */
      c={name:'Demo',slug:'demo',state:cfg.sampleState==='OH'?'OH':cfg.sampleState==='MA'?'MA':'MN',value_year:2026};cityName='Demo City';built='demo data';homes=demoCity().map(toHome);you=homes.find(h=>h.addr==='14 DEMO PINE CT');
    }
  }catch{return fail('We could not load the county data. Please try again in a minute.')}
  if(!you)return fail('We could not find the home for this packet. Please email hello@fairassessmentcheck.com and we will sort it out.');
  const r=want?near:compare(you,homes);
  if(!r)return fail('There are not enough similar homes nearby to build a fair comparison for this home.');
  /* Homes without map points are not cut to the nearest 25 by the comparison; keep the printed list to 25. */
  const shown=r.comps.slice(0,25);
  if(built&&/^\d{4}-/.test(built))built=new Date(built+'T12:00').toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'});
  (c.state==='OH'?renderOH:c.state==='MA'?renderMA:render)(you,r,shown,c,cityName,built);$('msg').hidden=true;$('doc').hidden=false;
}
$('print').addEventListener('click',()=>window.print());
load();
}
