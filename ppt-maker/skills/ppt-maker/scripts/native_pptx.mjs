import fs from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import path from 'node:path';
import {runtime} from './style_engine.mjs';
import {resolveEffects} from './native_effects.mjs';
const require=createRequire(path.join(runtime.node_modules,'pptxgenjs','package.json'));
const PptxGenJS=require('pptxgenjs');
const scale=1/120; // 1600횞900 design coordinates -> 13 1/3횞7 1/2 inch slide.
const box=o=>({x:o.bbox[0]*scale,y:o.bbox[1]*scale,w:Math.max(.001,o.bbox[2]*scale),h:Math.max(.001,o.bbox[3]*scale)});
const line=o=>({color:o.line||o.color||'222222',width:Math.max(.1,(o.lineWidth||1)*.6),transparency:Math.round((1-(o.lineOpacity??1))*100)});

function common(o){return {...box(o),objectName:o.id,altText:o.id,rotate:o.rotation||0};}

export async function writeNative(scenes,plan,out){
 const deck=new PptxGenJS();deck.defineLayout({name:'NATIVE_WIDE',width:plan.aspect_ratio==='4:3'?10:40/3,height:7.5});deck.layout='NATIVE_WIDE';
 deck.author='PPT Maker';deck.subject=plan.title;deck.title=plan.title;deck.company='';deck.lang='ko-KR';
 deck.theme={headFontFace:'Noto Sans KR',bodyFontFace:'Noto Sans KR',lang:'ko-KR'};
 const post=[];
 for(let n=0;n<scenes.length;n++){
  const scene=scenes[n],slide=deck.addSlide();resolveEffects(scene);const componentNames=[];
  slide.background={color:scene.background||'FFFFFF'};
  function emit(o){
   componentNames.push(o.id);
   const opts=common(o);
   if(o.type==='text'||o.type==='code'){
    const rich=o.runs?.length?o.runs.map(r=>({text:r.text,options:{color:r.color||o.color,bold:!!r.bold,italic:!!r.italic,underline:!!r.underline,fontFace:r.font||o.font,fontSize:(r.font_size||o.fontSize||30)*.6,transparency:Math.round((1-(r.opacity??o.opacity??1))*100)}})):o.text||'';
    slide.addText(rich,{...opts,fontFace:o.type==='code'?'Consolas':o.font||'Noto Sans KR',fontSize:(o.fontSize||o.font_size||30)*.6,color:o.color||'222222',bold:!!o.bold,italic:!!o.italic,align:['left','center','right','justify'].includes(o.align)?o.align:'left',valign:'top',margin:(o.padding||0)*.6,fill:o.fill?{color:o.fill}:undefined,wrap:!o.preserveLines,breakLine:false,paraSpaceAfter:0,lineSpacingMultiple:o.lineHeight?o.lineHeight/o.fontSize:1.2,charSpacing:(o.letterSpacing||0)*.6,transparency:Math.round((1-(o.opacity??1))*100)});
   } else if(o.type==='shape'){
    const fill=o.fill?{color:o.fill.replace('#',''),transparency:Math.round((1-(o.opacity??1))*100)}:{color:'FFFFFF',transparency:100};
    const shape=deck.ShapeType[o.shape||'rect']||deck.ShapeType.rect;
    slide.addShape(shape,{...opts,fill,line:o.line?line(o):{color:'FFFFFF',transparency:100},rotate:o.rotation||0,radius:o.shape==='roundRect'?.15:undefined});
    if(o.clip&&o.clip!=='none')post.push({slide:n+1,name:o.id,clip:o.clip,bbox:o.bbox});
    else if(o.radii?.some(r=>parseFloat(r)>0))post.push({slide:n+1,name:o.id,radii:o.radii,bbox:o.bbox});
    if(o.gradient&&o.gradient!=='none')post.push({slide:n+1,name:o.id,gradient:o.gradient,opacity:o.opacity??1,bbox:o.bbox});
   } else if(o.type==='line'){
    slide.addShape(deck.ShapeType.line,{...opts,line:{...line(o),beginArrowType:o.beginArrow,endArrowType:o.endArrow}});
   } else if(o.type==='image'){
    let imagePath=o.path.startsWith('file:')?fileURLToPath(o.path):o.path;
    if(!path.isAbsolute(imagePath))throw Error('Images must be authorized absolute local paths');
    awaitImageCheck(imagePath);
    const ratio=o.assetAspect||opts.w/opts.h,w=Math.min(opts.w,opts.h*ratio),h=w/ratio;
    slide.addImage({x:opts.x+(opts.w-w)/2,y:opts.y+(opts.h-h)/2,w,h,path:imagePath,objectName:o.id,altText:o.alt||o.id});
   } else if(o.type==='table'){
    const rows=o.rows.map((r,ri)=>r.map(v=>({text:String(typeof v==='object'?v.text:v??''),options:{bold:ri===0,fill:ri===0?(o.headerFill||'253B53'):(o.fill||'FFFFFF'),color:ri===0?(o.headerColor||'FFFFFF'):o.color||'222222',...(typeof v==='object'?v.options||{}:{})}})));
    slide.addTable(rows,{...opts,fontFace:o.font||'Noto Sans KR',fontSize:(o.font_size||27)*.6,border:{type:'solid',pt:.6,color:o.border||'B0B8C0'},margin:6,autoPage:false,colW:o.columnWidths?.map(x=>x*scale),rowH:o.rowHeights?.map(x=>x*scale),valign:'middle'});
   } else if(o.type==='chart'){
    const types={column:'bar',bar:'bar',line:'line',area:'area',pie:'pie',doughnut:'doughnut',scatter:'scatter',radar:'radar',stacked:'bar'};
    const t=types[o.chart_type];if(!t&&o.chart_type!=='combo')throw Error('Unsupported native chart '+o.chart_type);
    const data=o.series.map(s=>({name:s.name,labels:o.categories,values:s.values}));
    if(o.chart_type==='scatter'){
     if(o.categories.some(v=>typeof v!=='number'||!Number.isFinite(v)))throw Error('Scatter categories must be numeric x coordinates');
     data.unshift({name:o.category_title||'X',labels:o.categories.map(String),values:o.categories});
    }
    const options={...opts,showLegend:true,showTitle:!!o.title,title:o.title,showValue:true,catAxisLabelFontFace:'Noto Sans KR',catAxisLabelFontSize:12,valAxisLabelFontFace:'Noto Sans KR',valAxisLabelFontSize:12,titleFontFace:'Noto Sans KR',titleFontSize:18,legendFontFace:'Noto Sans KR',legendFontSize:11,showBorder:false,showCatName:false,showShadow:false,chartColors:o.colors||['4472C4','ED7D31','70AD47'],showCatName:false,showSerName:false,valAxisNumFmt:o.number_format||'0.##',dataLabelFormatCode:o.number_format||'0.##',showMarker:o.chart_type==='line',layout:{x:.12,y:.18,w:.76,h:.60},showCatName:false,barDir:o.chart_type==='bar'?'bar':'col',catAxisTitle:o.category_title||'',valAxisTitle:o.value_title||''};
    if(o.chart_type==='stacked')options.catName=false,options.barGrouping='stacked';
    options.showLegend=o.series.length>1||['pie','doughnut'].includes(o.chart_type);
    if(!['pie','doughnut'].includes(o.chart_type))options.chartColors=options.chartColors.slice(0,o.series.length);
    options.showCatAxisTitle=!!o.category_title;options.showValAxisTitle=!!(o.value_title||o.unit);options.valAxisTitle=o.value_title||o.unit||'';
    Object.assign(options,{color:o.color,catAxisLabelColor:o.color,valAxisLabelColor:o.color,legendColor:o.color,titleColor:o.color,dataLabelColor:o.color,catAxisTitleColor:o.color,valAxisTitleColor:o.color,chartArea:{fill:{color:o.background||scene.background}},plotArea:{fill:{color:o.background||scene.background}},catAxisLineColor:o.color,valAxisLineColor:o.color,catAxisTitleFontFace:'Noto Sans KR',valAxisTitleFontFace:'Noto Sans KR'});
    options.dataLabelFormatCode=o.number_format||'General';options.valAxisNumFmt=o.number_format||'General';
    if(o.chart_type==='combo') slide.addChart(data.map((d,i)=>({type:i?'line':'bar',data:[d],options:{}})),options);
    else slide.addChart(deck.ChartType[t],data,options);
   } else if(o.type==='diagram'){
    const nodeMap=new Map();
    for(const node of o.nodes||[]){
     const id=o.id+'.'+node.id;const b=[o.bbox[0]+node.x,o.bbox[1]+node.y,node.w,node.h];
     emit({id,type:'shape',bbox:b,shape:'roundRect',fill:node.fill||'E8EDF5',line:node.line||'4472C4',lineWidth:2,semantic:true,groupId:o.groupId});
     emit({id:id+'.label',type:'text',bbox:[b[0]+10,b[1]+10,b[2]-20,b[3]-20],text:node.label,fontSize:node.font_size||28,align:'center',color:node.color||'172A3A',semantic:true,groupId:o.groupId});
     nodeMap.set(node.id,{id,b});
    }
    for(let i=0;i<(o.edges||[]).length;i++){
     const edge=o.edges[i],from=nodeMap.get(edge.from),to=nodeMap.get(edge.to);if(!from||!to)throw Error('Diagram edge refers to a missing node');
     const x1=from.b[0]+from.b[2]/2,y1=from.b[1]+from.b[3],x2=to.b[0]+to.b[2]/2,y2=to.b[1];
     const id=o.id+'.edge.'+i;
     slide.addShape(deck.ShapeType.line,{x:Math.min(x1,x2)*scale,y:Math.min(y1,y2)*scale,w:Math.abs(x2-x1)*scale,h:Math.abs(y2-y1)*scale,flipH:x2<x1,flipV:y2<y1,line:{color:edge.color||'4472C4',width:1.5,endArrowType:'triangle'},objectName:id,altText:id});
     post.push({slide:n+1,name:id,connection:{from:from.id,to:to.id,fromIndex:2,toIndex:0},group:o.groupId});
    }
   }else throw Error('Unsupported component '+o.type);
   if(o.shadow)post.push({slide:n+1,name:o.id,shadow:o.shadow});
   if(o.groupId&&o.type!=='diagram')post.push({slide:n+1,name:o.id,group:o.groupId});
  }
  for(const o of scene.objects)emit(o);
  slide.addNotes(plan.slides[n].notes||'');
  scene.outputNames=componentNames;
 }
 await deck.writeFile({fileName:out});
 return post;
}

function awaitImageCheck(p){if(!p)throw Error('Image path missing');}
