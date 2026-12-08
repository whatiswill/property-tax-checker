/* The packet itself. This code is not part of the public site: the function in functions/api/packet-code.js sends it to the
   browser only for the sample home or after Stripe confirms a payment, with the home fixed by the server.
   It must stay one self-contained function, because it is sent as text (packetApp.toString()). */
export function packetApp(FAC,cfg){
const $=id=>document.getElementById(id);
const {money,esc,toHome,demoCity,compare}=FAC;
/* Year the packet is for. The value on the spring notice is as of January 2 and sets the next year's taxes. */
const YEAR=2027;
const DISCLAIMER='Fair Assessment Check gives you public county numbers and general self-help information so you can ask for a review yourself. It is not an appraisal, not an opinion of what your home is worth, and not legal advice. We do not file, appear or speak for you, and we are not affiliated with any county, city or government office. Deadlines and rules can change; check your valuation notice and your county. For advice about your situation, talk to a Minnesota attorney or a licensed appraiser.';
const EXHIBIT_NOTE='Prepared by the owner from public county records using Fair Assessment Check. This is a comparison of county numbers, not an appraisal and not an opinion of value. Differences can have good reasons, such as condition, updates, lot or view.';
const title=s=>String(s).toLowerCase().replace(/\b[a-z]/g,c=>c.toUpperCase());
const dist=h=>h.mi==null?'':h.mi<0.1?'under 0.1 mi':h.mi.toFixed(1)+' mi';
/* A fill-in spot: shows what the owner typed, or a blank line to write on after printing. */
const f=(k,hint)=>`<span data-f="${k}" data-hint="${esc(hint||'')}"></span>`;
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
  g+=`<circle cx="${yx}" cy="${y0}" r="9" fill="#c2410c" stroke="#fff" stroke-width="3"/><text x="${Math.min(Math.max(yx,70),W-70)}" y="${y0-24}" text-anchor="middle" font-size="13" font-weight="700" fill="#c2410c">This home ${money(r.yp)} per sq ft</text>`;
  return `<div class="fig"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="County value per square foot of similar homes, with this home marked">${g}</svg></div>`;
}
function render(you,r,shown,c,cityName,built){
  const n=r.comps.length,below=r.ps.filter(x=>x<r.yp).length,county=esc(c.name)+' County';
  const addr=esc(title(you.addr))+', '+esc(cityName),emv=money(you.emv);
  const where=r.located?`nearest first, all within ${r.radius<0.15?'a few blocks':r.radius.toFixed(1)+' miles'}`:`in ${esc(cityName)}`;
  const head=to=>`<p>${new Date().toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'})}</p><p>${to}</p>
    <p><b>Re: ${YEAR} estimated market value</b><br>Property: ${addr}<br>Parcel ID: ${esc(you.pin)}</p>`;
  const sign=`<p class="sig">Sincerely,</p><p><br>${f('name','Your name')}<br>${f('contact','Phone or email')}</p>`;
  const compLine=`Per finished square foot, my home is valued higher than ${below} of the ${n} similar homes ${r.located?'nearest to it':'in '+esc(cityName)}, using the county's own values (Exhibit 1). The median for those homes is ${money(r.mid)} per square foot, against ${money(r.yp)} for mine.`;
  const facts=`<p data-if="facts">${f('facts')}</p>`;

  $('cover').innerHTML=`<p class="kick">Review packet · ${YEAR} valuation</p><h1>${addr}</h1>
   <p class="small">${county} · Parcel ${esc(you.pin)} · ${you.sqft.toLocaleString()} finished sq ft · built ${you.year}</p>
   <div class="nums"><div><b>${emv}</b><span>County value in our data</span></div><div><b>${money(r.yp)}</b><span>That value per sq ft</span></div>
   <div><b>${money(r.mid)}</b><span>Median per sq ft, ${n} similar homes</span></div><div><b>${below} of ${n}</b><span>Similar homes valued lower per sq ft</span></div></div>
   <p>At the median rate of the similar homes, ${you.sqft.toLocaleString()} sq ft comes to ${money(r.typical)}. That is ${money(Math.abs(r.gap))} ${r.gap>=0?'below':'above'} the county value in our data.</p>
   <p><b>Check the value against your notice.</b> The county value above is from public county data updated ${esc(built)}. If your ${YEAR} valuation notice shows a different number, use the notice's number in your letters.</p>
   <h3>What is in this packet</h3>
   <ol><li>Your steps and dates</li><li>Exhibit 1: the county's values for similar homes near you</li><li>Letter A: asking the assessor for a review</li><li>Letter B: written appeal to your local board or open book meeting</li><li>Letter C: written appeal to the county board</li><li>Checklists: what to check, gather and say</li></ol>
   <p class="foot">${DISCLAIMER}</p>`;

  $('steps').innerHTML=`<p class="kick">Part 1</p><h2>Your steps and dates</h2>
   <p>Take the steps in order. You must ask your local board or open book meeting before you can go to the county board. Tax Court is a separate road you can take instead. You do every step yourself.</p>
   <ol>
   <li><b>Read your ${YEAR} valuation notice (it arrives in March).</b> It shows the county's value as of January 2, ${YEAR}, used for the taxes you pay in ${YEAR+1}. It names your local meeting (a Local Board of Appeal and Equalization or an Open Book meeting), the county board dates, and whether you need an appointment.</li>
   <li><b>Call or write to your assessor first (March to April).</b> Most questions are settled this way, free. Use Letter A. Ask them to check the facts they hold for your home and offer to let them look inside. If an owner refuses to let the assessor inspect the home, the boards are not allowed to lower its value.</li>
   <li><b>Local board or open book meeting (between April 1 and May 31).</b> Go in person, or send Letter B if you cannot attend. Bring Exhibit 1. If your city or township has handed this step to the county, your notice calls it Open Book and gives the instructions.</li>
   <li><b>County board (in June).</b> Only if you took step 3 and still disagree. Go in person or send Letter C. Follow any appointment rule on your notice. The board must finish by June 30.</li>
   <li><b>Minnesota Tax Court (by April 30, ${YEAR+1}, for the ${YEAR} value).</b> You can go here instead of steps 3 and 4, or after them. A homestead with one home, or any home valued under $300,000, can use the court's simpler Small Claims Division. You file at the district court in your county, deliver a copy to the county auditor and pay a filing fee. You must keep paying your property taxes on time while the case is open. A Small Claims decision is final. The court's forms and instructions are at mn.gov/tax-court. This packet does not prepare court papers.</li>
   </ol>
   <p><b>Unhappy with the value behind your ${YEAR} tax bill?</b> That is the ${YEAR-1} value. The county steps for it have closed. Its only remaining road is Tax Court, by April 30, ${YEAR}.</p>
   <p>You can appeal the value or the classification, not the tax amount itself. A lower value does not always lower the bill by the same share, because levies and other values change too.</p>
   <p class="foot">${DISCLAIMER}</p>`;

  const rows=[you,...shown];
  $('exhibit').innerHTML=`<p class="kick">Exhibit 1</p><h2>County values of similar homes near ${esc(title(you.addr))}</h2>
   <p class="small">${shown.length<n?`The ${shown.length} closest matches of the ${n} similar homes are listed. `:''}Source: ${county} public parcel data as published by the State of Minnesota, updated ${esc(built)}. Similar means the same property type, close in finished size and year built, ${where}. Values are the county's estimated market value.</p>
   ${strip(r)}
   <div class="scroll"><table><thead><tr><th>Address</th><th class="n">Finished sq ft</th><th class="n">Built</th><th class="n">County value</th><th class="n">Value per sq ft</th><th class="n">Last sale</th><th class="n">Distance</th></tr></thead><tbody>
   ${rows.map(h=>`<tr class="${h===you?'you':''}"><td>${esc(title(h.addr))}${h===you?' (subject)':''}</td><td class="n">${h.sqft.toLocaleString()}</td><td class="n">${h.year}</td><td class="n">${money(h.emv)}</td><td class="n">${money(h.emv/h.sqft)}</td><td class="n">${h.price?esc(h.sale)+' · '+money(h.price):'none on record'}</td><td class="n">${h===you?'':dist(h)}</td></tr>`).join('')}
   </tbody></table></div>
   <ul>
   <li>Median county value per sq ft of the ${n} similar homes: <b>${money(r.mid)}</b>.</li>
   <li>The subject is valued higher per sq ft than <b>${below} of ${n}</b> of them.</li>
   <li>The median rate applied to the subject's ${you.sqft.toLocaleString()} sq ft: ${money(r.mid)} × ${you.sqft.toLocaleString()} = <b>${money(r.typical)}</b>.</li>
   ${r.sold.length?`<li>Similar homes above with a recorded sale in the last 24 months: <b>${r.sold.length}</b>${r.saleMid?`, median sale price <b>${money(r.saleMid)}</b> per sq ft`:''}.</li>`:''}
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
   `<p>I appealed to my local board or open book meeting<span data-if="meeting"> on ${f('meeting')}</span>. The result was: <span class="blank" style="min-width:16em">&nbsp;</span></p>`);

  $('lists').innerHTML=`<p class="kick">Part 4</p><h2>Checklists</h2>
   <h3>Check your property record first</h3><p>Ask the assessor's office, or look on the county website, for the record of your home. Many high values come from simple errors.</p>
   <ul class="box"><li>Finished square feet, above ground and in the basement, match your home</li><li>Bedrooms, bathrooms, garage stalls and fireplaces are right</li><li>Year built and any remodel year are right</li><li>Quality and condition ratings look fair</li><li>Homestead is shown if you live there</li></ul>
   <h3>Gather</h3>
   <ul class="box"><li>Your ${YEAR} valuation notice</li><li>Exhibit 1, two copies: one to hand over, one for you</li><li>Any appraisal from the last 12 months, and your purchase papers if you bought in the last two years</li><li>Repair estimates for problems the county may not know about</li><li>Dated photos of problems a drive-by misses: roof, foundation, water damage, unfinished rooms, an outdated kitchen or baths, a busy road</li><li>Signed Letter B or C if you are not going in person</li></ul>
   <h3>What to say in three minutes</h3>
   <ol><li>“I own ${esc(title(you.addr))}. My ${YEAR} value is ${emv}.”</li><li>“Per square foot, that is higher than ${below} of the ${n} similar homes nearby, using the county's own values. Here is the list.”</li><li>One or two facts about your home that the record may miss.</li><li>“I am asking you to lower it to ${f('ask','Value you ask for')}.”</li><li>Listen to the assessor's answer, write down any figure they give, and thank the board.</li></ol>
   <h3>After the meeting</h3><p>Write down the decision and the date, and keep the letter the board sends. You need it for the next step.</p>
   <h3>When to get more help</h3><p>A Minnesota attorney can advise you or represent you, and a licensed appraiser can give an opinion of your home's value. Consider one if the difference is large, the home is unusual, or you are going to Tax Court.</p>
   <p class="foot">${DISCLAIMER}</p>`;
  bind();
}
async function load(){
  const fail=t=>{$('msg').innerHTML=t};
  let homes,c,cityName,built,you;const want=cfg.home;
  document.querySelector('.draft').textContent=cfg.label;
  try{
    if(want){
      const index=await (await fetch('data/index.json')).json();built=index.built;
      c=index.counties.find(x=>x.slug===want.county);const city=c&&c.cities.find(x=>x.file===want.file);
      if(!city)return fail('We could not find the county and city for this packet. Please email hello@fairassessmentcheck.com and we will sort it out.');
      cityName=city.name;homes=(await (await fetch(`data/${c.slug}/${city.file}`)).json()).map(toHome);
      you=homes.find(h=>String(h.pin)===String(want.pin));
    }else{
      /* The sample: a made-up home on a made-up street. */
      c={name:'Demo',slug:'demo'};cityName='Demo City';built='demo data';homes=demoCity().map(toHome);you=homes.find(h=>h.addr==='14 DEMO PINE CT');
    }
  }catch{return fail('We could not load the county data. Please try again in a minute.')}
  if(!you)return fail('We could not find the home for this packet. Please email hello@fairassessmentcheck.com and we will sort it out.');
  const r=compare(you,homes);
  if(!r)return fail('There are not enough similar homes nearby to build a fair comparison for this home.');
  /* Homes without map points are not cut to the nearest 25 by the comparison; keep the printed list to 25. */
  const shown=r.comps.slice(0,25);
  if(built&&/^\d{4}-/.test(built))built=new Date(built+'T12:00').toLocaleDateString('en-US',{month:'long',day:'numeric',year:'numeric'});
  render(you,r,shown,c,cityName,built);$('msg').hidden=true;$('doc').hidden=false;
}
$('print').addEventListener('click',()=>window.print());
load();
}
