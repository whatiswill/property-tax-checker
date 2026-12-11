/* Cloudflare Pages Function: POST /api/lookup
   Notes which home was just checked, for the private property database (Will, Dec 11 2026). Kept only in the
   private R2 bucket through the ARCHIVE binding (Cloudflare Pages > Settings > Bindings > R2 bucket,
   variable name ARCHIVE, bucket property-archive). Without the binding it does nothing.
   What is kept: the home (county|city file|parcel id), the result, whether the packet was offered, the time, the
   visitor's rough area as Cloudflare sees it (country, state, city) and the ad campaign codes. Never the IP
   address, and nothing that names the visitor. */
const HOME=/^[a-z0-9.-]{1,60}\|[a-z0-9.-]{1,80}\.json\|[^|\s]{1,60}$/;

export async function onRequestPost({request,env}){
  const done=new Response(null,{status:204,headers:{'cache-control':'no-store'}});
  if(!env.ARCHIVE)return done;
  let b;try{b=await request.json()}catch{return done}
  if(!b||!HOME.test(b.home||''))return done;
  const cf=request.cf||{},now=new Date(),utm={};
  for(const [k,v] of Object.entries(b.utm||{}))if(/^utm_[a-z]{1,10}$/.test(k))utm[k]=String(v).slice(0,150);
  const rec={t:now.toISOString(),home:b.home,verdict:String(b.verdict||'').slice(0,20),pct:Number(b.pct)||null,
    offer:!!b.offer,country:cf.country||null,region:cf.region||null,city:cf.city||null,
    ref:(()=>{try{return new URL(request.headers.get('referer')||'').hostname}catch{return null}})(),utm};
  const key=`activity/lookups/${now.toISOString().slice(0,10)}/${now.getTime()}-${crypto.randomUUID().slice(0,8)}.json`;
  try{await env.ARCHIVE.put(key,JSON.stringify(rec),{httpMetadata:{contentType:'application/json'}})}catch{}
  return done;
}
