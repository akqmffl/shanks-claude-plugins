"""Small native OOXML adapters for connections, polygon geometry and gradient fills."""
from pathlib import Path
import json
import re
import sys
import zipfile
from lxml import etree as E

NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}


def node(tag,**attrs):
    prefix,name=tag.split(':');return E.Element('{'+NS[prefix]+'}'+name,**{k:str(v) for k,v in attrs.items()})


def rounded_geometry(radii,bbox):
    w,h=bbox[2:]; pairs=[]
    for radius in radii:
        values=radius.split(); values=values if len(values)==2 else values*2
        pairs.append([float(v.rstrip('%px'))/100*axis if v.endswith('%') else float(v.rstrip('px')) for v,axis in zip(values,[w,h])])
    factor=min(1,w/max(pairs[0][0]+pairs[1][0],pairs[2][0]+pairs[3][0],1),h/max(pairs[0][1]+pairs[3][1],pairs[1][1]+pairs[2][1],1))
    pairs=[[x*factor/w*100000,y*factor/h*100000] for x,y in pairs]
    tl,tr,br,bl=pairs;k=.5522847498
    geom=node('a:custGeom')
    for tag in ['avLst','gdLst','ahLst','cxnLst']: geom.append(node('a:'+tag))
    geom.append(node('a:rect',l='l',t='t',r='r',b='b'));paths=node('a:pathLst');p=node('a:path',w=100000,h=100000)
    def cmd(tag,*points):
        el=node('a:'+tag)
        for x,y in points:el.append(node('a:pt',x=round(x),y=round(y)))
        p.append(el)
    cmd('moveTo',(tl[0],0));cmd('lnTo',(100000-tr[0],0))
    cmd('cubicBezTo',(100000-tr[0]+k*tr[0],0),(100000,tr[1]-k*tr[1]),(100000,tr[1]))
    cmd('lnTo',(100000,100000-br[1]));cmd('cubicBezTo',(100000,100000-br[1]+k*br[1]),(100000-br[0]+k*br[0],100000),(100000-br[0],100000))
    cmd('lnTo',(bl[0],100000));cmd('cubicBezTo',(bl[0]-k*bl[0],100000),(0,100000-bl[1]+k*bl[1]),(0,100000-bl[1]))
    cmd('lnTo',(0,tl[1]));cmd('cubicBezTo',(0,tl[1]-k*tl[1]),(tl[0]-k*tl[0],0),(tl[0],0));p.append(node('a:close'));paths.append(p);geom.append(paths)
    return geom


def gradient_fill(css,opacity=1):
    matches=list(re.finditer(r'rgba?\(([^)]+)\)\s*((?:[\d.]+%\s*){0,2})',css))
    if len(matches)<2:return None
    stops=[]
    for match in matches:
        rgba=[float(x) for x in re.split(r'[, /]+',match[1].strip())]
        positions=re.findall(r'([\d.]+)%',match[2])
        for position in positions or [None]:stops.append([None if position is None else float(position)/100,rgba])
    if stops[0][0] is None:stops[0][0]=0
    if stops[-1][0] is None:stops[-1][0]=1
    previous=0
    for i in range(1,len(stops)):
        if stops[i][0] is not None:
            end=max(stops[previous][0],stops[i][0]);stops[i][0]=end
            for j in range(previous+1,i):stops[j][0]=stops[previous][0]+(end-stops[previous][0])*(j-previous)/(i-previous)
            previous=i
    grad=node('a:gradFill',rotWithShape=1);gslist=node('a:gsLst')
    for position,rgba in stops:
        gs=node('a:gs',pos=round(min(1,max(0,position))*100000));paint=node('a:srgbClr',val=''.join(f'{round(v):02X}' for v in rgba[:3]));paint.append(node('a:alpha',val=round((rgba[3] if len(rgba)>3 else 1)*opacity*100000)));gs.append(paint);gslist.append(gs)
    grad.append(gslist)
    if css.startswith('radial-gradient'):
        p=node('a:path',path='circle');center=re.search(r'at ([\d.]+)% ([\d.]+)%',css);x,y=(map(float,center.groups()) if center else (50,50));p.append(node('a:fillToRect',l=round(x*1000),t=round(y*1000),r=round((100-x)*1000),b=round((100-y)*1000)));grad.append(p)
    else:
        angle=re.search(r'([-\d.]+)deg',css);degrees=float(angle[1]) if angle else 180
        grad.append(node('a:lin',ang=round((degrees-90)%360*60000),scaled=1))
    return grad


