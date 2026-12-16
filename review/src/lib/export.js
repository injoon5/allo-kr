import { PIN_SIZE, WHOLE, UPM } from './config.js';

export const cpLabel = (cp) => 'U+' + cp.toString(16).toUpperCase().padStart(4, '0');

export function specLine(f) {
	const at = f.whole ? WHOLE : { x: f.x, y: f.y, size: PIN_SIZE };
	return `${f.ch}:${f.wght},${f.rond}:${at.x},${at.y}:${f.whole ? WHOLE.size : PIN_SIZE}`;
}

export function toRecords(flags) {
	return flags.map((f, i) => ({
		n: i + 1,
		kind: f.whole ? 'glyph' : 'pin',
		char: f.ch,
		codepoint: cpLabel(f.cp),
		wght: f.wght,
		ROND: f.rond,
		opsz: f.opsz,
		glyph: f.glyph,
		x: f.whole ? WHOLE.x : f.x,
		y: f.whole ? WHOLE.y : f.y,
		spec: specLine(f),
		note: f.note,
		slide: f.slide,
		seed: f.seed,
		font: f.font
	}));
}

const cell = (s) => String(s).replace(/\|/g, '\\|').replace(/\s*\n\s*/g, ' ');

export function toMarkdown(flags, fontFile) {
	const recs = toRecords(flags);
	const fonts = [...new Set(recs.map((r) => r.font))];
	const seeds = [...new Set(recs.map((r) => r.seed))];
	const lines = [
		'# Allo KR glyph review',
		'',
		`font: ${(fonts.length ? fonts : [fontFile]).join(', ')}  `,
		`seed: ${seeds.join(', ') || '-'}  `,
		`flags: ${recs.length}  `,
		`units: font units, UPM ${UPM}, baseline y=0, y up. spec = \`ch:wght,rond:x,y:size\` for the zoom tool. kind glyph = whole glyph, centre (${WHOLE.x}, ${WHOLE.y}).`,
		'',
		'| # | spec | char | cp | wght | ROND | opsz | glyph | x | y | slide | seed | note |',
		'|---|------|------|----|------|------|------|-------|---|---|-------|------|------|'
	];
	for (const r of recs) {
		lines.push(
			`| ${r.n} | \`${r.spec}\` | ${r.char} | ${r.codepoint} | ${r.wght} | ${r.ROND} | ${r.opsz} | ${r.glyph} | ${r.x} | ${r.y} | ${r.slide} | ${r.seed} | ${cell(r.note)} |`
		);
	}
	return lines.join('\n') + '\n';
}

export function toJSON(flags, fontFile) {
	const recs = toRecords(flags);
	return JSON.stringify(
		{
			font: [...new Set(recs.map((r) => r.font))].join(', ') || fontFile,
			seeds: [...new Set(recs.map((r) => r.seed))],
			upm: UPM,
			exported: new Date().toISOString(),
			flags: recs
		},
		null,
		2
	);
}

export function download(name, text, type) {
	const url = URL.createObjectURL(new Blob([text], { type }));
	const a = Object.assign(document.createElement('a'), { href: url, download: name });
	document.body.append(a);
	a.click();
	a.remove();
	setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function copyText(text) {
	try {
		await navigator.clipboard.writeText(text);
		return true;
	} catch {
		const ta = Object.assign(document.createElement('textarea'), { value: text });
		ta.style.cssText = 'position:fixed;opacity:0';
		document.body.append(ta);
		ta.select();
		const ok = document.execCommand('copy');
		ta.remove();
		return ok;
	}
}
