// Measure the editable content in the same browser and draw.io layouts as HTML.
export function textRuns(root) {
  const runs = [];
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  const record = (text, rect, style) => {
    const preserve = /pre|break-spaces/.test(style.whiteSpace);
    const value = preserve ? text : text.replace(/[\t\r\n ]+/g, ' ');
    if (!value || rect.width <= .05 || rect.height <= .05) return;
    runs.push({ text: value, x: rect.x, y: rect.y, w: rect.width, h: rect.height,
      size: parseFloat(style.fontSize), font: style.fontFamily, color: style.color,
      bold: Number(style.fontWeight) >= 600, italic: style.fontStyle === 'italic' });
  };
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.data) continue;
    const element = node.parentElement;
    if (element.closest('script,style')) continue;
    const style = getComputedStyle(element);
    if (style.visibility === 'hidden' || style.display === 'none') continue;
    range.selectNodeContents(node);
    const rects = Array.from(range.getClientRects()).filter(rect => rect.height > .05);
    if (rects.length === 1) {
      record(node.data, rects[0], style);
      continue;
    }
    let start = 0;
    let lineY;
    for (let i = 0; i < node.length; i++) {
      range.setStart(node, i);
      range.setEnd(node, i + 1);
      const rect = range.getBoundingClientRect();
      if (rect.width <= .05) continue;
      if (lineY !== undefined && Math.abs(lineY - rect.y) > 2) {
        range.setStart(node, start);
        range.setEnd(node, i);
        record(node.data.slice(start, i).replace(/\r?\n+$/, ''), range.getBoundingClientRect(), style);
        start = i;
      }
      lineY = rect.y;
    }
    range.setStart(node, start);
    range.setEnd(node, node.length);
    record(node.data.slice(start).replace(/\r?\n+$/, ''), range.getBoundingClientRect(), style);
  }
  return runs;
}