def apply(path,operations):
    with zipfile.ZipFile(path) as z: files={n:z.read(n) for n in z.namelist()}
    for page in sorted(int(re.search(r'slide(\d+)\.xml$',n).group(1)) for n in files if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)):
        name=f'ppt/slides/slide{page}.xml';tree=E.fromstring(files[name]);by_name={}
        for native_id,pr in enumerate(tree.xpath('//p:cNvPr',namespaces=NS),1):
            pr.set('id',str(native_id))
            by_name[pr.get('name')]=pr.getparent().getparent()
        groups={}
        for op in [o for o in operations if o['slide']==page]:
            shape=by_name.get(op['name'])
            if shape is None: raise ValueError('Native shape missing: '+op['name'])
            if op.get('connection'):
                c=op['connection'];start=by_name[c['from']];end=by_name[c['to']]
                sid=start.find('.//p:cNvPr',NS).get('id');eid=end.find('.//p:cNvPr',NS).get('id')
                oldnv=shape[0];pr=oldnv.find('p:cNvPr',NS)
                nv=node('p:nvCxnSpPr');nv.append(pr);locks=node('p:cNvCxnSpPr')
                locks.append(node('a:stCxn',id=sid,idx=c['fromIndex']));locks.append(node('a:endCxn',id=eid,idx=c['toIndex']))
                nv.append(locks);nv.append(node('p:nvPr'));shape.remove(oldnv);shape.insert(0,nv);shape.tag='{'+NS['p']+'}cxnSp'
            if op.get('group'):
                members=groups.setdefault(op['group'],[])
                if shape not in members:members.append(shape)
            sp=shape.find('p:spPr',NS)
            if sp is None: continue
            if op.get('shadow'):
                shadow=op['shadow'];effects=sp.find('a:effectLst',NS)
                if effects is None:effects=node('a:effectLst');sp.append(effects)
                tag='innerShdw' if shadow['type']=='inner' else 'outerShdw'
                direction=(shadow['angle']+(180 if tag=='innerShdw' else 0))%360
                attrs=dict(blurRad=round(shadow['blur']*12700),dist=round(shadow['offset']*12700),dir=round(direction*60000))
                if tag=='outerShdw':attrs.update(algn='ctr',rotWithShape='1')
                effect=node('a:'+tag,**attrs);paint=node('a:srgbClr',val=shadow['color'].upper());paint.append(node('a:alpha',val=round(shadow['opacity']*100000)));effect.append(paint);effects.append(effect)
            if op.get('radii'):
                for old in sp.xpath('./a:prstGeom|./a:custGeom',namespaces=NS):sp.remove(old)
                sp.insert(1,rounded_geometry(op['radii'],op['bbox']))
            if op.get('clip','').startswith('polygon('):
                coords=re.findall(r'(-?[\d.]+)(%|px)?\s+(-?[\d.]+)(%|px)?',op['clip'])
                bw,bh=op.get('bbox',[0,0,100,100])[2:]
                points=[(float(x) if xu=='%' else float(x)/bw*100,float(y) if yu=='%' else float(y)/bh*100) for x,xu,y,yu in coords]
                if len(points)>=3:
                    old=sp.find('a:prstGeom',NS)
                    if old is not None: sp.remove(old)
                    geom=node('a:custGeom')
                    for tag in ['avLst','gdLst','ahLst','cxnLst']: geom.append(node('a:'+tag))
                    geom.append(node('a:rect',l='l',t='t',r='r',b='b'));paths=node('a:pathLst');p=node('a:path',w=100000,h=100000)
                    for i,(x,y) in enumerate(points):
                        cmd=node('a:moveTo' if i==0 else 'a:lnTo');cmd.append(node('a:pt',x=round(float(x)*1000),y=round(float(y)*1000)));p.append(cmd)
                    p.append(node('a:close'));paths.append(p);geom.append(paths);sp.insert(1,geom)
            if op.get('gradient'):
                grad=gradient_fill(op['gradient'],op.get('opacity',1))
                if grad is not None:
                    for fill in sp.xpath('./a:solidFill|./a:noFill|./a:gradFill',namespaces=NS):sp.remove(fill)
                    line=sp.find('a:ln',NS);sp.insert(list(sp).index(line) if line is not None else len(sp),grad)
        if groups:
            container=tree.find('p:cSld/p:spTree',NS);maxid=max(int(n.get('id')) for n in tree.xpath('//p:cNvPr',namespaces=NS))
            for i,(g,members) in enumerate(groups.items(),1):
                group=node('p:grpSp');nv=node('p:nvGrpSpPr');nv.append(node('p:cNvPr',id=maxid+i,name=g));nv.append(node('p:cNvGrpSpPr'));nv.append(node('p:nvPr'));group.append(nv)
                prop=node('p:grpSpPr');xf=node('a:xfrm')
                presentation=E.fromstring(files['ppt/presentation.xml']);size=presentation.find('p:sldSz',NS);cw,ch=size.get('cx'),size.get('cy')
                for tag,attrs in [('off',dict(x=0,y=0)),('ext',dict(cx=cw,cy=ch)),('chOff',dict(x=0,y=0)),('chExt',dict(cx=cw,cy=ch))]:xf.append(node('a:'+tag,**attrs))
                prop.append(xf);group.append(prop)
                position=min(list(container).index(member) for member in members if member.getparent() is container)
                for member in members:
                    if member.getparent() is container:container.remove(member);group.append(member)
                container.insert(position,group)
        files[name]=E.tostring(tree,xml_declaration=True,encoding='UTF-8',standalone=True)
    temp=Path(path).with_suffix('.native.tmp')
    with zipfile.ZipFile(temp,'w',zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items():z.writestr(n,b)
    temp.replace(path)


if __name__=='__main__':
    apply(Path(sys.argv[1]),json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')))
