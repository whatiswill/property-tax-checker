/* Cloudflare Pages Function: GET /api/packet-code
   Sends the packet code to the browser as a script, in one of two cases:
     ?sample=1          the sample packet (made-up homes), free for anyone
     ?check=1           a plain-text self-test of the Stripe key (shows nothing secret)
     ?session=cs_...    a real packet, only after Stripe confirms that Checkout Session was paid.
   Which home the packet is for comes from the session itself (client_reference_id, set by the checker
   before payment), so a paid session opens that one home and nothing else.
   Secrets (set in Cloudflare Pages > Settings > Variables and Secrets, never in the repo):
     STRIPE_KEY     a restricted Stripe key with read access to Checkout Sessions only
     PAYMENT_LINK   optional: the plink_... id of the $39 payment link, to accept only that link
     ALLOW_TEST     optional: "1" lets Stripe test-mode sessions through (previews only) */
import {PACKET_CODE} from '../../server/packet_code.js';

const js=(body,status=200)=>new Response(body,{status,headers:{'content-type':'application/javascript; charset=utf-8','cache-control':'private, no-store','x-robots-tag':'noindex'}});
const say=html=>js(`document.getElementById('msg').innerHTML=${JSON.stringify(html)};`);
const run=cfg=>js(`(()=>{${PACKET_CODE}
packetApp(FAC,${JSON.stringify(cfg)})})();${cfg.paid?'\nwindow.FAC_PAID=true;':''}`);

/* The checker packs "county|city file|parcel id" as hex, because Stripe allows only letters, digits, - and _ here. */
export function unpackHome(ref){
  if(!/^(?:[0-9a-f]{2}){5,100}$/.test(ref||''))return null;
  const text=new TextDecoder().decode(Uint8Array.from(ref.match(/../g),h=>parseInt(h,16)));
  const [county,file,pin,...rest]=text.split('|');
  if(rest.length||!/^[a-z0-9.-]+$/.test(county||'')||!/^[a-z0-9.-]+\.json$/.test(file||'')||!pin||county.includes('..')||file.includes('..'))return null;
  return {county,file,pin};
}

/* ?check=1 says, in plain words and without showing anything secret, whether the Stripe key is set and accepted. */
async function check(env){
  const text=t=>new Response(t+'\n',{headers:{'content-type':'text/plain; charset=utf-8','cache-control':'private, no-store','x-robots-tag':'noindex'}});
  if(!env.STRIPE_KEY)return text('No Stripe key found. Add the STRIPE_KEY secret in Cloudflare, then redeploy.');
  try{
    const r=await fetch('https://api.stripe.com/v1/checkout/sessions?limit=1',{headers:{authorization:'Bearer '+env.STRIPE_KEY}});
    if(r.ok)return text('Payment check is ready: Stripe accepted the key.');
    if(r.status===401)return text('Stripe did not recognise the key. Check that it was pasted in full.');
    if(r.status===403)return text('Stripe accepted the key, but it may not read Checkout Sessions. Set that permission to Read.');
    return text('Stripe answered with an unexpected error ('+r.status+'). Try again in a minute.');
  }catch{return text('Could not reach Stripe. Try again in a minute.')}
}

export async function onRequestGet({request,env}){
  const q=new URL(request.url).searchParams,session=q.get('session');
  if(q.get('check'))return check(env);
  if(!session)return run({home:null,label:'Sample packet · made-up homes',sampleState:q.get('state')==='oh'?'OH':q.get('state')==='ma'?'MA':'MN'});
  const back=' <a href="./">Check your address</a> or <a href="packet.html?sample=1">see a sample</a>.';
  if(!/^cs_(live|test)_[A-Za-z0-9]{10,200}$/.test(session))return say('That packet link is not valid.'+back);
  if(!env.STRIPE_KEY)return say('Packets are not on sale yet.'+back);
  let s;
  try{
    const r=await fetch('https://api.stripe.com/v1/checkout/sessions/'+session,{headers:{authorization:'Bearer '+env.STRIPE_KEY}});
    if(r.status===404)return say('We could not find that purchase.'+back);
    if(!r.ok)throw new Error('stripe '+r.status);
    s=await r.json();
  }catch{return say('We could not check your purchase just now. Please reload this page in a minute.')}
  const rightLink=env.PAYMENT_LINK?s.payment_link===env.PAYMENT_LINK:s.amount_total>=3900;
  if(s.payment_status!=='paid'||!rightLink||(!s.livemode&&env.ALLOW_TEST!=='1'))return say('That purchase has not been paid.'+back);
  const home=unpackHome(s.client_reference_id);
  if(!home)return say('Thank you, your payment went through, but we could not tell which home it was for. Please email <a href="mailto:hello@fairassessmentcheck.com">hello@fairassessmentcheck.com</a> with your address and we will send your packet.');
  return run({home,label:'Your packet · bookmark this page to open it again',paid:true});
}
