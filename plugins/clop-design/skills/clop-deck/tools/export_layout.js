(function exportLayout(){
  if(!/[?&]export(=|&|$)/.test(location.search)) return;

  if (document.readyState !== 'complete') {
    window.addEventListener('load', exportLayout, {once: true});
    return;
  }

  const style = document.createElement('style');
  style.textContent = `
    .export .slide{display:block!important;position:relative!important;transform:none!important;left:0;top:0;margin:0 0 20px 0}
    .export #stage{position:static}
  `;
  document.head.appendChild(style);
  document.body.classList.add('export');

  if(typeof window.fitAll === 'function'){ try{ window.fitAll(); }catch(e){} }

  function rgbToHex(c){
    if(!c) return null;
    const m = c.match(/rgba?\(([^)]+)\)/);
    if(!m) return null;
    const p = m[1].split(',').map(s=>parseFloat(s.trim()));
    const a = p.length>3 ? p[3] : 1;
    if(a < 0.05) return null;
    const h = n => Math.round(n).toString(16).padStart(2,'0');
    return '#'+h(p[0])+h(p[1])+h(p[2]);
  }
  function blendHex(c, bgHex, a){
    var m=(c||'').match(/rgba?\(([^)]+)\)/); if(!m) return rgbToHex(c);
    var v=m[1].split(',').map(parseFloat); var b=(bgHex||'#ffffff').replace('#','');
    var br=parseInt(b.substr(0,2),16), bgc=parseInt(b.substr(2,2),16), bb=parseInt(b.substr(4,2),16);
    var r=Math.round(v[0]*a+br*(1-a)), g=Math.round(v[1]*a+bgc*(1-a)), bl=Math.round(v[2]*a+bb*(1-a));
    return '#'+[r,g,bl].map(function(x){return ('0'+x.toString(16)).slice(-2);}).join('');
  }
  function gradInfo(img){  // 두 색 선형 그라데이션: 첫·끝 색과 CSS 각도
    const cols = (img||'').match(/rgba?\([^)]+\)/g)||[], a = (img||'').match(/linear-gradient\(\s*([-\d.]+)deg/);
    return cols.length>=2 ? {c1: rgbToHex(cols[0]), c2: rgbToHex(cols[cols.length-1]), angle: a ? parseFloat(a[1]) : 180} : null;
  }
  function parseShadow(s){  // 'rgba(…) 0px 20px 54px 0px' → 색·투명도·오프셋·흐림
    const c = ((s||'').match(/rgba?\([^)]+\)/)||[])[0];
    const n = ((s||'').replace(/rgba?\([^)]+\)/,'').match(/-?[\d.]+px/g)||[]).map(parseFloat);
    return (c && n.length>=3) ? {color: rgbToHex(c), alpha: alphaOf(c), x:n[0], y:n[1], blur:n[2]} : null;
  }
  function gradColor(img){
    // linear-gradient(..., rgb(a,b,c), ...) 의 첫 색 → PPTX 단색 대체값 (테마별 색 유지)
    const m = (img||'').match(/rgba?\([^)]+\)/);
    return m ? rgbToHex(m[0]) : null;
  }
  function alphaOf(c){
    if(!c) return 0;
    const m = c.match(/rgba?\(([^)]+)\)/);
    if(!m) return 0;
    const p = m[1].split(',').map(s=>parseFloat(s.trim()));
    return p.length>3 ? p[3] : 1;
  }
  function isHidden(el, cs){
    if(!cs) cs = getComputedStyle(el);
    if(cs.display==='none'||cs.visibility==='hidden') return true;
    if(parseFloat(cs.opacity)===0) return true;
    return false;
  }
  function hasTextNode(el){
    for(const n of el.childNodes){
      if(n.nodeType===3 && n.textContent.trim().length>0) return true;
    }
    return false;
  }
  function pickFont(cs){
    const f = (cs.fontFamily||'').toLowerCase();
    if(f.includes('arial')) return 'Arial';
    if(f.includes('montserrat')) return 'Montserrat';
    return 'Pretendard';
  }
  function zoomValue(value){
    const raw = String(value||'').trim();
    if(!raw || raw==='normal') return 1;
    const parsed = parseFloat(raw);
    if(!Number.isFinite(parsed) || parsed<=0) return 1;
    return raw.endsWith('%') ? parsed/100 : parsed;
  }
  function effectiveZoom(el, slide){
    let zoom = 1;
    for(let node=el; node; node=node.parentElement){
      const inlineZoom = node.style && node.style.zoom;
      zoom *= zoomValue(inlineZoom || getComputedStyle(node).zoom);
      if(node===slide) break;
    }
    return zoom;
  }
  function scaledPx(value, zoom, fallback){
    const parsed = parseFloat(value);
    return Number.isFinite(parsed) ? parsed*zoom : fallback;
  }
  function relRect(el, slideRect){
    // getBoundingClientRect() already reports CSS-zoomed visual geometry.
    const r = el.getBoundingClientRect();
    return {x:r.left-slideRect.left, y:r.top-slideRect.top, w:r.width, h:r.height};
  }
  function isExcluded(el){
    if(!el || !el.tagName) return true;
    const t = el.tagName.toLowerCase();
    if(t==='script'||t==='pre'||t==='style') return true;
    if(el.id==='stage'||el.id==='notes'||el.id==='ov'||el.id==='deck-export') return true;
    if(el.classList && (el.classList.contains('nav')||el.classList.contains('blob')||el.classList.contains('overlay')||el.classList.contains('notes'))) return true;
    return false;
  }
  function isTextTag(t){
    return ['h1','h2','h3','h4','p','li','td','th','span','div','b','strong','em','a','small'].includes(t);
  }
  function isBlockShapeTag(t){
    return ['div','section','li','td','th','footer','header','i'].includes(t);
  }
  function collectRuns(el, baseCS, slide){
    const runs = [];
    // 브라우저가 실제로 나눈 줄 위치를 \ue000으로 표시 → PPTX에서 같은 자리에 줄바꿈(a:br). 글자 윗변이 앞 줄 아랫변에 닿으면 새 줄
    let lineBottom = null;
    const rng = document.createRange();
    function markBreaks(node, txt){
      let out = '';
      for(let i=0;i<node.length;i++){
        rng.setStart(node,i); rng.setEnd(node,i+1);
        const rc = rng.getClientRects()[0];
        if(rc && rc.height>0){
          if(lineBottom!==null && rc.top >= lineBottom - 0.3*rc.height){ out += '\ue000'; lineBottom = rc.bottom; }  // 줄 끝 띄어쓰기는 남긴다(줄바꿈을 지워도 단어가 붙지 않게)
          else lineBottom = lineBottom===null ? rc.bottom : Math.max(lineBottom, rc.bottom);
        }
        out += txt[i];
        if(txt[i]==='\n') lineBottom = null;
      }
      return out;
    }
    function walk(node, inherited){
      for(const ch of node.childNodes){
        if(ch.nodeType===3){
          let txt = ch.textContent;
          if(txt && txt.length){
            if(inherited.tt==='uppercase') txt = txt.toUpperCase();
            txt = markBreaks(ch, txt);
            runs.push({
              text: txt,
              size: inherited.size,
              weight: inherited.weight,
              italic: inherited.italic,
              color: inherited.color,
              font: inherited.font
            });
          }
        } else if(ch.nodeType===1){
          const t = ch.tagName.toLowerCase();
          if(t==='br' && ch.classList.contains('soft')){ runs.push({text:'\ue001', size:inherited.size, weight:inherited.weight, italic:inherited.italic, color:inherited.color, font:inherited.font}); lineBottom = null; continue; }  // 폭 때문에 나뉜 줄: PowerPoint에서 한 문단으로 잇는다
          if(t==='br'){ runs.push({text:'\n', size:inherited.size, weight:inherited.weight, italic:inherited.italic, color:inherited.color, font:inherited.font}); lineBottom = null; continue; }
          const cs = getComputedStyle(ch);
          if(isHidden(ch, cs)) continue;
          const zoom = effectiveZoom(ch, slide);
          const next = {
            size: scaledPx(cs.fontSize, zoom, inherited.size),
            weight: parseInt(cs.fontWeight)||inherited.weight,
            italic: cs.fontStyle==='italic',
            color: rgbToHex(cs.color)||inherited.color,
            font: pickFont(cs),
            tt: cs.textTransform
          };
          if(ch.classList.contains('src') && runs.length && !/\s$/.test(runs[runs.length-1].text||'')){
            runs.push({text:'\n', ...next}); lineBottom = null;
          }
          walk(ch, next);
        }
      }
    }
    const baseZoom = effectiveZoom(el, slide);
    walk(el, {
      size: scaledPx(baseCS.fontSize, baseZoom, 16*baseZoom),
      weight: parseInt(baseCS.fontWeight)||400,
      italic: baseCS.fontStyle==='italic',
      color: ((baseCS.webkitBackgroundClip||baseCS.backgroundClip)==='text') ? (gradColor(baseCS.backgroundImage)||'#00CE90') : (rgbToHex(baseCS.color)||'#000000'),
      font: pickFont(baseCS),
      tt: baseCS.textTransform
    });
    return runs;
  }

  function processSlide(slide, num){
    const slideRect = slide.getBoundingClientRect();
    const slideCS = getComputedStyle(slide);
    const bg = rgbToHex(slideCS.backgroundColor) || '#ffffff';
    const items = [];
    const consumed = new Set();

    function isConsumed(el){
      let p = el.parentElement;
      while(p && p!==slide){
        if(consumed.has(p)) return true;
        p = p.parentElement;
      }
      return false;
    }

    function walk(el){
      if(!el || el.nodeType!==1) return;
      if(el.classList && el.classList.contains('blob')){
        const bcs = getComputedStyle(el), m = (bcs.backgroundImage||'').match(/rgba?\([^)]+\)/);
        if(bcs.display!=='none' && bcs.visibility!=='hidden' && m){
          const r = relRect(el, slideRect);
          items.push({type:'glow', x:r.x, y:r.y, w:r.w, h:r.h, color: rgbToHex(m[0]), alpha: alphaOf(m[0])});
        }
        return;
      }
      if(isExcluded(el)) return;
      const cs = getComputedStyle(el);
      if(isHidden(el, cs)) return;
      if(isConsumed(el)) return;
      const tag = el.tagName.toLowerCase();

      if(el.dataset.vector){
        items.push({type:'vector', ...JSON.parse(el.dataset.vector)});
        consumed.add(el);
        return;
      }

      // iframe content cannot be embedded in PPTX; export its local fallback image.
      if(tag==='iframe'){
        const fallback = el.parentElement && el.parentElement.querySelector('img.embed-fallback');
        if(fallback && fallback.getAttribute('src')){
          const r = relRect(el, slideRect);
          items.push({type:'image', x:r.x, y:r.y, w:r.w, h:r.h,
            src:fallback.getAttribute('src'), natural:[fallback.naturalWidth||r.w,fallback.naturalHeight||r.h], fit:'contain'});
          consumed.add(el);
        }
        return;
      }

      // image
      if(tag==='img'){
        const r = relRect(el, slideRect);
        const nw = el.naturalWidth||r.w, nh = el.naturalHeight||r.h;
        const fit = cs.objectFit||'fill';
        let x=r.x,y=r.y,w=r.w,h=r.h;
        if(fit==='contain' && nw>0 && nh>0){
          const scale = Math.min(r.w/nw, r.h/nh);
          const dw = nw*scale, dh = nh*scale;
          x = r.x + (r.w-dw)/2;
          y = r.y + (r.h-dh)/2;
          w = dw; h = dh;
        }
        items.push({type:'image', x,y,w,h, src: el.getAttribute('src')||'', natural:[nw,nh], fit, morph: el.dataset.morph||''});
        consumed.add(el);
        return;
      }

      // hr / line
      if(tag==='hr'){
        const r = relRect(el, slideRect);
        const color = rgbToHex(cs.borderTopColor) || rgbToHex(cs.backgroundColor) || '#000000';
        items.push({type:'line', x:r.x, y:r.y, w:r.w, h:Math.max(1,r.h), color});
        consumed.add(el);
        return;
      }

      const r = relRect(el, slideRect);
      const bgc = cs.backgroundColor;
      const bgAlpha = alphaOf(bgc);
      const borderSides = ['Top','Right','Bottom','Left'].map(side=>({
        width: parseFloat(cs['border'+side+'Width'])||0,
        color: rgbToHex(cs['border'+side+'Color'])
      }));
      const hasBorder = borderSides.some(side=>side.width>0 && side.color);
      const hasShadow = cs.boxShadow && cs.boxShadow!=='none';
      const bgImg = cs.backgroundImage||'';
      const hasGradient = bgImg.includes('gradient');

      // thin line
      if(r.h<=2 && bgAlpha>0.05 && !hasTextNode(el)){
        items.push({type:'line', x:r.x, y:r.y, w:r.w, h:Math.max(1,r.h), color: rgbToHex(bgc)||'#000000', morph: el.dataset.morph||''});
        consumed.add(el);
        return;
      }

      // shape
      const isBlock = isBlockShapeTag(tag);
      const isTextEl = ['h1','h2','h3','h4','p'].includes(tag);
      const isTdTh = (tag==='td'||tag==='th');
      const shapeEligible = isBlock && !isTextEl && !isTdTh;
      const hasShapeVisual = bgAlpha>0.05 || hasBorder || hasShadow || hasGradient;
      const sameAsSlide = Math.abs(r.w - slideRect.width)<1 && Math.abs(r.h - slideRect.height)<1;

      if(shapeEligible && hasShapeVisual && !sameAsSlide){
        const radius = parseFloat(cs.borderTopLeftRadius)||0;
        let border = null;
        const bordered = borderSides.filter(side=>side.width>0 && side.color);
        const allFourSides = bordered.length===4;
        // 네 면이 모두 테두리일 때만 도형 외곽선. 한두 면만 있으면(예: 푸터 border-top)
        // 아래에서 그 면만 선으로 따로 그린다 — PPTX에서 상자로 둘러싸이는 것을 막는다.
        if(hasBorder && (allFourSides)){
          const visibleBorder = bordered[0];
          if(visibleBorder) border = {color:visibleBorder.color, width:visibleBorder.width, style:cs.borderTopStyle};
        }
        const partialBorders = (hasBorder && !allFourSides)
          ? borderSides.map((side,idx)=>({side, idx})).filter(o=>o.side.width>0 && o.side.color)
          : [];
        if((cs.webkitBackgroundClip||cs.backgroundClip)==='text'){ /* gradient text: no shape */ } else
        items.push({
          type:'shape', x:r.x, y:r.y, w:r.w, h:r.h,
          fill: bgAlpha>0.05 ? rgbToHex(bgc) : null,
          fillAlpha: bgAlpha,
          gradient: hasGradient,
          grad_color: hasGradient ? gradColor(bgImg) : null,
          grad: hasGradient ? gradInfo(bgImg) : null,
          radius,
          border,
          shadow: hasShadow ? (parseShadow(cs.boxShadow) || true) : false,
          morph: el.dataset.morph||''
        });
        partialBorders.forEach(function(o){
          const wpx = Math.max(1, o.side.width), c = o.side.color;
          if(o.idx===0) items.push({type:'line', x:r.x, y:r.y, w:r.w, h:wpx, color:c});
          else if(o.idx===1) items.push({type:'line', x:r.x+r.w-wpx, y:r.y, w:wpx, h:r.h, color:c});
          else if(o.idx===2) items.push({type:'line', x:r.x, y:r.y+r.h-wpx, w:r.w, h:wpx, color:c});
          else items.push({type:'line', x:r.x, y:r.y, w:wpx, h:r.h, color:c});
        });
        // don't consume - children may have text
      }

      // text
      const textTags = ['h1','h2','h3','h4','p','li','td','th','span','div','b','strong','em','a','small'];
      // .label(가운데 맞춤 라벨): 글자는 안쪽 span에 있어도 바깥 flex 상자 전체를 한 글상자로(세로 가운데 맞춤·Morph 이름 유지)
      if(textTags.includes(tag) && (hasTextNode(el) || (el.classList && el.classList.contains('label')))){
        // For li/td/th/p/h*, treat whole element as one text item
        const wholeEl = ['li','td','th','p','h1','h2','h3','h4'].includes(tag);
        if(wholeEl || !isConsumed(el)){
          const zoom = effectiveZoom(el, slide);
          const runs = collectRuns(el, cs, slide);
          if(runs.length){
            const pad = [
              scaledPx(cs.paddingTop, zoom, 0),
              scaledPx(cs.paddingRight, zoom, 0),
              scaledPx(cs.paddingBottom, zoom, 0),
              scaledPx(cs.paddingLeft, zoom, 0)
            ];
            let align = cs.textAlign==='center'?'center':(cs.textAlign==='right'||cs.textAlign==='end')?'right':'left';
            if(cs.display.includes('flex') && !(cs.flexDirection||'row').startsWith('column') && cs.justifyContent==='center') align='center';  // flex 가운데(번호 원 등)
            let valign = isTdTh ? 'middle' : 'top';
            if(cs.display.includes('flex')){
              const ai = cs.alignItems;
              if(ai==='center') valign='middle';
              else if(ai==='flex-end'||ai==='end') valign='bottom';
            }
            const lh = cs.lineHeight;
            let lineHeight = 1.2;
            if(lh && lh!=='normal'){
              const fontSize = scaledPx(cs.fontSize, zoom, 16*zoom);
              const lineHeightPx = scaledPx(lh, zoom, NaN);
              if(Number.isFinite(lineHeightPx) && fontSize>0) lineHeight = lineHeightPx/fontSize;
            }
            const letterSpacing = scaledPx(cs.letterSpacing, zoom, 0);

            let bullet = false;
            let bullet_dot = null;
            let tx = r.x, tw = r.w;
            if(tag==='li'){
              const before = getComputedStyle(el, '::before');
              const bc = before.content;
              const hasMarker = before && before.display!=='none' && bc!=='none' && bc!=='normal' && (parseFloat(before.width)>0 || (bc && bc!=='""'));
              if(true){
                bullet = true;
                const pl = pad[3];
                tx = r.x + pl;
                tw = r.w - pl - pad[1];
                const dotColor = rgbToHex(before.backgroundColor) || rgbToHex(before.color) || rgbToHex(cs.color) || '#00CE90';
                const dotSize = scaledPx(before.width, zoom, scaledPx(before.fontSize, zoom, 8*zoom));
                bullet_dot = {x: r.x + pl*0.4, y: r.y + r.h/2 - dotSize/2, d: dotSize, color: dotColor};
              }
            }

            items.push({
              type:'text', x:tx, y:r.y, w:tw, h:r.h,
              runs, align, valign, lineHeight, letterSpacing,
              bullet, bullet_dot, padding: pad,
              cell: isTdTh ? {t: [...slide.querySelectorAll('table')].indexOf(el.closest('table')), r: el.parentElement.rowIndex, c: el.cellIndex,
                fill: bgAlpha>0.05 ? rgbToHex(bgc) : null, line: borderSides[2]} : null,
              tag, classes:Array.from(el.classList||[]), morph: el.dataset.morph||'',
              sh: el.scrollHeight, sw: el.scrollWidth, chh: el.clientHeight, cww: el.clientWidth
            });
            consumed.add(el);
            return;
          }
        }
      }

      // recurse
      for(const ch of el.children) walk(ch);
    }

    for(const ch of slide.children) walk(ch);
    return {num, background: bg, items};
  }

  document.fonts.ready.then(()=>{
    if(typeof window.fitAll === 'function'){ try{ window.fitAll(); }catch(e){} }
    const slides = document.querySelectorAll('.slide');
    const out = [];
    slides.forEach((s,i)=>{
      try{ out.push(processSlide(s, i+1)); }
      catch(e){ out.push({num:i+1, background:'#ffffff', items:[], error:String(e)}); }
    });
    let pre = document.getElementById('deck-export');
    if(!pre){
      pre = document.createElement('pre');
      pre.id = 'deck-export';
      pre.style.display='none';
      document.body.appendChild(pre);
    }
    pre.textContent = JSON.stringify(out);
  });
})();
