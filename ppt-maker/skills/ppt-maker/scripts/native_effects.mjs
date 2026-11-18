// Multiply ink is resolved as editable vector intersections, never a page bitmap.
const rgb=h=>h.match(/../g).map(x=>parseInt(x,16));
const hex=a=>a.map(n=>Math.max(0,Math.min(255,Math.round(n))).toString(16).padStart(2,'0')).join('');
function polygon(o){
 const [x,y,w,h]=o.bbox;
 const roundEllipse=o.radii?.length===4&&o.radii.every(r=>String(r).includes('%')&&parseFloat(r)>=50);
 let points=o.shape==='ellipse'||roundEllipse?Array.from({length:96},(_,i)=>[x+w/2+Math.cos(i*Math.PI/48)*w/2,y+h/2+Math.sin(i*Math.PI/48)*h/2]):[[x,y],[x+w,y],[x+w,y+h],[x,y+h]];
 if(o.clip?.startsWith('polygon(')){const matches=[...o.clip.matchAll(/(-?[\d.]+)%\s+(-?[\d.]+)%/g)];if(matches.length>=3)points=matches.map(m=>[x+ +m[1]*w/100,y+ +m[2]*h/100]);}
 const a=(o.rotation||0)*Math.PI/180,cx=x+w/2,cy=y+h/2;
 return points.map(([px,py])=>[cx+(px-cx)*Math.cos(a)-(py-cy)*Math.sin(a),cy+(px-cx)*Math.sin(a)+(py-cy)*Math.cos(a)]);
}
function intersect(subject,clip){
 const cross=(a,b,p)=>(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]);let output=subject;
 for(let i=0;i<clip.length&&output.length;i++){
  const a=clip[i],b=clip[(i+1)%clip.length],input=output;output=[];let s=input.at(-1);
  for(const e of input){const ds=cross(a,b,s),de=cross(a,b,e),si=ds>=-.00001,ei=de>=-.00001;if(si!==ei){const t=ds/(ds-de);output.push([s[0]+(e[0]-s[0])*t,s[1]+(e[1]-s[1])*t]);}if(ei)output.push(e);s=e;}
 }
 return output;
}
export function resolveEffects(scene){
 if(scene.effectsResolved)return;
 const painted=[];let count=0;
 for(const original of scene.objects){
  if(original.blend!=='multiply'||original.type!=='shape'||!original.fill){painted.push(original);continue;}
  const source=rgb(original.fill),base=rgb(original.blendBase||scene.background||'ffffff'),alpha=original.opacity??1;
  const sourcePolygon=polygon(original),overlays=[];
  for(const under of painted){
   if(under.type!=='shape'||!under.fill||under.gradient||under.semantic||under.opacity===0)continue;
   const [x,y,w,h]=original.bbox,[ux,uy,uw,uh]=under.bbox;if(x>ux+uw||ux>x+w||y>uy+uh||uy>y+h)continue;
   const region=intersect(sourcePolygon,polygon(under));if(region.length<3)continue;
   const below=rgb(under.fill).map((n,i)=>n*(under.opacity??1)+base[i]*(1-(under.opacity??1)));
   const fill=hex(below.map((n,i)=>n*(1-alpha)+n*source[i]/255*alpha));
   const minx=Math.min(...region.map(p=>p[0])),miny=Math.min(...region.map(p=>p[1])),rw=Math.max(...region.map(p=>p[0]))-minx,rh=Math.max(...region.map(p=>p[1]))-miny;if(rw<.01||rh<.01)continue;
   overlays.push({id:original.id+'.multiply.'+overlays.length,type:'shape',shape:'rect',bbox:[minx,miny,rw,rh],fill,opacity:1,clip:'polygon('+region.map(([px,py])=>`${(px-minx)/rw*100}% ${(py-miny)/rh*100}%`).join(',')+')',semantic:false});
  }
  painted.push({...original,fill:hex(source.map((n,i)=>n*base[i]/255)),blend:'normal'},...overlays);count++;
 }
 scene.objects=painted;scene.effectsResolved=true;scene.resolvedMultiply=count;
 if(count)scene.warnings=scene.warnings.filter(w=>w.effect!=='blend-mode-multiply');
}
