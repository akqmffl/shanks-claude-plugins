import fs from 'node:fs/promises';
import {sourceTheme} from './source_theme.mjs';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {resolveComponent,richHtml,codeRuns,chartSvg,boxesFor,contrast,hydrateSlots} from './components.mjs';
export const root=path.dirname(path.dirname(fileURLToPath(import.meta.url)));
// Machine-specific paths live outside the skill; `run.py setup` writes runtime.json there.
export const home=process.env.PPT_MAKER_HOME || path.join(process.env.USERPROFILE||process.env.HOME,'.claude','skill-runtimes','ppt-maker');
export const runtime=JSON.parse(await fs.readFile(path.join(home,'runtime.json'),'utf8'));
export const upstream=process.env.PPT_MAKER_UPSTREAM || runtime.upstream;
export const stylesDir=path.join(home,'styles');
const fancy=path.join(upstream,'Phlegonlabs--Powerpoint-fancy-design');
const {styles:fancyStyles}=await import(pathToFileURL(path.join(fancy,'scripts/slide_engine/styles.mjs')));
const {renderHtml}=await import(pathToFileURL(path.join(fancy,'scripts/slide_engine/shell.mjs')));
const {buildPagePlan}=await import(pathToFileURL(path.join(fancy,'scripts/slide_engine/layout_selection.mjs')));
const {renderDocument}=await import(pathToFileURL(path.join(fancy,'scripts/style_previews/render.mjs')));
const galleryStyles=JSON.parse(await fs.readFile(path.join(fancy,'scripts/style_previews/styles.json'),'utf8'));
export const escape=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const clone=x=>JSON.parse(JSON.stringify(x));
const palettes={
 'minimal-dark':['111318','F4F5F7','8EA7FF','222631'], 'minimal-light':['FFFFFF','17202A','3264D8','F1F4F8'],
 corporate:['F6F7FB','112B50','B69445','E8EDF5'], 'gradient-pop':['24123B','FFFFFF','ED78B9','4D2864'],
 'neon-terminal':['0B1414','DBFFF0','49EDB6','142823'], paper:['F7F2E8','343A31','769356','E9E3D5'],
 'keynote-apple':['FFFFFF','202124','3578F6','EFF2F6'], magazine:['F2EDE6','252525','CF4B36','E5DBCD'],
 'data-focus':['F5F8FB','19324A','178B95','E3EEF2'], playful:['FFF6EF','40304C','EE7BA4','F3E2EF']};
const briefNames={'clean-professional':'清爽专业风','mckinsey-style':'麦肯锡风格','scientific-defense':'科研答辩风','teaching-courseware':'教学课件风','data-dashboard':'数据仪表盘风','creative-magazine':'创意杂志风','e-ink-magazine':'电子墨水杂志风','handdrawn-technical':'手绘技术解释风','handdrawn-whiteboard':'手绘白板风','warm-handmade':'温暖手工风','retro-flat-illustration':'复古扁平插画风','party-government-red':'党政红风格'};
// Native interpretations of the briefs: each has its own composition and color roles.
const briefDesigns={
 'clean-professional':['a','hero-cover','F8FAFC','334155','2563EB','FFFFFF'],
 'mckinsey-style':['i','cover-editorial-ledger','F6F8FA','243447','64748B','FFFFFF'],
 'scientific-defense':['d','cover-bauhaus-frame','FFFFFF','111111','003F8F','EAF2FF'],
 'teaching-courseware':['b','hero-cover','F7FAFC','263238','3B82F6','E8F4F8'],
 'data-dashboard':['h','metric-commentary','0B1220','E8EDF5','38BDF8','142238'],
 'creative-magazine':['c','cover-riso-poster','FFF8F0','202020','E23E57','F2E7DA'],
 'e-ink-magazine':['a','editorial-thesis','F4F4F0','111111','555555','FFFFFF'],
 'handdrawn-technical':['b','story-rail','FFFDF5','30343B','267FC2','FFF5D9'],
 'handdrawn-whiteboard':['g','cover-brutal-stack','FAFAF8','222222','E25142','FFF3A4'],
 'warm-handmade':['e','cover-organic-cluster','FFF8ED','5C4033','A67C52','F5E6D5'],
 'retro-flat-illustration':['j','cover-memphis-splash','FFF4DF','34495E','E17055','95E1D3'],
 'party-government-red':['d','hero-cover','FFF9F2','262626','C41E3A','F3EEE7']};

