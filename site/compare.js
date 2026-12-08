/* Shared by the checker (index.html) and the appeal packet (packet.html), so both always show the same numbers. */
const FAC=(()=>{
const money=n=>'$'+Math.round(n).toLocaleString('en-US');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const median=a=>{const s=[...a].sort((x,y)=>x-y),m=s.length>>1;return s.length?(s.length%2?s[m]:(s[m-1]+s[m])/2):0};
const FIELDS=['pin','addr','sqft','year','emv','tax','type','sale','price','lat','lon'];
const toHome=r=>Object.fromEntries(FIELDS.map((k,i)=>[k,r[i]]));
const norm=s=>String(s).toUpperCase().replace(/[.,#]/g,' ').replace(/\b(STREET)\b/g,'ST').replace(/\b(AVENUE)\b/g,'AVE').replace(/\b(LANE)\b/g,'LN').replace(/\b(COURT)\b/g,'CT').replace(/\b(DRIVE)\b/g,'DR').replace(/\b(ROAD)\b/g,'RD').replace(/\bCIRCLE\b/g,'CIR').replace(/\bTRAIL\b/g,'TRL').replace(/\bPLACE\b/g,'PL').replace(/\bBOULEVARD\b/g,'BLVD').replace(/\bPARKWAY\b/g,'PKWY').replace(/\bTERRACE\b/g,'TER').replace(/\bNORTHEAST\b/g,'NE').replace(/\bNORTHWEST\b/g,'NW').replace(/\bSOUTHEAST\b/g,'SE').replace(/\bSOUTHWEST\b/g,'SW').replace(/\bNORTH\b/g,'N').replace(/\bSOUTH\b/g,'S').replace(/\bEAST\b/g,'E').replace(/\bWEST\b/g,'W').replace(/\bSAINT\b/g,'ST').replace(/\s+/g,' ').trim();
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
function compare(you,homes){
  const near=(pct,yrs)=>homes.filter(h=>h.pin!==you.pin&&h.type===you.type&&Math.abs(h.sqft-you.sqft)<=you.sqft*pct&&Math.abs(h.year-you.year)<=yrs);
  let comps=near(.2,15);if(comps.length<8)comps=near(.3,25);if(comps.length<5)return null;
  /* Prefer the closest similar homes: same neighbourhood beats same city. */
  const located=!!(you.lat&&you.lon);let radius=0;
  if(located){
    comps=comps.filter(h=>h.lat&&h.lon);comps.forEach(h=>h.mi=miles(you,h));comps.sort((a,b)=>a.mi-b.mi);
    comps=comps.slice(0,25);if(comps.length<5)return null;radius=comps[comps.length-1].mi;
  }
  const p=h=>h.emv/h.sqft,yp=p(you),ps=comps.map(p);
  const pct=ps.filter(x=>x<yp).length/ps.length;
  const mid=median(ps),typical=mid*you.sqft,gap=you.emv-typical;
  const cutoff=new Date();cutoff.setMonth(cutoff.getMonth()-24);
  const sold=comps.filter(h=>h.price>0&&h.sale&&new Date(h.sale+'T12:00')>=cutoff);
  const saleMid=sold.length>=3?median(sold.map(h=>h.price/h.sqft)):0;
  const rate=you.tax>0?you.tax/you.emv:0.0115;
  const verdict=pct>=0.75&&gap>=10000?'over':pct>=0.5&&gap>0?'some':'fine';
  if(!located)comps.sort((a,b)=>Math.abs(a.sqft-you.sqft)+Math.abs(a.year-you.year)*20-(Math.abs(b.sqft-you.sqft)+Math.abs(b.year-you.year)*20));
  return {located,radius,comps,ps,yp,pct,mid,typical,gap,sold,saleMid,rate,verdict};
}
/* The paid review packet. SELLING stays false until Will says go: while it is false the checker shows no
   buy button and packet.html is an unlinked draft. BUY_URL is the Stripe Payment Link ($39, one time); after
   payment Stripe sends the buyer to packet.html?paid=<checkout session id>. There is no server, so the unlock
   is on the honour system: it keeps honest buyers honest, it does not stop someone determined. */
const SELLING=false,PRICE='$39',BUY_URL='https://buy.stripe.com/9B614m4e78We6d12KY5Rm00';
return {money,esc,median,FIELDS,toHome,norm,demoCity,miles,compare,SELLING,PRICE,BUY_URL};
})();
if(typeof module!=='undefined')module.exports=FAC;
