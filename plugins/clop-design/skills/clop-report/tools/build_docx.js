// 블록 JSON → 깔끔한 DOCX(Pretendard, A4, 제목 남색 한 가지, 표는 연한 선).
// 사용: NODE_PATH=$(npm root -g) node build_docx.js blocks.json out.docx  (문서 이름과 꼬리 글은 HTML의 doc-title, doc-tag)
const fs = require('fs');
const d = require('docx');
const { Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, WidthType, BorderStyle,
  ShadingType, AlignmentType, HeadingLevel, LevelFormat, Footer, Header, PageNumber, TabStopType, VerticalAlign } = d;

const [blocksPath, outPath] = process.argv.slice(2);
const B = JSON.parse(fs.readFileSync(blocksPath, 'utf8'));
const { doc: docTitle, tag: docTag, logo: logoPath } = B[0];
const FONT = 'Pretendard', NAVY = '0E2A3F', GRAY = '555555', LINE = 'C5CED4';
const TW = 9638;                      // 본문 폭 170 mm(DXA)
const pt = (x) => Math.round(x * 2);  // 반 포인트

const run = (r, o = {}) => r.br ? new TextRun({ break: 1 }) :
  new TextRun({ text: r.t, bold: !!r.b || !!o.bold, color: r.color || o.color, size: o.size, font: FONT });
const runsOf = (rs, o = {}) => (rs || []).map((r) => run(r, o));
const P = (children, o = {}) => new Paragraph({ children, ...o });
const T = (t, o = {}) => new TextRun({ text: t, font: FONT, ...o });

// 표 열 폭: 칸 글자 길이(한글 1, 영문과 숫자 0.55)로 비례 배분
const vlen = (s) => [...s].reduce((a, ch) => a + (/[ㄱ-힝]/.test(ch) ? 1 : 0.55), 0);
function gridOf(rows) {
  const occ = [], cells = [];
  rows.forEach((row, ri) => {
    occ[ri] = occ[ri] || [];
    let ci = 0;
    row.cells.forEach((c) => {
      while (occ[ri][ci]) ci++;
      cells.push({ ri, ci, c });
      for (let r = 0; r < c.rs; r++) for (let k = 0; k < c.cs; k++) { occ[ri + r] = occ[ri + r] || []; occ[ri + r][ci + k] = true; }
      ci += c.cs;
    });
  });
  const ncol = Math.max(...occ.map((r) => r.length));
  return { cells, ncol };
}
function colWidths(rows, ncol, cells) {
  // 8.5pt 한글 한 자 ≈ 170 DXA. 짧은 열은 제 길이, 긴 열이 나머지를 나눔(쪼갤 수 없는 낱말 길이는 지킴)
  const CH = 170, PAD = 220;
  const nat = Array(ncol).fill(700), minw = Array(ncol).fill(700);
  cells.forEach(({ ci, c }) => {
    if (c.cs !== 1) return;
    const t = c.runs.map((r) => r.t || '').join('');
    const longest = Math.max(...t.split(/\s+/).map(vlen), 0);
    nat[ci] = Math.max(nat[ci], vlen(t) * CH + PAD);
    minw[ci] = Math.max(minw[ci], longest * CH + PAD);
  });
  const total = nat.reduce((a, b) => a + b, 0);
  let w;
  if (total <= TW) w = nat.map((x) => Math.round((x * TW) / total));
  else {
    const short = nat.map((x) => x <= TW * 0.2);
    const fixed = nat.reduce((a, x, i) => a + (short[i] ? x : 0), 0);
    const longNat = nat.reduce((a, x, i) => a + (short[i] ? 0 : x), 0);
    const rest = TW - fixed;
    w = (rest < TW * 0.35 || longNat === 0) ? nat.map((x) => Math.round((x * TW) / total))
      : nat.map((x, i) => short[i] ? Math.round(x) : Math.max(minw[i], Math.round((x * rest) / longNat)));
  }
  const fix = TW - w.reduce((a, b) => a + b, 0); w[w.indexOf(Math.max(...w))] += fix;
  return w;
}
const border = { style: BorderStyle.SINGLE, size: 4, color: LINE };
const borders = { top: border, bottom: border, left: border, right: border };

