import {htmlFor,escape} from './style_engine.mjs';
// Intern the generated HTML fragments: one copy of each stylesheet/shell/body.
// This keeps an offline, exact engine preview for each style/page/layout choice.
export async function choiceBundle(job){
 const pool=[],ids=new Map(),entries={};const intern=s=>{if(!ids.has(s)){ids.set(s,pool.length);pool.push(s);}return ids.get(s);};
 function pack(html){const parts=html.match(/^([\s\S]*?<main[^>]*>)([\s\S]*?)(<\/main>[\s\S]*)$/);return (parts?parts.slice(1):[html]).map(intern);}
 const layouts=[...job.catalog.layouts,...job.catalog.make_layouts];
 for(const style of job.catalog.styles)for(const page of job.plan.slides){
  for(const layout of new Set([page.layout,...layouts])){
   let slide=structuredClone(page);
   // A new layout is a proposed reflow; saving it requires a revised plan.
   if(layout!==page.layout&&slide.components)slide.components.forEach(c=>{delete c.bbox;delete c.slot;});
   const info=await htmlFor(slide,style.id,{profile:'engine',aspect_ratio:job.plan.aspect_ratio,layout_overrides:{[page.id]:layout}},1,true);
   entries[[style.id,page.id,layout].join('|')]=pack(info.html);
  }
  if(style.family==='fancy'){
   const info=await htmlFor({...page,components:undefined},style.id,{profile:'gallery'},1,true);
   entries[[style.id,page.id,'gallery'].join('|')]=pack(info.html);
  }
 }
 return {pool,entries};
}

export function blueprintSVG(bp){
 // These are source section maps, not falsely labelled finished PPT templates.
 const rows=bp.sections.length,h=70+rows*105;
 const sections=bp.sections.map((s,i)=>{
  const labels=s.labels.slice(0,3).map((l,j)=>`<text x="${42+j*242}" y="${119+i*105}" font-size="14" fill="#263e48">${escape(l.slice(0,29))}</text>`).join('');
  return `<rect x="24" y="${60+i*105}" width="752" height="90" rx="8" fill="${i%2?'#e3edf3':'#ecf2ed'}"/><text x="42" y="${86+i*105}" font-size="18" fill="#18495b">${escape(s.position)} · ${s.count}</text>${labels}`;
 }).join('');
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 ${h}" role="img" aria-label="${escape(bp.name)}"><rect width="800" height="${h}" fill="#f8fafc"/><text x="28" y="38" fill="#16333c" font-size="22">${escape(bp.name.slice(0,57))}</text>${sections}</svg>`;
}
