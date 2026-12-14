// Optional browser smoke test. Supply Playwright and a Chromium executable (CHROME_PATH).
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const fs = require('node:fs/promises');
const {chromium} = require('playwright');

async function check(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('request', request => {
    if (request.url().startsWith('http')) errors.push('Unexpected network dependency');
  });
  await page.goto(pathToFileURL(path.resolve('docs/index.html')).href);
  const get = id => page.locator('#'+id);
  await page.waitForFunction(()=>document.querySelector('video').readyState>=2, null, {timeout:10000});
  const media=await get('recording').evaluate(v=>[v.videoWidth,v.videoHeight,v.duration,v.muted,v.paused]);
  assert.deepEqual(media.slice(0,2),[504,840]);
  assert.ok(Math.abs(media[2]-29.73)<.01);
  assert.deepEqual(media.slice(3),[false,true]);
  for (const width of [320,390,768,1200,1440]) {
    await page.setViewportSize({width,height:840});
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), width);
    assert.ok(await get('recording').isVisible());
    const button=page.locator('[data-compare]:visible');
    await button.click();
    assert.ok(await get('comparison').isVisible());
    assert.deepEqual(await page.locator('#comparison img').evaluateAll(images=>images.map(im=>im.naturalWidth)),[2260,2160]);
    await get('close').click();
  }
  for (const [i,count] of [1,43,45,40].entries()) {
    await page.locator('[data-mode="'+i+'"]').click();
    assert.equal(await get('count').innerText(),String(count).padStart(2,'0')+' 段');
  }
  await get('toggle').click();
  await page.waitForFunction(() => Number(document.getElementById('scrub').value) > 0.2);
  await get('sound').click();
  assert.equal(await get('recording').evaluate(v=>v.muted),true);
  await page.keyboard.press('m');
  assert.equal(await get('recording').evaluate(v=>v.muted),false);
  await get('toggle').click();
  assert.equal(await get('toggle').getAttribute('aria-label'),'播放');
  await get('two').click();
  await page.waitForFunction(() => document.querySelector('video').currentTime > 18.5);
  assert.ok(await page.evaluate(()=>Math.abs(document.querySelector('video').currentTime-
    Number(document.getElementById('scrub').value))<.12));
  await get('toggle').click();
  assert.equal(await get('recording').evaluate(v=>v.paused),true);
  await get('speed').click();
  assert.equal(await get('speed').innerText(),'2×');
  assert.equal(await get('recording').evaluate(v=>v.playbackRate),2);
  await seek(page,29.6);
  assert.equal(await get('slope').innerText(),'失去观测');
  await get('expandBtn').click();
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('body').getAttribute('class'),'');
  await get('all').click();
  const event = page.waitForEvent('download');
  await get('download').click();
  const file = await event;
  assert.ok((await fs.readFile(await file.path(),'utf8')).includes('<polyline'));
  // Stub out the clipboard so the test never overwrites personal clipboard contents.
  await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{
    value:{writeText:async text=>{window.captured=text;}}
  }));
  for(const selector of ['raw','choice']){
    await page.locator('[data-copy="'+selector+'"]').click();
    const actual=await page.evaluate(()=>window.captured);
    assert.ok(actual && (await get(selector).innerText()).startsWith(actual));
  }
  await get('details').click();
  assert.equal(await page.locator('#variants tr').count(),3);
  assert.equal(await page.locator('.truth').isVisible(),false);
  await page.locator('summary').click();
  assert.equal(await page.locator('.truth').isVisible(),true);
  await get('close').click();
  await get('explain').click();
  assert.ok(await get('method').isVisible());
  await page.keyboard.press('Escape');
  assert.deepEqual(errors,[]);
  console.log('Responsive layout, recording sync, sound controls, photo, comparisons, export and offline loading passed.');
}
async function seek(page,t) {
  await page.locator('#scrub').evaluate((el,time)=>{
    el.value=time;el.dispatchEvent(new Event('input'));
  },t);
  await page.waitForFunction(time=>{
    const v=document.querySelector('video');
    return !v.seeking && v.readyState>=2 && Math.abs(v.currentTime-time)<.02;
  },t);
}

// Optional deterministic frames, from the actual app, for the README loop.
async function capture(page) {
  const dir=path.resolve('outputs/inktrace_frames');
  await fs.mkdir(dir,{recursive:true});
  await page.setViewportSize({width:1200,height:872});
  await page.reload();
  await page.waitForTimeout(150);
  let i=0;
  async function snap(count=1) {
    const height=await page.locator('.results').evaluate(el=>Math.ceil((el.getBoundingClientRect().bottom+10)/2)*2);
    const frame=await page.screenshot({clip:{x:0,y:0,width:1200,height}});
    while(count--) await fs.writeFile(path.join(dir,String(i++).padStart(4,'0')+'.png'),frame);
  }
  await snap(10);
  for (let mode=0;mode<3;mode++) {
    await page.locator('[data-mode="'+mode+'"]').click();
    await page.waitForTimeout(220);
    await snap(12);
  }
  await page.locator('[data-mode="3"]').click();
  await page.waitForTimeout(220);
  // Shorten long pauses in the preview only. Interactive playback preserves all timestamps.
  for (const [start,end,n] of [[1.1,4.1,15],[4.1,7.2,4],[7.2,8.3,7],[8.3,10.4,4],
    [10.4,13.2,15],[13.2,18.4,7],[18.4,22,20],[22,26.6,25]]) {
    for(let j=0;j<n;j++) {await seek(page,start+(end-start)*j/n);await snap();}
  }
  await page.locator('#all').click();await snap(18);
  console.log(i+' frames written');
}
(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.CHROME_PATH,
    args:['--disable-background-networking','--disable-default-apps']});
  try {
    const page=await browser.newPage({reducedMotion:'reduce'});
    await check(page);
    if(process.argv.includes('--capture')) await capture(page);
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
