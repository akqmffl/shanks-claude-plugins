import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import {contrast} from './components.mjs';
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
export async function fingerprint(root,upstream,runtime){
 const result={node:process.version,chromium:runtime.chromium,fonts:[]};
 async function scan(dir){for(const e of await fs.readdir(dir,{withFileTypes:true})){if(['.git','node_modules','__pycache__'].includes(e.name))continue;const f=path.join(dir,e.name);if(e.isDirectory())await scan(f);else if(/\.(mjs|js|json|py|md|css|html)$/.test(e.name))result[f]=hash(await fs.readFile(f));}}
 await scan(path.join(root,'scripts'));await scan(upstream);
 for(const dir of [path.join(process.env.WINDIR||'C:/Windows','Fonts'),path.join(process.env.LOCALAPPDATA||'','Microsoft/Windows/Fonts')]){
  try{for(const name of await fs.readdir(dir)){const stat=await fs.stat(path.join(dir,name));result.fonts.push([name,stat.size,stat.mtimeMs]);}}catch{}
 }
 return hash(JSON.stringify(result));
}
export async function assetHashes(slide,selection){
 const values={};for(const c of slide.components||[])if(c.type==='image')values[c.path]=hash(await fs.readFile(c.path));
 if(selection.style_id.startsWith('custom:')){const f=path.join(process.env.PPT_MAKER_HOME||path.join(process.env.USERPROFILE||process.env.HOME,'.claude','skill-runtimes','ppt-maker'),'styles',selection.style_id.slice(7)+'.json');values[f]=hash(await fs.readFile(f));}
 return values;
}
function leaves(o){if(Array.isArray(o))return o.flatMap(leaves);if(o&&typeof o==='object')return Object.values(o).flatMap(leaves);return o===null||o===undefined?[]:[String(o)];}
export function expectedText(s){
 const out=[s.title,s.message,...leaves(s.layout_data||{})];
 for(const c of s.components||[]){if(['text','code'].includes(c.type))out.push(c.text||'');if(c.type==='table')out.push(...c.rows.flat().map(v=>typeof v==='object'?v.text:String(v)));if(c.type==='chart')out.push(...c.categories.map(String),...c.series.flatMap(s=>[s.name,...s.values.map(String)]),...['title','category_title','value_title','unit'].map(k=>c[k]||''));if(c.type==='diagram')out.push(...c.nodes.map(n=>n.label));}
 return out.filter(s=>String(s||'').trim());
}
export function sceneText(scene){const out=[];for(const c of scene.objects){if(['text','code'].includes(c.type))out.push(c.text||'');if(c.type==='table')out.push(...c.rows.flat().map(v=>typeof v==='object'?v.text:String(v)));if(c.type==='chart')out.push(...c.categories.map(String),...c.series.flatMap(s=>[s.name,...s.values.map(String)]),...['title','category_title','value_title','unit'].map(k=>c[k]||''));if(c.type==='diagram')out.push(...c.nodes.map(n=>n.label));}return out;}
export function validateScene(slide,scene,plan){
 const clean=s=>String(s).replace(/\s/g,'');const rendered=sceneText(scene).map(clean).join('\n');
 const missing=expectedText(slide).filter(t=>!rendered.includes(clean(t)));
 if(missing.length)throw Error('Authored content was not rendered on '+slide.id+': '+JSON.stringify(missing));
 for(const o of scene.objects){
  if(o.type==='table'){
   if(contrast(o.color,o.fill)<4.5||contrast(o.headerColor,o.headerFill)<4.5)scene.warnings.push({kind:'contrast',id:o.id,scope:'table'});
   for(const [ri,row] of o.rows.entries())for(const cell of row)if(typeof cell==='object'){const opt=cell.options||{};if(contrast(opt.color||(ri?o.color:o.headerColor),opt.fill||(ri?o.fill:o.headerFill))<4.5)scene.warnings.push({kind:'contrast',id:o.id,scope:'table-cell',row:ri});}
  }else if(o.type==='chart'&&contrast(o.color,o.background)<4.5)scene.warnings.push({kind:'contrast',id:o.id,scope:'chart-labels'});
  else if(['text','code'].includes(o.type)&&contrast(o.color,o.fill||o.backgroundColor||scene.background)<3)scene.warnings.push({kind:'contrast',id:o.id,scope:'text',ratio:contrast(o.color,o.fill||o.backgroundColor||scene.background)});
  if(['text','code'].includes(o.type))for(const run of o.runs||[]){const ratio=contrast(run.color||o.color,o.fill||o.backgroundColor||scene.background);if(run.text?.trim()&&ratio<(o.type==='code'?4.5:3))scene.warnings.push({kind:'contrast',id:o.id,scope:'text-run',ratio});}
  if(o.semantic&&o.fontSize&&o.fontSize<20)scene.warnings.push({kind:'readability',id:o.id,fontSize:o.fontSize});
  if(plan.quality?.safe_zone&&o.semantic){const [l,t,r,b]=plan.quality.safe_zone;if(o.bbox[0]<l||o.bbox[1]<t||o.bbox[0]+o.bbox[2]>r||o.bbox[1]+o.bbox[3]>b)scene.warnings.push({kind:'safe-zone',id:o.id,bbox:o.bbox});}
  const brand=plan.brand;
  if(brand&&o.semantic){if(brand.fonts?.length&&o.font&&!brand.fonts.includes(o.font))scene.warnings.push({kind:'brand-font',id:o.id,font:o.font});if(brand.colors?.length&&o.color&&!brand.colors.map(x=>x.replace('#','').toLowerCase()).includes(o.color.toLowerCase()))scene.warnings.push({kind:'brand-color',id:o.id,color:o.color});}
 }
 if(plan.brand?.required_logo&&!scene.objects.some(o=>o.type==='image'&&o.path===plan.brand.required_logo))scene.warnings.push({kind:'brand-logo',id:slide.id});
 const fatal=scene.warnings.filter(x=>['overflow','contrast','brand-font','brand-color','brand-logo','safe-zone'].includes(x.kind));
 if(fatal.length)throw Error('Scene quality failed '+slide.id+': '+JSON.stringify(fatal));
 return {slide_id:slide.id,expected:expectedText(slide),verified:true};
}
