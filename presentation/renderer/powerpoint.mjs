import assert from 'node:assert/strict';
import { access, mkdir, readFile, readdir, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { homedir, tmpdir } from 'node:os';
import { basename, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { captureDiagram, captureSlide, prepareDiagram, textRuns } from './powerpoint-capture.mjs';

const require = createRequire(import.meta.url);
const renderer = fileURLToPath(new URL('.', import.meta.url));
const source = join(renderer,'..','source');
const output = join(renderer,'..','distribution','java-observability.pptx');
const engine = process.env.DRAWIO_WEBAPP || join(tmpdir(),'jfr-drawio-native-engine','webapp');
const emu = pixels => Math.round(pixels*9525);
const esc = value => String(value??'').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'}[c]));

async function loadDependencies(){
  try{
    return ['pptxgenjs','jszip','playwright','sharp'].map(name=>require(name));
  }catch(error){
    if(error.code!=='MODULE_NOT_FOUND')throw error;
    const pointer=join(homedir(),'.cache','codex-runtimes','codex-primary-runtime','selected-framework');
    const root=(await readFile(pointer,'utf8')).trim();
    return ['pptxgenjs','jszip','playwright','sharp'].map(name=>require(join(root,'dependencies','node','node_modules',name)));
  }
}

function color(value,opacity=1){
  if(!value||value==='none'||value==='transparent'||opacity<=0)return null;
  let hex=value;
  if(value.startsWith('#')){
    hex=value.slice(1);
    if(hex.length===3)hex=[...hex].map(c=>c+c).join('');
  }else if(/^rgba?\(/.test(value)){
    const [r,g,b,a=1]=value.match(/[\d.]+/g).map(Number);
    opacity*=a;
    hex=[r,g,b].map(n=>Math.round(n).toString(16).padStart(2,'0')).join('');
  }
  return /^[\da-f]{6}$/i.test(hex)&&opacity>0 ? {hex:hex.toUpperCase(),opacity} : null;
}

function solid(value,opacity){
  const c=color(value,opacity);
  if(!c)return '<a:noFill/>';
  const alpha=c.opacity<.999?`<a:alpha val="${Math.round(c.opacity*100000)}"/>`:'';
  return `<a:solidFill><a:srgbClr val="${c.hex}">${alpha}</a:srgbClr></a:solidFill>`;
}

function bounds(points){
  const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);
  const x=Math.min(...xs),y=Math.min(...ys);
  return {x,y,w:Math.max(Math.max(...xs)-x,.02),h:Math.max(Math.max(...ys)-y,.02)};
}

function transform({x,y,w,h},group=false){
  const off=`<a:off x="${emu(x)}" y="${emu(y)}"/>`,ext=`<a:ext cx="${Math.max(1,emu(w))}" cy="${Math.max(1,emu(h))}"/>`;
  return `<a:xfrm>${off}${ext}${group?off.replace('a:off','a:chOff')+ext.replace('a:ext','a:chExt'):''}</a:xfrm>`;
}

function preset(name){return `<a:prstGeom prst="${name}"><a:avLst/></a:prstGeom>`;}

function rectangle(x,y,w,h,r=0){
  r=Math.max(0,Math.min(r,w/2,h/2));
  return r ? [['M',x+r,y],['L',x+w-r,y],['Q',x+w,y,x+w,y+r],['L',x+w,y+h-r],
    ['Q',x+w,y+h,x+w-r,y+h],['L',x+r,y+h],['Q',x,y+h,x,y+h-r],['L',x,y+r],['Q',x,y,x+r,y],['Z']]
    : [['M',x,y],['L',x+w,y],['L',x+w,y+h],['L',x,y+h],['Z']];
}

function pathCommands(data){
  const tokens=data?.match(/[a-z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:e[-+]?\d+)?/gi)??[];
  const commands=[];
  const sizes={M:2,L:2,H:1,V:1,Q:4,C:6,Z:0};
  let x=0,y=0,startX=0,startY=0,op='';
  for(let i=0;i<tokens.length;){
    if(/^[a-z]$/i.test(tokens[i]))op=tokens[i++];
    const code=op.toUpperCase(),count=sizes[code];
    if(count===undefined||i+count>tokens.length)throw new Error('Unsupported SVG path command: '+op+' in '+data);
    if(code==='Z'){commands.push(['Z']);x=startX;y=startY;op='';continue;}
    const v=tokens.slice(i,i+count).map(Number);
    if(v.some(n=>!Number.isFinite(n)))throw new Error('Invalid SVG path: '+data);
    i+=count;
    const relative=code!==op;
    if(code==='H'||code==='V'){
      if(code==='H')x=v[0]+(relative?x:0);else y=v[0]+(relative?y:0);
      commands.push(['L',x,y]);
    }else{
      if(relative)for(let k=0;k<v.length;k+=2){v[k]+=x;v[k+1]+=y;}
      x=v.at(-2);y=v.at(-1);
      commands.push([code,...v]);
      if(code==='M'){startX=x;startY=y;op=relative?'l':'L';}
    }
  }
  return commands;
}

function pointsFor(commands){
  return commands.flatMap(([, ...v])=>v.filter((_,i)=>i%2===0).map((x,i)=>[x,v[i*2+1]]));
}

function primitive(spec, map){
  const a=spec.attr??{}, number=k=>Number(a[k]??0);
  let path;
  switch(spec.type){
    case 'box': path=rectangle(spec.x,spec.y,spec.w,spec.h);break;
    case 'rect': path=rectangle(number('x'),number('y'),number('width'),number('height'),number('rx'));break;
    case 'ellipse':{
      const x=number('cx'),y=number('cy'),rx=number('rx'),ry=number('ry'),k=.55228475;
      path=[['M',x+rx,y],['C',x+rx,y+k*ry,x+k*rx,y+ry,x,y+ry],['C',x-k*rx,y+ry,x-rx,y+k*ry,x-rx,y],
        ['C',x-rx,y-k*ry,x-k*rx,y-ry,x,y-ry],['C',x+k*rx,y-ry,x+rx,y-k*ry,x+rx,y],['Z']];break;
    }
    case 'path':path=pathCommands(a.d);break;
    case 'line':path=[['M',number('x1'),number('y1')],['L',number('x2'),number('y2')]];break;
    case 'polygon':case 'polyline':{
      const p=a.points.trim().split(/[ ,]+/).map(Number);
      path=p.filter((_,i)=>i%2===0).map((x,i)=>[i===0?'M':'L',x,p[i*2+1]]);
      if(spec.type==='polygon')path.push(['Z']);
      break;
    }
    default:throw new Error('Unexpected shape: '+spec.type);
  }
  const [a0,b,c,d,e,f]=spec.matrix??[1,0,0,1,0,0];
  return path.map(([cmd,...values])=>[cmd,...values.filter((_,i)=>i%2===0).flatMap((x,i)=>{
    const y=values[i*2+1];
    return map(a0*x+c*y+e,b*x+d*y+f);
  })]);
}

function flattenedPath(path){
  const points=[];
  for(const [command,...coordinates] of path){
    const end=coordinates.slice(-2);
    if(command==='Q'||command==='C'){
      const start=points.at(-1);
      const controls=pointsFor([[command,...coordinates]]);
      const distance=controls.reduce((sum,p,i)=>{
        const q=i?controls[i-1]:start;
        return sum+Math.hypot(p[0]-q[0],p[1]-q[1]);
      },0);
      const samples=Math.max(2,Math.min(10,Math.ceil(distance/12)));
      for(let i=1;i<samples;i++){
        const t=i/samples;
        let level=[start,...controls];
        while(level.length>1)level=level.slice(0,-1).map((p,j)=>[
          p[0]*(1-t)+level[j+1][0]*t,p[1]*(1-t)+level[j+1][1]*t,
        ]);
        points.push(level[0]);
      }
    }
    if(end.length===2&&(!points.length||Math.hypot(end[0]-points.at(-1)[0],end[1]-points.at(-1)[1])>.015))points.push(end);
  }
  return points;
}

function customGeometry(path,box,sites=[]){
  const w=Math.max(1,emu(box.w)),h=Math.max(1,emu(box.h));
  const xy=(x,y)=>` x="${Math.round((x-box.x)*w/box.w)}" y="${Math.round((y-box.y)*h/box.h)}"`;
  const commands=path.map(([cmd,...values])=>{
    if(cmd==='Z')return '<a:close/>';
    const type={M:'moveTo',L:'lnTo',Q:'quadBezTo',C:'cubicBezTo'}[cmd];
    const list=values.filter((_,i)=>i%2===0).map((x,i)=>`<a:pt${xy(x,values[i*2+1])}/>`).join('');
    return `<a:${type}>${list}</a:${type}>`;
  }).join('');
  const connections=sites.map(([x,y])=>`<a:cxn ang="0"><a:pos${xy(x,y)}/></a:cxn>`).join('');
  return `<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst>${connections}</a:cxnLst><a:rect l="l" t="t" r="r" b="b"/><a:pathLst><a:path w="${w}" h="${h}" extrusionOk="0">${commands}</a:path></a:pathLst></a:custGeom>`;
}

function line(spec,scale,edge){
  if(!color(spec.stroke,spec.opacity))return '<a:ln><a:noFill/></a:ln>';
  const arrow=value=>({block:'triangle',classic:'stealth',open:'arrow',oval:'oval',diamond:'diamond'})[value]??'none';
  const arrows=edge?`<a:headEnd type="${arrow(edge.start)}"/><a:tailEnd type="${arrow(edge.end)}"/>`:'';
  const dash=spec.dash&&spec.dash!=='none'?'<a:prstDash val="dash"/>':'';
  return `<a:ln w="${Math.max(1,emu((spec.weight||1)*scale))}">${solid(spec.stroke,spec.opacity*spec.strokeOpacity)}${dash}<a:round/>${arrows}</a:ln>`;
}

function textShapes(runs,map,scale,nextId){
  // Collect adjacent runs on one line while retaining the browser's code colors.
  const lines=[];
  for(const run of runs){
    if(!run.text||!run.size||!run.h)continue;
    const previous=lines.at(-1)?.at(-1);
    if(previous&&Math.abs(previous.y-run.y)<1.9&&Math.abs(previous.x+previous.w-run.x)<3.5)lines.at(-1).push(run);
    else lines.push([run]);
  }
  return lines.filter(parts=>parts.some(p=>p.text.trim())).map(parts=>{
    const first=parts[0],last=parts.at(-1);
    const [x,y]=map(first.x,first.y+first.h*.5);
    const h=Math.max(...parts.map(p=>p.h))*scale*1.4;
    const w=Math.max((last.x+last.w-first.x)*scale+12,22);
    const name=parts.map(p=>p.text).join('');
    const r=parts.map(p=>{
      let font=p.font.split(',')[0].replace(/["']/g,'').trim();
      if(/^(Helvetica|sans-serif|system-ui)$/i.test(font))font='Arial';
      return `<a:r><a:rPr lang="ru-RU" sz="${Math.max(100,Math.round(p.size*scale*75))}" b="${p.bold?1:0}" i="${p.italic?1:0}">${solid(p.color??'#F3F7F8')}<a:latin typeface="${esc(font)}"/><a:cs typeface="${esc(font)}"/></a:rPr><a:t>${esc(p.text)}</a:t></a:r>`;
    }).join('');
    return `<p:sp><p:nvSpPr><p:cNvPr id="${nextId()}" name="${esc(name.trim().slice(0,100))}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>${transform({x,y:y-h/2,w,h})}${preset('rect')}<a:noFill/><a:ln><a:noFill/></a:ln></p:spPr><p:txBody><a:bodyPr wrap="none" lIns="0" rIns="0" tIns="0" bIns="0" anchor="ctr"><a:noAutofit/></a:bodyPr><a:lstStyle/><a:p><a:pPr algn="l"/>${r}<a:endParaRPr lang="ru-RU"/></a:p></p:txBody></p:sp>`;
  }).join('');
}

const assetName = path => basename(path).replace(/[^a-zA-Z0-9._-]/g,'-');

async function assembleSlide(layout,zip,sharp,diagramFor,number){
  let seq=1;
  const nextId=()=>++seq;
  const relations=[];
  const picture=(box,data,name,description,drawioSource)=>{
    const id=nextId(),relationship='rIdGraphic'+id;
    const target=drawioSource?'drawio-source-'+assetName(drawioSource):`editable-${number}-${id}.png`;
    zip.file('ppt/media/'+target,data);
    relations.push(`<Relationship Id="${relationship}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/${target}"/>`);
    return `<p:pic><p:nvPicPr><p:cNvPr id="${id}" name="${esc(name)}" descr="${esc(description)}"${drawioSource?' hidden="1"':''}/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="${relationship}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>${transform(box)}${preset('rect')}</p:spPr></p:pic>`;
  };
  const group=(id,name,box,content)=>`<p:grpSp><p:nvGrpSpPr><p:cNvPr id="${id}" name="${esc(name)}"/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr>${transform(box,true)}</p:grpSpPr>${content}</p:grpSp>`;
  const rect=(box,fill,name)=>`<p:sp><p:nvSpPr><p:cNvPr id="${nextId()}" name="${esc(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr>${transform(box)}${preset('rect')}${solid(fill)}<a:ln><a:noFill/></a:ln></p:spPr></p:sp>`;

  async function diagram(image,sourceBytes){
    const d=await diagramFor(image,sourceBytes);
    const scale=Math.min(image.w/d.width,image.h/d.height,(layout.frame.h-image.y-14)/d.height);
    const x0=image.x+(image.w-scale*d.width)*.5,y0=image.y;
    const map=(x,y)=>[x0+x*scale,y0+y*scale];
    const diagramBox={x:x0,y:y0,w:d.width*scale,h:d.height*scale};
    const cells=new Map(d.cells.map(c=>[c.id,c]));
    const children=new Map();
    const primary=new Map();
    const sites=new Map();
    for(const cell of d.cells){
      if(cells.has(cell.parent)){
        const siblings=children.get(cell.parent)??[];
        siblings.push(cell);children.set(cell.parent,siblings);
      }
      if(!cell.edge)primary.set(cell.id,nextId());
      if(cell.edge&&cell.points?.length>1){
        for(const [id,p] of [[cell.source,cell.points[0]],[cell.target,cell.points.at(-1)]]){
          if(id){const list=sites.get(id)??[];list.push(map(...p));sites.set(id,list);}
        }
      }
    }
    const anchor=(type,id,point)=>{
      if(!primary.has(id))return '';
      const idx=(sites.get(id)??[]).findIndex(p=>Math.hypot(p[0]-point[0],p[1]-point[1])<.001);
      return idx<0?'':`<a:${type} id="${primary.get(id)}" idx="${idx}"/>`;
    };
    const imageType=/^data:([^;,]+)(;base64)?,(.*)$/s;
    async function part(spec,name,id,connections=[]){
      if(spec.type==='image'){
        const match=spec.data.match(imageType);
        if(!match)throw new Error('Unsupported embedded image: '+name);
        const bytes=match[2]?Buffer.from(match[3],'base64'):Buffer.from(decodeURIComponent(match[3]));
        const raster=match[1]==='image/png'?bytes:await sharp(bytes).png().toBuffer();
        const [x,y]=map(spec.x,spec.y);
        return picture({x,y,w:spec.w*scale,h:spec.h*scale},raster,name,'');
      }
      const path=primitive(spec,map);
      if(!path.length)return '';
      const box=bounds(pointsFor(path));
      const geometry=customGeometry(path,box,connections);
      const props=`<p:spPr>${transform(box)}${geometry}${solid(spec.fill,(spec.opacity??1)*(spec.fillOpacity??1))}${line(spec,scale)}</p:spPr>`;
      return `<p:sp><p:nvSpPr><p:cNvPr id="${id}" name="${esc(name)}"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>${props}</p:sp>`;
    }
    async function renderConnector(spec,name,edge){
      const path=primitive(spec,map);
      if(path.length<2)return '';
      if(edge.points?.length>1){
        path[0].splice(1,2,...map(...edge.points[0]));
        path.at(-1).splice(-2,2,...map(...edge.points.at(-1)));
      }
      const points=flattenedPath(path);
      const ids=[];
      let output='';
      // PowerPoint renders connectors with preset geometry. Fixed waypoints
      // preserve the route while keeping each segment attached at both ends.
      for(const [x,y] of points.slice(1,-1)){
        const id=nextId();
        ids.push(id);
        output+=await part({type:'box',x:(x-x0)/scale-.25,y:(y-y0)/scale-.25,w:.5,h:.5,opacity:0},'Точка изгиба',id,[[x,y]]);
      }
      for(const [i,p] of points.slice(0,-1).entries()){
        const q=points[i+1], last=i===points.length-2;
        const firstSite=i===0?anchor('stCxn',edge.source,p):`<a:stCxn id="${ids[i-1]}" idx="0"/>`;
        const lastSite=last?anchor('endCxn',edge.target,q):`<a:endCxn id="${ids[i]}" idx="0"/>`;
        const flips=`${p[0]>q[0]?' flipH="1"':''}${p[1]>q[1]?' flipV="1"':''}`;
        const xf=transform(bounds([p,q])).replace('<a:xfrm>',`<a:xfrm${flips}>`);
        output+=`<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="${nextId()}" name="${esc(name)}"/><p:cNvCxnSpPr>${firstSite}${lastSite}</p:cNvCxnSpPr><p:nvPr/></p:nvCxnSpPr><p:spPr>${xf}${preset('line')}${line(spec,scale,{start:i===0&&edge.start,end:last&&edge.end})}</p:spPr></p:cxnSp>`;
      }
      return output;
    }
    async function renderCell(cell){
      const name=cell.runs.map(r=>r.text).join(' ').trim().slice(0,95)|| (cell.edge?'Соединитель':'Фигура')+' '+cell.id;
      let body='';
      const connections=sites.get(cell.id)??[];
      if(cell.edge){
        const edgePath=cell.geometries.find(s=>s.type==='path'&&color(s.stroke));
        if(edgePath)body+=await renderConnector(edgePath,name,cell);
      }else{
        let picked=false;
        for(const s of cell.geometries){
          if(s.type==='image'){
            body+=await part(s,name,nextId());
          }else if(color(s.fill)||color(s.stroke)||(!picked&&connections.length)){
            body+=await part(s,name,picked?nextId():primary.get(cell.id),picked?[]:connections);
            picked=true;
          }
        }
        if(!picked&&connections.length){
          body+=await part({type:'box',x:cell.x,y:cell.y,w:Math.max(1,cell.w),h:Math.max(1,cell.h),opacity:0},name,primary.get(cell.id),connections);
        }
      }
      for(const s of cell.parts)body+=await part(s,name,nextId());
      body+=textShapes(cell.runs,map,scale,nextId);
      for(const child of children.get(cell.id)??[])body+=await renderCell(child);
      if(!body)return '';
      if(body.match(/<p:(?:sp|pic|grpSp|cxnSp)>/g)?.length===1)return body;
      const [x,y]=map(cell.x,cell.y);
      return group(nextId(),name,{x,y,w:Math.max(cell.w*scale,1),h:Math.max(cell.h*scale,1)},body);
    }
    let fragments='';
    if(color(d.background)?.hex!=='142D3C'&&color(d.background))fragments+=rect(diagramBox,d.background,'Фон Draw.io');
    for(const c of d.cells)if(!cells.has(c.parent))fragments+=await renderCell(c);
    const original=basename(fileURLToPath(image.path));
    return group(nextId(),original,diagramBox,fragments)
      +picture({x:x0,y:y0,w:1,h:1},sourceBytes,'Исходник Draw.io — '+original,image.description,original);
  }

  let shapes=rect({x:0,y:0,w:layout.frame.w,h:3.84},'#89E2CE','Верхняя граница');
  for(const block of layout.blocks)shapes+=rect(block,block.fill,'Фон текста');
  for(const image of layout.images){
    const file=fileURLToPath(image.path);
    const bytes=await readFile(file);
    shapes+=file.endsWith('.drawio.png')?await diagram(image,bytes):picture(image,await sharp(bytes).png().toBuffer(),basename(file),image.description);
  }
  shapes+=textShapes(layout.runs,(x,y)=>[x,y],1,nextId);
  return {shapes,relations};
}

async function main(){
  await import('./build.mjs');
  await access(join(engine,'export3.html'));
  const [PptxGenJS,JSZip,{chromium},sharp]=await loadDependencies();
  const executablePath=process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe';
  const browser=await chromium.launch({executablePath,headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1360,height:940}});
    const drawio=await browser.newPage({viewport:{width:4200,height:2100}});
    await drawio.route(/^https?:\/\//,route=>route.abort());
    const rasterCache=new Map();
    const diagramFor=(image,bytes)=>{
      if(!rasterCache.has(image.path))rasterCache.set(image.path,(async()=>{
        await drawio.goto(pathToFileURL(join(engine,'export3.html')).href);
        await drawio.addScriptTag({content:'window.presentationTextRuns = '+textRuns.toString()});
        await drawio.evaluate(prepareDiagram,{data:bytes.toString('base64'),width:image.width,height:image.height});
        await drawio.locator('#LoadingComplete').waitFor({state:'attached'});
        return drawio.evaluate(captureDiagram);
      })());
      return rasterCache.get(image.path);
    };
    const decks=(await readdir(source)).filter(f=>/^\d{2}-[a-z0-9-]+\.md$/.test(f)).sort();
    const layouts=[];
    const ppt=new PptxGenJS();
    ppt.layout='LAYOUT_WIDE';
    ppt.title='Наблюдаемость Java';
    ppt.subject='Трассировка, метрики и цена автоматической инструментации';
    ppt.lang='ru-RU';
    ppt.theme={headFontFace:'Arial',bodyFontFace:'Arial',lang:'ru-RU'};
    ppt.defineSlideMaster({title:'Deck',background:{color:'142D3C'},objects:[]});
    let section;
    for(const file of decks){
      const html=file.replace(/\.md$/,'.html');
      await page.goto(pathToFileURL(join(source,html)).href);
      await page.addScriptTag({content:'window.presentationTextRuns = '+textRuns.toString()});
      const layout=await page.evaluate(captureSlide);
      assert.equal(layout.frame.w,1280,html);
      assert.equal(layout.frame.h,720,html);
      layouts.push(layout);
      if(section!==layout.section){section=layout.section;ppt.addSection({title:section});}
      const slide=ppt.addSlide({masterName:'Deck',sectionTitle:section});
      slide.background={color:layout.cover?'153747':'142D3C'};
      if(layout.speaker)slide.addNotes(layout.speaker);
    }
    const zip=await JSZip.loadAsync(await ppt.write({outputType:'nodebuffer'}));
    for(const [i,layout] of layouts.entries()){
      const number=i+1;
      const xmlPart=`ppt/slides/slide${number}.xml`;
      const relPart=`ppt/slides/_rels/slide${number}.xml.rels`;
      const {shapes,relations}=await assembleSlide(layout,zip,sharp,diagramFor,number);
      const xml=await zip.file(xmlPart).async('string');
      const rels=await zip.file(relPart).async('string');
      zip.file(xmlPart,xml.replace('</p:spTree>',()=>shapes+'</p:spTree>'));
      zip.file(relPart,rels.replace('</Relationships>',relations.join('')+'</Relationships>'));
      console.log(`${number}/${layouts.length} ${layout.title}`);
    }
    const typePath='[Content_Types].xml';
    const types=await zip.file(typePath).async('string');
    if(!types.includes('Extension="png"'))zip.file(typePath,types.replace('</Types>','<Default Extension="png" ContentType="image/png"/></Types>'));
    await mkdir(join(renderer,'..','distribution'),{recursive:true});
    await writeFile(output,await zip.generateAsync({type:'nodebuffer',compression:'DEFLATE'}));
    console.log(output);
  }finally{await browser.close();}
}

await main();
