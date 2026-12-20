const {chromium}=require('playwright-core'), assert=require('node:assert/strict');
// Run with playwright-core and a loopback FrontierSight instance.
const url=process.argv[2]||'http://127.0.0.1:8799/';
assert.match(url,/^http:\/\/127[.]0[.]0[.]1:[0-9]+\/$/);
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true,args:['--disable-background-networking','--enable-unsafe-swiftshader','--disable-sync']});
 try{
  const p=await browser.newPage({viewport:{width:1360,height:1000}});
  p.setDefaultTimeout(32000);
  const api=[];
  await p.route('**/*',r=>{
    const u=new URL(r.request().url());
    if(u.origin!==new URL(url).origin)return r.abort();
    if(r.request().method()==='POST'&&!['/api/v2/scenes/demo','/api/v2/simulations/run','/api/v2/evidence/motion','/api/v2/counterfactuals/compare'].includes(u.pathname))return r.abort();
    return r.continue();
  })
  p.on('response',r=>{const u=new URL(r.url());if(u.pathname.startsWith('/api/v2/')){console.log('v2',u.pathname,r.status());api.push([u.pathname,r.status()])}});
  p.on('pageerror',e=>console.log('script error',e.name));
  try {
   await p.goto(url+'physical-intelligence',{waitUntil:'domcontentloaded'});
   await p.waitForSelector('#pi-object option[value="payload"]',{state:'attached'});
   await p.selectOption('#pi-object','payload');
   await p.locator('#pi-review').press('Enter');
   await p.locator('#pi-review-data').waitFor({state:'visible'});
   console.log(await p.locator('#pi-review-metrics').innerText());
   assert.match(await p.locator('#pi-review-metrics').innerText(),/4\.600 m/);
   assert.match(await p.locator('#pi-review-summary').textContent(),/extend forks/);
   const jump=p.getByRole('button',{name:/Jump to forks start/});
   await jump.press('Enter');
   assert.equal(await p.locator('#pi-clock').textContent(),'4.00 s');
   await p.getByRole('button',{name:/Jump to forks cruise/}).click();
   const data=JSON.parse(await p.locator('#pi-source').inputValue());
   assert.equal(data.coordinate_frame,'world_enu');
   assert.match(await p.locator('#pi-values').textContent(),/0\.325 m\/s/);
   const downloadPromise=p.waitForEvent('download');
   await p.click('#pi-review-save');
   const download=await downloadPromise;
   const report=JSON.parse(require('fs').readFileSync(await download.path(),'utf8'));
   assert.equal(report.object_id,'payload');
   assert.equal(report.simulation_only,true);
   await p.setViewportSize({width:375,height:812});
   const overflow=await p.locator('.pi-review').evaluate(e=>[e.getBoundingClientRect().right,e.scrollWidth-e.clientWidth]);
   console.log('mobile right, overflow',overflow);
   assert.ok(overflow[0]<=375 && overflow[1]<=1);
   await p.selectOption('#pi-object','forks');
   assert.ok(await p.locator('#pi-review-data').isHidden());
   await p.click('#pi-compare');
   await p.locator('#pi-status').filter({hasText:'Counterfactual recomputed'}).waitFor();
   await p.click('#pi-review');
   await p.locator('#pi-review-data').waitFor({state:'visible'});
   assert.match(await p.locator('#pi-review-status').innerText(),/^forks/);
   await p.click('#pi-run');
   await p.locator('#pi-review-data').waitFor({state:'hidden'});
   await p.waitForFunction(()=>!document.getElementById('pi-review').disabled);
   {
    await p.route('**/api/v2/evidence/motion',async route=>{
      const r=await route.fetch();
      await p.evaluate(()=>window.frontierPhysical.reset());
      await route.fulfill({response:r});
    });
    await p.click('#pi-review');
    await p.waitForFunction(()=>!document.getElementById('pi-review').disabled);
    assert.equal(await p.locator('#pi-review-rows tr').count(),0);
   }
   assert.ok(api.length>=5 && api.every(([path,status])=>status===200));
   console.log('browser checks passed','loopback');
  }catch(e){console.error(e.name,e.message.slice(0,350),await p.locator('#pi-status').textContent({timeout:1000}).catch(()=>''),await p.locator('#pi-values').textContent({timeout:1000}).catch(()=>''));process.exitCode=1;}
 }finally{await browser.close();}
})()
