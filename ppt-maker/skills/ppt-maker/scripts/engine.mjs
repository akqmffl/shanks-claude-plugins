import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {spawnSync} from 'node:child_process';
import {root,runtime,upstream,htmlFor,escape,recommendLayouts} from './style_engine.mjs';
import {extractScene} from './dom_scene.mjs';
import {writeNative} from './native_pptx.mjs';
import {buildGallery,buildPresenter} from './gallery.mjs';
import {fingerprint,assetHashes,validateScene} from './render_checks.mjs';
import {choiceBundle} from './choice_bundle.mjs';
import {hydrateSlots} from './components.mjs';
const require=createRequire(path.join(runtime.node_modules,'playwright','package.json'));
const {chromium}=require('playwright');
const [command,jobPath]=process.argv.slice(2);
const job=JSON.parse(await fs.readFile(jobPath,'utf8'));
const w=job.workspace;
await fs.mkdir(w,{recursive:true});

async function replaceGallery(page,slide,preview){
 return await page.evaluate(({slide,preview})=>{
  const elements=[];const walker=document.createTreeWalker(document.querySelector('.slide'),NodeFilter.SHOW_TEXT);
  while(walker.nextNode()){const node=walker.currentNode;if(node.textContent.trim()&&!['SCRIPT','STYLE'].includes(node.parentElement.tagName))elements.push(node);}
  const slots=elements.map((el,i)=>({id:'slot-'+i,tag:el.parentElement.tagName,classes:el.parentElement.className,original:el.textContent}));
  const supplied=slide.layout_data?.gallery_slots;
  const content=slide.layout_data||{};
  const fallback=[content.eyebrow||'',content.metric?.value||'',slide.title,slide.message,...(content.items||[]).flatMap(x=>[x.label,x.text]),''];
  if(supplied && supplied.length!==elements.length)throw Error('gallery_slots must match '+elements.length+' text slots');
  if(!supplied && !preview)throw Error('This gallery layout requires explicit gallery_slots ('+elements.length+'); read gallery-slots.json and map source-grounded text before build');
  elements.forEach((el,i)=>{el.textContent=(supplied||fallback)[i]||'';el.parentElement.dataset.componentId=slide.id+'.gallery.slot-'+i;});
  return slots;
 },{slide,preview});
}

async function openPage(page,html){
 await page.setContent(html,{waitUntil:'load'});
 await page.evaluate(()=>document.fonts.ready);
 await page.evaluate(hydrateSlots);
}