export async function captureSlide() {
  await document.fonts.ready;
  const slide = document.querySelector('.slide');
  const frame = slide.getBoundingClientRect();
  const area = node => {
    const {x,y,width,height} = node.getBoundingClientRect();
    return {x:x-frame.x, y:y-frame.y, w:width,h:height};
  };
  const textBoxes = [];
  const tables = [];
  function format(style) {
    const size = parseFloat(style.fontSize);
    return {
      size, font: style.fontFamily, color: style.color,
      bold: Number(style.fontWeight) >= 600,
      italic: style.fontStyle === 'italic',
      underline: style.textDecorationLine.includes('underline'),
      strike: style.textDecorationLine.includes('line-through'),
      strokeWidth: parseFloat(style.webkitTextStrokeWidth) || 0,
      strokeColor: style.webkitTextStrokeColor,
      charSpacing: parseFloat(style.letterSpacing) || 0,
    };
  }
  function paragraph(node, preserve = false) {
    const style = getComputedStyle(node);
    const defaultRun = format(style);
    const runs = [];
    let atStart = true;
    let trailingSpace = false;
    function collect(child) {
      if (child.nodeType === Node.TEXT_NODE) {
        const run = format(getComputedStyle(child.parentElement));
        if (preserve) {
          child.data.split(/(\r?\n)/).filter(Boolean).forEach(text => {
            runs.push(text.endsWith('\n') ? { ...run, break: true } : { ...run, text });
          });
        } else {
          let text = child.data.replace(/[\t\r\n ]+/g, ' ');
          if (atStart || trailingSpace) text = text.replace(/^ /, '');
          if (text) {
            runs.push({ ...run, text });
            atStart = false;
            trailingSpace = text.endsWith(' ');
          }
        }
      } else if (child.nodeType === Node.ELEMENT_NODE) {
        if (child.matches('br')) {
          runs.push({ ...defaultRun, break: true });
          atStart = true;
          trailingSpace = false;
        } else if (!child.matches('ul, ol, img')) {
          child.childNodes.forEach(collect);
        }
      }
    }
    node.childNodes.forEach(collect);
    const last = runs.at(-1);
    if (!preserve && last?.text) last.text = last.text.trimEnd();
    return {
      runs, defaultRun,
      lineHeight: parseFloat(style.lineHeight) || defaultRun.size * 1.2,
      align: style.textAlign === 'center' ? 'ctr' : style.textAlign === 'right' ? 'r' : 'l',
    };
  }
  function textBlock(node, preserve = false) {
    let {x,y,w,h} = area(node);
    const style = getComputedStyle(node);
    let rotation = 0;
    if (style.transform !== 'none') {
      const matrix = new DOMMatrix(style.transform);
      rotation = Math.atan2(matrix.b, matrix.a) * 180 / Math.PI;
      if (rotation) {
        x += (w - node.offsetWidth) / 2;
        y += (h - node.offsetHeight) / 2;
        w = node.offsetWidth;
        h = node.offsetHeight;
      }
    }
    const inset = side => parseFloat(style['padding' + side]) + parseFloat(style['border' + side + 'Width']);
    const insets = {left:inset('Left'), top:inset('Top'), right:inset('Right'), bottom:inset('Bottom')};
    const width = parseFloat(style.borderTopWidth);
    const border = width > 0 ? {width, color:style.borderTopColor, dashed:style.borderTopStyle === 'dashed'} : undefined;
    const ellipse = node.matches('.question h1');
    return {x,y,w,h,rotation,insets,border,ellipse,fill:style.backgroundColor,preserve,items:[paragraph(node, preserve)]};
  }
  function textBox(node, preserve = false) {
    const block = textBlock(node, preserve);
    if (block.items[0].runs.some(run => run.text?.trim())) textBoxes.push(block);
  }
  function table(node) {
    const rows = [...node.rows].map(row => ({
      height: area(row).h,
      cells: [...row.cells].map(cell => {
        const style = getComputedStyle(cell);
        const border = {width:parseFloat(style.borderBottomWidth), color:style.borderBottomColor};
        return {...textBlock(cell), border};
      }),
    }));
    if (rows.length) tables.push({...area(node), rows});
  }
  function listBox(node) {
    const {x,y,w,h} = area(node);
    const items = [];
    let previousBottom = y;
    function collect(list, level) {
      const numbered = list.matches('ol');
      for (const [index, item] of [...list.children].filter(child => child.matches('li')).entries()) {
        const itemBox = area(item);
        const p = paragraph(item);
        const type = getComputedStyle(item).listStyleType;
        const bullet = type === 'none' ? null : {
          type, numbered, startAt: numbered && index === 0 ? list.start : null,
          color: getComputedStyle(item, '::marker').color,
        };
        items.push({
          ...p, bullet, level: Math.min(level, 8), left: itemBox.x - x,
          before: Math.max(0, itemBox.y - previousBottom),
        });
        const nested = [...item.children].filter(child => child.matches('ul, ol'));
        previousBottom = nested.length ? area(nested[0]).y : itemBox.y + itemBox.h;
        nested.forEach(child => collect(child, level + 1));
      }
    }
    collect(node, 0);
    if (items.length) textBoxes.push({x,y,w,h,items});
  }
  for (const node of slide.querySelectorAll('.slide-header > *, .copy > *')) {
    if (node.matches('ul, ol')) {
      if (getComputedStyle(node).display === 'grid') [...node.children].forEach(child => textBox(child));
      else listBox(node);
    } else if (node.matches('table')) {
      table(node);
    } else {
      textBox(node, node.matches('pre'));
    }
  }
  const images = await Promise.all([...slide.querySelectorAll('img')].map(async node => {
    await node.decode();
    const box = area(node);
    const style = getComputedStyle(node);
    if (style.objectFit === 'contain') {
      const scale = Math.min(box.w/node.naturalWidth,box.h/node.naturalHeight);
      const w = scale*node.naturalWidth, h = scale*node.naturalHeight;
      box.x += (box.w-w)/2;
      box.w=w;
      box.h=h;
    }
    return {...box, path:node.src, description:node.alt, width:node.naturalWidth, height:node.naturalHeight,
      overlay:!!node.closest('.annotated-code .figures')};
  }));
  const notes=document.querySelector('details.speaker');
  let speaker='';
  if(notes){
    notes.open=true;
    notes.querySelector('summary')?.remove();
    for(const a of notes.querySelectorAll('a[href^="http"]'))a.append(' ('+a.href+')');
    speaker=notes.innerText.trim();
  }
  const style=getComputedStyle(slide);
  return {title:slide.querySelector('h1')?.innerText??document.title,section:slide.dataset.section??'Введение',
    topBorder:{width:parseFloat(style.borderTopWidth),color:style.borderTopColor},
    frame:{w:frame.width,h:frame.height}, textBoxes, tables, images, speaker, cover:slide.classList.contains('cover')};
}

