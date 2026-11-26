const {join,resolve}=require('node:path'),{readFileSync}=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require(require.resolve('playwright',{paths:[resolve('frontend')]}));
(async()=>{const browser=await chromium.launch();try{
 const page=await browser.newPage({viewport:{width:320,height:800}});const measurements={};
 for(const label of ['base','head']){
  await page.setContent(readFileSync(join(process.argv[2],'layout-'+label+'.html'),'utf8'));
  await page.addStyleTag({path:resolve('frontend/dist/workbench.css')});
  measurements[label]=await page.evaluate(()=>{document.documentElement.style.fontSize='200%';return [innerWidth,document.documentElement.scrollWidth,...Array.from(document.querySelectorAll('input[type=email],input[type=password]'),x=>x.getBoundingClientRect().width)];});
 }
 assert.deepEqual(measurements.base,measurements.head);assert(measurements.head[1]>measurements.head[0]);console.log(JSON.stringify(measurements));
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