async function run(){
 const browser=await chromium.launch({headless:true,...(runtime.chromium?{executablePath:runtime.chromium}:{})});
 const context=await browser.newContext({viewport:{width:1600,height:900},deviceScaleFactor:1});
 // Referenced sources are data. No remote requests, scripts or trackers are needed for layout.
 await context.route('http://**/*',r=>r.abort());await context.route('https://**/*',r=>r.abort());
 const page=await context.newPage();
 try{
  if(command==='recommend'){
   const recommendations=[];for(const id of job.style_ids)recommendations.push(...await recommendLayouts(job.slides,id));
   console.log(JSON.stringify({recommendations}));
  }else if(command==='gallery'){
   const dir=path.join(w,'gallery');await fs.mkdir(dir,{recursive:true});
   const previews=[],slots={};
   const base={...job.plan.slides[0],role:'cover',layout:'hero-cover',components:undefined,layout_data:{...(job.plan.slides[0].layout_data||{}),items:[{label:'청중에게 전달할 주장',text:job.plan.slides[0].message},{label:'근거와 데이터',text:'선택 후 원문에 맞춰 구성합니다.'},{label:'편집 가능한 요소',text:'텍스트 · 표 · 차트 · 도형'}]}};
   for(const style of job.catalog.styles){
    const choice={profile:'engine',layout_overrides:{}};
    const info=await htmlFor(base,style.id,choice,1,true);await openPage(page,info.html);
    const name=style.id.replace(':','-');
    await page.screenshot({path:path.join(dir,name+'.png')});
    await fs.writeFile(path.join(dir,name+'.html'),info.html);
    previews.push({...style,thumbnail:name+'.png',nativePreview:name+'.html'});
    if(style.family==='fancy'){
     const alternate=await htmlFor(base,style.id,{profile:'gallery'},1,true);await openPage(page,alternate.html);
     slots[style.id]=await replaceGallery(page,base,true);
     await page.screenshot({path:path.join(dir,name+'-gallery.png')});
    }
   }
   const layoutPreviews=[];
   for(const layout of job.catalog.layouts.concat(job.catalog.make_layouts)){
    const example={...base,role:'content',layout};
    const info=await htmlFor(example,'fancy:a',{layout_overrides:{[example.id]:layout}},1,true);await openPage(page,info.html);
    await page.screenshot({path:path.join(dir,'layout-'+layout+'.png')});layoutPreviews.push({id:layout,thumbnail:'layout-'+layout+'.png'});
   }
   await fs.writeFile(path.join(w,'gallery-slots.json'),JSON.stringify(slots,null,2));
   const bundle=await choiceBundle(job);
   const file=path.join(dir,'index.html');await fs.writeFile(file,buildGallery(job,previews,layoutPreviews,bundle));
   console.log(JSON.stringify({gallery:file,styles:previews.length,layouts:layoutPreviews.length,templates:job.catalog.templates.length,gallery_slots:path.join(w,'gallery-slots.json')}));
  } else if(command==='build'){
   const scenes=[],previews=[],ledger=[];await fs.mkdir(path.join(w,'preview'),{recursive:true});
   let oldPageState={};try{oldPageState=JSON.parse(await fs.readFile(path.join(w,'page-state.json'),'utf8'));}catch{}
   const pageState={};for(const s of job.plan.slides)pageState[s.id]={status:'pending',attempts:oldPageState[s.id]?.attempts||0};
   const saveState=()=>fs.writeFile(path.join(w,'page-state.json'),JSON.stringify(pageState,null,2));
   let previous=[];try{previous=JSON.parse(await fs.readFile(path.join(w,'scene.json'),'utf8'));}catch{}
   const engineHash=await fingerprint(root,upstream,runtime);
   let reusedPages=0;
   for(let i=0;i<job.plan.slides.length;i++){
    const slide=job.plan.slides[i];
    pageState[slide.id]={status:'dispatched',attempts:pageState[slide.id].attempts+1};await saveState();
    try{
    const design={style_id:job.selection.style_id,profile:job.selection.profile,background:job.selection.background,layout:job.selection.layout_overrides?.[slide.id],elements:job.selection.elements,tokens:job.selection.tokens};
    const renderHash=crypto.createHash('sha256').update(JSON.stringify({slide,design,index:i,engineHash,aspect_ratio:job.plan.aspect_ratio,quality:job.plan.quality,brand:job.plan.brand,assets:await assetHashes(slide,job.selection)})).digest('hex');
    const cached=previous.find(s=>s.id===slide.id&&s.render_hash===renderHash);
    if(cached&&await fs.stat(path.join(w,'preview',slide.id+'.html')).then(()=>true,()=>false)&&await fs.stat(path.join(w,'preview',slide.id+'.png')).then(()=>true,()=>false)){
     ledger.push(validateScene(slide,cached,job.plan));scenes.push(cached);previews.push({id:slide.id,title:slide.title,html:slide.id+'.html',source:await fs.readFile(path.join(w,'preview',slide.id+'.html'),'utf8'),notes:slide.notes});reusedPages++;pageState[slide.id].status='accepted';await saveState();continue;
    }
    const info=await htmlFor(slide,job.selection.style_id,{...job.selection,aspect_ratio:job.plan.aspect_ratio},i+1,false);
    await page.setViewportSize({width:job.plan.aspect_ratio==='4:3'?1200:1600,height:900});
    await openPage(page,info.html);
    if(info.galleryProfile)await replaceGallery(page,slide,false);
    const scene=await page.evaluate(extractScene,{slideId:slide.id,components:info.components});
    if(!job.selection.elements.includes('decoration'))scene.objects=scene.objects.filter(o=>o.semantic!==false||o.type==='image');
    scene.background=info.theme.vars.bg.replace('#','');scene.style=job.selection.style_id;scene.layout=info.layout;
    scene.render_hash=renderHash;scene.notes=slide.notes;
    if(scene.warnings.some(x=>x.kind==='overflow'))throw Error('Component outside slide '+slide.id+': '+JSON.stringify(scene.warnings.filter(x=>x.kind==='overflow')));
    if(!scene.objects.some(o=>o.type==='text'||o.type==='table'||o.type==='chart'))throw Error('No native semantic content on '+slide.id);
    ledger.push(validateScene(slide,scene,job.plan));
    await page.screenshot({path:path.join(w,'preview',slide.id+'.png')});
    const html=await page.content();await fs.writeFile(path.join(w,'preview',slide.id+'.html'),html);
    scenes.push(scene);previews.push({id:slide.id,title:slide.title,html:slide.id+'.html',source:html,notes:slide.notes});
    pageState[slide.id].status='recorded';await saveState();
    }catch(error){pageState[slide.id].status='blocked';pageState[slide.id].error=String(error);await saveState();throw error;}
   }
   const pptx=path.join(w,'deck.pptx');
   const post=await writeNative(scenes,job.plan,pptx);
   await fs.writeFile(path.join(w,'scene.json'),JSON.stringify(scenes,null,2));
   await fs.writeFile(path.join(w,'native-post.json'),JSON.stringify(post,null,2));
   const finalize=spawnSync(runtime.python,['-X','utf8','-B',path.join(root,'scripts/native_finalize.py'),pptx,path.join(w,'native-post.json')],{encoding:'utf8'});
   if(finalize.status!==0)throw Error(finalize.stderr||finalize.stdout);
   await fs.writeFile(path.join(w,'content-ledger.json'),JSON.stringify(ledger,null,2));
   for(const item of Object.values(pageState))item.status='accepted';await saveState();
   await fs.writeFile(path.join(w,'component-map.json'),JSON.stringify(scenes.map(s=>({slide_id:s.id,components:s.objects.map(o=>({id:o.id,type:o.type,bbox:o.bbox}))})),null,2));
   await fs.writeFile(path.join(w,'speech.md'),job.plan.slides.map((s,i)=>'# Slide '+(i+1)+' ['+s.id+']\n\n'+s.notes).join('\n\n'));
   if(job.plan.feature_decisions?.some(d=>d.id==='presenter'&&d.use))await fs.writeFile(path.join(w,'preview','presenter.html'),buildPresenter(job.plan,previews));
   console.log(JSON.stringify({pptx,slides:scenes.length,reused_pages:reusedPages,components:scenes.reduce((n,s)=>n+s.objects.length,0),warnings:scenes.flatMap(s=>s.warnings.map(x=>({slide:s.id,...x}))),preview:path.join(w,'preview'),component_map:path.join(w,'component-map.json')}));
  }else throw Error('Unknown command '+command);
 }finally{await context.close();await browser.close();}
}
await run();
