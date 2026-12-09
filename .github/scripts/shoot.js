const {chromium}=require('playwright');
(async()=>{
  const b=await chromium.launch();
  for(const [name,q] of [['oh','1030 Highland'],['mn','100 Belmont']]){
    const p=await b.newPage({viewport:{width:390,height:844},deviceScaleFactor:2,userAgent:'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) fairassessmentcheck screenshot'});
    await p.goto('http://localhost:8765/');await p.waitForTimeout(1000);
    await p.fill('#addr',q);await p.waitForTimeout(1500);await p.click('#sug li[data-i="0"]');
    await p.waitForTimeout(6000);
    const dot=p.locator('#map circle.c').nth(3);if(await dot.count())await dot.dispatchEvent("click");
    await p.waitForTimeout(500);
    await p.locator('.stripbox').screenshot({path:`mockups/shots/${name}-map.png`});
    await p.close();
  }
  await b.close();
})();
