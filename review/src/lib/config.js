// The font build lives here and nowhere else. Replace the files in static/fonts
// (or change these paths) when a newer build is available.
// VITE_HOSTED=1 builds for a host that serves only the KS subset and blocks downloads.
export const HOSTED = import.meta.env.VITE_HOSTED === '1';
export const FONTS = {
	ks: { label: 'KS X 1001', file: 'AlloKRVariable-KSX1001.ttf', path: 'fonts/AlloKRVariable-KSX1001.ttf' },
	...(HOSTED ? {} : { full: { label: 'Full', file: 'AlloKRVariable.ttf', path: 'fonts/AlloKRVariable.ttf' } })
};
export const DEFAULT_FONT = 'ks';

export const UPM = 2048;
export const AXES = {
	wght: { min: 100, max: 900 },
	ROND: { min: 0, max: 100 },
	opsz: { min: 9, max: 32 }
};

// Whole-glyph flags use the glyph centre and a large zoom size.
export const WHOLE = { x: 886, y: 800, size: 950 };
export const PIN_SIZE = 240;

// Drawing frame in font units (y up). Centred on WHOLE.
export const FRAME = { x0: -164, x1: 1936, yTop: 1950, yBottom: -220 };
