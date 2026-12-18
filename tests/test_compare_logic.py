"""Runs site/compare.js in Node: offer deadlines and the comparison across town files."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def run(js: str):
    code = f"const FAC=require({json.dumps(str(ROOT / 'site' / 'compare.js'))});(async()=>{{{js}}})().catch(e=>{{console.error(e);process.exit(1)}})"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_offers_stop_after_the_deadline_day():
    got = run("""
      const sale={price:200000,sqft:2000,emv:220000},r={verdict:'over',located:true,sold:[sale,sale,sale],saleMid:100},you={emv:400000,sqft:2000,price:0,sale:''};
      const at=d=>new Date(d);
      console.log(JSON.stringify({
        maLast:FAC.sells('berkshire-ma','MA',r,you,2026,'berkshire-ma/great-barrington.json',at('2027-02-01T23:30:00-05:00')),
        maAfter:FAC.sells('berkshire-ma','MA',r,you,2026,'berkshire-ma/great-barrington.json',at('2027-02-02T09:00:00-05:00')),
        ohLast:FAC.sells('franklin-oh','OH',r,you,2026,'franklin-oh/bexley.json',at('2027-03-31T20:00:00-04:00')),
        ohAfter:FAC.sells('franklin-oh','OH',r,you,2026,'franklin-oh/bexley.json',at('2027-04-01T08:00:00-04:00'))}));
    """)
    assert got == {"maLast": True, "maAfter": False, "ohLast": True, "ohAfter": False}


def test_offer_ignores_odd_sales_and_owners_who_paid_more():
    got = run("""
      const near={price:330000,sqft:2000,emv:340000},odd={price:40000,sqft:2000,emv:300000};
      const r={verdict:'fine',located:true,sold:[near,near,odd],saleMid:165},you={emv:350000,sqft:2000,price:0,sale:''};
      const r2={...r,sold:[near,near,near,{price:100000,sqft:2000,emv:330000}]};
      const sell=(rr,yy)=>FAC.sells('franklin-oh','OH',rr,yy,2026,'franklin-oh/bexley.json',new Date('2027-01-15T12:00:00-05:00'));
      const cheap={price:300000,sqft:2000,emv:310000};const r3={...r,sold:[cheap,cheap,cheap],saleMid:150};
      console.log(JSON.stringify({odd:sell(r,you),clean:sell(r3,you),paidMore:sell(r3,{...you,price:380000,sale:'2025-05-01'}),
        ownLower:sell({...r,sold:[]},{...you,price:300000,sale:'2025-05-01'})}));
    """)
    assert got == {"odd": False, "clean": True, "paidMore": False, "ownLower": True}


def test_comparison_reaches_across_a_town_line_in_the_same_county():
    got = run("""
      /* Town A: the subject on its east edge, similar homes far to the west. Town B: similar homes just east of it. */
      const h=(pin,lon,emv)=>({pin,addr:pin+' MAIN ST',sqft:1500,year:1990,emv,tax:0,type:'single family',sale:'',price:0,lat:45,lon});
      const you=h('you',-93.000,300000);
      const a=[you,...Array.from({length:30},(_,i)=>h('a'+i,-93.10-i*0.002,300000))];
      const b=Array.from({length:30},(_,i)=>h('b'+i,-92.995+i*0.0005,150000));
      const c=Array.from({length:30},(_,i)=>h('c'+i,-92.995+i*0.0005,150000));
      const boxes={'a.json':[45,-93.2,45,-93.0,'x-co','A'],'b.json':[45,-92.995,45,-92.98,'x-co','B'],'c.json':[45,-92.995,45,-92.98,'other','C']};
      const files={'x-co/b.json':b,'x-co/c.json':c},asked=[];
      const load=p=>{asked.push(p);return files[p]};
      const alone=FAC.compare(you,a),near=await FAC.compareNear(you,'x-co/a.json',a,load,boxes);
      console.log(JSON.stringify({alone:alone.radius>4,near:near.radius<1,asked,towns:[...new Set(near.comps.map(x=>x.town||''))],
        cached:b[0].town===undefined}));
    """)
    assert got == {"alone": True, "near": True, "asked": ["x-co/b.json"], "towns": ["B"], "cached": True}


def test_comparison_without_boxes_is_unchanged():
    got = run("""
      const h=(pin,lon)=>({pin,addr:pin+' MAIN ST',sqft:1500,year:1990,emv:300000,tax:0,type:'single family',sale:'',price:0,lat:45,lon});
      const homes=Array.from({length:30},(_,i)=>h('a'+i,-93-i*0.001));
      const r1=FAC.compare(homes[0],homes),r2=await FAC.compareNear(homes[0],'x/a.json',homes,()=>[],null);
      console.log(JSON.stringify(r1.radius===r2.radius&&r1.comps.length===r2.comps.length));
    """)
    assert got is True


def test_rural_home_looks_next_door_even_when_its_own_file_reaches_far():
    got = run("""
      const h=(pin,lat,emv)=>({pin,addr:pin+' RD',sqft:2000,year:1980,emv,tax:0,type:'single family',sale:'',price:0,lat,lon:-79});
      const you=h('you',37.0,300000);
      const own=[you,...Array.from({length:25},(_,i)=>h('a'+i,37.0+0.3+i*0.01,300000))];   /* 20+ miles north */
      const next=Array.from({length:25},(_,i)=>h('b'+i,36.99-i*0.001,200000));               /* just south */
      const boxes={'a.json':[37.0,-79,37.6,-79,'co','A'],'b.json':[36.96,-79,36.99,-79,'co','B']};
      const before=FAC.compare(you,own),after=await FAC.compareNear(you,'co/a.json',own,p=>({'co/b.json':next})[p],boxes);
      console.log(JSON.stringify({before:before.radius>15,after:after.radius<3,n:after.comps.length}));
    """)
    assert got == {"before": True, "after": True, "n": 25}


def test_land_is_left_out_and_lots_match_where_known():
    got = run("""
      /* The subject: a small house on a valuable lot. Neighbours: bigger houses on the same land value, some on big lots. */
      const h=(pin,sqft,emv,land,acres,lon)=>({pin,addr:pin+' MAIN ST',sqft,year:1950,emv,tax:0,type:'single family',sale:'',price:0,lat:42,lon,land,acres});
      const you=h('you',900,520000,300000,0.12,-71.000);
      const near=Array.from({length:30},(_,i)=>h('n'+i,880+i*8,500000+i*1000,300000,0.11+(i%3)*0.01,-71.001-i*0.0005));
      const big=Array.from({length:10},(_,i)=>h('b'+i,900,900000,700000,3.2,-71.0002-i*0.0001));
      const r=FAC.compare(you,[you,...near,...big]);
      const plain=FAC.compare({...you,land:0,acres:0},[you,...near,...big].map(x=>({...x,land:0,acres:0})));
      console.log(JSON.stringify({basis:r.basis,lot:r.lot,bigUsed:r.comps.some(c=>c.pin[0]==='b'),typical:Math.round(r.typical),
        landBack:Math.round(r.typical-r.mid*you.sqft),plainBasis:plain.basis,plainLot:plain.lot}));
    """)
    assert got["basis"] == "building" and got["lot"] is True and got["bigUsed"] is False
    assert got["landBack"] == 300000
    assert got["plainBasis"] == "total" and got["plainLot"] is False


def test_over_waits_when_recent_sales_say_higher():
    got = run("""
      const h=(pin,sqft,emv,price,lon)=>({pin,addr:pin+' ELM ST',sqft,year:1990,emv,tax:0,type:'single family',sale:price?'2026-06-01':'',price,lat:40,lon,land:0,acres:0});
      const you=h('you',1500,400000,0,-83);
      const comps=Array.from({length:20},(_,i)=>h('c'+i,1500,300000,i<4?420000:0,-83.001-i*0.0003));
      const r=FAC.compare(you,[you,...comps]);
      console.log(JSON.stringify({verdict:r.verdict,salesSayHigher:r.salesSayHigher}));
    """)
    assert got == {"verdict": "some", "salesSayHigher": True}


def test_condition_grade_and_land_location_pick_like_homes():
    got = run("""
      /* The subject: an average-condition house on an ordinary lot. Next street over: lakefront lots (land worth 3x)
         and a few homes in excellent condition with a high grade. Neither group should be picked. */
      const h=(pin,cond,grade,land,lon,eff)=>({pin,addr:pin+' LAKE RD',sqft:1500,year:1960,emv:250000+land,tax:0,type:'single family',
        sale:'',price:0,lat:41,lon,land,acres:0.25,cond,grade,eff:eff||0});
      const you=h('you',4,9,50000,-82.000);
      const like=Array.from({length:30},(_,i)=>h('n'+i,4+(i%2),9,48000+i*200,-82.001-i*0.0004));
      const lake=Array.from({length:10},(_,i)=>h('l'+i,4,9,150000,-82.0002-i*0.0001));
      const fancy=Array.from({length:10},(_,i)=>h('x'+i,7,15,50000,-82.0003-i*0.0001,2020));
      const r=FAC.compare(you,[you,...like,...lake,...fancy]);
      /* A file without condition data falls back to size and age only. */
      const bare=[you,...like,...fancy].map(x=>({...x,cond:0,grade:0}));
      const b=FAC.compare(bare[0],bare);
      console.log(JSON.stringify({lake:r.comps.some(c=>c.pin[0]==='l'),fancy:r.comps.some(c=>c.pin[0]==='x'),
        cond:r.match.cond,grade:r.match.grade,land:r.match.land,bareCond:b.match.cond,bareFancy:b.comps.some(c=>c.pin[0]==='x')}));
    """)
    assert got["lake"] is False and got["fancy"] is False
    assert got["cond"] and got["grade"] and got["land"]
    assert got["bareCond"] is False and got["bareFancy"] is True


def test_condition_is_set_aside_when_it_would_reach_far_away():
    got = run("""
      const h=(pin,cond,lon)=>({pin,addr:pin+' OAK ST',sqft:1500,year:1960,emv:300000,tax:0,type:'single family',sale:'',price:0,
        lat:41,lon,land:0,acres:0,cond,grade:0,eff:0});
      const you=h('you',6,-82.000);
      /* 40 nearby homes are all average; the only very-good ones are ~10 miles away. */
      const near=Array.from({length:40},(_,i)=>h('n'+i,4,-82.001-i*0.0003));
      const far=Array.from({length:30},(_,i)=>h('f'+i,6,-82.2-i*0.0003));
      const r=FAC.compare(you,[you,...near,...far]);
      console.log(JSON.stringify({cond:r.match.cond,far:r.comps.some(c=>c.pin[0]==='f')}));
    """)
    assert got == {"cond": False, "far": False}


def test_far_above_its_neighbours_is_hard_to_compare_not_over():
    got = run("""
      const h=(pin,sqft,emv,lon)=>({pin,addr:pin+' GULF DR',sqft,year:1960,emv,tax:0,type:'single family',sale:'',price:0,lat:26,lon,land:0,acres:0});
      const you=h('you',1500,2500000,-81.8);
      const comps=Array.from({length:20},(_,i)=>h('c'+i,1500,600000+i*5000,-81.801-i*0.0003));
      const r=FAC.compare(you,[you,...comps]);
      console.log(JSON.stringify({verdict:r.verdict,unlike:r.unlike,sells:FAC.sells('x-mn','MN',r,you,2026,'x',new Date())}));
    """)
    assert got["unlike"] is True and got["verdict"] != "over" and got["sells"] is False


def test_without_land_values_over_needs_sales_to_agree():
    got = run("""
      const h=(pin,emv,price,lon)=>({pin,addr:pin+' PINE ST',sqft:1500,year:1980,emv,tax:0,type:'single family',sale:price?'2026-05-01':'',price,lat:30,lon,land:0,acres:0});
      const you=h('you',450000,0,-95);
      const quiet=Array.from({length:20},(_,i)=>h('c'+i,330000+i*1000,0,-95.001-i*0.0003));
      const sold=Array.from({length:20},(_,i)=>h('c'+i,330000+i*1000,i<4?340000:0,-95.001-i*0.0003));
      const a=FAC.compare(you,[you,...quiet]),b=FAC.compare(you,[you,...sold]);
      console.log(JSON.stringify({noSales:a.verdict,withSales:b.verdict}));
    """)
    assert got == {"noSales": "some", "withSales": "over"}


def test_condos_do_not_switch_the_lot_match_off_for_houses():
    got = run("""
      const h=(pin,type,acres,lon)=>({pin,addr:pin+' BAY ST',sqft:1500,year:1950,emv:500000,tax:0,type,sale:'',price:0,lat:42,lon,land:200000,acres});
      const you=h('you','single family',0.2,-71);
      const houses=Array.from({length:30},(_,i)=>h('h'+i,'single family',0.15+(i%4)*0.03,-71.001-i*0.0003));
      const condos=Array.from({length:40},(_,i)=>h('k'+i,'condo',0,-71.002-i*0.0003));
      console.log(JSON.stringify({lot:FAC.compare(you,[you,...houses,...condos]).lot}));
    """)
    assert got == {"lot": True}
