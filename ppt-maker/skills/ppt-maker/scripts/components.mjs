// Shared resolved component styles drive both browser previews and native objects.
export const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const hex=x=>{const value=String(x||'#222222'),rgb=value.match(/rgba?\(([^)]+)\)/);if(rgb)return rgb[1].split(/[, /]+/).slice(0,3).map(x=>Math.round(+x).toString(16).padStart(2,'0')).join('');const h=value.replace('#','');return h.length===3?h.split('').map(x=>x+x).join(''):h;};
const paint=(x,bg)=>{const match=String(x).match(/rgba\(([^)]+)\)/);if(!match)return hex(x);const a=match[1].split(/[, /]+/).map(Number),b=hex(bg).match(/../g).map(x=>parseInt(x,16));return b.map((v,i)=>Math.round(a[i]*a[3]+v*(1-a[3])).toString(16).padStart(2,'0')).join('');};
export function contrast(a,b){const lum=h=>{const rgb=hex(h).match(/../g).map(v=>parseInt(v,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;};const x=lum(a),y=lum(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);}
const ink=bg=>contrast(bg,'FFFFFF')>contrast(bg,'000000')?'FFFFFF':'000000';
export function resolveComponent(c,theme){
 const v=theme.vars,fg=hex(v.fg),bg=hex(v.bg),accent=hex(v.accent),panel=paint(v.panel||v.bg,bg);
 const result={...c,color:hex(c.color||v.fg),font_size:c.font_size||theme.typography?.body_size||30};
 if(c.type==='table'){const fill=paint(c.fill||v.panel||v.bg,bg);Object.assign(result,{fill,color:c.color?hex(c.color):contrast(fg,fill)>=4.5?fg:ink(fill),headerFill:hex(c.headerFill||v.accent),headerColor:hex(c.headerColor||ink(c.headerFill||accent)),border:paint(c.border||v.muted||v.fg,bg),font_size:c.font_size||26});}
 if(c.type==='chart')Object.assign(result,{colors:(c.colors||theme.custom?.chart_colors||[accent,hex(v.accent2||v.fg),hex(v.muted||v.fg)]).map(hex),background:bg,color:c.color?hex(c.color):contrast(fg,bg)>=4.5?fg:ink(bg),font_size:24});
 if(c.type==='code')Object.assign(result,{fill:paint(theme.sourceTokens?.['code-bg']||v.panel||v.bg,bg),color:ink(paint(theme.sourceTokens?.['code-bg']||v.panel||v.bg,bg)),font_size:c.font_size||26,font:'Consolas'});
 if(c.type==='diagram')Object.assign(result,{nodes:c.nodes.map(n=>({...n,fill:hex(n.fill||panel),color:hex(n.color||fg),line:hex(n.line||accent)})),edges:(c.edges||[]).map(e=>({...e,color:hex(e.color||accent)}))});
 return result;
}

export function richHtml(c){
 const runs=c.runs||[{text:c.text||''}];
 return runs.map(r=>`<span style="color:#${hex(r.color||c.color)};font-weight:${r.bold?700:400};font-style:${r.italic?'italic':'normal'};${r.underline?'text-decoration:underline;':''}${r.font_size?'font-size:'+r.font_size+'px;':''}${r.font?'font-family:'+esc(r.font)+';':''}">${esc(r.text).replaceAll('\n','<br>')}</span>`).join('');
}

export function codeRuns(c){
 if(c.runs)return c.runs;
 const pattern=/(\/\/[^\n]*|#[^\n]*|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:const|let|var|function|return|if|else|for|while|class|def|import|from|as|try|except|await|async|True|False|null|None)\b|\b\d+(?:\.\d+)?\b)/g;
 const light=contrast(c.fill||'FFFFFF','000000')>contrast(c.fill||'FFFFFF','FFFFFF');
 const palette=light?['3F6250','923A20','416528','12549C']:['8CAE9C','CE9178','B5CEA8','79B8FF'];
 const background=c.fill||'FFFFFF',target=hex(ink(background)).match(/../g).map(x=>parseInt(x,16));
 for(let p=0;p<palette.length;p++){const start=palette[p].match(/../g).map(x=>parseInt(x,16));for(let step=0;step<=20;step++){const color=start.map((n,i)=>Math.round(n*(1-step/20)+target[i]*step/20).toString(16).padStart(2,'0')).join('');if(contrast(color,background)>=4.5){palette[p]=color;break;}}}
 const parts=[];let pos=0;
 for(const m of (c.text||'').matchAll(pattern)){if(m.index>pos)parts.push({text:c.text.slice(pos,m.index),color:c.color});const t=m[0];parts.push({text:t,color:/^(\/\/|#)/.test(t)?palette[0]:/^["']/.test(t)?palette[1]:/^\d/.test(t)?palette[2]:palette[3],bold:/^[a-z]/i.test(t)});pos=m.index+t.length;}
 if(pos<(c.text||'').length)parts.push({text:c.text.slice(pos),color:c.color});return parts;
}

export function chartSvg(c,w,h){
 const col=c.colors,fg='#'+c.color,bg='#'+c.background;let body='';
 const title=c.title?`<text x="${w/2}" y="30" text-anchor="middle" font-size="24">${esc(c.title)}</text>`:'';
 const L=78,T=58,R=w-28,B=h-95,W=R-L,H=B-T;
 const vals=c.series.flatMap(s=>s.values);let low=Math.min(0,...vals),high=Math.max(0,...vals);if(high===low)high=low+1;
 if(c.chart_type==='stacked'){low=Math.min(0,...c.categories.map((_,j)=>c.series.reduce((a,s)=>a+Math.min(0,s.values[j]),0)));high=Math.max(1,...c.categories.map((_,j)=>c.series.reduce((a,s)=>a+Math.max(0,s.values[j]),0)));}
 const y=v=>B-(v-low)/(high-low)*H,x=j=>L+(j+.5)*W/c.categories.length,zero=y(0);
 const tx=(x,y,t,size=18,anchor='middle')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" font-size="${size}">${esc(t)}</text>`;
 const colors=j=>'#'+col[j%col.length];
 if(['pie','doughnut'].includes(c.chart_type)){
  let start=-Math.PI/2;const total=c.series[0].values.reduce((a,b)=>a+b,0),cx=w/2,cy=(T+B)/2,r=Math.min(W,H)*.43;
  c.series[0].values.forEach((v,j)=>{const a=v/total*2*Math.PI,end=start+a;const p=t=>[cx+Math.cos(t)*r,cy+Math.sin(t)*r];const q=p(start),e=p(end);body+=a>=2*Math.PI-.0001?`<circle cx="${cx}" cy="${cy}" r="${r}" fill="${colors(j)}"/>`:`<path d="M${cx},${cy} L${q} A${r},${r} 0 ${a>Math.PI?1:0} 1 ${e} Z" fill="${colors(j)}"/>`;body+=tx(cx+Math.cos(start+a/2)*r*.72,cy+Math.sin(start+a/2)*r*.72,`${c.categories[j]}: ${v}`,16);start=end;});
  if(c.chart_type==='doughnut')body+=`<circle cx="${cx}" cy="${cy}" r="${r*.52}" fill="${bg}"/>`;
 }else if(c.chart_type==='radar'){
  const cx=w/2,cy=(T+B)/2,r=Math.min(W,H)*.43,max=Math.max(...vals.map(Math.abs),1),point=(j,v)=>[cx+Math.sin(j*2*Math.PI/c.categories.length)*r*v/max,cy-Math.cos(j*2*Math.PI/c.categories.length)*r*v/max];
  c.categories.forEach((v,j)=>{const [px,py]=point(j,max);body+=`<path d="M${cx},${cy} L${px},${py}" stroke="${fg}" opacity=".4"/>`+tx(px,py-8,v,16);});
  c.series.forEach((s,k)=>body+=`<polygon points="${s.values.map((v,j)=>point(j,v).join(',')).join(' ')}" stroke="${colors(k)}" fill="${colors(k)}" fill-opacity=".12" stroke-width="3"/>`);
 }else if(c.chart_type==='bar'){
  const xx=v=>L+(v-low)/(high-low)*W;body+=`<path d="M${xx(0)},${T} V${B}" stroke="${fg}"/>`;
  c.categories.forEach((v,j)=>{const yy=T+(j+.5)*H/c.categories.length;body+=tx(L-8,yy,v,17,'end');c.series.forEach((s,k)=>{const hh=H/c.categories.length/(c.series.length+1),yy2=yy+(k-c.series.length/2)*hh;body+=`<rect x="${Math.min(xx(0),xx(s.values[j]))}" y="${yy2}" width="${Math.abs(xx(s.values[j])-xx(0))}" height="${hh*.8}" fill="${colors(k)}"/>`+tx(xx(s.values[j])+7,yy2+hh*.65,s.values[j],15,'start');});});
 }else{
  body+=`<path d="M${L},${T} V${B} H${R} M${L},${zero} H${R}" stroke="${fg}" fill="none" opacity=".7"/>`;
  for(let t=0;t<=4;t++){const v=low+(high-low)*t/4;body+=tx(L-10,y(v)+6,Number(v.toPrecision(4)),16,'end');}
  c.categories.forEach((v,j)=>body+=tx(x(j),B+26,v,17));
  if(c.chart_type==='stacked'){
   c.categories.forEach((_,j)=>{let positive=0,negative=0;c.series.forEach((s,k)=>{const v=s.values[j],base=v>=0?positive:negative;if(v>=0)positive+=v;else negative+=v;const end=base+v,bw=W/c.categories.length*.6;body+=`<rect x="${x(j)-bw/2}" y="${Math.min(y(base),y(end))}" width="${bw}" height="${Math.abs(y(end)-y(base))}" fill="${colors(k)}"/>`+tx(x(j),y((base+end)/2),v,15);});});
  }else c.series.forEach((s,k)=>{
   const type=c.chart_type==='combo'?(k?'line':'column'):c.chart_type;
   const xmin=Math.min(...c.categories),xmax=Math.max(...c.categories),xx=j=>type==='scatter'?L+(Number(c.categories[j])-xmin)/(xmax-xmin||1)*W:x(j);
   if(['line','area','scatter'].includes(type)){
    const pts=s.values.map((v,j)=>[xx(j),y(v)]);
    if(type==='area')body+=`<path d="M${pts[0][0]},${zero} L${pts.map(p=>p.join(',')).join(' L')} L${pts.at(-1)[0]},${zero} Z" fill="${colors(k)}" fill-opacity=".25"/>`;
    if(type!=='scatter')body+=`<polyline points="${pts.map(p=>p.join(',')).join(' ')}" fill="none" stroke="${colors(k)}" stroke-width="3"/>`;
    pts.forEach(([px,py],j)=>body+=`<circle cx="${px}" cy="${py}" r="5" fill="${colors(k)}"/>`+tx(px,py-10,s.values[j],15));
   }else s.values.forEach((v,j)=>{const bw=W/c.categories.length/(c.series.length+1),px=x(j)+(k-c.series.length/2)*bw;body+=`<rect x="${px}" y="${Math.min(y(v),zero)}" width="${bw*.85}" height="${Math.abs(y(v)-zero)}" fill="${colors(k)}"/>`+tx(px+bw*.42,y(v)+(v<0?20:-10),v,16);});
  });
 }
 const legend=c.series.map((s,k)=>`<tspan fill="${colors(k)}">■ </tspan>${esc(s.name)}`).join('  ');
 if(c.category_title)body+=tx((L+R)/2,h-53,c.category_title,17);
 if(c.value_title||c.unit)body+=`<text x="18" y="${(T+B)/2}" transform="rotate(-90 18 ${(T+B)/2})" text-anchor="middle" font-size="17">${esc(c.value_title||c.unit)}</text>`;
 body+=`<text x="${w/2}" y="${h-24}" text-anchor="middle" font-size="18">${legend}</text>`;
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" style="display:block;background:${bg};color:${fg};font-family:inherit;fill:currentColor" aria-label="${esc(c.chart_type)} chart">${title}${body}</svg>`;
}

export function boxesFor(slide,layout,width=1600,spacing={}){
 const margin=spacing.margin??100,bodyY=spacing.body_y??260;
 const area=[margin,bodyY,width-margin*2,800-bodyY],n=slide.components?.length||1;
 let title=[margin,spacing.title_y??100,width-margin*2,90],message=[margin,(spacing.title_y??100)+100,width-margin*2,50];
 if(layout==='centered'){title=[200,230,width-400,100];message=[200,350,width-400,65];area.splice(0,4,200,470,width-400,280);}
 if(layout==='editorial'){title=[100,390,width*.7,100];message=[100,515,width*.5,60];area.splice(0,4,100,610,width*.5,190);}
 if(slide.role==='divider'){title=[100,300,width-200,110];message=[100,430,width-200,70];area.splice(0,4,100,540,width-200,260);}
 if(slide.role==='quote'){title=[150,110,width-300,80];message=[180,240,width-360,150];area.splice(0,4,180,460,width-360,290);}
 const boxes=[];const columns=(layout==='split'||slide.role==='comparison')?2:slide.role==='cards'?Math.min(3,n):slide.role==='process'?Math.min(4,n):1;
 const rows=Math.ceil(n/columns),gap=spacing.gap??28;
 for(let i=0;i<n;i++){const cw=(area[2]-gap*(columns-1))/columns,ch=(area[3]-gap*(rows-1))/rows;boxes.push([area[0]+i%columns*(cw+gap),area[1]+Math.floor(i/columns)*(ch+gap),cw,ch]);}
 return {title,message,boxes,align:layout==='centered'?'center':'left'};
}

export function hydrateSlots(){
 const template=document.querySelector('#native-slot-content');if(!template)return;
 const slide=document.querySelector('.slide'),root=slide.getBoundingClientRect(),layer=document.createElement('div');layer.className='native-frame';layer.style.cssText='position:absolute;inset:0;pointer-events:none';
 for(const c of JSON.parse(template.dataset.slots||'[]')){
  const targets=slide.querySelectorAll(c.slot);if(targets.length!==1)throw Error('Native slot must match exactly one source container: '+c.slot);
  const target=targets[0],r=target.getBoundingClientRect(),el=template.content.querySelector('[data-component-id="'+CSS.escape(c.id)+'"]');
  if(!el||r.width<10||r.height<10)throw Error('Native source slot is empty or too small');
  target.replaceChildren();el.style.left=(r.x-root.x)+'px';el.style.top=(r.y-root.y)+'px';el.style.width=r.width+'px';el.style.height=r.height+'px';
  const svg=el.querySelector('svg');if(svg){svg.setAttribute('width','100%');svg.setAttribute('height','100%');}
  layer.append(el);
 }
 slide.append(layer);template.remove();
}