export function prepareDiagram({data,width,height}) {
  const xml=Editor.extractGraphModelFromPng('data:image/png;base64,'+data);
  if(!xml)throw new Error('В PNG отсутствует модель Draw.io');
  const doc=new DOMParser().parseFromString(xml,'application/xml');
  const model=doc.querySelector('mxGraphModel') ?? Editor.parseDiagramNode(doc.querySelector('diagram'));
  const pageWidth=Number(model.getAttribute('pageWidth')),pageHeight=Number(model.getAttribute('pageHeight'));
  const full=Math.abs(width-pageWidth*2)<=2&&Math.abs(height-pageHeight*2)<=2;
  window.presentationDiagramBackground=model.getAttribute('background');
  window.presentationDiagramPage=full?{width:width/2,height:height/2}:null;
  window.Graph=new Proxy(window.Graph,{construct(Target,args){
    const graph=Reflect.construct(Target,args);
    if(!window.presentationGraph)window.presentationGraph=graph;
    return graph;
  }});
  window.render({xml,format:'png',theme:'light',scale:1,border:0,exportType:full?'page':undefined});
}

export async function captureDiagram() {
  await document.fonts.ready;
  const graph=window.presentationGraph;
  const svg=graph.view.canvas.ownerSVGElement;
  const origin=svg.getBoundingClientRect();
  const primitives='rect,path,ellipse,polygon,polyline,image,line';
  function shape(element) {
    const style=getComputedStyle(element);
    if(style.visibility==='hidden'||style.display==='none')return null;
    const type=element.localName;
    if(type==='image'){
      const r=element.getBoundingClientRect();
      const data=element.getAttribute('href')||element.getAttribute('xlink:href');
      if(!data?.startsWith('data:'))throw new Error('В диаграмме есть внешнее изображение: '+data);
      return {type,data,x:r.x,y:r.y,w:r.width,h:r.height};
    }
    const matrix=element.getScreenCTM();
    const attr=Object.fromEntries([...element.attributes].map(a=>[a.name,a.value]));
    let opacity=1;
    for(let node=element;node&&node!==svg;node=node.parentElement)opacity*=Number(getComputedStyle(node).opacity);
    return {type,attr,matrix:[matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f],
      fill:style.fill,stroke:style.stroke,weight:parseFloat(style.strokeWidth),dash:style.strokeDasharray,
      opacity,fillOpacity:Number(style.fillOpacity),strokeOpacity:Number(style.strokeOpacity)};
  }
  function label(state){
    const node=state.text?.node;
    if(!node)return {parts:[],runs:[]};
    const parts=[...node.querySelectorAll(primitives)].filter(e=>e.namespaceURI===svg.namespaceURI).map(shape).filter(Boolean);
    const foreign=node.querySelector('foreignObject');
    const runs=foreign ? window.presentationTextRuns(foreign) : [...node.querySelectorAll('text')].map(el=>{
      const rect=el.getBoundingClientRect(),style=getComputedStyle(el);
      return {text:el.textContent,x:rect.x,y:rect.y,w:rect.width,h:rect.height,
        size:parseFloat(style.fontSize),font:style.fontFamily,color:style.fill,
        bold:Number(style.fontWeight)>=600,italic:style.fontStyle==='italic'};
    });
    if(foreign){
      for(const div of foreign.querySelectorAll('div,span')){
        const style=getComputedStyle(div);
        if(style.backgroundColor==='rgba(0, 0, 0, 0)')continue;
        const {x,y,width:w,height:h}=div.getBoundingClientRect();
        if(w&&h)parts.push({type:'box',x,y,w,h,fill:style.backgroundColor,opacity:1});
      }
    }
    return {parts,runs};
  }
  const cells=[];
  function visit(cell){
    const state=graph.view.getState(cell);
    if(state&&(cell.vertex||cell.edge)){
      const {parts,runs}=label(state);
      const node=state.shape?.node;
      const geometries=node?[...node.querySelectorAll(primitives)].map(shape).filter(Boolean):[];
      const points=state.absolutePoints?.filter(Boolean).map(p=>[p.x+origin.x,p.y+origin.y]);
      cells.push({id:cell.id,parent:cell.parent?.id,edge:!!cell.edge,source:cell.source?.id,target:cell.target?.id,
        start:state.style.startArrow,end:state.style.endArrow,x:state.x+origin.x,y:state.y+origin.y,w:state.width,h:state.height,
        geometries,parts,runs,points});
    }
    for(const child of cell.children??[])visit(child);
  }
  visit(graph.model.root);
  const size=window.presentationDiagramPage??{width:origin.width,height:origin.height};
  return {...size,background:window.presentationDiagramBackground,cells};
}
