/* Text width estimation and wrapping: the JavaScript twin of text.py.
 *
 * Kept in lockstep with src/figwright/text.py so browser layout and Python
 * exports wrap every label identically.
 */

export const LINE_HEIGHT = 1.3;

const NARROW = new Set("iljI.,:;'|!`");
const SEMI = new Set('ftr()[]{}-"*/\\');
const WIDE = new Set('mwMW@%');
const NO_LINE_START = new Set('，。、；：！？）》」』】〉…,.;:!?)]}%');

export function isWide(ch) {
  const o = ch.codePointAt(0);
  return (
    (o >= 0x1100 && o <= 0x115f) || (o >= 0x2e80 && o <= 0xa4cf) || (o >= 0xac00 && o <= 0xd7a3) ||
    (o >= 0xf900 && o <= 0xfaff) || (o >= 0xfe30 && o <= 0xfe4f) || (o >= 0xff00 && o <= 0xff60) ||
    (o >= 0xffe0 && o <= 0xffe6) || (o >= 0x20000 && o <= 0x3fffd)
  );
}

export function charWidth(ch, fontSize, bold = false) {
  let w;
  if (isWide(ch)) w = 1.0;
  else if (ch === ' ') w = 0.28;
  else if (NARROW.has(ch)) w = 0.28;
  else if (SEMI.has(ch)) w = 0.36;
  else if (WIDE.has(ch)) w = 0.88;
  else if (ch >= 'A' && ch <= 'Z') w = 0.68;
  else if (ch >= '0' && ch <= '9') w = 0.56;
  else w = 0.54;
  if (bold) w *= 1.06;
  return w * fontSize;
}

export function textWidth(s, fontSize, bold = false) {
  let total = 0;
  for (const ch of String(s ?? '')) total += charWidth(ch, fontSize, bold);
  return total;
}

function tokens(par) {
  const out = [];
  let word = '';
  for (const ch of par) {
    if (ch === ' ' || ch === '\t') {
      if (word) { out.push(word); word = ''; }
      if (!out.length || out[out.length - 1] !== ' ') out.push(' ');
    } else if (isWide(ch)) {
      if (word) { out.push(word); word = ''; }
      out.push(ch);
    } else word += ch;
  }
  if (word) out.push(word);
  return out;
}

export function wrapText(text, maxWidth, fontSize, bold = false) {
  if (text === null || text === undefined) return [];
  const body = String(text).replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  const limit = Math.max(Number(maxWidth) || 0, fontSize);
  const spaceW = charWidth(' ', fontSize, bold);
  const lines = [];
  for (const par of body.split('\n')) {
    let cur = '';
    let curW = 0;
    let pendingSpace = false;
    for (const tok of tokens(par)) {
      if (tok === ' ') { pendingSpace = Boolean(cur); continue; }
      const tw = textWidth(tok, fontSize, bold);
      if (tw > limit && [...tok].length > 1) {
        if (cur) { lines.push(cur); cur = ''; curW = 0; }
        let piece = '';
        let pieceW = 0;
        for (const ch of tok) {
          const cw = charWidth(ch, fontSize, bold);
          if (piece && pieceW + cw > limit) { lines.push(piece); piece = ''; pieceW = 0; }
          piece += ch;
          pieceW += cw;
        }
        cur = piece; curW = pieceW; pendingSpace = false;
        continue;
      }
      const add = tw + (pendingSpace && cur ? spaceW : 0);
      const keep = [...tok].length === 1 && NO_LINE_START.has(tok);
      if (cur && curW + add > limit && !keep) { lines.push(cur); cur = tok; curW = tw; }
      else { cur += (pendingSpace && cur ? ' ' : '') + tok; curW += add; }
      pendingSpace = false;
    }
    lines.push(cur);
  }
  return lines;
}

export function textBlockSize(text, maxWidth, fontSize, bold = false) {
  const lines = wrapText(text, maxWidth, fontSize, bold);
  let w = 0;
  for (const line of lines) w = Math.max(w, textWidth(line, fontSize, bold));
  return { width: w, height: lines.length * fontSize * LINE_HEIGHT, lines };
}