export async function themeFor(id,choice={}){
 const [family,key]=id.split(':');
 let theme;
 if(family==='fancy') theme=clone(fancyStyles.find(x=>x.id===key));
 else {
  theme=clone(fancyStyles.find(x=>x.id===({magazine:'a',paper:'b',playful:'j','neon-terminal':'h','gradient-pop':'g','data-focus':'d'}[key]||'a')));
  let colors=palettes[key]||palettes['minimal-light'];
  if(family==='make'){
   const raw=await fs.readFile(path.join(upstream,'Kuneosu--make-slide','themes',key,'reference.html'),'utf8');
   const source=sourceTheme(raw),variables=source.tokens;
   colors=[source.vars.bg,source.vars.fg,source.vars.accent,source.vars.panel].map(v=>v.slice(1));
   theme.sourceTokens=variables;theme.sourceVars=source.vars;theme.sourceBackground=source.background;
   const sourceSize=selector=>{const block=raw.match(new RegExp(selector+'\\s*\\{([^}]+)'));return Number(block?.[1].match(/font-size:\s*([\d.]+)px/)?.[1]);};
   theme.typography={title_size:sourceSize('h1')||64,body_size:sourceSize('p')||30};
  }
  if(family==='brief'){
   const file=path.join(upstream,'ningzimu--codex-ppt-skill','skills/codex-ppt/references',briefNames[key]+'.md');
   const raw=await fs.readFile(file,'utf8');
   const found=raw.match(/```json\s*([\s\S]*?)```/);
   if(found){const brief=JSON.parse(found[1]);const design=briefDesigns[key];theme=clone(fancyStyles.find(x=>x.id===design[0]));theme.coverPrototype=design[1];theme.brief=brief;colors=design.slice(2);theme.vars.titleFont=key==='retro-flat-illustration'?'serif':'sans-serif';}
  }
  if(family==='custom'){
   const file=path.join(stylesDir,key+'.json');
   const custom=JSON.parse(await fs.readFile(file,'utf8'));theme.custom=custom;
   if(custom.cover)theme.coverPrototype=custom.cover;
   colors=[custom.tokens.bg,custom.tokens.fg,custom.tokens.accent,custom.tokens.panel].map(x=>x.replace('#',''));
   theme.typography=custom.typography||{};
  }
  theme.vars={...theme.vars,bg:'#'+colors[0],fg:'#'+colors[1],accent:'#'+colors[2],panel:'#'+colors[3],panelStrong:'#'+colors[3],muted:'#'+colors[1]};
  theme.enName=id;theme.zhName=id;theme.shellCss='';theme.ornaments='';
  const secondary=theme.sourceTokens?.['accent-gold']||theme.sourceTokens?.['accent-secondary']||theme.sourceTokens?.['accent-light']||theme.custom?.tokens.accent2;
  if(secondary)theme.vars.accent2=secondary;
  if(theme.brief){const second=theme.brief.color_palette?.secondary?.match(/#[0-9a-f]{6}/i);if(second)theme.vars.accent2=second[0];}
 }
 if(!theme) throw Error('Unknown style '+id);
 theme.originalId=theme.id;theme.styleId=id;
 theme.vars.bodyFont='"Noto Sans KR","Malgun Gothic",sans-serif';
 theme.vars.titleFont= /Serif|serif/.test(theme.vars.titleFont)&&! /sans-serif/.test(theme.vars.titleFont)?'"Noto Serif KR","Georgia",serif':'"Noto Sans KR","Malgun Gothic",sans-serif';
 theme.vars.labelFont='"Consolas","Noto Sans KR",monospace';
 theme.vars.accentFont=theme.vars.titleFont;
 if(theme.custom?.typography){const t=theme.custom.typography;for(const k of ['body','title','label'])if(t[k+'_font'])theme.vars[k+'Font']=t[k+'_font'];}
 if(choice.background==='white') theme.vars.bg='#ffffff';
 if(choice.tokens) for(const [k,v] of Object.entries(choice.tokens)){if(['bg','fg','accent','accent2','panel','muted'].includes(k)&&/^#[0-9a-f]{6}$/i.test(v))theme.vars[k]=v;}
 if(theme.sourceVars)Object.assign(theme.vars,theme.sourceVars);
 if(choice.background==='white'){theme.vars.bg='#ffffff';theme.sourceBackground=null;}
 if(choice.tokens)for(const [k,v] of Object.entries(choice.tokens))if(['bg','fg','accent','accent2','panel','muted'].includes(k)&&/^#[0-9a-f]{6}$/i.test(v))theme.vars[k]=v;
 theme.fonts='';
 return theme;
}

export function sampleData(slide,index=1){
 const d=slide.layout_data||{};const items=d.items||[];
 const text=x=>typeof x==='string'?x:x.text||'';
 return {
  index,role:slide.role==='cover'?'cover':slide.role==='closing'?'closing':'thesis',metaLabel:'',
  blocks:[{text:d.eyebrow||''},{text:slide.title},{text:slide.message},{text:d.body||''}],
  yearRange:d.yearRange||'',notes:d.notes||items,thesis:d.thesis||slide.message,
  commentary:d.commentary||items,bullets:d.bullets||items.map(text),footer:d.footer||'',
  accentFigure:d.accentFigure||'',metric:d.metric||{value:'',label:'',note:''},
  events:d.events||items.map(x=>({date:x.label,title:x.label,text:text(x)})),
  railTitle:d.railTitle||'',railLabel:d.railLabel||'',railNote:d.railNote||'',railItems:d.railItems||items,
  columns:d.columns||items.map(x=>({heading:x.label,points:[text(x)]})),
  cards:d.cards||items.map(x=>({tag:x.label,title:x.label,text:text(x)})),
  steps:d.steps||items.map((x,i)=>({tag:String(i+1),title:x.label,text:text(x)})),
  cells:d.cells||items.map(x=>({date:x.label,title:x.label,text:text(x)})),
  pillars:d.pillars||items.map(x=>({title:x.label,text:text(x)})),...d
 };
}

export async function recommendLayouts(slides,styleId){
 const theme=await themeFor(styleId);let previous;
 return slides.map((slide,index)=>{
  const roles={cover:'cover',data:'metric',comparison:'comparison',process:'chronology',cards:'synthesis',closing:'closing'};
  const spec={...sampleData(slide,index+1),role:roles[slide.role]||'thesis',preferredLayouts:[slide.layout].filter(Boolean)};
  const selected=buildPagePlan(theme,spec,index+1,previous,{});previous=selected.layoutId;
  return {slide_id:slide.id,style_id:styleId,layout:selected.layoutId||slide.layout,source:'original Fancy family/role selector',requires_replan:true};
 });
}

export async function componentsHtml(slide,theme){
 const comps=slide.components||[];
 const geometry=boxesFor(slide,slide.layout,slide.canvas_width||1600,theme.custom?.spacing||{});
 if(theme.custom?.density?.max_components&&comps.length>theme.custom.density.max_components)throw Error('Custom density maximum exceeded; split/replan');
 if(theme.custom?.density?.min_font_size&&comps.some(c=>c.font_size<theme.custom.density.min_font_size))throw Error('Custom minimum font size violated');
 const boxcss=b=>`left:${b[0]}px;top:${b[1]}px;width:${b[2]}px;height:${b[3]}px;`;
 let html=`<div class="native-title" style="${boxcss(geometry.title)}text-align:${geometry.align};font-size:${theme.typography?.title_size||64}px" data-component-id="${escape(slide.id)}.title">${escape(slide.title)}</div><div class="native-message" style="${boxcss(geometry.message)}text-align:${geometry.align}" data-component-id="${escape(slide.id)}.message">${escape(slide.message)}</div>`;
 for(let i=0;i<comps.length;i++){
  const c=comps[i];const box=c.bbox||geometry.boxes[i];c.bbox=box;
  const attrs=`data-native="${escape(c.type)}" data-component-id="${escape(c.id)}" style="position:absolute;${boxcss(box)}text-align:${c.align||(c.type==='text'?geometry.align:'left')};font-size:${c.font_size||30}px;line-height:1.2;color:#${c.color};${c.type==='code'?'font-family:Consolas;background:#'+c.fill+';padding:16px;':''}"`;
  if(c.type==='text'||c.type==='code') html+=`<div ${attrs}>${richHtml(c)}</div>`;
  else if(c.type==='table') html+=`<div ${attrs}><table style="font-size:${c.font_size}px"><colgroup>${(c.columnWidths||[]).map(w=>`<col style="width:${w}px">`).join('')}</colgroup>${c.rows.map((r,j)=>`<tr>${r.map(v=>{const opt=typeof v==='object'?v.options||{}:{};return `<${j===0?'th':'td'} colspan="${opt.colspan||1}" rowspan="${opt.rowspan||1}" style="background:#${(opt.fill||(j===0?c.headerFill:c.fill)).replace("#","")};color:#${(opt.color||(j===0?c.headerColor:c.color)).replace("#","")};border-color:#${c.border};font-weight:${opt.bold===undefined?(j===0?700:400):(opt.bold?700:400)};text-align:${opt.align||"left"}">${escape(typeof v==='object'?v.text:v)}</${j===0?'th':'td'}>`;}).join('')}</tr>`).join('')}</table></div>`;
  else if(c.type==='chart')html+=`<div ${attrs}>${chartSvg(c,box[2],box[3])}</div>`;
  else if(c.type==='image'){
   const mime={'.png':'image/png','.jpg':'image/jpeg','.jpeg':'image/jpeg','.webp':'image/webp','.svg':'image/svg+xml'}[path.extname(c.path).toLowerCase()];
   if(!mime)throw Error('Unsupported image asset format');
   const data=(await fs.readFile(c.path)).toString('base64');html+=`<div ${attrs}><img src="data:${mime};base64,${data}" style="width:100%;height:100%;object-fit:contain"></div>`;
  }
  else if(c.type==='diagram') html+=`<div ${attrs}><svg style="position:absolute;width:100%;height:100%">${(c.edges||[]).map(e=>{const a=c.nodes.find(n=>n.id===e.from),b=c.nodes.find(n=>n.id===e.to);return a&&b?`<line x1="${a.x+a.w/2}" y1="${a.y+a.h}" x2="${b.x+b.w/2}" y2="${b.y}" stroke="${theme.vars.accent}" stroke-width="3"/>`:''}).join('')}</svg>${(c.nodes||[]).map(n=>`<div class="diagram-node" style="left:${n.x}px;top:${n.y}px;width:${n.w}px;height:${n.h}px">${escape(n.label)}</div>`).join('')}</div>`;
  else html+=`<div ${attrs}>${c.type==='shape'?`<svg width="100%" height="100%"><rect width="100%" height="100%" fill="${escape(c.fill||theme.vars.accent)}"/></svg>`:''}</div>`;
 }
 return html;
}

export async function htmlFor(slide,styleId,choice={},index=1,preview=false){
 const theme=await themeFor(styleId,choice);
 let layout=choice.layout_overrides?.[slide.id]||slide.layout;
 if(slide.role==='cover'&&!slide.components?.length && !choice.layout_overrides?.[slide.id]) layout=theme.coverPrototype;
 const useSlots=styleId.startsWith('fancy:')&&slide.components?.length&&slide.components.every(c=>c.slot);
 const isCustom=!useSlots&&(Boolean(slide.components?.length)||['centered','wide','split','editorial','data-wide','diagram','freeform'].includes(layout)||styleId.startsWith('make:'));
 let nativeComponents=slide.components||[];
 const plan={...sampleData(slide,index),family:theme.family,styleId:theme.id,layoutId:isCustom?'hero-cover':layout};
 let html=renderHtml(theme,plan,{chromeMode:'none',pageCount:1,qualityTier:choice.quality_tier||'public-stage'});
 if(useSlots){
  nativeComponents=nativeComponents.map(c=>resolveComponent(c,theme));
  const content=await componentsHtml({...slide,components:nativeComponents},theme);
  html=html.replace('</body>',`<template id="native-slot-content" data-slots="${escape(JSON.stringify(nativeComponents.map(c=>({id:c.id,slot:c.slot}))))}">${content}</template><script>document.fonts.ready.then(${hydrateSlots.toString()});</script></body>`);
 }
 if(isCustom){
  if(!nativeComponents.length){
   const items=slide.layout_data?.items||[];const part=(id,list,bbox,font_size=30)=>({id:slide.id+'.'+id,type:'text',text:list.map(x=>x.label+'\n'+x.text).join('\n\n'),bbox,font_size});
   nativeComponents=items.map((item,i)=>part('item'+i,[item],undefined));
   if(!nativeComponents.length&&slide.layout_data?.body)nativeComponents=[{id:slide.id+'.body',type:'text',text:slide.layout_data.body}];
  }
  nativeComponents=nativeComponents.map(c=>resolveComponent(c,theme));
  nativeComponents.forEach(c=>{if(c.type==='code')c.runs=codeRuns(c);});
  let content=await componentsHtml({...slide,layout,canvas_width:choice.aspect_ratio==='4:3'?1200:1600,components:nativeComponents},theme);
  html=html.replace(/<main class="main-frame">[\s\S]*?<\/main>/,`<main class="native-frame">${content}</main>`);
 }
 if(choice.profile==='gallery'&&styleId.startsWith('fancy:')&&!slide.components?.length){
  html=renderDocument(galleryStyles.find(s=>s.id===styleId.split(':')[1]),{id:'en',titleSuffix:''});
  if(choice.background==='white')html=html.replace('</head>','<style>.slide{background:#fff!important}</style></head>');
 }
 const extra=`<style>html,body{margin:0}.slide{width:1600px!important;height:900px!important;overflow:hidden!important}*{animation:none!important;transition:none!important}body{font-family:var(--bodyFont,"Noto Sans KR")} .native-frame{position:relative;width:1600px;height:900px;color:var(--fg);font-family:var(--bodyFont)}.native-title{position:absolute;left:100px;top:85px;width:1400px;height:100px;font-family:var(--titleFont);font-size:64px;font-weight:700;line-height:1.2}.native-message{position:absolute;left:100px;top:188px;width:1400px;height:50px;font-size:26px}.native-frame table{border-collapse:collapse;width:100%;font-size:27px;table-layout:fixed}.native-frame th,.native-frame td{border:1px solid var(--fg);padding:12px;text-align:left}.native-frame th{background:var(--accent);color:var(--bg)}.chart-label,.chart-legend{font-size:24px}.chart-preview{height:365px;display:flex;justify-content:space-around;align-items:flex-end;gap:20px}.bar-group{position:relative;display:flex;gap:8px;align-items:flex-end;min-width:65px}.bar{position:relative;width:56px;background:var(--accent)}.bar span{position:absolute;top:-32px;font-size:22px}.bar-group small{position:absolute;bottom:-35px;font-size:20px;white-space:nowrap}.chart-legend{margin-top:55px}.diagram-node{position:absolute;background:var(--panel);border:2px solid var(--accent);padding:15px;text-align:center;font-size:28px;display:flex;align-items:center;justify-content:center}</style>`;
 html=html.replace(/<link[^>]+>/g,'').replace('</head>',extra+'</head>');
 if(theme.sourceBackground)html=html.replace('</head>',`<style>.slide{background:${theme.sourceBackground}!important}</style></head>`);
 html=html.replace('</head>','<style>.theme-j[data-quality-tier="public-stage"] .badge-card .panel-label{color:#202020}</style></head>');
 if(choice.aspect_ratio==='4:3')html=html.replace('</head>','<style>.slide,.native-frame{width:1200px!important}</style></head>');
 html=html.replace('</head>','<style>.native-frame [data-native]{box-sizing:border-box}.native-frame img,.native-frame svg{display:block}.native-frame th,.native-frame td{padding:10px;line-height:1.25;overflow-wrap:anywhere}.native-frame [data-native="text"],.native-frame [data-native="code"]{white-space:pre-wrap;overflow-wrap:anywhere}</style></head>');
 return {html,theme,layout,components:nativeComponents,useSlots,galleryProfile:choice.profile==='gallery'&&styleId.startsWith('fancy:')&&!slide.components?.length};
}