function table(b) {
  const { cells, ncol } = gridOf(b.rows);
  const w = colWidths(b.rows, ncol, cells);
  const byRow = b.rows.map(() => []);
  cells.forEach((x) => byRow[x.ri].push(x));
  const trs = b.rows.map((row, ri) => new TableRow({
    tableHeader: ri < b.head, cantSplit: true,
    children: byRow[ri].map(({ ci, c }) => {
      const width = w.slice(ci, ci + c.cs).reduce((a, x) => a + x, 0);
      const shade = c.h ? 'EEF2F4' : (row.hl ? 'F2F7F4' : undefined);
      return new TableCell({
        width: { size: width, type: WidthType.DXA }, columnSpan: c.cs, rowSpan: c.rs, borders,
        verticalAlign: VerticalAlign.CENTER,
        shading: shade ? { type: ShadingType.CLEAR, color: 'auto', fill: shade } : undefined,
        margins: { top: 40, bottom: 40, left: 80, right: 80 },
        children: [P(runsOf(c.runs, { size: pt(8.5), bold: c.h || row.total }), {
          alignment: c.grp ? AlignmentType.CENTER : (c.r ? AlignmentType.RIGHT : AlignmentType.LEFT), spacing: { after: 0, line: 264 } })],
      });
    }),
  }));
  return new Table({ width: { size: TW, type: WidthType.DXA }, columnWidths: w, rows: trs });
}

const caption = (b) => P([T(b.no + '  ', { bold: true, color: NAVY, size: pt(9.5) }), T(b.title, { bold: true, color: NAVY, size: pt(9.5) }),
  ...(b.sub ? [T('   ' + b.sub, { color: GRAY, size: pt(8.5) })] : [])], { keepNext: true, spacing: { before: 200, after: 80 } });
const note = (rs) => P(runsOf(rs, { size: pt(8.5), color: GRAY }), { spacing: { before: 60, after: 60, line: 276 } });

function pngSize(file) { const buf = fs.readFileSync(file); return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20), buf }; }
function image(file, mmMax = 170, dpi = 300) {
  const { w, h, buf } = pngSize(file);
  let mm = dpi ? (w / dpi) * 25.4 : mmMax; if (mm > mmMax) mm = mmMax;
  const px = (mm / 25.4) * 96;
  return new ImageRun({ type: 'png', data: buf, transformation: { width: Math.round(px), height: Math.round((px * h) / w) } });
}

