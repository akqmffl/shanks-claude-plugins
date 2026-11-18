// Executed in the browser only to measure layout. No page raster enters a PPTX.
export function extractScene({slideId,components=[]}){
 const slide=document.querySelector('.slide');const sr=slide.getBoundingClientRect();
 const objects=[],warnings=[],seen=new Set();let sequence=0;
 // Materialize non-texture pseudo-elements so border-only shapes and transforms
 // use the same measured geometry as ordinary elements. Originals are hidden.
 for(const el of [slide,...slide.querySelectorAll('*')])for(const pseudo of ['::before','::after']){
  const ps=getComputedStyle(el,pseudo);
  if(ps.content==='none'||ps.content==='normal'||ps.display==='none'||ps.position!=='absolute')continue;
  if(ps.backgroundImage.includes('radial-gradient')&&/px/.test(ps.backgroundSize))continue;
  const replacement=document.createElement('span');replacement.dataset.materializedPseudo=pseudo;
  for(const key of ps)replacement.style.setProperty(key,ps.getPropertyValue(key));
  replacement.style.setProperty('content','normal');replacement.style.setProperty('pointer-events','none');
  if(ps.content&&!['""',"''"].includes(ps.content))replacement.textContent=ps.content.replace(/^["']|["']$/g,'');
  if(pseudo==='::before')el.prepend(replacement);else el.append(replacement);
  el.dataset[pseudo==='::before'?'hideBefore':'hideAfter']='true';
 }
 const hide=document.createElement('style');hide.textContent='[data-hide-before]::before,[data-hide-after]::after{content:none!important}';document.head.append(hide);
 const componentMap=new Map(components.map(c=>[c.id,c]));
 const bounds=el=>{const r=el.getBoundingClientRect();return [r.x-sr.x,r.y-sr.y,r.width,r.height]};
 const rotation=el=>{let angle=0;for(let e=el;e&&e!==slide;e=e.parentElement){const m=new DOMMatrix(getComputedStyle(e).transform);angle+=Math.atan2(m.b,m.a)*180/Math.PI;}return angle;};
 const geometry=el=>{const b=bounds(el),a=rotation(el);if(Math.abs(a)>.001){let sx=1,sy=1;for(let e=el;e&&e!==slide;e=e.parentElement){const m=new DOMMatrix(getComputedStyle(e).transform);sx*=Math.hypot(m.a,m.b);sy*=Math.hypot(m.c,m.d);}const w=el.offsetWidth*sx,h=el.offsetHeight*sy;return {box:[b[0]+b[2]/2-w/2,b[1]+b[3]/2-h/2,w,h],rotation:a};}return {box:b,rotation:0};};
 const opacity=el=>{let value=1;for(let e=el;e;e=e.parentElement){value*=Number(getComputedStyle(e).opacity);if(e===slide)break;}return value;};
 const color=s=>{const m=s?.match(/rgba?\(([^)]+)\)/);if(!m)return null;const n=m[1].split(/[, /]+/).map(Number);return {hex:n.slice(0,3).map(v=>Math.max(0,Math.min(255,Math.round(v))).toString(16).padStart(2,'0')).join(''),alpha:n[3]??1};};
 function background(el){
  if(!el)return 'ffffff';const style=getComputedStyle(el),stops=[...style.backgroundImage.matchAll(/rgba?\([^)]+\)/g)].map(m=>color(m[0])).filter(c=>c?.alpha===1);
  if(stops.length)return stops[Math.floor(stops.length/2)].hex;
  const c=color(style.backgroundColor);if(!c?.alpha)return background(el.parentElement);if(c.alpha>=1)return c.hex;
  const under=background(el.parentElement),rgb=c.hex.match(/../g).map(x=>parseInt(x,16)),base=under.match(/../g).map(x=>parseInt(x,16));return rgb.map((v,i)=>Math.round(v*c.alpha+base[i]*(1-c.alpha)).toString(16).padStart(2,'0')).join('');
 }
 function add(o){if(!o.id)o.id=`${slideId}.auto.${String(++sequence).padStart(3,'0')}`;if(seen.has(o.id))o.id+='.'+(++sequence);seen.add(o.id);objects.push(o);}
 function layers(s){let depth=0,start=0,out=[];for(let i=0;i<s.length;i++){if(s[i]==='(')depth++;if(s[i]===')')depth--;if(s[i]===','&&!depth){out.push(s.slice(start,i).trim());start=i+1;}}out.push(s.slice(start).trim());return out;}
 function browserLines(el,fontSize){
  const walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT),rows=[];let previousY=null;
  while(walker.nextNode()){
   const node=walker.currentNode;
   if(node.parentElement.closest('[data-materialized-pseudo]')&&!el.dataset.materializedPseudo)continue;
   for(let i=0;i<node.textContent.length;i++){
    const range=document.createRange();range.setStart(node,i);range.setEnd(node,i+1);const rect=range.getBoundingClientRect();
    if(!rect.width||!rect.height)continue;
    if(previousY===null||Math.abs(rect.top-previousY)>fontSize*.45){rows.push('');previousY=rect.top;}
    rows[rows.length-1]+=node.textContent[i];
   }
  }
  return rows.map(x=>x.replace(/\s+/g,' ').trim()).filter(Boolean).join('\n');
 }
 function richRuns(el){
  const out=[],walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT);
  while(walker.nextNode()){
   const n=walker.currentNode;
   if(n.nodeType!==Node.TEXT_NODE&&n.nodeName!=='BR')continue;
   const content=n.nodeName==='BR'?'\n':n.textContent,cs=getComputedStyle(n.parentElement);
   if(!content||(n.parentElement.closest('[data-materialized-pseudo]')&&!el.dataset.materializedPseudo))continue;
   out.push({text:content,color:color(cs.color)?.hex,opacity:opacity(n.parentElement)*(color(cs.color)?.alpha??1),bold:parseInt(cs.fontWeight)>=600,italic:cs.fontStyle==='italic',underline:cs.textDecorationLine.includes('underline'),font:cs.fontFamily.split(',')[0].replaceAll('"',''),font_size:parseFloat(cs.fontSize)});
  }
  return out;
 }
 function checkInternal(el,id){if(el.scrollHeight>el.clientHeight+2||el.scrollWidth>el.clientWidth+2)warnings.push({kind:'overflow',scope:'internal',id,client:[el.clientWidth,el.clientHeight],scroll:[el.scrollWidth,el.scrollHeight]});}
 // Paint siblings in their stacking order, including materialized pseudo elements.
 function paintOrder(el){return [el,...[...el.children].map((e,i)=>({e,i,z:Number(getComputedStyle(e).zIndex)||0})).sort((a,b)=>a.z-b.z||a.i-b.i).flatMap(x=>paintOrder(x.e))];}
 for(const el of paintOrder(slide)){
  if(el.closest('[data-native]')&&el.closest('[data-native]')!==el)continue;
  if(el.closest('table')&&el.closest('table')!==el)continue;
  const cs=getComputedStyle(el);const geom=geometry(el),box=geom.box;const op=opacity(el);
  if(cs.display==='none'||cs.visibility==='hidden'||op===0||box[2]<.1||box[3]<.1)continue;
  const native=el.dataset.native;const cid=el.dataset.componentId;
  // Original HTML geometry tables remain a single native, cell-editable table.
  if(el.tagName==='TABLE'&&!native){
   const rows=[...el.rows],first=rows[0];if(!first)continue;
   const style=getComputedStyle(first.cells[0]),rowData=rows.map(r=>[...r.cells].map(c=>{const s=getComputedStyle(c);return {text:c.innerText,options:{bold:parseInt(s.fontWeight)>=600,color:color(s.color)?.hex||'222222',fill:background(c),align:s.textAlign==='center'?'center':'left',...(c.colSpan>1?{colspan:c.colSpan}:{}),...(c.rowSpan>1?{rowspan:c.rowSpan}:{})}};}));
   const columns=[...first.cells].flatMap(c=>Array(c.colSpan).fill(c.getBoundingClientRect().width/c.colSpan));
   add({id:cid,type:'table',bbox:box,rows:rowData,columnWidths:columns,rowHeights:rows.map(r=>r.getBoundingClientRect().height),font:style.fontFamily.split(',')[0].replaceAll('"',''),font_size:parseFloat(style.fontSize),color:color(style.color)?.hex||'222222',fill:background(el),headerFill:background(first.cells[0]),headerColor:color(style.color)?.hex||'222222',border:color(style.borderBottomColor)?.hex||'999999',semantic:true});continue;
  }
  if(native){
   const definition=componentMap.get(cid);
   if(!definition) {warnings.push({kind:'missing-definition',id:cid});continue;}
   const o={...definition,bbox:box,font:cs.fontFamily.split(',')[0].replaceAll('"',''),fontSize:Number.parseFloat(cs.fontSize),color:color(cs.color)?.hex||'222222',opacity:op,semantic:true,rotation:geom.rotation};
   o.backgroundColor=background(el);
   checkInternal(el,cid);
   if(native==='text'||native==='code'){
    o.align=cs.textAlign;
    o.runs=definition.runs||richRuns(el);o.text=definition.text||o.runs.map(r=>r.text).join('');
    if(native==='code')o.padding=16;
   }
   if(native==='table'){
    const rows=[...el.querySelectorAll('tr')];o.rowHeights=rows.map(r=>r.getBoundingClientRect().height);
    if(!o.columnWidths){const count=Math.max(...rows.map(r=>[...r.children].reduce((n,c)=>n+c.colSpan,0)));o.columnWidths=Array(count).fill(box[2]/count);}
    const height=rows.reduce((n,r)=>n+r.getBoundingClientRect().height,0);if(height>box[3]+2)warnings.push({kind:'overflow',scope:'table-height',id:cid,actual:height,available:box[3]});
   }
   if(native==='image'){const img=el.querySelector('img');if(!img?.naturalWidth)throw Error('Image asset failed to load: '+cid);o.assetAspect=img.naturalWidth/img.naturalHeight;}
   if(native==='diagram')for(const [i,node] of [...el.querySelectorAll('.diagram-node')].entries())checkInternal(node,cid+'.node.'+i);
   add(o);continue;
  }
  const bg=color(cs.backgroundColor);const border=color(cs.borderTopColor);const sides=['Top','Right','Bottom','Left'];
  const uniform=sides.every(s=>cs['border'+s+'Width']===cs.borderTopWidth&&cs['border'+s+'Color']===cs.borderTopColor);
  const bw=uniform?(parseFloat(cs.borderTopWidth)||0):0;
  const shadows=[...cs.boxShadow.matchAll(/(rgba?\([^)]+\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px\s+(-?[\d.]+)px/g)];
  let innerShadow;
  for(const match of shadows){
   const paint=color(match[1]),dx=+match[2],dy=+match[3],blur=+match[4],spread=+match[5];
   if(paint&&blur===0&&!cs.boxShadow.includes('inset'))add({type:'shape',bbox:[box[0]+dx-spread,box[1]+dy-spread,box[2]+spread*2,box[3]+spread*2],shape:parseFloat(cs.borderRadius)>2?'roundRect':'rect',fill:paint.hex,opacity:paint.alpha*op,semantic:false});
   else if(paint){const shadow={type:cs.boxShadow.includes('inset')?'inner':'outer',color:paint.hex,opacity:paint.alpha*op,blur:blur*.6,offset:Math.hypot(dx,dy)*.6,angle:(Math.atan2(dy,dx)*180/Math.PI+360)%360};if(shadow.type==='inner')innerShadow=shadow;else add({type:'shape',bbox:[box[0]-spread,box[1]-spread,box[2]+spread*2,box[3]+spread*2],shape:parseFloat(cs.borderRadius)>2?'roundRect':'rect',fill:bg?.alpha?bg.hex:background(el),opacity:op,rotation:geom.rotation,shadow,semantic:false});}
  }
  if(el===slide || (bg?.alpha>0) || bw>0 || cs.backgroundImage!=='none'){
   let shape='rect';const radius=parseFloat(cs.borderTopLeftRadius)||0;
   if(radius>=Math.min(box[2],box[3])*.45)shape='ellipse';else if(radius>2)shape='roundRect';
   const radii=['TopLeft','TopRight','BottomRight','BottomLeft'].map(c=>cs['border'+c+'Radius']);
   add({type:'shape',id:cid?cid+'.background':undefined,bbox:box,shape,fill:bg?.alpha?bg.hex:null,opacity:(bg?.alpha||0)*op,line:bw?border?.hex:null,lineWidth:bw,lineOpacity:(border?.alpha??1)*op,clip:cs.clipPath,radii,rotation:geom.rotation,shadow:innerShadow,blend:cs.mixBlendMode,blendBase:background(el.parentElement),semantic:false});
   if(cs.backgroundImage!=='none')for(const layer of layers(cs.backgroundImage).reverse()){
    if(layer.startsWith('repeating-linear-gradient')){
     const pixels=[...layer.matchAll(/([\d.]+)px/g)].map(m=>+m[1]),step=Math.max(...pixels),thickness=pixels.find(n=>n>0),paint=color(layer);
     if(layer.includes('180deg')&&step>0&&paint)for(let y=0;y<box[3];y+=step)add({type:'shape',bbox:[box[0],box[1]+y,box[2],thickness],shape:'rect',fill:paint.hex,opacity:paint.alpha*op,semantic:false});
     else warnings.push({kind:'effect',effect:'unsupported-repeating-gradient',element:el.className});
    }else if(/^(linear|radial)-gradient/.test(layer)){
     add({type:'shape',bbox:box,shape,fill:null,gradient:layer,opacity:op,clip:cs.clipPath,radii,rotation:geom.rotation,semantic:false});
     if(layer.startsWith('radial-gradient'))warnings.push({kind:'effect',effect:'radial-gradient-native-path-approximation',element:el.className});
    }else warnings.push({kind:'effect',effect:'unsupported-background-image',element:el.className});
   }
  }
  const triangle=parseFloat(cs.width)===0&&parseFloat(cs.height)===0&&sides.some(s=>parseFloat(cs['border'+s+'Width'])>0&&color(cs['border'+s+'Color'])?.alpha);
  if(triangle){const side=sides.find(s=>parseFloat(cs['border'+s+'Width'])>0&&color(cs['border'+s+'Color'])?.alpha),clips={Bottom:'polygon(50% 0%,100% 100%,0% 100%)',Top:'polygon(0% 0%,100% 0%,50% 100%)',Left:'polygon(0% 0%,100% 50%,0% 100%)',Right:'polygon(100% 0%,100% 100%,0% 50%)'};add({type:'shape',bbox:box,shape:'rect',fill:color(cs['border'+side+'Color']).hex,clip:clips[side],rotation:geom.rotation,semantic:false});}
  for(const side of sides){
   const width=parseFloat(cs['border'+side+'Width'])||0;if(!width||uniform||triangle)continue;
   const lineColor=color(cs['border'+side+'Color']);if(!lineColor?.alpha)continue;
   const b=side==='Left'?[box[0],box[1],0,box[3]]:side==='Right'?[box[0]+box[2],box[1],0,box[3]]:side==='Top'?[box[0],box[1],box[2],0]:[box[0],box[1]+box[3],box[2],0];
   add({type:'line',bbox:b,color:lineColor.hex,lineWidth:width,lineOpacity:lineColor.alpha*op,semantic:false});
  }
  if(el.tagName==='IMG') {add({type:'image',id:cid,bbox:box,path:el.src,semantic:false});continue;}
  // One paragraph/leaf is one editable text box; nested inline markup remains text runs.
  const hasBlockChild=[...el.children].some(c=>!['SPAN','B','STRONG','EM','I','U','BR','SMALL','SUP','SUB','A'].includes(c.tagName));
  const candidateRuns=!hasBlockChild?richRuns(el):[],candidateText=candidateRuns.map(r=>r.text).join('').trim();
  if(!hasBlockChild && candidateText && !['STYLE','SCRIPT','SVG','PATH'].includes(el.tagName)){
   const parentInline=!el.dataset.materializedPseudo&&el.parentElement && [...el.parentElement.children].every(c=>['SPAN','B','STRONG','EM','I','U','BR','SMALL','SUP','SUB','A'].includes(c.tagName)) && ['SPAN','B','STRONG','EM','I','U','SMALL','SUP','SUB','A'].includes(el.tagName);
   if(!parentInline){
    // CSS line boxes may intentionally be tighter than glyph ink. Expand the
    // editable frame to the measured ink when the browser itself permits it.
    if(cs.overflow==='visible')box[3]=Math.max(box[3],el.scrollHeight);
    else checkInternal(el,cid||el.className);
    const px=parseFloat(cs.paddingLeft)||0,py=parseFloat(cs.paddingTop)||0;
    let text=candidateText;const measured=browserLines(el,parseFloat(cs.fontSize));const preserveLines=measured.replace(/\s/g,'')===text.replace(/\s/g,'');if(preserveLines)text=measured;
    const runs=candidateRuns,mixed=new Set(runs.map(r=>JSON.stringify({...r,text:''}))).size>1;
    const ts=cs.textShadow.match(/(rgba?\([^)]+\))\s+(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px/),shadow=ts?{type:'outer',color:color(ts[1]).hex,opacity:color(ts[1]).alpha*op,offset:Math.hypot(+ts[2],+ts[3])*.6,angle:(Math.atan2(+ts[3],+ts[2])*180/Math.PI+360)%360,blur:+ts[4]*.6}:undefined;
    // Office's font ink box includes extra ascent/descent beyond CSS line boxes.
    // Reserve frame height without shrinking text or changing its top position.
    const inkReserve=parseFloat(cs.fontSize)*.6,textLeft=Math.max(0,box[0]+px-(['center','right'].includes(cs.textAlign)?inkReserve/(cs.textAlign==='center'?2:1):0));
    add({type:'text',id:cid,bbox:[textLeft,box[1]+py,Math.min(sr.width-textLeft,box[2]-px-(parseFloat(cs.paddingRight)||0)+inkReserve),box[3]-py-(parseFloat(cs.paddingBottom)||0)+inkReserve],text:mixed?candidateText:text,backgroundColor:background(el),runs:mixed?runs:undefined,font:cs.fontFamily.split(',')[0].replaceAll('"',''),fontSize:parseFloat(cs.fontSize),bold:parseInt(cs.fontWeight)>=600,italic:cs.fontStyle==='italic',color:color(cs.color)?.hex||'222222',opacity:op*(color(cs.color)?.alpha??1),align:cs.textAlign,letterSpacing:parseFloat(cs.letterSpacing)||0,lineHeight:parseFloat(cs.lineHeight)||parseFloat(cs.fontSize)*1.2,preserveLines:!mixed&&preserveLines,rotation:geom.rotation,shadow,semantic:true});
   }
  }
  if(cs.boxShadow!=='none'&&!shadows.length) warnings.push({kind:'effect',effect:'unparsed-box-shadow',element:el.className});
  if(cs.mixBlendMode!=='normal')warnings.push({kind:'effect',effect:'blend-mode-'+cs.mixBlendMode,element:el.className});
  if(cs.backdropFilter&&cs.backdropFilter!=='none')warnings.push({kind:'effect',effect:'backdrop-'+cs.backdropFilter,element:el.className});
  if(cs.filter!=='none')warnings.push({kind:'effect',effect:'filter-'+cs.filter,element:el.className});
  for(const pseudo of ['::before','::after']){
   const ps=getComputedStyle(el,pseudo);if(ps.content==='none'||ps.display==='none')continue;
   const pb=color(ps.backgroundColor);const pw=parseFloat(ps.width),ph=parseFloat(ps.height);
   if(pb?.alpha&&pw>0&&ph>0){
    const left=Number.isFinite(parseFloat(ps.left))?parseFloat(ps.left):0,top=Number.isFinite(parseFloat(ps.top))?parseFloat(ps.top):0;
    add({type:'shape',bbox:[box[0]+left,box[1]+top,pw,ph],shape:parseFloat(ps.borderRadius)>Math.min(pw,ph)*.4?'ellipse':'rect',fill:pb.hex,opacity:pb.alpha,semantic:false});
   }
   if(ps.backgroundImage!=='none'){
    let rendered=true;const sizes=layers(ps.backgroundSize);
    for(const [i,layer] of layers(ps.backgroundImage).entries()){
     const pos=layer.match(/circle at ([\d.]+)% ([\d.]+)%/),paint=color(layer),pixels=[...layer.matchAll(/([\d.]+)px/g)].map(m=>+m[1]),size=sizes[i%sizes.length].match(/([\d.]+)px\s+([\d.]+)px/);
     if(layer.startsWith('radial-gradient')&&pos&&paint&&size&&pixels.length&&Math.max(...pixels)<=4){
      const dx=+size[1],dy=+size[2],radius=Math.max(...pixels);
      for(let y=+pos[2]/100*dy;y<box[3];y+=dy)for(let x=+pos[1]/100*dx;x<box[2];x+=dx)add({type:'shape',bbox:[box[0]+x-radius,box[1]+y-radius,radius*2,radius*2],shape:'ellipse',fill:paint.hex,opacity:paint.alpha*Number(ps.opacity)*op,blend:ps.mixBlendMode,blendBase:background(el),semantic:false});
     }else if(layer.startsWith('linear-gradient'))add({type:'shape',bbox:[box[0],box[1],pw||box[2],ph||box[3]],shape:'rect',fill:null,gradient:layer,semantic:false});
     else rendered=false;
    }
    if(!rendered)warnings.push({kind:'decorative-texture',element:el.className,pseudo});
   }
  }
 }
 for(const o of objects){if(o.semantic && (o.bbox[0]<-1||o.bbox[1]<-1||o.bbox[0]+o.bbox[2]>sr.width+1||o.bbox[1]+o.bbox[3]>sr.height+1))warnings.push({kind:'overflow',id:o.id,bbox:o.bbox});}
 return {id:slideId,objects,warnings,width:sr.width,height:sr.height};
}
