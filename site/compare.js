/* Shared by the checker (index.html) and the appeal packet (packet.html), so both always show the same numbers. */
const FAC=(()=>{
const money=n=>'$'+Math.round(n).toLocaleString('en-US');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const median=a=>{const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length?(s.length%2?s[m]:(s[m-1]+s[m])/2):0};
/* land: the county's land value (0 where the county doesn't split land from building). acres: lot size (0 where
   unknown). cond, grade, eff: condition, build quality and effective year (see pick()). Older files stop at lon; toHome fills the missing columns with 0. */
const FIELDS=['pin','addr','sqft','year','emv','tax','type','sale','price','lat','lon','land','acres','cond','grade','eff'];
const toHome=r=>Object.fromEntries(FIELDS.map((k,i)=>[k,r[i]===undefined&&i>10?0:r[i]]));
const norm=s=>String(s).toUpperCase().replace(/[.,#]/g,' ').replace(/\b(STREET)\b/g,'ST').replace(/\b(AVENUE)\b/g,'AVE').replace(/\b(LANE)\b/g,'LN').replace(/\b(COURT)\b/g,'CT').replace(/\b(DRIVE)\b/g,'DR').replace(/\b(ROAD)\b/g,'RD').replace(/\bCIRCLE\b/g,'CIR').replace(/\bTRAIL\b/g,'TRL').replace(/\bPLACE\b/g,'PL').replace(/\bBOULEVARD\b/g,'BLVD').replace(/\bPARKWAY\b/g,'PKWY').replace(/\bTERRACE\b/g,'TER').replace(/\bNORTHEAST\b/g,'NE').replace(/\bNORTHWEST\b/g,'NW').replace(/\bSOUTHEAST\b/g,'SE').replace(/\bSOUTHWEST\b/g,'SW').replace(/\bNORTH\b/g,'N').replace(/\bSOUTH\b/g,'S').replace(/\bEAST\b/g,'E').replace(/\bWEST\b/g,'W').replace(/\bSAINT\b/g,'ST').replace(/\b(\d+)(ST|ND|RD|TH)\b/g,'$1').replace(/\s+/g,' ').trim();
/* Demo homes: made-up streets and numbers so the preview works without county data. */
function demoCity(){
  let seed=7;const rnd=()=>(seed=(seed*16807)%2147483647)/2147483647;
  const streets=['DEMO PINE CT','DEMO MAPLE LN','DEMO BIRCH DR','DEMO CEDAR AVE','DEMO ASPEN WAY'];
  const rows=[];
  for(let i=0;i<120;i++){
    const sqft=Math.round(1300+rnd()*1700),year=Math.round(1972+rnd()*40);
    const ppsf=175+(year-1972)*0.9+(rnd()-0.5)*40;
    let emv=Math.round(sqft*ppsf/100)*100;
    const st=streets[i%5],num=2+2*Math.floor(i/5);
    if(st==='DEMO PINE CT'&&num===14)emv=Math.round(emv*1.16/100)*100;
    if(st==='DEMO MAPLE LN'&&num===8)emv=Math.round(emv*0.97/100)*100;
    const sold=rnd()<0.18;const m=1+Math.floor(rnd()*12);
    rows.push(['DEMO'+i,num+' '+st,sqft,year,emv,Math.round(emv*0.0112),'single family',sold?`2026-${String(m).padStart(2,'0')}-15`:'',sold?Math.round(emv*(0.97+rnd()*0.1)/100)*100:0]);
  }
  return rows;
}
/* The comparison. Kept simple so a homeowner can explain it to the county. */
const miles=(a,b)=>{const dy=(a.lat-b.lat)*69,dx=(a.lon-b.lon)*69*Math.cos(a.lat*Math.PI/180);return Math.sqrt(dx*dx+dy*dy)};
/* Two refinements where the county's data allows them (Will, December 16, 2026: a small house on a valuable lot looked
   high only because its land counts in the total, and big lots were compared with small ones):
   - Building basis: where the county splits land from building, the homes are ranked on BUILDING value per sq ft
     (total value minus land value). Your own land value is then added back, so "typical" = your land value + the
     typical building rate x your size. The land is left as the county set it; only the building part is compared.
   - Lot match: where lot sizes are known (houses, not condo units), only homes on half to double your lot count,
     unless that leaves too few; then lot size is set aside and the result says so (r.lot false).
   Elsewhere the comparison is the plain total value per sq ft it has always been (r.basis 'total').
   Later fields (condition, grade, remodel year) can join the same way: one more test in fit(). */
const hasLand=h=>h.land>0&&h.land<h.emv;
const lotKnown=you=>you.acres>0&&you.type!=='condo';
const lotFits=(you,h)=>h.acres>=you.acres/2&&h.acres<=you.acres*2;
/* Location (Will, December 17, 2026: a block from the lake, or from a rough street, moves value even for the same
   house). The county's land value is its own price for the spot, so where land is split out, only homes whose land is
   valued within a third of yours (per acre where lot sizes are known) count. cond: the county's condition rating on a
   1 (very poor) to 7 (excellent) scale; grade: build quality, 3 points per letter (E=3 ... A=15, X=18); eff: the
   effective year (built, or remodelled/renovated as the county records it). 0 means the county doesn't say. */
const landRate=(h,perAcre)=>perAcre?h.land/h.acres:h.land;
const MATCHES=['land','grade','cond','eff','lot','building'];/* given up in this order when too few homes are left */
function pick(you,homes,tier,f){
  const perAcre=f.lot&&you.acres>0,lr=f.land?landRate(you,perAcre):0;
  const fit=h=>h.pin!==you.pin&&h.type===you.type&&(!f.building||hasLand(h))&&(!f.lot||lotFits(you,h))
    &&(!f.land||(x=>x>=lr/1.5&&x<=lr*1.5)(landRate(h,perAcre)))
    &&(!f.cond||h.cond>0&&Math.abs(h.cond-you.cond)<=1)&&(!f.grade||h.grade>0&&Math.abs(h.grade-you.grade)<=3);
  const age=h=>f.eff&&h.eff>0?h.eff:h.year;
  const near=(pct,yrs)=>homes.filter(h=>fit(h)&&Math.abs(h.sqft-you.sqft)<=you.sqft*pct&&Math.abs(age(h)-age(you))<=yrs);
  /* Tier 1: within 20% in size and 15 years in age; tier 2 (too few of those): 30% and 25 years. compareNear passes
     the tier the home's own town file chose, so neighbours from the next town only add candidates. */
  let comps=tier===2?[]:near(.2,15);if(!tier&&comps.length<8||tier===2){comps=near(.3,25);tier=2}else tier=1;
  return {comps,tier};
}
/* Which refinements this home can use: the field on the home and on most homes in its file, so a few filled-in rows
   don't narrow the pick to themselves. */
function usable(you,homes){
  const most=(test,share)=>homes.filter(test).length>=homes.length*share;
  const building=hasLand(you)&&most(hasLand,0.5);
  /* Lot sizes are judged among homes of the same type: condos carry no lot, so a town with many condos must not
     switch the lot match off for its houses. */
  const kin=homes.filter(h=>h.type===you.type);
  return {building,lot:lotKnown(you)&&kin.filter(h=>h.acres>0).length>=kin.length*0.8,land:building&&you.type!=='condo',
    cond:you.cond>0&&most(h=>h.cond>0,0.5),grade:you.grade>0&&most(h=>h.grade>0,0.5),eff:you.eff>0&&most(h=>h.eff>0,0.5)};
}
const nearest=(you,list)=>list.filter(h=>h.lat&&h.lon).map(h=>miles(you,h)).sort((a,b)=>a-b);
function compare(you,homes,tier,how){
  /* how (from compareNear) keeps the choices the home's own file made while neighbours join. */
  let f=how?{...how}:usable(you,homes),got=pick(you,homes,tier,f);
  if(!how){
    for(const k of MATCHES){if(got.comps.length>=5)break;if(f[k]){f[k]=false;if(k==='building')f.land=false;got=pick(you,homes,tier,f)}}
    /* Condition and grade must not send the comparison far away: if the 25th matching home is more than twice as far
       (and over a mile) as it would be without them, they are set aside. */
    if((f.cond||f.grade)&&you.lat&&you.lon){
      const loose=pick(you,homes,tier,{...f,cond:false,grade:false}),d0=nearest(you,loose.comps),d1=nearest(you,got.comps);
      const r0=d0[Math.min(24,d0.length-1)]||0,r1=d1[Math.min(24,d1.length-1)]||0;
      if(d1.length<5||r1>Math.max(2*r0,1)){f={...f,cond:false,grade:false};got=loose}
    }
  }
  const building=f.building,lot=f.lot;
  let comps=got.comps;tier=got.tier;if(comps.length<5)return null;let pool=[];
  const located=!!(you.lat&&you.lon);let radius=0;
  if(located){
    comps=comps.filter(h=>h.lat&&h.lon);comps.forEach(h=>h.mi=miles(you,h));comps.sort((a,b)=>a.mi-b.mi);
    pool=comps;
    /* Balanced sizes: about half the homes a bit smaller than yours and half a bit bigger, each the nearest of its
       kind. Smaller homes are valued higher per sq ft, so a home that is the smallest on its street would otherwise
       look high just for being small. A side may reach out to twice the plain nearest-25 distance (or half a mile)
       before the other side fills the gap. */
    const plain=comps.slice(0,25),far=Math.max(2*(plain.length?plain[plain.length-1].mi:0),0.5);
    const lo=comps.filter(h=>h.sqft<you.sqft&&h.mi<=far),hi=comps.filter(h=>h.sqft>=you.sqft&&h.mi<=far);
    let a=lo.slice(0,12),b=hi.slice(0,13);
    if(a.length<12)b=hi.slice(0,25-a.length);if(b.length<13)a=lo.slice(0,25-b.length);
    comps=a.length+b.length>=Math.min(25,plain.length)?a.concat(b).sort((x,y)=>x.mi-y.mi):plain;
    if(comps.length<5)return null;radius=comps[comps.length-1].mi;
  }else{
    /* No map point: the 25 homes closest in size and age, so the result never rests on hundreds of homes county-wide. */
    comps.sort((a,b)=>Math.abs(a.sqft-you.sqft)+Math.abs(a.year-you.year)*20-(Math.abs(b.sqft-you.sqft)+Math.abs(b.year-you.year)*20));
    comps=comps.slice(0,25);
  }
  /* per: the value per sq ft being compared; salePer: a sale's price per sq ft on the same basis (on the building
     basis, the sale price less that home's land value); at(rate): what a rate means for your home (your land + rate x size). */
  const land=h=>building?h.land:0,per=h=>(h.emv-land(h))/h.sqft,salePer=h=>(h.price-land(h))/h.sqft,at=x=>land(you)+x*you.sqft;
  const yp=per(you),ps=comps.map(per);
  const pct=ps.filter(x=>x<yp).length/ps.length;
  const mid=median(ps),typical=at(mid),gap=you.emv-typical;
  const cutoff=new Date();cutoff.setMonth(cutoff.getMonth()-24);
  const sold=comps.filter(h=>h.price>0&&h.sale&&new Date(h.sale+'T12:00')>=cutoff&&h.price>land(h));
  const saleMid=sold.length>=3?median(sold.map(salePer)):0;
  /* The nearest similar homes that sold in the same two years, looking past the 25 compared: for places where the
     result has to rest on sales (a Connecticut town whose new values are not public yet). */
  const soldNear=pool.filter(h=>h.price>0&&h.sale&&new Date(h.sale+'T12:00')>=cutoff&&h.price>land(h)).slice(0,12);
  const rate=you.tax>0?you.tax/you.emv:0.0115;
  /* "over" also needs the recent sales not to say otherwise: where at least 3 of the compared homes sold in the last
     two years (open-market-looking sales only) and their rate puts this home at or above its own value, the result
     stays at "some" (Will, December 16, 2026). */
  const fair=sold.filter(h=>!oddSale(h)),salesSayHigher=fair.length>=3&&at(median(fair.map(salePer)))>=you.emv;
  /* unlike: a home far above its comparison homes (value over twice theirs, or land over twice theirs): waterfront,
     estate lots, luxury builds. Per-sq-ft comparisons say little there, so no "over" and no dollar gap is claimed.
     salesSayLower: where the county gives no land value, "over" also needs at least 3 clean recent sales putting the
     home $10,000 or more below its value, since land alone can make a home look high (review, December 17, 2026). */
  const unlike=you.emv>2*median(comps.map(h=>h.emv))||building&&you.land>2*median(comps.map(h=>h.land));
  const salesSayLower=fair.length>=3&&you.emv-at(median(fair.map(salePer)))>=10000;
  const verdict=pct>=0.75&&gap>=10000&&!salesSayHigher&&!unlike&&(building||salesSayLower)?'over':pct>=0.5&&gap>0?'some':'fine';
  return {located,radius,comps,ps,yp,pct,mid,typical,gap,sold,saleMid,soldNear,rate,verdict,tier,
    basis:building?'building':'total',lot,salesSayHigher,salesSayLower,unlike,match:f,acres:lot?you.acres:0,land:land(you),per,salePer,at};
}
/* Nearby homes across town lines. A home near the edge of its town or ZIP file has neighbours in the next file, so
   the comparison also pulls in the files whose homes come within reach, then applies the same filters. boxes is the
   county's data/boxes/<county>.json: file -> [min lat, min lon, max lat, max lon, assessor group, place name]. Only
   files with the same assessor group join: the whole county where the county assesses, but in Massachusetts and
   Connecticut each town assesses its own homes, so only that town's files (Boston's ZIP files) count together.
   load(path) returns a file's homes. Homes from another file are copies that carry .town, so lists can name it. */
const plainPlace=s=>String(s||'').replace(/\s*\(\d{5}\)$/,'');
const boxMiles=(you,b)=>miles(you,{lat:Math.max(b[0],Math.min(you.lat,b[2])),lon:Math.max(b[1],Math.min(you.lon,b[3]))});
async function compareNear(you,path,homes,load,boxes){
  let r=compare(you,homes);
  const [cs,file]=String(path).split('/'),own=boxes&&boxes[file];
  if(!own||!(you.lat&&you.lon)||typeof load!=='function')return r;
  const used=new Set([file]),seen=new Set(homes.map(h=>h.pin||h.addr)),ownPlace=plainPlace(own[5]);
  /* Start with the files near the home, then widen step by step (at most doubling each time) until the nearest
     similar homes all sit inside the distance searched. A rural home whose own file reaches 26 miles still looks
     next door first. */
  let all=homes,reach=Math.min(r?r.radius:2,2),tier=r?r.tier:undefined,how=r?r.match:undefined;
  for(let pass=0;pass<12;pass++){
    const add=Object.keys(boxes).filter(f=>!used.has(f)&&boxes[f][4]===own[4]&&boxMiles(you,boxes[f])<=reach);
    if(add.length){
      add.forEach(f=>used.add(f));
      const more=await Promise.all(add.map(f=>Promise.resolve().then(()=>load(cs+'/'+f)).catch(()=>[])));
      const extra=[];
      more.forEach((list,i)=>{const place=plainPlace(boxes[add[i]][5]);
        for(const h of list||[]){const k=h.pin||h.addr;if(seen.has(k))continue;seen.add(k);extra.push(place&&place!==ownPlace?{...h,town:place}:{...h})}});
      if(extra.length){all=all.concat(extra);r=compare(you,all,tier,how);if(r&&tier===undefined){tier=r.tier;how=r.match}/* the nearest homes set the filters */}
    }
    if(r&&r.radius<=reach)break;
    if(reach>=60)break;
    reach=Math.min(r?r.radius:reach*2,reach*2);
  }
  return r;
}
/* The paid review packet. SELLING stays false until Will says go: while it is false the checker shows no
   buy button and packet.html is an unlinked draft. BUY_URL is the Stripe Payment Link ($39, one time); after
   payment Stripe sends the buyer to packet.html?paid=<checkout session id>, and the Cloudflare function in
   functions/api/packet-code.js confirms the payment with Stripe before it sends the packet. */
const SELLING=false,PRICE='$39',BUY_URL='https://buy.stripe.com/9B614m4e78We6d12KY5Rm00';
/* Ohio is switched on county by county, apart from Minnesota's SELLING switch: list a county's slug here
   (for example 'franklin-oh') to show the buy button on its results. Empty means no Ohio county is on sale. Add a county only after checking its
   Board of Revision rules (and adding it to OH in server/packet_app.js) and that its data holds tax year 2026 values.
   Ohio boards decide on sales, not on other homes' auditor values, and they can raise a value. So an Ohio packet is
   offered only when the owner's own recent purchase was at least OH_MIN_GAP dollars below the auditor's value, or
   nearby similar homes (map-located) include at least OH_MIN_SALES recent sales AND their median sale rate puts
   this home at least OH_MIN_GAP dollars below the auditor's value. */
const SELL_IN=['franklin-oh','cuyahoga-oh','summit-oh','stark-oh','union-oh','lorain-oh','clark-oh','erie-oh','muskingum-oh','ottawa-oh','carroll-oh','logan-oh','medina-oh','lucas-oh','butler-oh','montgomery-oh','champaign-oh','morrow-oh','hocking-oh','lake-oh','fairfield-oh','shelby-oh'],OH_MIN_SALES=3,OH_MIN_GAP=10000;
/* Boards that say comparable sales without a formal appraisal generally do not show value: there the packet is offered
   only on the owner's own recent purchase, never on nearby sales (Will, December 20, 2026). Since that purchase is the
   whole case there, a price far from the home's value (oddSale: likely not an open-market sale) does not count. */
const OWN_ONLY=['lake-oh','fairfield-oh','shelby-oh'];
/* A rate on the comparison's own basis (building or total) turned into a figure for this home. */
const atRate=(you,r,x)=>r.at?r.at(x):x*you.sqft,salePerOf=r=>r.salePer||(h=>h.price/h.sqft);
const salesGap=(you,r)=>r&&r.saleMid>0?you.emv-atRate(you,r,r.saleMid):0;
/* A sale far from that home's own value (under 60% or over 167% of it) is often not an open-market sale (family,
   foreclosure, auction, tear-down, full renovation). Boards tend to throw those out, so the offer leaves them out
   (Will, December 15, 2026). The packet still lists them, marked, so the owner can check them. */
const oddSale=h=>h.emv>0&&(h.price<0.6*h.emv||h.price>1.67*h.emv);
const cleanSales=r=>r?r.sold.filter(h=>!oddSale(h)):[];
const cleanSalesGap=(you,r)=>{const k=cleanSales(r);return k.length>=OH_MIN_SALES?you.emv-atRate(you,r,median(k.map(salePerOf(r)))):0};
/* The owner's own purchase since OH_OWN_SINCE (about two years before the January 1, 2026 value date) for less than
   the auditor's value is the strongest evidence an Ohio board accepts. Returns how far below the value it was. */
const OH_OWN_SINCE='2024-01-01';
const ownSaleGap=you=>you.price>0&&you.sale&&you.sale>=OH_OWN_SINCE?you.emv-you.price:0;
/* The owner's own purchase since OH_OWN_SINCE was ABOVE the value: the board or assessors will see it, so no offer
   (Will, December 15, 2026). */
const paidAbove=you=>ownSaleGap(you)<0;
/* The Ohio packet is for the tax year 2026 value (complaints January 1 to March 31, 2027). It is sold only where the
   county's data is confirmed to hold that year's values (index.json value_year), or an earlier value that carries into
   it because the county made no county-wide change that year (carried_into). Pass standsFor(county) as valueYear. */
const OH_TAX_YEAR=2026;
const standsFor=c=>c?c.carried_into||c.value_year||0:0;
/* Massachusetts: one switch for the state (MA_SELLING). Will switched it on December 10, 2026. The packet is for
   the fiscal MA_FY abatement season, so it is offered only in towns whose data already holds fiscal MA_FY values
   (valueYear = MA_FY - 1, the January 1 assessment date) AND whose application deadline is still ahead. The deadline
   is the due date of the first actual tax bill: February 1, 2027 where bills come four times a year, but last fall
   where they come twice a year (Cambridge's was November 18, 2026). MA_OPEN lists the towns ("county-slug/file")
   whose own site confirms quarterly bills; a town not on it is not sold in. Assessments of comparable homes are
   usable evidence in Massachusetts, alongside sales, so the offer shows when the home stands well above similar
   homes' assessments, or when the owner's own purchase or nearby sales point at least MA_MIN_GAP lower. */
const MA_SELLING=true,MA_FY=2027,MA_MIN_GAP=10000;
const MA_OPEN=['norfolk-ma/quincy','essex-ma/haverhill','plymouth-ma/hingham','bristol-ma/new-bedford','essex-ma/lynn',
  'middlesex-ma/natick','plymouth-ma/marshfield','norfolk-ma/needham','barnstable-ma/mashpee','middlesex-ma/tewksbury',
  'bristol-ma/seekonk','hampshire-ma/ware','franklin-ma/greenfield','middlesex-ma/townsend','worcester-ma/lunenburg',
  'essex-ma/saugus','essex-ma/swampscott','essex-ma/marblehead','middlesex-ma/boxborough','norfolk-ma/randolph',
  'norfolk-ma/franklin','bristol-ma/north-attleborough','worcester-ma/westminster','berkshire-ma/great-barrington',
  'norfolk-ma/brookline','worcester-ma/shrewsbury','essex-ma/beverly','bristol-ma/somerset',
  /* Added December 20, 2026: each town's own site says bills come four times a year (third quarter due February 1). */
  'nantucket-ma/nantucket','plymouth-ma/wareham','middlesex-ma/wakefield','bristol-ma/rehoboth','plymouth-ma/lakeville',
  'bristol-ma/acushnet','worcester-ma/charlton','dukes-ma/edgartown','worcester-ma/clinton','middlesex-ma/pepperell',
  'barnstable-ma/orleans','worcester-ma/harvard','worcester-ma/southborough','plymouth-ma/mattapoisett','worcester-ma/douglas',
  'norfolk-ma/cohasset','middlesex-ma/ayer','plymouth-ma/west-bridgewater','franklin-ma/orange','essex-ma/manchester-by-the-sea',
  'worcester-ma/boylston','norfolk-ma/dover','worcester-ma/hopedale','essex-ma/essex','middlesex-ma/ashby',
  'dukes-ma/west-tisbury'];
const MA_CLOSED={'middlesex-ma/cambridge':'November 18, 2026'};
const maTown=path=>String(path||'').replace(/\.json$/,'');
const maOpen=path=>MA_OPEN.includes(maTown(path)),maClosed=path=>MA_CLOSED[maTown(path)]||'';
/* New offers stop once the filing deadline has passed (the day itself still counts: a postmark that day is on time).
   The free check keeps working, and a packet already bought still opens: packet.html never asks sells().
   Dates are read on the East Coast clock, where these deadlines are set. Ohio: March 31 for every county's Board of
   Revision. Massachusetts: the first actual bill's due date, February 1, 2027 in every town on MA_OPEN (each one's own
   site confirmed it); put a town in MA_LAST_DAY if its date differs. */
const OH_LAST_DAY='2027-03-31',MA_LAST_DAY_ALL='2027-02-01',MA_LAST_DAY={};
/* The state guide: the application is due with the first actual bill, usually February 1 in quarterly towns, but if
   the actual bills go out after December 31 it is May 1 or 30 days after mailing, whichever is later. So the site
   states a fixed date only for a town whose own site gives its fiscal 2027 third-quarter due date (MA_DUE_VERIFIED);
   elsewhere it says "usually February 1" and points to the bill. Sales still stop after February 1 everywhere: a
   town that mailed late only has more time, never less. */
/* Checked December 15, 2026 on each town's own site: Great Barrington (tax page lists fiscal 2027 Q3 due Feb 1, 2027),
   Hingham ("Abatement Application Period: January 1st - February 1st, 2027"), Boxborough ("4:00 pm on February 1,
   2027"), Lynn (assessors' calendar: "Feb. 1, 2027 ... Abatement filing deadline"), Mashpee ("3rd Quarter due:
   February 1, 2027"). Checked December 20: West Bridgewater (collector's dates: "3rd Quarter: February 1, 2027"). The other on-sale towns had not posted a fiscal 2027 date yet. */
const MA_DUE_VERIFIED={'berkshire-ma/great-barrington':'February 1, 2027','plymouth-ma/hingham':'February 1, 2027',
  'middlesex-ma/boxborough':'February 1, 2027','essex-ma/lynn':'February 1, 2027','barnstable-ma/mashpee':'February 1, 2027',
  'plymouth-ma/west-bridgewater':'February 1, 2027'};
const maDue=path=>MA_DUE_VERIFIED[String(path||'').replace(/\.json$/,'')]||'';
const eastDay=now=>{try{const p=Object.fromEntries(new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now).map(x=>[x.type,x.value]));return `${p.year}-${p.month}-${p.day}`}catch{return now.toISOString().slice(0,10)}};
const before=(last,now)=>eastDay(now||new Date())<=last;
const maLastDay=path=>MA_LAST_DAY[maTown(path)]||MA_LAST_DAY_ALL;
const sellsMA=(r,you,valueYear,path,now)=>MA_SELLING&&maOpen(path)&&before(maLastDay(path),now)&&valueYear===MA_FY-1&&!paidAbove(you)&&(r.verdict==='over'||ownSaleGap(you)>=MA_MIN_GAP||r.located&&cleanSalesGap(you,r)>=MA_MIN_GAP);
const sells=(countySlug,state,r,you,valueYear,path,now)=>!!r&&state!=='CT'&&!['IL','TX','FL','NC','VA','WA','CO','PA','AZ','UT','OR','NV','WI','MI','MD','NE','NY','DC','TN','MO','OK','SC','GA','IA','MT','ID'].includes(state)&&(state==='MA'?sellsMA(r,you,valueYear,path,now):state==='OH'
  ?SELL_IN.includes(countySlug)&&before(OH_LAST_DAY,now)&&valueYear===OH_TAX_YEAR&&!paidAbove(you)&&(OWN_ONLY.includes(countySlug)?ownSaleGap(you)>=OH_MIN_GAP&&!oddSale(you):ownSaleGap(you)>=OH_MIN_GAP||r.located&&cleanSalesGap(you,r)>=OH_MIN_GAP)
  :SELLING&&r.verdict!=='fine'&&!r.unlike);
/* Whether the packet is on sale at all in this home's county or town today (the home's own numbers aside): decides
   whether the page's packet band shows the packet and price or only a deadline reminder. */
const sellsHere=(countySlug,state,valueYear,path,now)=>state==='MA'?MA_SELLING&&maOpen(path)&&before(maLastDay(path),now)&&valueYear===MA_FY-1
  :state==='OH'?SELL_IN.includes(countySlug)&&before(OH_LAST_DAY,now)&&valueYear===OH_TAX_YEAR:false;
/* Ad tracking. Off while ADS.id is empty. Fill in the Google Ads tag id (AW-...) and the label of each conversion
   action from Google Ads > Goals > Conversions. Only these three events go to Google: an address was checked, the
   buy button was shown, a paid packet opened (with the Stripe session id so a reload doesn't count twice). Never
   the address, the email or the home. */
const ADS={tag:'GTM-KTDBQF95',id:'',check:'',offer:'',purchase:''};
let gtagReady=false;
/* Google's tag, as Google Ads gave it. It loads on every page so Google can tie an ad click to a later purchase;
   Google counts a purchase when the paid packet page (/packet?paid=...) loads. */
function loadTag(){
  if(gtagReady||!ADS.tag||typeof document==='undefined')return;gtagReady=true;
  window.dataLayer=window.dataLayer||[];window.gtag=function(){dataLayer.push(arguments)};
  /* The footer promises the address and email never go to Google. The tag's settings in Google Ads turn on automatic
     collection of emails, phone numbers and addresses typed on the page ("enhanced conversions"), so tell the tag no:
     ad_user_data denied stops that, while ad clicks and the purchase are still counted with Google's cookie. */
  gtag('consent','default',{ad_storage:'granted',analytics_storage:'granted',ad_user_data:'denied',ad_personalization:'denied'});
  /* ADS.tag is a Tag Manager container (GTM-...), so it starts the way Google's own container snippet does. */
  dataLayer.push({'gtm.start':Date.now(),event:'gtm.js'});
  const s=document.createElement('script');s.async=true;s.src='https://www.googletagmanager.com/gtm.js?id='+ADS.tag;document.head.append(s);
  if(ADS.id){gtag('js',new Date());gtag('config',ADS.id)}
}
function track(kind,extra){
  if(!ADS.id||!ADS[kind]||typeof document==='undefined')return;
  loadTag();gtag('event','conversion',Object.assign({send_to:ADS.id+'/'+ADS[kind]},extra||{}));
}
/* A packet link with ?paid= waits until the server has confirmed the payment (packet.html calls loadTag then),
   so an unpaid or mistyped link is never counted as a sale. */
if(typeof location!=='undefined'&&!/[?&]paid=/.test(location.search))loadTag();
/* The ad's utm_ codes ride along to Stripe, so each payment shows which campaign and county it came from.
   Kept for this visit only; Stripe accepts letters, digits, - and _ (150 characters). */
const UTM=['utm_source','utm_medium','utm_campaign','utm_term','utm_content'];
function utmQuery(){
  if(typeof location==='undefined')return '';
  let saved={};try{saved=JSON.parse(sessionStorage.getItem('fac_utm')||'{}')}catch{}
  const q=new URLSearchParams(location.search);
  if(UTM.some(k=>q.get(k))){saved={};UTM.forEach(k=>{const v=(q.get(k)||'').replace(/[^A-Za-z0-9_-]/g,'_').slice(0,150);if(v)saved[k]=v});try{sessionStorage.setItem('fac_utm',JSON.stringify(saved))}catch{}}
  return Object.entries(saved).map(([k,v])=>'&'+k+'='+v).join('');
}
if(typeof location!=='undefined')utmQuery();
return {money,esc,median,FIELDS,toHome,norm,demoCity,miles,compare,compareNear,SELLING,PRICE,BUY_URL,SELL_IN,OWN_ONLY,OH_TAX_YEAR,MA_SELLING,MA_FY,MA_OPEN,maOpen,maClosed,standsFor,sells,sellsHere,salesGap,ownSaleGap,oddSale,cleanSalesGap,paidAbove,ADS,track,loadTag,utmQuery,maDue};
})();
if(typeof module!=='undefined')module.exports=FAC;