let listInst = 0;
const out = [];
const cover = [];
for (const b of B) {
  switch (b.type) {
    case 'cover': {
      cover.push(P([image(logoPath, 45, 0)], { spacing: { after: 1200 } }));
      cover.push(P([T(b.kicker, { color: NAVY, size: pt(10), bold: true })], { spacing: { after: 160 } }));
      cover.push(P([T(b.title, { bold: true, color: NAVY, size: pt(24) })], { spacing: { after: 360, line: 240 } }));
      cover.push(P([T(b.sub, { size: pt(11) })], { spacing: { after: 600, line: 312 } }));
      cover.push(P([T(b.stats.map((s) => `${s.label} ${s.v}`).join(', '), { bold: true, size: pt(11), color: NAVY })], { spacing: { after: 600 } }));
      for (const m of b.meta) cover.push(P([T(m.k + '  ', { bold: true, size: pt(9.5) }), T(m.v, { size: pt(9.5) }), ...(m.sm ? [T('  ' + m.sm, { size: pt(9), color: GRAY })] : [])], { spacing: { after: 80 } }));
      cover.push(P(runsOf(b.note, { size: pt(9), color: GRAY }), { spacing: { before: 600 } }));
      break;
    }
    case 'h1': out.push(P([T(b.text)], { heading: HeadingLevel.HEADING_1, pageBreakBefore: !!b.pb })); break;
    case 'h2': out.push(P([T(b.text)], { heading: HeadingLevel.HEADING_2 })); break;
    case 'h3': out.push(P([T(b.text)], { heading: HeadingLevel.HEADING_3 })); break;
    case 'h4': out.push(P([T(b.text, { bold: true })], { keepNext: true, spacing: { before: 160, after: 40 } })); break;
    case 'lede': out.push(P(runsOf(b.runs, { size: pt(10.5) }), { keepNext: true, spacing: { after: 160, line: 288 } })); break;
    case 'p': out.push(P(runsOf(b.runs))); break;
    case 'note': out.push(note(b.runs)); break;
    case 'label': out.push(P([T(b.text, { bold: true, color: NAVY, size: pt(9.5) })], { keepNext: true, spacing: { before: 200, after: 60 } })); break;
    case 'legend': for (const it of b.items) out.push(P(runsOf(it, { size: pt(9) }), { spacing: { after: 20 } })); break;
    case 'toc':
      for (const ch of b.items) {
        out.push(P([T(`${ch.no}  ${ch.name}`, { bold: true, color: NAVY })], { spacing: { before: 160, after: 40 } }));
        for (const it of ch.items) out.push(P([T(it)], { indent: { left: 567 }, spacing: { after: 20 } }));
      }
      break;
    case 'kpi':
      for (const it of b.items) out.push(P([T(it.label + ': ', {}), T(it.v, { bold: true }), ...(it.sub ? [T(` (${it.sub})`, { color: GRAY })] : [])],
        { numbering: { reference: 'bul', level: 0 }, spacing: { after: 40 } }));
      break;
    case 'findings':
      b.items.forEach((it, i) => {
        out.push(P([T(String(i + 1).padStart(2, '0') + '  ', { bold: true, color: NAVY }), T(it.title, { bold: true })], { keepNext: true, spacing: { before: 160, after: 40 } }));
        for (const p of it.paras) out.push(P(runsOf(p), { indent: { left: 454 } }));
      });
      break;
    case 'list':
      listInst++;
      for (const it of b.items) out.push(P(runsOf(it), { numbering: b.ordered ? { reference: 'num', level: 0, instance: listInst } : { reference: 'bul', level: 0 }, spacing: { after: 40 } }));
      break;
    case 'refs':
      b.items.forEach((it, i) => out.push(P([T(`${b.start + i}. `, { size: pt(8.5) }), ...runsOf(it, { size: pt(8.5) })],
        { indent: { left: 397, hanging: 397 }, spacing: { after: 40, line: 264 } })));
      break;
    case 'defs': {
      const w = [Math.round(TW * 0.28), TW - Math.round(TW * 0.28)];
      out.push(new Table({ width: { size: TW, type: WidthType.DXA }, columnWidths: w, rows: b.pairs.map((pr) => new TableRow({ cantSplit: true, children: [
        new TableCell({ width: { size: w[0], type: WidthType.DXA }, borders, margins: { top: 40, bottom: 40, left: 80, right: 80 }, children: [P(runsOf(pr.term, { size: pt(8.5), bold: true }), { spacing: { after: 0, line: 264 } })] }),
        new TableCell({ width: { size: w[1], type: WidthType.DXA }, borders, margins: { top: 40, bottom: 40, left: 80, right: 80 }, children: [P(runsOf(pr.desc, { size: pt(8.5) }), { spacing: { after: 0, line: 264 } })] }),
      ] })) }));
      out.push(P([], { spacing: { after: 80 } }));
      break;
    }
    case 'figure':
      out.push(caption(b));
      out.push(P([image(b.png)], { keepNext: b.notes.length > 0, spacing: { after: 40 } }));
      for (const n of b.notes) out.push(note(n));
      break;
    case 'table':
      out.push(caption(b));
      out.push(table(b));
      for (const n of b.notes) out.push(note(n));
      if (!b.notes.length) out.push(P([], { spacing: { after: 80 } }));
      break;
    default: throw new Error('모르는 블록 ' + b.type);
  }
}

const H = (size, before, after) => ({ run: { font: FONT, size: pt(size), bold: true, color: NAVY }, paragraph: { spacing: { before, after }, keepNext: true, keepLines: true } });
const doc = new Document({
  title: docTitle, creator: '주식회사 클롭',
  styles: {
    default: { document: { run: { font: FONT, size: pt(10), color: '222222' }, paragraph: { spacing: { after: 100, line: 276 } } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, ...H(16, 0, 240), paragraph: { spacing: { before: 0, after: 240 }, keepNext: true, keepLines: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, ...H(13, 360, 120), paragraph: { spacing: { before: 360, after: 120 }, keepNext: true, keepLines: true, outlineLevel: 1 } },
      { id: 'Heading3', name: 'Heading 3', basedOn: 'Normal', next: 'Normal', quickFormat: true, ...H(11.5, 280, 100), paragraph: { spacing: { before: 280, after: 100 }, keepNext: true, keepLines: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: 'bul', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 397, hanging: 227 } } } }] },
    { reference: 'num', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 397, hanging: 284 } } } }] },
  ] },
  sections: [
    { properties: { page: { margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } } }, children: cover },
    {
      properties: { page: { margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 }, pageNumbers: { start: 2 } } },
      headers: { default: new Header({ children: [P([T(docTitle, { size: pt(8), color: GRAY })], { alignment: AlignmentType.RIGHT })] }) },
      footers: { default: new Footer({ children: [P([T(docTag, { size: pt(8), color: GRAY }), T('\t', {}), new TextRun({ children: [PageNumber.CURRENT], size: pt(8), color: GRAY, font: FONT })],
        { tabStops: [{ type: TabStopType.RIGHT, position: TW }] })] }) },
      children: out,
    },
  ],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(outPath, buf); console.log('written', outPath, buf.length); });
