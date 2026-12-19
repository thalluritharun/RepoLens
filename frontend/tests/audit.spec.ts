import {test,expect} from '@playwright/test';
import report from './report.json';
import methodology from './methodology.json';

test.beforeEach(async({page})=>{
 let submitted=false,deleted=false,polls=0;
 const scan={id:'fixture-scan',repository:report.repository,created:1700000000,status:'partial',score:report.score,error:null,report};
 await page.route('**/api/**',async route=>{
  const request=route.request(),url=new URL(request.url()),path=url.pathname;
  if(path==='/api/methodology')return route.fulfill({json:methodology});
  if(path==='/api/ai/status')return route.fulfill({json:{available:false}});
  if(request.method()==='POST'){
   if(request.postDataJSON().url.includes('invalid'))return route.fulfill({status:422,json:{detail:'Enter a public GitHub repository root URL.'}});
   submitted=true;return route.fulfill({status:202,json:{id:scan.id,status:'queued'}});
  }
  if(request.method()==='DELETE'){deleted=true;return route.fulfill({status:204})}
  if(path.endsWith('/export'))return route.fulfill({json:report,headers:{'content-disposition':'attachment; filename="audit.json"'}});
  if(path==='/api/scans')return route.fulfill({json:submitted&&!deleted?[scan]:[]});
  return route.fulfill({json:polls++===0?{...scan,status:'fetching',report:null}:scan});
 });
});

test('empty workspace and methodology',async({page})=>{
 const errors:string[]=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('/');
 await expect(page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/})).toBeEnabled();
 await expect(page.getByRole('heading',{name:'Your repository, explained.'})).toBeVisible();
 await page.getByRole('button',{name:'How scoring works'}).click();
 await expect(page.getByRole('dialog')).toContainText('possible score range of 60');
 await expect(page.getByRole('dialog')).toContainText('Language and repository coverage');
 await expect(page.getByRole('dialog')).toContainText('multi-ecosystem-v2');
 await page.locator('.method-category summary').filter({hasText:'Environment'}).click();
 await expect(page.getByRole('dialog')).toContainText('ENV02');
 await page.getByRole('button',{name:'Close methodology'}).focus();
 await page.keyboard.press('Shift+Tab');
 await expect(page.getByRole('button',{name:'Back to the audit'})).toBeFocused();
 await page.keyboard.press('Tab');
 await expect(page.getByRole('button',{name:'Close methodology'})).toBeFocused();
 await page.screenshot({path:'test-results/methodology-desktop.png',fullPage:true});
 await page.keyboard.press('Escape');
 await expect(page.getByRole('dialog')).toHaveCount(0);
 await page.screenshot({path:'test-results/desktop-empty.png',fullPage:true});
 expect(errors).toEqual([]);
});

test('submit, progress, evidence, filters, export, and delete',async({page})=>{
 await page.goto('/');
 await page.getByLabel('GitHub repository URL').fill('https://github.com/example/research-demo');
 await page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/}).click();
 await expect(page.getByText('Inspecting example/research-demo')).toBeVisible();
 await expect(page.getByRole('heading',{name:'Findings & evidence'})).toBeVisible({timeout:10000});
 await page.locator('summary').filter({hasText:'Does the project have a README?'}).click();
 await expect(page.locator('.evidence pre').first()).toContainText('<img src=x');
 expect(await page.evaluate(()=>Boolean((window as Window & {pwned?:boolean}).pwned))).toBe(false);
 await page.evaluate(()=>window.scrollTo(0,0));
 await page.screenshot({path:'test-results/desktop-report.png',fullPage:true});
 await page.getByRole('button',{name:'Issues',exact:true}).click();
 await expect(page.locator('.finding')).toHaveCount(2);
 await page.getByLabel('Filter category').selectOption('Environment');
 await expect(page.locator('.finding')).toHaveCount(2);
 const download=page.waitForEvent('download');await page.getByRole('button',{name:'JSON',exact:true}).click();
 expect((await download).suggestedFilename()).toContain('.json');
 const deleteReport=page.getByRole('button',{name:'Delete report',exact:true});
 page.once('dialog', dialog=>dialog.dismiss());
 await deleteReport.click();
 await expect(deleteReport).toBeVisible();
 page.once('dialog', dialog=>dialog.accept());
 await deleteReport.click();
 await expect(deleteReport).toHaveCount(0);
 await page.getByRole('button',{name:/Scan history/}).click();
 await expect(page.locator('.history-row')).toHaveCount(0);
});

