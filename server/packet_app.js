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
const howNote=(r,you,who)=>(bas(r)?`<li>Land is left out of the rates: each home's ${who} land value is subtracted from its value (or sale price) before dividing by its size, and the subject's own land value, ${money(you.land)}, is added back.</li>`:'')+(r.lot?`<li>Only homes on lots from half to double the subject's lot (${lotText(r)}) are included.</li>`:'')+matchNote(r);
/* Extra matching the county's records allowed (FAC.compare's usable()). */
const matchNote=r=>{const m=r.match||{},q=[m.cond&&'condition (within one step)',m.grade&&'quality grade (within one letter)'].filter(Boolean);
  return (q.length?`<li>Only homes the county rates like the subject for ${q.join(' and ')} are included.</li>`:'')
    +(m.land?`<li>Only homes whose land value${r.lot&&r.acres>0?' per acre':''} is between two thirds and one and a half times the subject's are included, so homes in a pricier or cheaper location are left out.</li>`:'')
    +(m.eff?`<li>Age is counted from the county's remodel or effective year where it records one.</li>`:'');};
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
/* Answers are kept in this browser only (localStorage), so a buyer who comes back finds them again. They are never sent. */
const KEEP='fac_answers_'+(cfg.home?cfg.home.county+'|'+cfg.home.pin:'sample-'+(cfg.sampleState||'MN'));
const val=i=>i.type==='checkbox'?(i.checked?i.value:''):i.type==='radio'?(i.checked?i.value:null):i.value.trim();
/* derive(v) may add worked-out answers (sentences, sums) before the packet is painted. */
function bind(derive){
  const ins=()=>document.querySelectorAll('[data-k]');
  try{const saved=JSON.parse(localStorage.getItem(KEEP)||'null');if(saved)ins().forEach(i=>{const x=saved[i.dataset.k];if(x==null)return;
    if(i.type==='checkbox')i.checked=x===i.value;else if(i.type==='radio')i.checked=x===i.value;else if(!(i.dataset.auto&&!saved[i.dataset.k+'!'])){i.value=x;if(i.dataset.auto)i.dataset.touched='1'}})}catch{}
  const paint=e=>{if(e&&e.target&&e.target.dataset&&e.target.dataset.auto)e.target.dataset.touched=e.target.value?'1':'';
    const v={},keep={};ins().forEach(i=>{const x=val(i);if(x===null)return;
      v[i.dataset.k]=x;keep[i.dataset.k]=x;if(i.dataset.auto&&i.dataset.touched)keep[i.dataset.k+'!']=1});
    if(derive)derive(v);
    document.querySelectorAll('[data-f]').forEach(s=>{const x=v[s.dataset.f];
      if(x){s.className='';s.textContent=x}else{s.className='blank';s.innerHTML='&nbsp;';s.title=s.dataset.hint}});
    document.querySelectorAll('[data-if]').forEach(e=>e.hidden=!v[e.dataset.if]);
    document.querySelectorAll('[data-unless]').forEach(e=>e.hidden=!!v[e.dataset.unless]);
    try{localStorage.setItem(KEEP,JSON.stringify(keep))}catch{}};
  $('fill').addEventListener('input',paint);$('fill').addEventListener('change',paint);paint();
  const clear=$('clearAnswers');if(clear)clear.onclick=()=>{try{localStorage.removeItem(KEEP)}catch{};$('fill').reset();ins().forEach(i=>{if(i.dataset.auto)i.dataset.touched=''});paint()};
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
   The packet fills in the public form only with the owner's own answers and the public record; the owner chooses the
   value, can rewrite every line, signs it and files it. We never file it. */
const OH={'franklin-oh':{county:'Franklin County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://property.franklincountyauditor.com/',filing:'https://auditor.franklincountyohio.gov/Real-Estate/Board-of-Revision/Filing-Instructions',
  how:'The Franklin County board takes complaints until March 31, 2027. It prefers its online e-file, which sends you an email confirmation. It also takes a signed printed form by email to BOR@franklincountyohio.gov, by fax to 614-525-6252, or by mail or in person at 373 S. High St., 20th Floor, Columbus, OH 43215. Franklin County does not require the form to be notarized. The county says its online property records will be frozen at January 1 data from January 4 to 10, 2027 while it moves systems; complaints can still be filed that week. Call (614) 525-3913 with questions.',
  evidence:'The board must receive your evidence at least 7 business days before your hearing. Sending it with your complaint can speed things up.',
  mediation:'Franklin County may offer a free mediation by phone with the auditor\'s staff. If you reach an agreement and the board approves it, you usually do not need a hearing. A mediated agreement gives up your right to appeal.'},
 /* Checked December 2026 (rechecked December 24) against each board's own pages. These boards take complaints from January 1 to March 31. */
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
  how:'The Union County board takes complaints after January 1 and on or before March 31, 2027. You can start one from your home\'s page on the county\'s property search (the "Petition to Board of Revision" button), or send a notarized form by email to auditor@unioncountyohio.gov, by fax to 937-645-3057, or by mail to the Auditor\'s Office, ATTN: Board of Revision, 233 W. 6th St., Marysville, OH 43040. It must be received on or before March 31. Call 937-645-3003 (Real Estate) with questions.',
  evidence:'Send your supporting papers with your complaint. For a recent purchase the county asks for the closing statement, purchase contract and deed. The board treats a sale as recent if it closed within 24 months of January 1 of the tax year.',mediation:''},
 'lorain-oh':{county:'Lorain County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://loraincountyauditor.gov/Search',filing:'https://loraincountyauditor.gov/board-of-revision',
  how:'The Lorain County board takes complaints after January 1 and until March 31, 2027. The printed form must be signed and notarized. Mail it to the Lorain County Auditor, 226 Middle Ave., Room 200, Elyria, OH 44035-5641, or bring it in. The postmark date counts as the filing date.',
  evidence:'Send your evidence with your complaint if you can. Your hearing notice gives any later cut-off.',mediation:'',
  carry:'Lorain County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'clark-oh':{county:'Clark County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://clarkcountyauditor.org/',filing:'https://clarkcountyauditor.org/Posts',
  how:'The Clark County board takes complaints from January 1 to March 31, 2027. Bring the printed form to the Auditor\'s Office, 31 N. Limestone Street (A.B. Graham Building), Springfield, or mail it; the postmark date counts. Call the board at (937) 521-1886 with questions. Fill in every line: the board can dismiss a form that is incomplete. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'Send your evidence with your complaint. The county says evidence must be specific to your property, and that if you rely on an appraisal the appraiser should be able to testify. You get at least 20 days\' notice of your hearing.',mediation:'',
  carry:'Clark County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'erie-oh':{county:'Erie County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.eriecounty.oh.gov/Search',filing:'https://auditor.eriecounty.oh.gov/board-of-revision',
  how:'The Erie County board takes complaints after January 1; the form must be in the Auditor\'s office, 247 Columbus Ave., Room 210, Sandusky, OH 44870, by 4:00 PM on March 31, 2027, or carry a U.S. Postal Service postmark by that date. The county warns that postmark rules have changed and a postmark can be later than the day you drop the envelope off, so mail it early or bring it in. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary.',
  evidence:'The board must have all your evidence at least 5 business days before your hearing. The board\'s rules say it does not accept listings, broker or Realtor opinions of value, one-page appraisals or appraisals made for a loan, and it does not count foreclosure, sheriff, auction, bank-owned or family sales. Check each sale in Exhibit 1 against that list before you use it.',mediation:'',
  carry:'Erie County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'muskingum-oh':{county:'Muskingum County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.muskingumcountyauditor.org/Search',filing:'https://www.muskingumcountyauditor.org/real-estate-board-of-revision',
  how:'The Muskingum County board takes complaints from January 1 to March 31, 2027. File the form with the County Auditor, 401 Main Street (County Courthouse), Zanesville. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call the office at (740) 455-7109 if you want to file another way.',
  evidence:'Send your evidence with your complaint if you can. The board says it can consider sales of similar properties, independent appraisals and repair estimates, and that it does not consider how much your taxes rose or the difference between your value and a neighbor\'s. You get at least ten days\' notice of your hearing.',mediation:'',
  carry:'Muskingum County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
 'ottawa-oh':{county:'Ottawa County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.ottawa.oh.us/Search',filing:'https://auditor.co.ottawa.oh.us/board-of-revision',
  how:'The Ottawa County board takes complaints from January 1 to March 31, 2027. File the form with the County Auditor, 315 Madison Street, Room 202, Port Clinton, OH 43452. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call the board at (419) 734-6863 if you want to file another way.',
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
 'butler-oh':{county:'Butler County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.butlercountyauditor.org/',filing:'https://www.butlercountyauditor.org/Real-Estate/Board-of-Revision',
  how:'The Butler County board takes complaints from January 1 to March 31, 2027. You can file online through the county\'s SmartFile (instructions are on the Auditor\'s site), by email to bor@bcohio.gov, or by mail or in person at the Butler County Auditor, 130 High Street, 3rd floor, Hamilton, OH 45011. A March 31 postmark counts. Send one copy on letter-size paper, not bound. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (513) 887-3150 with questions.',
  evidence:'Send your evidence with your complaint, or no later than 10 working days before your hearing. The board\'s rules list a sale of your own home within the past 3 years (closing statement or sales contract), a recent appraisal, and similar homes sold in your neighborhood within the past 3 years, alike in location, age, size and quality. If you rely on sales of other homes, bring the conveyance statement for each sale (the county\'s record of that sale). The board says it cannot accept the county\'s values of other properties, or how much your value rose compared with others.',mediation:''},
 'montgomery-oh':{county:'Montgomery County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://www.mcrealestate.org/',filing:'https://www.mcohio.org/779/Board-of-Revision',
  how:'The Montgomery County board takes complaints from January 1 to March 31, 2027. You can file with the county\'s online complaint form (linked from the board\'s page), or mail or bring the form to the Board of Revision, 451 W. Third Street, 3rd floor, Dayton, OH 45422. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Hearings are held by Zoom or telephone. Call (937) 496-6856 with questions.',
  evidence:'Send your evidence through the board\'s Evidence Portal at least 10 days before your hearing. The board lists a record of an open market sale of your home in the last three years, a recent independent appraisal, a list of recent sales of nearby similar properties, a realtor\'s market analysis of similar sold homes, and repair estimates or photos. It says it cannot consider lists of the county\'s values of similar properties, or the condition of surrounding properties.',mediation:''},
 'champaign-oh':{county:'Champaign County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.champaign.oh.us/',filing:'https://auditor.co.champaign.oh.us/Forms',
  how:'The Champaign County board takes complaints from January 1 to March 31, 2027. The complaint must be in the Auditor\'s Office by the close of business on March 31; a postmark alone does not count, so mail it early or bring it in: 1512 S. U.S. Highway 68, Suite B300, Urbana, OH 43078. The board asks for one original and two copies. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (937) 484-1600 with questions.',
  evidence:'Send your evidence with your complaint, or at least 5 days before your hearing. The board\'s guide asks for comparable sales of homes similar to yours in a similar neighborhood, alike in size, age, grade, condition and location. It says to compare property values, not tax bills, and that it gives appraisals only some weight. Evidence must speak to the total value of the property, land and buildings together.',mediation:''},
 'morrow-oh':{county:'Morrow County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.co.morrow.oh.us/',filing:'https://auditor.co.morrow.oh.us/Posts?category=Board%20of%20Revision',
  how:'The Morrow County board takes complaints from January 1 to March 31, 2027. File the form with the Morrow County Auditor, 48 East High Street, Room 7, Mt. Gilead, OH 43338. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (419) 946-4060 to ask about other ways to file.',
  evidence:'Send your evidence with your complaint. The board\'s brochure says it may consider a recent arm\'s-length sale for a lower amount, an appraisal by a certified appraiser, evidence of recent similar sales, and conditions inside the home that an outside inspection would miss. It may choose not to consider evidence prepared by someone who is not at the hearing. Hearings for homes usually run 15 minutes, and not appearing is grounds for dismissal.',mediation:''},
 'hocking-oh':{county:'Hocking County',year:2026,deadline:'March 31, 2027',checked:true,
  auditor:'https://auditor.hocking.oh.gov/',filing:'https://auditor.hocking.oh.gov/Posts',
  how:'The Hocking County board takes complaints from January 1 to March 31, 2027, in person or by mail at the Hocking County Auditor, 1 East Main Street, Logan, OH 43138. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (740) 385-2127 with questions.',
  evidence:'Send your evidence with your complaint. The county says owners may present information at the hearing such as recent appraisals or sales data for similar properties. The board hears complaints about values, not tax bills.',mediation:''},
 'lake-oh':{county:'Lake County',year:2026,deadline:'March 31, 2027',checked:true,ownOnly:true,
  auditor:'https://www.lakecountyohio.gov/auditor/',filing:'https://www.lakecountyohio.gov/auditor/',
  how:'The Lake County board takes complaints from January 1 to March 31, 2027 and cannot accept late filings. The board prefers its online SmartFile (linked from the Auditor\'s site). You can also mail or bring the form to the Lake County Auditor, 105 Main Street, Suite C101, Painesville, OH 44077; a mailed complaint must be postmarked by March 31. A paper form must be signed in front of a notary; an online filing does not need one. Email bor@lakecountyohio.gov or call (440) 350-2532 with questions.',
  evidence:'Send your evidence when you file. The board\'s packet lists a recent arm\'s-length sale of the property, generally within 24 months of January 1 of the tax year, and a formal appraisal by an appraiser who can testify. It says a forced sale or a sale between relatives may not count, and that comparable sales without a formal appraisal, listing prices and the values of other properties generally do not show value. Bring the closing statement, purchase contract and deed for your purchase.',mediation:''},
 'fairfield-oh':{county:'Fairfield County',year:2026,deadline:'March 31, 2027',checked:true,ownOnly:true,
  auditor:'https://www.co.fairfield.oh.us/auditor/',filing:'https://www.co.fairfield.oh.us/OBORRC/',
  how:'The Fairfield County board takes complaints from January 1 to March 31, 2027. Mail or bring the form to the Board of Revision, 108 N. High Street, Lancaster, OH 43130, or email it to boardofrevision@fairfieldcountyohio.gov. A U.S. Postal Service postmark of March 31 or earlier counts. Send one copy on letter-size paper with no staples or binders, and fill in every line: an incomplete form may be dismissed. The state\'s printed form has a notary block: unless the board tells you otherwise, sign it in front of a notary. Call (740) 652-7030 with questions.',
  evidence:'Send your evidence with your complaint, or no later than ten business days before your hearing. The board\'s guidance lists a recent arm\'s-length sale between unrelated parties within 24 months of the January 1 value date, supported by the closing statement, purchase contract and conveyance fee statement, and a formal appraisal as of that date. It says comparable sales without a formal appraisal generally do not show value, and that it cannot accept arguments based on the values of other properties.',mediation:'',
  carry:'Fairfield County did not reset home values for 2026, so the value in this packet is the one the county set earlier and still uses. Confirm it on the auditor\'s site before you file.'},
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
  /* Boards that say a list of comparable sales without a formal appraisal generally does not show value (Lake,
     Fairfield): the packet rests on the owner's own purchase, so the sales list is left out of it entirely. */
  if(o.ownOnly)r={...r,sold:[],saleMid:0};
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
  /* The buyer's answers. They fill in a line-by-line answer sheet for form DTE 1 and the owner statement, and stay on
     this device. The line we hold: the packet only records what the owner tells it and what the public record shows.
     It never picks or suggests the value asked for, never says what the home is worth, never turns a skipped question
     into "No", and the owner can rewrite every sentence before signing. */
  const plain=title(you.addr)+', '+cityName,since=`${Y-3}-01-01`,recSale=you.price>0&&!!you.sale&&you.sale>=since;
  const notarySays=/does not require/.test(o.how)?'no':/notar/i.test(o.how)?'yes':'';
  const online=/online|e-file|smartfile|petition to board/i.test(o.how);
  const num=x=>{const n=Math.round(+String(x||'').replace(/[^\d.]/g,''));return n>0?n:0};
  const JAN=`January 1, ${Y}`;
  /* Condition on the valuation date: [key, tick-box label, words for the owner's sentence] */
  const CONDS=[['roof','Roof','the roof'],['found','Foundation or structure','the foundation or structure'],['water','Basement, water or leaks','water getting into the home'],
    ['systems','Heating, wiring or plumbing','the heating, wiring or plumbing'],['kitchen','Kitchen','the kitchen'],['baths','Bathrooms','the bathrooms'],
    ['outside','Surroundings, such as a busy road or power lines','the home\'s surroundings']];
  const DOCS=[['closing','Closing statement'],['contract','Purchase contract'],['deed','Deed'],['listing','Sale listing'],['exhibit','Exhibit 1, the recent sales'],
    ['appraisal','Appraisal report'],['photos','Dated photos'],['estimates','Written repair estimates']].filter(([k])=>k!=='exhibit'||sold.length);
  const inp=(k,label,more='',hint='')=>`<label${/wide/.test(more)?' class="wide"':''}>${label}<input data-k="${k}" ${more.replace('wide','')}>${hint?`<span class="small">${hint}</span>`:''}</label>`;
  const pick=(k,label,opts,def,hint)=>`<fieldset class="yn wide"><legend>${label}</legend>${opts.map(([v,t])=>`<label><input type="radio" name="${k}" data-k="${k}" value="${v}"${def===v?' checked':''}>${t}</label>`).join('')}${hint?`<span class="small" style="width:100%">${hint}</span>`:''}</fieldset>`;
  const YN=[['yes','Yes'],['no','No']],YNS=[['yes','Yes'],['no','No'],['unsure','Not sure']];
  const box=(k,l)=>`<label><input type="checkbox" data-k="${k}" value="1">${esc(l)}</label>`;
  $('fill').innerHTML=`<h2>Prepare your complaint answers</h2>
   <p class="small">Your answers fill in a line-by-line answer sheet for the official DTE 1 form and your statement below. They are saved in this browser only; we never see them. Answer only what is true, and leave a question unanswered rather than guess. You can come back and change them.</p>
   <h3>1. You and the property</h3><div class="grid">
   ${pick('owner','Are you named on the deed as an owner?',[['me','Yes, just me'],['joint','Yes, with someone else'],['other','No: a trust, company or estate owns it'],['help','No, I am helping the owner']])}
   <p class="warn wide" data-if="notIndividual">This answer sheet is made for owners filing for themselves. Ohio limits who may file for someone else or for a trust, company or estate, and a complaint from the wrong person can be dismissed. Check the board's instructions, or ask an Ohio attorney, before you use it.</p>
   ${inp('name','Owner name(s), exactly as on the deed','wide autocomplete="name"')}
   ${inp('zip','ZIP code of the property','inputmode="numeric" autocomplete="postal-code"')}
   ${inp('mail','Mailing address for the board\'s notices, if not this home','wide placeholder="Leave blank if notices should come to this home"','The board mails your hearing notice and decision here.')}
   ${inp('phone','Phone','inputmode="tel" autocomplete="tel"')}${inp('email','Email','inputmode="email" autocomplete="email"')}
   ${inp('use','How the property is mainly used (form line 7)','wide value="Single-family home"','For example: single-family home, condominium, two-family home.')}
   ${inp('cur',`The auditor's tax year ${Y} market value${yr.match?`, if the auditor's site shows a figure other than ${data}`:''}`,`wide inputmode="numeric" placeholder="${yr.match?'Leave blank if it shows '+data:'Copy the total market value exactly'}"`,'Use the full market (appraised) value, not the 35% taxable value.')}</div>
   <h3>2. Sales and listings</h3><div class="grid">
   ${pick('sold',`Has the home sold since January 1, ${Y-3}? Include the sale when you bought it.`,YNS,recSale?'yes':'',recSale?`The auditor's records show a sale on ${day(you.sale)} for ${money(you.price)}. Check that it is right.`:'')}
   <div class="grid wide" data-if="isSold">${inp('soldOn','Date of the sale','type="date"'+(recSale?` value="${esc(you.sale)}"`:''))}${inp('soldFor','Sale price','inputmode="numeric"'+(recSale?` value="${money(you.price)}"`:''))}
   ${pick('mine','Was that the sale when you bought it?',YN,'')}
   ${pick('kind','Which describes the sale?',[['open','An ordinary sale between unrelated people'],['family','Between relatives or people connected to each other'],['distress','A foreclosure, sheriff\'s sale, auction, short sale or bank sale'],['other','Something else, or not sure']])}
   ${pick('parcels','Did the sale include any other parcel, such as a separate lot?',YNS)}
   <p class="warn wide" data-if="moreParcels">Then the price may cover more than this parcel. Check the deed and the auditor's records before you rely on it.</p></div>
   ${pick('listed',`Has the home been listed for sale since January 1, ${Y-3}? Include the listing you bought it through.`,YNS)}
   <div class="grid wide" data-if="isListed">${inp('listFor','Asking price','inputmode="numeric"')}${inp('listOn','Date listed','type="date"')}</div></div>
   <h3>3. Improvements, appraisal and earlier complaints</h3><div class="grid">
   ${pick('improved',`Has the home had an addition, remodel or other improvement since January 1, ${Y-3}? Include work done before you bought it, if you know of it.`,YNS)}
   <div class="grid wide" data-if="isImproved">${inp('impWhat','What was done','wide')}${inp('impOn','When it was finished','type="date"')}${inp('impCost','What it cost, if known','inputmode="numeric"')}</div>
   ${pick('appraised','Do you have an appraisal of the home?',[['yes','Yes'],['no','No'],['ordered','Ordered, not back yet']])}
   <div class="grid wide" data-if="isAppraised">${inp('apOn','The date the appraisal gives the value for','type="date"')}${inp('apValue','Value it gives','inputmode="numeric"')}</div>
   ${pick('apPlan','Will you give the board an appraiser\'s report, or have an appraiser speak at the hearing? (form line 13)',[['yes','Yes'],['no','No'],['undecided','Not decided']])}
   ${pick('again','Have you already filed a Board of Revision complaint on this parcel since the county last set values county-wide? (form line 14)',YNS,'','A complaint means a formal filing with the board, not a call or email to the auditor.')}
   <p class="warn wide" data-if="againWarn">Check the repeat-filing rule before you file. Ohio generally allows one complaint on a parcel in each three-year period, unless one of the exceptions listed on line 14 of the form applies. If none fits, a second complaint can be dismissed. If you are not sure, ask the Board of Revision.</p></div>
   <h3>4. The home's condition on ${JAN}</h3><p class="small">Tick parts of the home that had problems on ${JAN}, even if you have fixed them since. Leave out anything that first went wrong later. Some problems don't show in the public record.</p>
   <div class="checks">${CONDS.map(([k,l])=>box('c_'+k,l)).join('')}</div>
   <div class="grid"><label class="wide" data-if="anyCond">What was wrong, in your own words<textarea data-k="condNote" placeholder="e.g. The roof leaked over the back bedroom and a roofer said it needed replacing. The kitchen cabinets and counters were the originals from 1988."></textarea><span class="small">Say what was wrong, when you noticed it, and what shows it was there on ${JAN}.</span></label>
   ${inp('repairs','Total of written repair estimates, if you have them','inputmode="numeric"','Don\'t add up competing quotes for the same work. Repair costs show condition; they are not always a dollar-for-dollar drop in value.')}
   ${inp('repWhat','What the estimates cover','wide')}
   <label class="wide">Anything wrong in the auditor's record of your home? (optional)<textarea data-k="errs" placeholder="e.g. The record says 1,850 finished sq ft; it is 1,620. The basement is not finished."></textarea></label></div>
   <h3>5. The value you ask for</h3>
   <div class="refs"><b>Figures you can review</b><ul>
   <li>Auditor's market value: ${f('curTxt')}</li>
   <li data-if="soldForTxt">The sale: ${f('soldForTxt')}<span data-if="soldOnTxt">, ${f('soldOnTxt')}</span></li>
   <li data-if="apValueTxt">Your appraisal: ${f('apValueTxt')}</li>
   ${sold.length?`<li>${sold.length} recorded ${sold.length===1?'sale':'sales'} in Exhibit 1: ${money(Math.min(...sold.map(h=>h.price)))}${sold.length>1?' to '+money(Math.max(...sold.map(h=>h.price))):''}${r.saleMid?`, median ${money(r.saleMid)} per finished sq ft`:''}. Not adjusted for differences between homes.</li>`:''}</ul>
   <span class="small">You choose the value to enter. We do not calculate or recommend a value for your home, and the board expects you to back up yours with your evidence.</span></div>
   <div class="grid">${inp('ask',`Your opinion of the home's market value on ${JAN}`,'wide inputmode="numeric" placeholder="Your choice"')}</div>
   <p class="small" data-if="diff">Change you are asking for: <b>${f('diff')}</b>.</p>
   <p class="warn" data-if="askHigh">That is not below the auditor's value. A complaint asks the board to change the value, and it can raise it as well as lower it.</p>
   <p class="note" data-if="bigAsk">About school board participation: at a decrease of $50,000 or more, the school board is notified and may file a counter-complaint to take part in your case. Enter your own honest opinion of value either way.</p>
   <label class="wide">What led you to that value? In your own words (optional, but the board may ask)<textarea data-k="askWhy" placeholder="The facts you relied on."></textarea>
   <span class="small" data-if="belowPaid">You entered less than the ${f('soldForTxt')} you paid. The board may ask what changed between your purchase and ${JAN}.</span></label>
   ${sold.length?`<div class="grid">${pick('useSales','Use the recent sales in Exhibit 1 as part of your evidence? Check each one first.',YN,supports&&!salesHigher?'yes':'')}</div>`:''}
   <h3>6. Your reasons (form line 9)</h3>
   <label class="wide">Built from your answers. Edit it freely: it must be true and in your own words. It also goes into your statement.<textarea data-k="why" data-auto="1" rows="8"></textarea></label>
   <p class="note" data-if="whyStale">Your answers changed after you edited this. <button type="button" class="link" id="rebuildWhy">Rebuild it from my answers</button> or keep your wording.</p>
   <h3>7. What you will send with it</h3><p class="small">Tick only what you will actually include. Only these are listed in your statement.</p>
   <div class="checks">${DOCS.map(([k,l])=>box('d_'+k,l)).join('')}${box('inspect','Say in my statement that I can arrange an inspection')}</div>
   <p class="small" data-if="missing"><b>${f('missing')}</b> Unanswered lines print blank.</p>
   <button type="button" id="dte1">Download my filled-in DTE 1 form</button> <button type="button" id="print" class="ghost">Print or save this packet</button>
   <p class="small" id="dte1Msg" role="status" style="margin:8px 0 0">The state's own form, with your answers typed in. Line 14's reasons, the date, your signature and any notary part are left for you.</p>
   <p class="small" style="margin:10px 0 0">Then check every line against the official form, sign it yourself and file it. We do not file, appear or speak for you.</p>
   <details class="small" style="margin-top:18px"><summary>After you file</summary><div class="grid">${inp('meeting','Date you filed','type="date"')}</div></details>
   <p style="margin-top:18px"><button type="button" id="clearAnswers" class="ghost">Clear my answers</button></p>`;
  $('print').onclick=()=>window.print();
  $('letterC').hidden=true;
  let lastAuto='',lastV=null;
  const derive=v=>{
    lastV=v;
    ['sold','listed','improved','appraised'].forEach(k=>v['is'+k[0].toUpperCase()+k.slice(1)]=v[k]==='yes'?'1':'');
    v.notIndividual=v.owner==='other'||v.owner==='help'?'1':'';v.moreParcels=v.parcels&&v.parcels!=='no'?'1':'';v.againWarn=v.again&&v.again!=='no'?'1':'';
    const curN=num(v.cur)||(yr.match?you.emv:0),askN=num(v.ask);
    v.curTxt=curN?money(curN):'';v.askTxt=askN?money(askN):'';
    if(curN&&askN){if(askN<curN){v.diff='−'+money(curN-askN)+' (decrease)';v.diffForm='-'+money(curN-askN).replace('$','');if(curN-askN>=50000)v.bigAsk='1'}else v.askHigh='1'}
    v.contact=[v.phone,v.email].filter(Boolean).join(' · ');v.addrFull=plain+', OH'+(v.zip?' '+v.zip:'');v.mailTxt=v.mail||v.addrFull;
    v.soldOnTxt=v.isSold&&v.soldOn?day(v.soldOn):'';v.soldForTxt=v.isSold&&num(v.soldFor)?money(num(v.soldFor)):'';
    v.belowPaid=v.soldForTxt&&v.mine==='yes'&&askN&&askN<num(v.soldFor)?'1':'';
    v.apValueTxt=v.isAppraised&&num(v.apValue)?money(num(v.apValue)):'';v.apOnTxt=v.isAppraised&&v.apOn?day(v.apOn):'';
    v.filedTxt=v.meeting?day(v.meeting):'';
    const conds=CONDS.filter(([k])=>v['c_'+k]).map(c=>c[2]),list=a=>a.length<3?a.join(' and '):a.slice(0,-1).join(', ')+' and '+a[a.length-1];
    v.anyCond=conds.length?'1':'';
    /* Line 9: the owner's own facts, short, in the order boards weigh them. */
    const why=[];
    if(v.soldOnTxt&&v.soldForTxt)why.push(v.mine==='yes'?`I bought the property ${v.kind==='open'?'from an unrelated seller ':''}for ${v.soldForTxt} on ${v.soldOnTxt}.`:`The property sold for ${v.soldForTxt} on ${v.soldOnTxt}.`);
    if(v.apValueTxt)why.push(`An appraisal gives its value${v.apOnTxt?` as of ${v.apOnTxt}`:''} as ${v.apValueTxt}.`);
    if(conds.length)why.push(v.condNote?`On ${JAN}: ${v.condNote}`:`On ${JAN}, ${list(conds)} had problems.`);
    if(num(v.repairs))why.push(`I have written repair estimates totaling ${money(num(v.repairs))}${v.repWhat?` for ${v.repWhat}`:''}.`);
    if(v.useSales==='yes'&&sold.length)why.push(`I also rely on the recent sales listed in Exhibit 1.`);
    if(v.errs)why.push(`The auditor's record of the home is wrong: ${v.errs}`);
    if(v.askWhy)why.push(v.askWhy);
    const auto=why.join(' '),w=document.querySelector('[data-k="why"]');
    if(w){if(!w.dataset.touched){w.value=auto;w.dataset.base=auto}else if(w.dataset.base!==undefined&&w.dataset.base!==auto)v.whyStale='1';v.why=w.value;lastAuto=auto}
    /* Lines 10 to 14 of the form. A skipped question stays blank; "not sure" is flagged, never turned into No. */
    const todo='Needs your answer before you file.';
    v.l10=v.sold==='yes'?`Yes. ${[v.soldOnTxt,v.soldForTxt].filter(Boolean).join(' · ')}`:v.sold==='no'?'No':v.sold==='unsure'?todo+' Check the auditor\'s sales history for this parcel.':'';
    v.l10docs=v.sold==='yes'?'1':'';
    v.l11=v.listed==='yes'?`Yes${num(v.listFor)?'. Asking price '+money(num(v.listFor)):''}${v.listOn?', listed '+day(v.listOn):''}`:v.listed==='no'?'No':v.listed==='unsure'?todo:'';
    v.l12=v.improved==='yes'?`Yes: ${v.impWhat||'(what was done)'}${v.impOn?', finished '+day(v.impOn):''}${num(v.impCost)?', cost '+money(num(v.impCost)):''}`:v.improved==='no'?'No':v.improved==='unsure'?todo:'';
    v.l13=v.apPlan==='yes'?'Yes':v.apPlan==='no'?'No':v.apPlan==='undecided'?todo:'';
    v.l14=v.again==='no'?'No':v.again?`${todo} Read line 14 of the form: a second complaint is allowed only for the reasons it lists.`:'';
    v.useTxt=v.use;
    v.docs=DOCS.filter(([k])=>v['d_'+k]||k==='exhibit'&&v.useSales==='yes').map(([,l])=>l).join(' · ');
    const need=[['owner','who owns it'],['name','owner name'],['sold','sales'],['listed','listings'],['improved','improvements'],['apPlan','appraiser (line 13)'],['again','earlier complaints (line 14)'],['ask','the value you ask for']].filter(([k])=>!v[k]);
    if(!curN)need.push(['cur','the auditor\'s value']);
    v.missing=need.length?`${need.length} ${need.length===1?'answer':'answers'} still needed: ${need.map(x=>x[1]).join(', ')}.`:'';
  };
  $('rebuildWhy').onclick=()=>{const w=document.querySelector('[data-k="why"]');w.dataset.touched='';w.value=lastAuto;w.dataset.base=lastAuto;$('fill').dispatchEvent(new Event('input'))};
  /* The official form, filled in. The state's fill-in DTE 1 (Rev. 12/22, site/forms/oh-dte1.pdf) is filled in this browser
     with pdf-lib (site/vendor, MIT licence) from the same answers. Fields stay editable; nothing is signed, dated or
     notarized for the owner, and line 14's reasons are left for the owner to tick. */
  const fillDTE1=async()=>{
    const btn=$('dte1'),say=t=>{$('dte1Msg').textContent=t};btn.disabled=true;say('Filling in your form…');
    try{
      if(!window.PDFLib)await new Promise((ok,no)=>{const s=document.createElement('script');s.src='vendor/pdf-lib.min.js';s.onload=ok;s.onerror=no;document.head.append(s)});
      const {PDFDocument,PDFName}=window.PDFLib,v=lastV||{};
      const pdf=await PDFDocument.load(await (await fetch('forms/oh-dte1.pdf')).arrayBuffer()),form=pdf.getForm();
      const T=(n,x,size,multi)=>{try{const t=form.getTextField(n);if(multi)t.enableMultiline();if(size)t.setFontSize(size);t.setText(String(x||''))}catch(e){}};
      const R=(n,o)=>{try{if(o)form.getRadioGroup(n).select(o)}catch(e){}};
      T('Tax year',String(Y));T('County',county.replace(/ County$/,''));
      try{form.getCheckBox('Complaint').acroField.setValue(PDFName.of('Original'))}catch(e){}
      T('NameRow1',v.name);T('Street address City State ZIP codeRow1',v.mailTxt,8);
      T('4 Telephone number and email address of contact person',v.contact);
      T('6 Parcel numbers from tax billRow1',you.pin);T('Address of propertyRow1',v.addrFull,8);T('7. Principal use of property',v.useTxt);
      T('ParcelRow1',you.pin,8);T('ColumnARow1',v.askTxt.replace('$',''));T('Column B Current Value Full Market ValueRow1',v.curTxt.replace('$',''));T('ColumnCRow1',v.diffForm);
      const why=v.why||'';T('9 The requested change in value is justified for the following reasons',why.length>620?'My reasons are set out in the attached owner\'s statement.':why,why.length>380?7:8,true);
      R('10 Was property sold within the last three years',{yes:'Yes',no:'No',unsure:'undefined'}[v.sold]);
      if(v.sold==='yes'){T('Unknown  If yes show date of sale',v.soldOnTxt,8);T('and sale price',v.soldForTxt?v.soldForTxt.replace('$',''):'',8)}
      if(v.improved==='yes'){T('12 If any improvements were completed in the last three years show date',v.impOn?day(v.impOn):'',8);T('and total cost',num(v.impCost)?money(num(v.impCost)).replace('$',''):'',8)}
      R('13 Do you intend to present the testimony or report of a professional appraiser',{yes:'Yes_2',no:'No_2',undecided:'Unknown'}[v.apPlan]);
      T('Complainant or agent printed',v.name,8);
      const url=URL.createObjectURL(new Blob([await pdf.save()],{type:'application/pdf'})),a=document.createElement('a');
      a.href=url;a.download=`DTE1-${String(you.pin).replace(/[^\w-]+/g,'')}-filled.pdf`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
      say('Done: check your downloads. Open it, check every line, then sign it'+(notarySays==='yes'?' in front of a notary.':'.'));
    }catch(e){say('We could not fill in the form on this device. Use the answer sheet in Part 2 with the blank form instead, or email hello@fairassessmentcheck.com.')}
    btn.disabled=false;
  };
  $('dte1').onclick=fillDTE1;

  $('cover').innerHTML=`${BRAND}<p class="kick">Review packet · Ohio · tax year ${Y} value</p><h1>${addr}</h1>
   <p class="small">${esc(county)}, Ohio · Parcel ${esc(you.pin)} · ${you.sqft.toLocaleString()} finished sq ft · built ${you.year}</p>
   <div class="nums"><div><b>${data}</b><span>Auditor's value in our data · ${yr.tag}</span></div><div><b>${money(r.yp)}</b><span>${bas(r)?'Building value per sq ft (land left out)':'That value per sq ft'}</span></div>
   ${o.ownOnly?(own?`<div><b>${money(you.price)}</b><span>Sale of this home on record, ${day(you.sale)}</span></div>`:''):r.saleMid?`<div><b>${money(r.saleMid)}</b><span>Median sale price per sq ft, ${sold.length} similar homes sold in 2 years</span></div>`:`<div><b>${sold.length}</b><span>Similar ${sold.length===1?'home':'homes'} with a sale in the last 2 years</span></div>`}
   <div><b>${below} of ${n}</b><span>Similar homes the auditor values lower per sq ft</span></div></div>
   <p><b>What counts in Ohio.</b> The Board of Revision decides what your home would have sold for on January 1, ${Y}. It gives the most weight to a recent arm's-length sale of your own home and to a professional appraisal as of that date. ${o.ownOnly?`The ${esc(o.county)} board says that comparable sales without a formal appraisal generally do not show a property's value, and that it cannot accept arguments based on the values of other properties. So this packet rests on your own purchase of the home and leaves a list of other sales out. The comparison of auditor's values is background for you, not evidence for the board.`:`Recent sales of similar homes can support your case. Boards generally do not accept the auditor's values of other homes as evidence, so this packet leads with sales and treats the comparison of auditor's values as background.`}</p>
   ${you.price>you.emv&&you.sale>='2024-01-01'?`<p><b>Be ready for your own purchase.</b> The records show this property sold on ${day(you.sale)} for ${money(you.price)}, above the auditor's value. The board will see it. If you bought it, be ready to explain what changed since, such as condition or a falling market, with proof.</p>`:''}
   ${own?`<p><b>Your own purchase may be your best evidence.</b> ${ownLine} If that was your purchase in an open-market sale, the board gives it the most weight. You will need the closing statement, purchase contract and deed. A sale between relatives, a foreclosure or an auction usually does not count.</p>`:''}
   ${salesHigher?`<p><b>Caution: the nearby sales point higher.</b> ${salesAt?`At their median rate this home's size comes to ${money(salesAt)}, above the auditor's ${data}.`:`Each recent nearby sale sold for more per sq ft than the auditor's value of this home.`} Base your complaint on your own purchase. The board looks at sales too, and it can raise a value as well as lower it, so think about why those homes sold for more (size, updates, lot, a later date) before you file.</p>`:''}
   ${!own&&salesAt>=you.emv?`<p><b>Caution: the recent sales in our data do not point to a lower value.</b> At their median rate this home's size comes to ${money(salesAt)}, which is not below the auditor's ${data}. The board can raise a value as well as lower it. Unless you have stronger evidence of your own, such as a recent purchase, an appraisal or serious condition problems, think carefully before you file.</p>`:sold.length<3&&!o.ownOnly?`<p><b>Few recent sales were found near this home.</b> Without your own recent purchase, an appraisal or clear evidence of your home's condition, a complaint is hard to prove. Read Part 1 before you decide to file.</p>`:''}
   ${yr.match?`<p><b>Check the value against your records.</b> The value above is the auditor's ${yr.say}, from public data updated ${esc(built)}. If the auditor's website or your tax bill shows a different ${Y} value, use that number.</p>`
   :`<p><b>Copy your tax year ${Y} value from the auditor's site.</b> The value in our data is ${yr.vy?`the ${yr.say}`:`from public data updated ${esc(built)}, and the county did not say which year it is for`}. Your complaint is about the tax year ${Y} value, so the worksheet and statement leave a space for that figure.</p>`}
   <p><b>In this packet:</b> your steps and dates · ${sold.length?'Exhibit 1, recent sales of similar homes near you · ':''}background: the auditor's values for similar homes · a line-by-line answer sheet for the official complaint form (DTE 1), filled in from your answers · your written statement for the board · a letter to correct your home's record, if you say it is wrong · checklists.</p>
   ${CONTACT}<p class="foot">${OH_DISCLAIMER}</p>`;

  $('steps').innerHTML=`<p class="kick">Part 1</p><h2>Your steps and dates</h2>
   <p>In Ohio you ask the county Board of Revision to change your home's value by filing a complaint on form DTE 1. There is no filing fee. The owner of the home, or the owner's spouse, can file and speak at the hearing without a lawyer. If the home is owned by a company or a trust, talk to an Ohio attorney before filing, because a complaint filed by the wrong person can be dismissed.</p>
   <ol>
   <li><b>Check your home's record first.</b> Look your home up on the <a href="${o.auditor}">${esc(o.county)} Auditor's site</a>. If the size, bedrooms, baths or condition are wrong, send the letter to the auditor in this packet. A wrong record is the easiest thing to fix.${o.carry?' '+o.carry:''}</li>
   <li><b>Decide whether your evidence is strong enough.</b> You have to prove the value; the board does not have to disprove it. The strongest evidence is your own purchase of the home in an open-market sale within about two years of January 1, ${Y}, or an appraisal by an Ohio-licensed appraiser that gives the value as of January 1, ${Y}. Recent sales of similar homes${sold.length?' (Exhibit 1)':''}, dated photos and contractor repair estimates can support your case. A complaint that only says the value or the taxes went up too much, or that neighbors are valued lower, usually fails.</li>
   <li><b>File form DTE 1 by ${o.deadline}.</b> This is the deadline for complaints about tax year ${Y} values. ${o.how} If you mail it, a U.S. Postal Service postmark on or before the deadline counts; a private postage-meter date does not. Part 2 of this packet is an answer sheet for every line, filled in from your answers to the questions above. <a href="${o.filing}">The board's filing instructions</a>.</li>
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

  const signHow=`<b>Filing on paper?</b> ${notarySays==='no'?`${esc(county)} does not require the form to be notarized; sign and date it yourself.`:notarySays==='yes'?`${esc(county)}'s board wants the printed form notarized: wait to sign until you are with the notary.`:`The state's form has a notary section. Follow the board's instructions, and if it must be notarized, wait to sign until you are with the notary.`}${online?' <b>Filing online?</b> Follow the e-file system\'s signature steps.':''} You declare that every answer is true, so read each line before you sign.`;
  $('letterA').innerHTML=`<p class="kick">Part 2</p><h2>Your DTE 1 answer sheet</h2>
   <p><b>This page is not the form and cannot be filed in its place.</b> Get the official form, "Complaint Against the Valuation of Real Property" (DTE 1), from <a href="${o.filing}">the board's filing page</a>${online?', or open the board\'s e-file form,':''} and copy these answers onto it, line by line. Line numbers follow the state's printed form (Rev. 12/22); an online version may order them differently. A blank line below is a question you have not answered yet.</p>
   <table class="kv"><tbody>
   <tr><th>Tax year</th><td>${Y}</td></tr>
   <tr><th>County</th><td>${esc(county)}</td></tr>
   <tr><th>Top: original or counter complaint</th><td>Tick "Original complaint".</td></tr>
   <tr><th>Line 1: owner of property</th><td>${f('name','Owner name(s) as on the deed')}<br>${f('mailTxt','Mailing address with ZIP code')}<br><span class="small">Notices go only to those named here, so give the address where you get mail.</span></td></tr>
   <tr><th>Lines 2, 3 and 5</th><td>Leave blank: you are the owner, filing without an agent.</td></tr>
   <tr><th>Line 4: phone and email</th><td>${f('contact','Phone and email')}<br><span class="small">The auditor may send notices by email as well as regular mail.</span></td></tr>
   <tr><th>Line 6: parcel and address</th><td>Parcel ${esc(you.pin)} · ${f('addrFull')}</td></tr>
   <tr><th>Line 7: principal use</th><td>${f('useTxt','How the property is mainly used')}</td></tr>
   <tr><th>Line 8: values</th><td><b>A</b>, your opinion of full market value: ${f('askTxt','Value you choose')}<br><b>B</b>, current full market value: ${f('curTxt',`Tax year ${Y} value from the auditor's site`)}<br><b>C</b>, change: ${f('diff','A minus B')}<br><span class="small">One row: parcel ${esc(you.pin)}, then A, B and C. Use full market value, not the 35% taxable value: the form says B equals the taxable value on your tax bill divided by 0.35.</span></td></tr>
   <tr><th>Line 9: reasons</th><td>${f('why','Your reasons, in your own words')}</td></tr>
   <tr><th>Line 10: sold in the last 3 years?</th><td>${f('l10','Yes or no')}<span data-if="l10docs"><br><span class="small">Tick Yes, No or Unknown, and give the date and price. The form asks you to attach the purchase agreement, closing statement or other evidence of the sale, and an explanation if the buyer and seller were related or shared business interests.</span></span></td></tr>
   <tr><th>Line 11: listed but not sold?</th><td>${f('l11','Yes or no')}<br><span class="small">Nothing to fill in on the form. If the home was listed in the last three years but not sold, attach the listing agreement or other evidence of the listing.</span></td></tr>
   <tr><th>Line 12: improvements in the last 3 years?</th><td>${f('l12','Yes or no')}</td></tr>
   <tr><th>Line 13: appraiser's report or testimony?</th><td>${f('l13','Yes or no')}</td></tr>
   <tr><th>Line 14: earlier complaint this period?</th><td>${f('l14','Yes or no')}<br><span class="small">Only if you filed before since the last county-wide update: tick the reasons that apply (an arm's-length sale, a substantial improvement, a casualty loss, or a 15% occupancy change) and explain on an attached sheet. Otherwise leave it blank.</span></td></tr>
   <tr><th>Line 15</th><td>Not for an owner filing about their own home. Leave blank.</td></tr>
   <tr><th>Signature</th><td>${signHow}</td></tr>
   </tbody></table>
   <p class="small" data-if="docs">You said you will send: ${f('docs')}. Keep a copy of everything you file.</p>`;

  $('letterB').innerHTML=`<p class="kick noprint">Your owner statement, ready to review and sign</p><p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>${esc(county)} Board of Revision</p>
   <p><b>Re: Owner's statement · tax year ${Y} complaint</b><br>Property: ${f('addrFull')}<br>Parcel ID: ${esc(you.pin)}</p>
   <p>Dear Board Members,</p>
   <p>I own the property above. This statement goes with my complaint (form DTE 1)<span data-if="filedTxt">, filed on ${f('filedTxt')}</span>. The auditor's market value for tax year ${Y} is ${f('curTxt',`Tax year ${Y} value`)}. My opinion of its market value on January 1, ${Y} is ${f('askTxt','Value you choose')}.</p>
   <p>${f('why','Your reasons, in your own words')}</p>
   <div data-if="docs"><p>Documents sent with this statement: ${f('docs')}.</p></div>
   <p data-if="inspect">I can arrange an inspection of the property if the board would like one.</p>
   <p class="sig">Sincerely,</p><p>Signature: <span class="blank" style="min-width:16em">&nbsp;</span></p><p>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>
   <div style="break-before:page" data-if="errs"></div><hr class="noprint">
   <div data-if="errs"><p class="small help">Send this letter too: you said the auditor's record of your home is wrong. It does not replace your complaint or extend its deadline.</p><p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>${esc(county)} Auditor</p>
   <p><b>Re: Request to correct a property record</b><br>Property: ${f('addrFull')}<br>Parcel ID: ${esc(you.pin)}</p>
   <p>Dear Auditor,</p>
   <p>Your record for my home lists ${you.sqft.toLocaleString()} finished square feet, built ${you.year}. These facts in the record are wrong, and this is what they should say:</p>
   <p>${f('errs','What is wrong, and what is right')}</p>
   <p>Please correct the record and let me know whether it changes the value.</p>
   <p class="sig">Sincerely,</p><p>Signature: <span class="blank" style="min-width:16em">&nbsp;</span></p><p>${f('name','Your name')}<br>${f('contact','Phone or email')}</p></div>`;

  $('lists').innerHTML=`<p class="kick">Part 3</p><h2>Checklists</h2>
   <h3>Check your property record first</h3>
   <ul class="box"><li>Finished square feet above ground match your home</li><li>Bedrooms, bathrooms, garage and basement finish are right</li><li>Year built and condition look fair</li><li>Owner-occupancy credit is shown if you live there</li></ul>
   <h3>Gather</h3>
   <ul class="box"><li>Your filed DTE 1 complaint and the board's notices</li><li>If you bought the home recently: closing statement, purchase contract and deed</li><li>Any appraisal, as the full report, ideally giving the value as of January 1, ${Y}</li>${sold.length?'<li>Exhibit 1, with the sales you checked and kept</li>':''}<li>Dated photos of problems a drive-by misses, and written contractor estimates for the repairs</li><li>Your signed statement, with copies of everything for the board</li></ul>
   <h3>What to say in three minutes</h3>
   <ol><li>“I own ${esc(title(you.addr))}. The auditor's ${Y} value is ${emv}. I believe its market value on January 1, ${Y} was ${f('askTxt','Value you choose')}.”</li><li>Your strongest evidence first: your purchase, your appraisal${sold.length&&!salesHigher?', or the recent sales in Exhibit 1 and why those homes are like yours':''}.</li><li>One or two facts about your home's condition, with photos or estimates.</li><li>Answer questions plainly. If you do not know, say so.</li><li>Write down anything the board or the auditor's staff says about value.</li></ol>
   <h3>When to get more help</h3><p>An Ohio attorney can advise or represent you, and a licensed appraiser can give an opinion of your home's value. An appraisal is often the strongest evidence at the board. Consider one if the difference is large, the home is unusual, the home is owned by a company or trust, or the school district joins your case.</p>
   <p class="foot">${OH_DISCLAIMER}</p>`;
  bind(derive);
}
/* Massachusetts: one abatement application (State Tax Form 128) to the city or town's board of assessors, due on the
   due date of the first actual tax bill of the fiscal year (February 1 where bills come quarterly). Checked December
   2026 against the Division of Local Services' abatement guide (chapter 6 of its assessors' course handbook) and
   State Tax Form 128 (Rev. 11/2016). Recheck each filing season.
   The question is fair cash value on January 1 before the fiscal year. Sales are the main evidence; assessments of
   comparable homes may be offered too (G.L. c. 58A, s. 12B), and count for more when differences are explained.
   The packet fills in the public form only with the owner's own answers and the public record; the owner chooses the
   value and reasons, can rewrite every line, signs it and files it. We never file it. */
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
  /* The applicant's answers. They fill in State Tax Form 128 itself (site/forms/ma-128.pdf, Rev. 11/2016, filled in this
     browser with pdf-lib), a line-by-line answer sheet and the applicant's statement, and stay on this device. Same line
     as Ohio: only the owner's own answers and the public record; the owner picks the value and the reasons, can rewrite
     every sentence, signs and files. A skipped question stays blank. */
  const JAN=`January 1, ${AY}`,since=`${AY-2}-01-01`,recSale=you.price>0&&!!you.sale&&you.sale>=since;
  const num=x=>{const n=Math.round(+String(x||'').replace(/[^\d.]/g,''));return n>0?n:0};
  const street=title(you.addr),m0=/^(\d+[A-Z]?(?:-\d+)?)\s+(.*)$/i.exec(street)||[null,'',street];
  const CONDS=[['roof','Roof','the roof'],['found','Foundation or structure','the foundation or structure'],['water','Basement, water or leaks','water getting into the home'],
    ['systems','Heating, wiring or plumbing','the heating, wiring or plumbing'],['kitchen','Kitchen','the kitchen'],['baths','Bathrooms','the bathrooms'],
    ['outside','Surroundings, such as a busy road or power lines','the home\'s surroundings']];
  const DOCS=[['closing','Closing statement'],['deed','Deed'],['exhibit1','Exhibit 1, the recent sales'],['exhibit2',`Exhibit ${sold.length?2:1}, assessments of similar homes`],
    ['card','My property record card, marked up'],['appraisal','Appraisal report'],['photos','Dated photos'],['estimates','Written repair estimates']].filter(([k])=>(k!=='exhibit1'||sold.length));
  const inp=(k,label,more='',hint='')=>`<label${/wide/.test(more)?' class="wide"':''}>${label}<input data-k="${k}" ${more.replace('wide','')}>${hint?`<span class="small">${hint}</span>`:''}</label>`;
  const pick=(k,label,opts,def,hint)=>`<fieldset class="yn wide"><legend>${label}</legend>${opts.map(([v,t])=>`<label><input type="radio" name="${k}" data-k="${k}" value="${v}"${def===v?' checked':''}>${t}</label>`).join('')}${hint?`<span class="small" style="width:100%">${hint}</span>`:''}</fieldset>`;
  const YN=[['yes','Yes'],['no','No']],YNS=[['yes','Yes'],['no','No'],['unsure','Not sure']];
  const box=(k,l,on)=>`<label><input type="checkbox" data-k="${k}" value="1"${on?' checked':''}>${esc(l)}</label>`;
  $('fill').innerHTML=`<h2>Prepare your abatement application</h2>
   <p class="small">Your answers fill in the official State Tax Form 128, a line-by-line answer sheet and your statement below. They are saved in this browser only; we never see them. Answer only what is true, and leave a question unanswered rather than guess.</p>
   <h3>1. You and the property</h3><div class="grid">
   ${pick('owner','Who are you?',[['me',`The owner on ${JAN}`],['later',`I bought it after ${JAN}`],['other','Someone else: an executor, trustee, tenant or other']])}
   <p class="warn wide" data-if="notOwner">Form 128 lets some others apply too, such as an executor or a tenant who pays more than half the tax, but this answer sheet is made for owners. Check the form's "Who may file" section, or ask the assessors, before you use it.</p>
   ${inp('name','Name(s) of the assessed owner, as on your tax bill','wide autocomplete="name"')}
   ${inp('mailNo','Mailing address: number',`value="${esc(m0[1])}"`)}${inp('mailStreet','Street',`value="${esc(m0[2])}"`)}${inp('mailCity','City or town',`value="${esc(town)}"`)}${inp('mailZip','ZIP code','inputmode="numeric" autocomplete="postal-code"')}
   ${inp('phone','Phone','inputmode="tel" autocomplete="tel"')}${inp('email','Email (for your statement)','inputmode="email" autocomplete="email"')}</div>
   <h3>2. From your fiscal ${FY} tax bill</h3><div class="grid">
   ${inp('taxBill','Tax bill number')}${inp('cur',`Assessed value${match?`, if your bill shows a figure other than ${data}`:''}`,`inputmode="numeric" placeholder="${match?'Leave blank if it shows '+data:'Copy it from your bill'}"`)}
   ${inp('parcel','Parcel ID (map-block-lot), as on your bill',`value="${esc(you.pin)}"`)}${inp('cls','Class, as on your bill','placeholder="e.g. 101"')}${inp('land','Land area, as on your bill','placeholder="e.g. 0.25 acres"')}
   ${inp('use','Description of the property','value="Single-family home"')}
   ${inp('paid','Tax payments made so far, with dates (optional)','wide placeholder="e.g. $1,850 on Aug 1, 2026; $1,850 on Nov 1, 2026"','You do not need to have paid to apply, but pay each bill on time to keep your appeal rights.')}</div>
   <h3>3. Sales</h3><div class="grid">
   ${pick('sold',`Has the home sold since January 1, ${AY-2}? Include the sale when you bought it.`,YNS,recSale?'yes':'',recSale?`The state's records show a sale on ${day(you.sale)} for ${money(you.price)}. Check that it is right.`:'')}
   <div class="grid wide" data-if="isSold">${inp('soldOn','Date of the sale','type="date"'+(recSale?` value="${esc(you.sale)}"`:''))}${inp('soldFor','Sale price','inputmode="numeric"'+(recSale?` value="${money(you.price)}"`:''))}
   ${pick('mine','Was that the sale when you bought it?',YN,'')}
   ${pick('kind','Which describes the sale?',[['open','An ordinary sale between unrelated people'],['family','Between relatives or people connected to each other'],['distress','A foreclosure, auction, short sale or bank sale'],['other','Something else, or not sure']])}</div>
   ${pick('appraised','Do you have an appraisal of the home?',[['yes','Yes'],['no','No'],['ordered','Ordered, not back yet']])}
   <div class="grid wide" data-if="isAppraised">${inp('apOn','The date the appraisal gives the value for','type="date"')}${inp('apValue','Value it gives','inputmode="numeric"')}</div></div>
   <h3>4. The home's condition on ${JAN}</h3><p class="small">The assessed value is meant to be what the home would have sold for on ${JAN}. Tick parts of the home that had problems on that date, even if you have fixed them since. Leave out anything that first went wrong later.</p>
   <div class="checks">${CONDS.map(([k,l])=>box('c_'+k,l)).join('')}</div>
   <div class="grid"><label class="wide" data-if="anyCond">What was wrong, in your own words<textarea data-k="condNote" placeholder="e.g. The roof leaked over the back bedroom and a roofer said it needed replacing."></textarea></label>
   ${inp('repairs','Total of written repair estimates, if you have them','inputmode="numeric"','Don\'t add up competing quotes for the same work.')}${inp('repWhat','What the estimates cover','wide')}
   <label class="wide">Anything wrong on your property record card? (optional)<textarea data-k="errs" placeholder="e.g. The card says 1,850 sq ft of living area; it is 1,620. It lists 2 full baths; there is 1."></textarea></label></div>
   <h3>5. Reasons and the value you ask for</h3>
   <div class="checks">${box('r_over','Overvaluation: the assessed value is more than the home would have sold for',true)}${r.gap>0?box('r_disp','Disproportionate assessment: the home is assessed higher than similar homes'):''}</div>
   <div class="refs"><b>Figures you can review</b><ul>
   <li>Assessed value: ${f('curTxt')}</li>
   <li data-if="soldForTxt">The sale: ${f('soldForTxt')}<span data-if="soldOnTxt">, ${f('soldOnTxt')}</span></li>
   <li data-if="apValueTxt">Your appraisal: ${f('apValueTxt')}</li>
   ${sold.length?`<li>${sold.length} recorded ${sold.length===1?'sale':'sales'} in Exhibit 1: ${money(Math.min(...sold.map(h=>h.price)))}${sold.length>1?' to '+money(Math.max(...sold.map(h=>h.price))):''}. Not adjusted for differences between homes.</li>`:''}
   ${r.gap>0?`<li>Per square foot, your home is assessed higher than ${below} of ${n} similar homes (Exhibit ${sold.length?2:1}).</li>`:''}</ul>
   <span class="small">You choose the value to enter. We do not calculate or recommend a value for your home, and the assessors expect you to back up yours with your evidence.</span></div>
   <div class="grid">${inp('ask',`Your opinion of the home's value on ${JAN}`,'wide inputmode="numeric" placeholder="Your choice"')}</div>
   <p class="warn" data-if="askHigh">That is not below the assessed value.</p>
   <label class="wide">What led you to that value? In your own words (optional, but the assessors may ask)<textarea data-k="askWhy" placeholder="The facts you relied on."></textarea>
   <span class="small" data-if="belowPaid">You entered less than the ${f('soldForTxt')} you paid. The assessors may ask what changed between your purchase and ${JAN}.</span></label>
   <div class="grid">${sold.length?pick('useSales','Use the recent sales in Exhibit 1? Check each one first.',YN,supports&&!salesHigher?'yes':''):''}${r.gap>0?pick('useAssess',`Use the assessments of similar homes (Exhibit ${sold.length?2:1})?`,YN,''):''}</div>
   <h3>6. Your explanation (section C)</h3>
   <label class="wide">Built from your answers. Edit it freely: it must be true and in your own words. It also goes into your statement.<textarea data-k="why" data-auto="1" rows="8"></textarea></label>
   <p class="note" data-if="whyStale">Your answers changed after you edited this. <button type="button" class="link" id="rebuildWhy">Rebuild it from my answers</button> or keep your wording.</p>
   <h3>7. What you will send with it</h3><p class="small">Tick only what you will actually include. Only these are listed in your statement.</p>
   <div class="checks">${DOCS.map(([k,l])=>box('d_'+k,l)).join('')}${box('inspect','Say in my statement that I can arrange an inspection')}</div>
   <p class="small" data-if="missing"><b>${f('missing')}</b> Unanswered lines print blank.</p>
   <button type="button" id="f128">Download my filled-in Form 128</button> <button type="button" id="print" class="ghost">Print or save this packet</button>
   <p class="small" id="f128Msg" role="status" style="margin:8px 0 0">The state's own form, with your answers typed in. The date and your signature are left for you.</p>
   <p class="small" style="margin:10px 0 0">Then check every line, sign it yourself and file it with the ${esc(town)} assessors by the due date. We do not file, appear or speak for you.</p>
   <p style="margin-top:18px"><button type="button" id="clearAnswers" class="ghost">Clear my answers</button></p>`;
  $('print').onclick=()=>window.print();
  $('letterC').hidden=true;
  let lastAuto='',lastV=null;
  const derive=v=>{
    lastV=v;
    ['sold','appraised'].forEach(k=>v['is'+k[0].toUpperCase()+k.slice(1)]=v[k]==='yes'?'1':'');
    v.notOwner=v.owner==='other'?'1':'';
    const curN=num(v.cur)||(match?you.emv:0),askN=num(v.ask);
    v.curTxt=curN?money(curN):'';v.askTxt=askN?money(askN):'';if(curN&&askN&&askN>=curN)v.askHigh='1';
    v.mailTxt=[[v.mailNo,v.mailStreet].filter(Boolean).join(' '),v.mailCity,v.mailZip?'MA '+v.mailZip:''].filter(Boolean).join(', ');
    v.contact=[v.phone,v.email].filter(Boolean).join(' · ');
    v.soldOnTxt=v.isSold&&v.soldOn?day(v.soldOn):'';v.soldForTxt=v.isSold&&num(v.soldFor)?money(num(v.soldFor)):'';
    v.belowPaid=v.soldForTxt&&v.mine==='yes'&&askN&&askN<num(v.soldFor)?'1':'';
    v.apValueTxt=v.isAppraised&&num(v.apValue)?money(num(v.apValue)):'';v.apOnTxt=v.isAppraised&&v.apOn?day(v.apOn):'';
    const conds=CONDS.filter(([k])=>v['c_'+k]).map(c=>c[2]),list=a=>a.length<3?a.join(' and '):a.slice(0,-1).join(', ')+' and '+a[a.length-1];
    v.anyCond=conds.length?'1':'';
    v.reasons=[v.r_over?'Overvaluation':'',v.r_disp?'Disproportionate assessment':''].filter(Boolean).join(' · ');
    const why=[];
    if(v.soldOnTxt&&v.soldForTxt)why.push(v.mine==='yes'?`I bought the property ${v.kind==='open'?'from an unrelated seller ':''}for ${v.soldForTxt} on ${v.soldOnTxt}.`:`The property sold for ${v.soldForTxt} on ${v.soldOnTxt}.`);
    if(v.apValueTxt)why.push(`An appraisal gives its value${v.apOnTxt?` as of ${v.apOnTxt}`:''} as ${v.apValueTxt}.`);
    if(conds.length)why.push(v.condNote?`On ${JAN}: ${v.condNote}`:`On ${JAN}, ${list(conds)} had problems.`);
    if(num(v.repairs))why.push(`I have written repair estimates totaling ${money(num(v.repairs))}${v.repWhat?` for ${v.repWhat}`:''}.`);
    if(v.useSales==='yes'&&sold.length)why.push('I also rely on the recent sales listed in Exhibit 1.');
    if(v.useAssess==='yes'&&r.gap>0)why.push(`Per square foot, my home is assessed higher than ${below} of the ${n} similar homes in Exhibit ${sold.length?2:1}.`);
    if(v.errs)why.push(`My property record card is wrong: ${v.errs}`);
    if(v.askWhy)why.push(v.askWhy);
    const auto=why.join(' '),w=document.querySelector('[data-k="why"]');
    if(w){if(!w.dataset.touched){w.value=auto;w.dataset.base=auto}else if(w.dataset.base!==undefined&&w.dataset.base!==auto)v.whyStale='1';v.why=w.value;lastAuto=auto}
    v.laterTxt=v.owner==='later'?`Tick "Subsequent owner" and give the month and year you took title${v.soldOnTxt&&v.mine==='yes'?` (${v.soldOnTxt})`:''}.`:'';
    v.docs=DOCS.filter(([k])=>v['d_'+k]||k==='exhibit1'&&v.useSales==='yes'||k==='exhibit2'&&v.useAssess==='yes').map(([,l])=>l).join(' · ');
    const need=[['owner','who you are'],['name','owner name'],['taxBill','tax bill number'],['reasons','a reason'],['ask','the value you ask for']].filter(([k])=>!v[k]);
    if(!curN)need.push(['cur','the assessed value']);
    v.missing=need.length?`${need.length} ${need.length===1?'answer':'answers'} still needed: ${need.map(x=>x[1]).join(', ')}.`:'';
  };
  $('rebuildWhy').onclick=()=>{const w=document.querySelector('[data-k="why"]');w.dataset.touched='';w.value=lastAuto;w.dataset.base=lastAuto;$('fill').dispatchEvent(new Event('input'))};
  /* Section C has seven short lines. Split the explanation at word breaks; if it runs over, the last line points to the statement. */
  const lines=(t,widths)=>{const out=[];let rest=t.trim();for(let i=0;i<widths.length&&rest;i++){if(rest.length<=widths[i]){out.push(rest);rest='';break}
    let cut=rest.lastIndexOf(' ',widths[i]);if(cut<20)cut=widths[i];out.push(rest.slice(0,cut));rest=rest.slice(cut).trim()}
    if(rest){out[widths.length-1]='Continued in my attached statement.'}return out};
  $('f128').onclick=async()=>{
    const btn=$('f128'),say=t=>{$('f128Msg').textContent=t};btn.disabled=true;say('Filling in your form…');
    try{
      if(!window.PDFLib)await new Promise((ok,no)=>{const s=document.createElement('script');s.src='vendor/pdf-lib.min.js';s.onload=ok;s.onerror=no;document.head.append(s)});
      const {PDFDocument}=window.PDFLib,v=lastV||{};
      const pdf=await PDFDocument.load(await (await fetch('forms/ma-128.pdf')).arrayBuffer()),form=pdf.getForm();
      const T=(n,x,size)=>{try{const t=form.getTextField(n);if(size)t.setFontSize(size);t.setText(String(x||''))}catch(e){}};
      const C=(...ns)=>ns.forEach(n=>{try{form.getCheckBox(n).check()}catch(e){}});
      T('Name of City or Town',town);C('REAL PROPERTY TAX','Check Box');T('FISCAL YEAR',String(FY));
      T('Names of assessed owner',v.name);
      if(v.owner==='later'&&v.mine==='yes'&&v.soldOn){C('Check Box3');const d=new Date(v.soldOn+'T12:00');T('Month',d.toLocaleDateString('en-US',{month:'long'}),8);T('Year',String(d.getFullYear()),8)}
      T('No',v.mailNo,8);T('Street',v.mailStreet,8);T('CityTown',v.mailCity,8);T('Zip Code',v.mailZip,7);T('Telephone No',v.phone,8);
      T('Amounts and dates of tax payments',v.paid,7);T('Tax bill no',v.taxBill);T('Assessed valuation',v.curTxt.replace('$',''));
      T('Location',title(you.addr));T('Description',v.use);T('Parcel ID no mapblocklot',v.parcel,8);T('Land area',v.land,7);T('Class',v.cls,8);
      if(v.r_over)C('Overvaluation','Check Box8');if(v.r_disp)C('Disproportionate assessment','Check Box9');
      T('Applicants opinion of Value',v.askTxt.replace('$',''));
      lines(v.why||'',[88,100,100,100,100,100,100]).forEach((x,i)=>T('Explanation '+(i+1),x,8));
      const url=URL.createObjectURL(new Blob([await pdf.save()],{type:'application/pdf'})),a=document.createElement('a');
      a.href=url;a.download=`Form128-${String(v.parcel||you.pin).replace(/[^\w-]+/g,'')}-filled.pdf`;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000);
      say('Done: check your downloads. Open it, check every line, then sign and date page 2.');
    }catch(e){say('We could not fill in the form on this device. Use the answer sheet in Part 2 with the blank form instead, or email hello@fairassessmentcheck.com.')}
    btn.disabled=false;
  };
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
  $('letterA').innerHTML=`<p class="kick">Part 2</p><h2>Your Form 128 answer sheet</h2>
   <p><b>This page is not the form and cannot be filed in its place.</b> Use the "Download my filled-in Form 128" button above, or copy these answers onto the official "Application for Abatement of Real Property Tax" (State Tax Form 128) from the ${esc(town)} assessors. A blank line below is a question you have not answered yet.</p>
   <table class="kv"><tbody>
   <tr><th>Top</th><td>City or town: ${esc(town)} · tick "Real property tax" · fiscal year ${FY}</td></tr>
   <tr><th>A. Name(s) of assessed owner</th><td>${f('name','As on your tax bill')}<span data-if="laterTxt"><br>${f('laterTxt')}</span></td></tr>
   <tr><th>A. Mailing address and telephone</th><td>${f('mailTxt','Number, street, city or town, ZIP')}<br>${f('phone','Phone')}</td></tr>
   <tr><th>A. Tax payments and dates</th><td>${f('paid','Optional')}</td></tr>
   <tr><th>B. Tax bill no. · assessed valuation</th><td>${f('taxBill','From your bill')} · ${f('curTxt','From your bill')}</td></tr>
   <tr><th>B. Location · description</th><td>${esc(title(you.addr))} · ${f('use','Description')}</td></tr>
   <tr><th>B. Parcel ID · land area · class</th><td>${f('parcel','From your bill')} · ${f('land','From your bill')} · ${f('cls','From your bill')}</td></tr>
   <tr><th>C. Reason(s)</th><td>${f('reasons','Tick at least one')}</td></tr>
   <tr><th>C. Applicant's opinion of value</th><td>${f('askTxt','Your opinion of value')}</td></tr>
   <tr><th>C. Explanation</th><td>${f('why','Your explanation, in your own words')}<br><span class="small">The form has seven short lines. Continue on an attachment, such as your statement on the next page.</span></td></tr>
   <tr><th>D. Signature</th><td>Sign and date page 2 yourself. You sign under the penalties of perjury, so check every figure against your bill first.</td></tr>
   </tbody></table>
   <p class="small" data-if="docs">You said you will send: ${f('docs')}.</p>
   <p>Keep a copy of everything you file, and proof of the date: a stamped copy if you hand it in, or a certificate of mailing if you post it.</p>
   <p class="foot">${MA_DISCLAIMER}</p>`;

  $('letterB').innerHTML=`<p class="kick noprint">Your statement, ready to review and sign</p><p>Date: <span class="blank" style="min-width:9em">&nbsp;</span></p><p>Board of Assessors<br>${esc(town)}, Massachusetts</p>
   <p><b>Re: Application for abatement, fiscal year ${FY} · statement of the applicant</b><br>Property: ${addr}<br>Parcel ID: ${f('parcel')}</p>
   <p>Dear Members of the Board,</p>
   <p>I own the property above. This statement is attached to my application for abatement (State Tax Form 128). Its fiscal year ${FY} assessed value is ${f('curTxt','Assessed value')}. In my opinion its value on January 1, ${AY} was ${f('askTxt','Your opinion of value')}.</p>
   <p>${f('why','Your explanation, in your own words')}</p>
   <div data-if="docs"><p>Documents attached: ${f('docs')}.</p></div>
   <p data-if="inspect">I can arrange an inspection of the property if the assessors would like one.</p>
   <p class="sig">Sincerely,</p><p>Signature: <span class="blank" style="min-width:16em">&nbsp;</span></p><p>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>`;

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
  bind(derive);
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
  if(!want)sampleFirst();
}
/* The sample opens on the finished packet: made-up answers are typed in for a visitor who has typed none, and the
   questions a buyer answers move below the pages. */
function sampleFirst(){
  const demo={name:'Jordan Sample',phone:'555-0100',email:'jordan@example.com',contact:'555-0100',mail:'14 Demo Pine Ct, Demo City',zip:'00000',mailZip:'00000'};
  document.querySelectorAll('#fill input[data-k]').forEach(i=>{if((i.type==='text'||!i.getAttribute('type'))&&!i.value&&demo[i.dataset.k])i.value=demo[i.dataset.k]});
  $('fill').dispatchEvent(new Event('input'));
  const f=$('fill'),d=$('doc');d.append(f);
  f.insertAdjacentHTML('afterbegin','<p class="small" style="margin:0 0 10px"><b>Try it.</b> These are the questions a buyer answers. Change one and the pages above update.</p>');
  d.insertAdjacentHTML('afterbegin','<p class="help noprint" style="max-width:46rem;margin:.5rem auto;padding:0 1rem;font-size:.9rem;color:#5b6478"><b>Sample packet for a made-up home.</b> A real packet uses your home\'s records and your own answers. The questions are at the bottom.</p>');
  const bar=document.querySelector('.bar p');if(bar)bar.textContent='A sample for a made-up home. Nothing you type here leaves your device.';
}
$('print').addEventListener('click',()=>window.print());
load();
}