test('actionable submission error',async({page})=>{
 await page.goto('/');await page.getByLabel('GitHub repository URL').fill('https://invalid.test/owner/repo');
 await page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/}).click();
 await expect(page.locator('.error[role=alert]')).toContainText('public GitHub');
 await expect(page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/})).toBeEnabled();
});

test('mobile report fits the viewport',async({page})=>{
 await page.setViewportSize({width:390,height:844});await page.goto('/');
 await page.getByLabel('GitHub repository URL').fill('https://github.com/example/research-demo');
 await page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/}).click();
 await expect(page.getByRole('heading',{name:'Findings & evidence'})).toBeVisible({timeout:10000});
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
 await page.screenshot({path:'test-results/mobile-report.png',fullPage:true});
});


test('null scores and history render without mojibake',async({page})=>{
 const emptyReport={...report,score:null,coverage:null,possible_max:null,categories:Object.fromEntries(Object.keys(report.categories).map(k=>[k,{score:null,coverage:null,possible_max:null,provisional:true}]))};
 await page.route('**/api/scans/fixture-scan',route=>route.fulfill({json:{id:'fixture-scan',repository:report.repository,created:1700000000,status:'partial',score:null,error:null,report:emptyReport}}));
 await page.goto('/');await page.getByLabel('GitHub repository URL').fill('https://github.com/example/research-demo');
 await page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/}).click();
 await expect(page.getByRole('heading',{name:'Findings & evidence'})).toBeVisible();
 const benchmark=page.getByRole('region',{name:'Reproducibility readiness'});
 await expect(benchmark.getByRole('heading',{name:'Unscored'})).toBeVisible();
 await expect(benchmark.getByText('N/A',{exact:true})).toBeVisible();
 await expect(benchmark.locator('[aria-current]')).toHaveCount(0);
 await expect(page.locator('.category').first()).toContainText('N/A');
 expect(await page.locator('body').innerText()).not.toMatch(/[\u00e2][\u20ac]|\u00c2\u00b7|\ufffd/);
 await page.getByRole('button',{name:/Scan history/}).click();
 await expect(page.locator('.history-panel')).toContainText("browser's session cookie");
 expect(await page.locator('body').innerText()).not.toMatch(/\u00e2\u20ac|\u00c2\u00b7|\ufffd/);
 await page.screenshot({path:'test-results/history-encoding.png',fullPage:true});
});

test('detailed methodology is usable on mobile',async({page})=>{
 await page.setViewportSize({width:390,height:844});await page.goto('/');
 await page.getByRole('button',{name:'How scoring works'}).click();
 await expect(page.getByRole('dialog')).toContainText('Universal baseline');
 await expect(page.getByRole('dialog')).toContainText('All remaining languages');
 await expect(page.getByRole('dialog')).toContainText('When a check does not apply');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
 await page.screenshot({path:'test-results/methodology-mobile.png',fullPage:true});
 await page.getByRole('button',{name:'Back to the audit'}).click();
 await expect(page.getByRole('dialog')).toHaveCount(0);
});


test('AI review adds explanations to the matching check',async({page})=>{
 const previousError='The previous generation timed out.';
 const saved={id:'fixture-scan',repository:report.repository,status:'partial',score:report.score,
  created:1700000000,error:null,report:{...report,ai_error:previousError}};
 await page.route('**/api/scans/fixture-scan',route=>route.fulfill({json:saved}));
 let finishReview!:()=>void;
 const pending=new Promise<void>(resolve=>{finishReview=resolve});
 await page.route('**/api/ai/status',route=>route.fulfill({json:{available:true}}));
 await page.route('**/api/scans/fixture-scan/ai',async route=>{
  await pending;
  await route.fulfill({json:{model:'test-model',installation_guide:{steps:[{title:'Install packages',instruction:'Use the project lockfile.',source:'README.md',line:4,url:'https://github.com/example/research-demo/blob/abc/README.md#L4',command:'npm ci',origin:'inferred',stage:'dependencies',directory:'web'}],gaps:['Runtime version undocumented.']},findings:[
  {rule_id:'ENV02',explanation:'The dependency list leaves some versions open.',suggestion:'Add a version constraint to each listed dependency.'},
 ]}})});
 await page.goto('/');
 await page.getByLabel('GitHub repository URL').fill('https://github.com/example/research-demo');
 await page.getByRole('button',{name:/^(Audit repository|Run AI-assisted audit)$/}).click();
 await expect(page.getByText(previousError)).toBeVisible();
 const shortcut=page.getByRole('link',{name:'Open installation guide'});
 await expect(shortcut).toHaveCount(0);
 await page.getByRole('button',{name:'Generate AI review',exact:true}).click();
 await expect(page.getByRole('status')).toContainText('Preparing your review');
 await expect(page.getByText(previousError)).toHaveCount(0);
 finishReview();
 await expect(shortcut).toBeVisible();
 for (const width of [390,1280]) {
  await page.setViewportSize({width,height:800});
  await page.evaluate(()=>window.scrollTo(0,0));
  await expect(shortcut).toBeInViewport({ratio:1});
  await shortcut.focus();
  await page.keyboard.press('Enter');
  const heading=page.locator('#installation-guide-heading');
  await expect(heading).toBeFocused();
  await expect(heading).toBeInViewport({ratio:1});
 }
 const viewReport=page.getByRole('button',{name:'View AI report'});
 await viewReport.click();
 const reader=page.getByRole('dialog');
 const readerShortcut=reader.getByRole('button',{name:'Installation guide',exact:true});
 await expect(readerShortcut).toBeInViewport();
 await readerShortcut.click();
 await expect(reader.locator('#reader-guide-heading')).toBeFocused();
 await expect(reader.locator('#reader-guide-heading')).toBeInViewport();
 await reader.getByRole('button',{name:'Overview',exact:true}).click();
 await expect(reader.getByRole('heading',{name:'At a glance'})).toBeVisible();
 await expect(reader.getByRole('region',{name:'Reproducibility readiness'}).getByRole('heading',{name:'Excellent'})).toBeVisible();
 await expect(reader.getByRole('heading',{name:'What to fix first'})).toBeVisible();
 await expect(reader.locator('.reader-check')).toHaveCount(report.results.length);
 const check=reader.locator('.reader-check').filter({has:page.locator('summary',{hasText:'Are dependency versions specified?'})});
 const explanation=check.getByText('The dependency list leaves some versions open.',{exact:true});
 await expect(explanation).toBeHidden();
 const filters=reader.getByRole('group',{name:'Filter audit checks'});
 await filters.getByRole('button',{name:/Needs work/}).click();
 await expect(reader.locator('.reader-check:visible')).toHaveCount(report.results.filter(row=>row.status==='FAIL').length);
 await check.locator('summary').click();
 await expect(explanation).toBeVisible();
 await reader.getByRole('button',{name:'Full screen',exact:true}).click();
 const fullScreenSize=()=>reader.evaluate(element=>{
  const bounds=element.getBoundingClientRect();
  return {x:bounds.x,y:bounds.y,viewportWidth:bounds.width===innerWidth,viewportHeight:bounds.height===innerHeight};
 });
 await expect.poll(fullScreenSize).toEqual({x:0,y:0,viewportWidth:true,viewportHeight:true});
 await expect(explanation).toBeVisible();
 await page.setViewportSize({width:390,height:844});
 await expect.poll(fullScreenSize).toEqual({x:0,y:0,viewportWidth:true,viewportHeight:true});
 await expect.poll(()=>reader.locator('.reader-scroll').evaluate(element=>element.scrollWidth<=element.clientWidth)).toBe(true);
 await page.keyboard.press('Escape');
 await expect(reader.getByRole('button',{name:'Full screen',exact:true})).toBeVisible();
 await expect(explanation).toBeVisible();
 await page.setViewportSize({width:1280,height:720});
 await expect(reader.getByRole('link',{name:'Markdown'})).toHaveAttribute('href',/export\?format=markdown$/);
 const exported=page.waitForEvent('download');
 await reader.getByRole('link',{name:'JSON',exact:true}).click();
 await exported;
 await page.keyboard.press('Escape');
 await expect(reader).toHaveCount(0);
 await expect(viewReport).toBeFocused();
 const guide=page.locator('#installation-guide');
 await expect(guide).toContainText('Install packages');
 await expect(guide.locator('code').last()).toHaveText('npm ci');
 await expect(guide.locator('.guide-command code')).toHaveCSS('background-color','rgba(0, 0, 0, 0)');
 await expect(guide.locator('.guide-command code')).toHaveCSS('color','rgb(253, 251, 212)');
 await expect(guide.getByRole('link')).toHaveAttribute('href',/README.md#L4$/);
 await expect(guide).toContainText('Inferred command');
 await expect(guide).toContainText('Working directory web');
 await expect(guide).toContainText('Runtime version undocumented.');
 await expect(page.locator('.review-priorities')).toContainText('Are dependency versions specified?');
 await page.locator('.finding summary').filter({hasText:'Are dependency versions specified?'}).click();
 await expect(page.getByText('The dependency list leaves some versions open.',{exact:true})).toBeVisible();
 await expect(page.locator('.finding-body:visible').getByText('Add a version constraint to each listed dependency.',{exact:true})).toBeVisible();
});


test('dark mode follows the system and remembers an explicit choice',async({page})=>{
 await page.emulateMedia({colorScheme:'dark'});
 await page.goto('/');
 const toggle=page.getByRole('button',{name:'Dark mode'});
 await expect(toggle).toHaveAttribute('aria-pressed','true');
 await expect(page.locator('.scan-box')).toHaveCSS('background-color','rgba(56, 36, 13, 0.82)');
 await toggle.click();
 await page.reload();
 await expect(toggle).toHaveAttribute('aria-pressed','false');
 await toggle.click();
 await page.setViewportSize({width:390,height:844});
 await expect(toggle).toBeVisible();
 expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('report library searches repository names without a score graph',async({page})=>{
 const items=['example/atlas','example/beacon'].map((repository,index)=>({
  id:String(index),repository,created:1700000000+index,status:'completed',score:50+index,error:null
 }));
 await page.route('**/api/scans',route=>route.fulfill({json:items}));
 await page.goto('/');
 await page.getByRole('button',{name:'View library'}).click();
 await expect(page.getByRole('heading',{name:'Recent audit scores'})).toHaveCount(0);
 await expect(page.locator('.history-panel .recharts-wrapper')).toHaveCount(0);
 const search=page.getByRole('searchbox',{name:'Search report library'});
 await search.fill('ATLAS');
 await expect(page.locator('.history-row')).toHaveCount(1);
 await expect(page.locator('.history-row')).toContainText('example/atlas');
 await search.fill('missing');
 await expect(page.getByText('No reports match your search.')).toBeVisible();
});

test('dashboard entrance and theme reveal respect motion preferences',async({page})=>{
 await page.emulateMedia({reducedMotion:'no-preference'});
 await page.addInitScript(()=>{
  const seen:string[]=[];
  document.addEventListener('animationstart',event=>{
   seen.push(event.animationName);
   if(event.animationName==='theme-spread'){
    const root=document.documentElement;
    root.dataset.testRevealOrigin=[root.style.getPropertyValue('--reveal-x'),root.style.getPropertyValue('--reveal-y')].join(',');
   }
   document.documentElement.dataset.testAnimations=seen.join(',');
  });
 });
 await page.goto('/');
 await expect(page.locator('html')).toHaveAttribute('data-test-animations',/dashboard-enter/);
 await expect(page.locator('html')).toHaveAttribute('data-test-animations',/dashboard-ink/);
 await expect(page.locator('.dashboard-enter')).toHaveCount(0);
 await page.mouse.move(480,210);
 await expect(page.locator('.pointer-glow')).toHaveCount(0);
 await expect(page.locator('.brand-symbol')).toBeVisible();
 expect(await page.locator('.brand-symbol').evaluate(image=>(image as HTMLImageElement).naturalWidth)).toBeGreaterThan(0);
 const favicon=page.locator('link[rel~="icon"][href*="favicon.ico"]').first();
 const iconResponse=await page.request.get((await favicon.getAttribute('href'))!);
 expect(iconResponse.ok()).toBe(true);
 expect((await iconResponse.body()).readUInt16LE(2)).toBe(1);
 await expect(page.locator('.scan-box')).toHaveCSS('background-image',/linear-gradient/);
 await expect(page.locator('.sidebar')).toHaveCSS('backdrop-filter',/blur/);
 await expect(page.locator('button canvas').first()).toBeAttached();
 const toggle=page.getByRole('button',{name:'Dark mode'});
 const box=(await toggle.boundingBox())!;
 await toggle.click();
 await expect(page.locator('html')).toHaveAttribute('data-test-reveal-origin',
  (box.x+box.width/2)+'px,'+(box.y+box.height/2)+'px');
 await expect(page.locator('.theme-reveal')).toHaveCount(0);
 await page.emulateMedia({reducedMotion:'reduce'});
 await page.reload();
 await toggle.click();
 await expect(page.locator('html')).not.toHaveAttribute('data-test-animations',/dashboard-enter|theme-spread/);
 await expect(toggle).toHaveAttribute('aria-pressed','false');
});

for (const [score, coverage, maximum, label] of [
  [0, 100, 0, 'Getting started'], [20, 60, 60, 'Early progress'],
  [69.9, 100, 69.9, 'Taking shape'], [70, 100, 70, 'Great work'],
  [79.9, 100, 79.9, 'Great work'], [80, 100, 80, 'Excellent'],
  [100, 100, 100, 'Excellent'], [0, 0, 100, 'Awaiting evidence'],
] as const) {
  test(`readiness benchmark at ${score} points and ${coverage}% coverage`, async ({page}) => {
    const fixture = {...report, score, coverage, possible_max: maximum, provisional: coverage < 80};
    await page.route('**/api/scans/fixture-scan', route => route.fulfill({json: {
      id: 'fixture-scan', repository: report.repository, status: 'completed', created: 1700000000, score, report: fixture,
    }}));
    await page.goto('/');
    await page.getByLabel('GitHub repository URL').fill('https://github.com/example/research-demo');
    await page.getByRole('button', {name: 'Audit repository'}).click();
    const card = page.getByRole('region', {name: 'Reproducibility readiness'});
    await expect(card.getByRole('heading', {name: label, exact: true})).toBeVisible();
    if (coverage < 80) {
      await expect(card.getByText('Provisional', {exact: true})).toBeVisible();
      await expect(card.getByText(`${score}–${maximum}`, {exact: true})).toBeVisible();
    }
    await card.locator('summary').focus();
    await page.keyboard.press('Enter');
    await expect(card.getByRole('listitem')).toHaveCount(5);
    const active = card.locator('li[aria-current="true"]');
    if (coverage === 0) await expect(active).toHaveCount(0);
    else await expect(active).toContainText(label);
    if (score === 79.9) await expect(card.getByText('0.1 points')).toBeVisible();
  });
}
