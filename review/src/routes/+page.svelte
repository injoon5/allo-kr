<script>
	import '../app.css';
	import { FONTS, WHOLE, HOSTED } from '#lib/config.js';
	import { loadFont } from '#lib/font.js';
	import { buildPools, sampleGlyph } from '#lib/sample.js';
	import { newSeed } from '#lib/rng.js';
	import { session } from '#lib/session.svelte.js';
	import { toMarkdown, toJSON, download, copyText, cpLabel, specLine } from '#lib/export.js';
	import GlyphView from '#lib/GlyphView.svelte';
	import Sheet from '#lib/Sheet.svelte';
	import Icon from '#lib/Icon.svelte';

	session.load();

	let font = $state.raw(null);
	let pools = $state.raw(null);
	let loadError = $state('');

	$effect(() => {
		const def = FONTS[session.fontKey] ?? FONTS.ks;
		let live = true;
		font = null;
		loadError = '';
		loadFont(def.path)
			.then((f) => {
				if (!live) return;
				pools = buildPools(f);
				font = f;
			})
			.catch((e) => live && (loadError = e.message));
		return () => (live = false);
	});

	$effect(() => session.save());

	const fontFile = $derived((FONTS[session.fontKey] ?? FONTS.ks).file);

	const glyphs = $derived(
		font && pools
			? Array.from({ length: session.count }, (_, i) => {
					const s = sampleGlyph(pools, session.seed, session.slide, i);
					return { ...s, ...font.shape(s.ch, s) };
				})
			: []
	);

	// Flags attached to each glyph of the current slide.
	const numbered = $derived(session.flags.map((flag, i) => ({ flag, n: i + 1 })));
	const perGlyph = $derived(
		glyphs.map((g) =>
			numbered.filter(
				({ flag: f }) =>
					f.seed === session.seed && f.slide === session.slide && f.cp === g.cp && f.wght === g.wght && f.rond === g.rond && f.opsz === g.opsz
			)
		)
	);

	let editor = $state(null); // { gi, id|null, x, y, whole, note }
	let selectedId = $state(null);
	let activeGi = $state(0);
	let focusGi = $state(null);
	let panel = $state(null); // 'flags' | 'settings' | 'help'
	let toast = $state(null);
	let toastTimer;
	let views = $state([]);

	const shown = $derived(
		focusGi === null ? glyphs.map((g, i) => ({ g, i })) : glyphs[focusGi] ? [{ g: glyphs[focusGi], i: focusGi }] : []
	);

	const draftFor = (gi) => {
		if (!editor || editor.gi !== gi) return null;
		const n = editor.id ? numbered.find((x) => x.flag.id === editor.id)?.n : session.flags.length + 1;
		return { ...editor, n };
	};

	function say(text, undo) {
		clearTimeout(toastTimer);
		toast = { text, undo };
		toastTimer = setTimeout(() => (toast = null), undo ? 6000 : 2200);
	}

	function makeFlag(gi, extra) {
		const g = glyphs[gi];
		return {
			id: Math.random().toString(36).slice(2, 10),
			ch: g.ch,
			cp: g.cp,
			wght: g.wght,
			rond: g.rond,
			opsz: g.opsz,
			glyph: g.name,
			slide: session.slide,
			seed: session.seed,
			font: fontFile,
			whole: false,
			x: 0,
			y: 0,
			note: '',
			...extra
		};
	}

	function commit(note) {
		if (!editor) return;
		if (editor.id) {
			const f = session.flags.find((f) => f.id === editor.id);
			if (f) f.note = note;
			selectedId = editor.id;
		} else {
			const flag = makeFlag(editor.gi, { whole: editor.whole, x: editor.x, y: editor.y, note });
			session.flags.push(flag);
			selectedId = flag.id;
		}
		editor = null;
	}

	function cancel() {
		editor = null;
	}

	function remove(id) {
		const i = session.flags.findIndex((f) => f.id === id);
		if (i < 0) return;
		const [f] = session.flags.splice(i, 1);
		if (editor?.id === id) editor = null;
		if (selectedId === id) selectedId = null;
		say(`Flag ${i + 1} removed`, () => {
			session.flags.splice(Math.min(i, session.flags.length), 0, f);
			toast = null;
		});
	}

	function pin(gi, pt) {
		activeGi = gi;
		selectedId = null;
		if (editor?.id) commit(editor.note ?? session.flags.find((f) => f.id === editor.id)?.note ?? '');
		editor = { gi, id: null, whole: false, x: pt.x, y: pt.y, note: editor && !editor.id ? editor.note : '' };
	}

	function select(id) {
		const f = session.flags.find((f) => f.id === id);
		if (!f) return;
		const gi = glyphs.findIndex((g) => g.cp === f.cp && g.wght === f.wght && g.rond === f.rond && g.opsz === f.opsz);
		activeGi = Math.max(0, gi);
		selectedId = id;
		editor = { gi: activeGi, id, whole: f.whole, x: f.x, y: f.y, note: f.note };
	}

	function flagGlyph(gi) {
		if (gi >= glyphs.length) return;
		activeGi = gi;
		const existing = perGlyph[gi]?.find((x) => x.flag.whole);
		if (existing) return select(existing.flag.id);
		editor = { gi, id: null, whole: true, x: WHOLE.x, y: WHOLE.y, note: '' };
	}

	function go(slide) {
		if (slide < 1) return;
		editor = null;
		selectedId = null;
		focusGi = null;
		session.slide = slide;
	}

	function reshuffle() {
		session.seed = newSeed();
		go(1);
	}

	function expand(gi) {
		editor = null;
		focusGi = focusGi === null ? gi : null;
		activeGi = gi;
	}

	function copyMd() {
		if (!session.flags.length) return say('No flags to copy');
		copyText(toMarkdown(session.flags, fontFile)).then((ok) =>
			say(ok ? `Copied ${session.flags.length} ${session.flags.length === 1 ? 'flag' : 'flags'}` : 'Copy failed')
		);
	}

	const stamp = () => new Date().toISOString().slice(0, 16).replace(/[-:T]/g, '');
	function downloadMd() {
		download(`allo-review-${session.seed}-${stamp()}.md`, toMarkdown(session.flags, fontFile), 'text/markdown');
	}
	function downloadJson() {
		download(`allo-review-${session.seed}-${stamp()}.json`, toJSON(session.flags, fontFile), 'application/json');
	}

	function clearFlags() {
		const all = [...session.flags];
		if (!all.length) return;
		session.flags = [];
		editor = null;
		selectedId = null;
		say(`Cleared ${all.length} flags`, () => {
			session.flags = all;
			toast = null;
		});
	}

	function jumpTo(f) {
		session.seed = f.seed;
		go(f.slide);
		panel = null;
	}

	function onkey(e) {
		if (e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return;
		const t = e.target;
		if (t.closest?.('input, textarea, select, dialog')) return;
		const k = e.key;
		const onButton = t.closest?.('button, a');
		if (k === 'ArrowRight' || k === 'PageDown' || (k === ' ' && !onButton)) go(session.slide + 1);
		else if (k === 'ArrowLeft' || k === 'PageUp') go(session.slide - 1);
		else if (k === 'Escape') {
			if (focusGi !== null) focusGi = null;
			else if (editor) cancel();
			else selectedId = null;
		} else if ((k === 'Backspace' || k === 'Delete') && selectedId && !editor) remove(selectedId);
		else if (/^[1-9]$/.test(k)) flagGlyph(+k - 1);
		else if (k === 'e' || k === 'E') copyMd();
		else if (k === 'r' || k === 'R') reshuffle();
		else if (k === 'o' || k === 'O') session.outline = !session.outline;
		else if (k === 'z' || k === 'Z') expand(activeGi);
		else if ((k === '+' || k === '=') && focusGi !== null) views[focusGi]?.zoomBy(1.6);
		else if ((k === '-' || k === '_') && focusGi !== null) views[focusGi]?.zoomBy(1 / 1.6);
		else if (k === 'f' || k === 'F') panel = 'flags';
		else if (k === '?') panel = 'help';
		else return;
		e.preventDefault();
	}

	// Layout: pick the column count that gives the largest glyphs.
	let sw = $state(0);
	let sh = $state(0);
	const GAP = 20;
	const CAP = 68;
	const RATIO = 2100 / 2170;
	const layout = $derived.by(() => {
		const n = shown.length || 1;
		if (!sw) return { cols: 1, w: 320 };
		const aw = sw - 40;
		const ah = sh - 24;
		if (sw < 700 && focusGi === null && n > 1) {
			const w = Math.min((sw - 24 - 10) / 2, 320);
			return { cols: 2, w: Math.max(140, w) };
		}
		if (sw < 700 || focusGi !== null) {
			const w = focusGi !== null ? Math.min(aw, (ah - CAP) * RATIO) : Math.min(aw, 560);
			return { cols: 1, w: Math.max(200, w) };
		}
		let best = { cols: 1, w: 0 };
		for (let c = 1; c <= n; c++) {
			const rows = Math.ceil(n / c);
			const w = Math.min((aw - GAP * (c - 1)) / c, ((ah - GAP * (rows - 1)) / rows - CAP) * RATIO, 640);
			if (w > best.w) best = { cols: c, w };
		}
		return { cols: best.cols, w: Math.max(160, best.w) };
	});

	// Swipe between slides on touch.
	let swipe = null;
	function sdown(e) {
		swipe = e.pointerType === 'touch' && focusGi === null && !editor ? { x: e.clientX, y: e.clientY, t: Date.now() } : null;
	}
	function sup(e) {
		if (!swipe) return;
		const dx = e.clientX - swipe.x;
		const dy = e.clientY - swipe.y;
		swipe = null;
		if (Math.abs(dx) > 56 && Math.abs(dx) > Math.abs(dy) * 1.6) go(session.slide + (dx < 0 ? 1 : -1));
	}
</script>

<svelte:window onkeydown={onkey} />
<svelte:head><title>Allo review</title><meta name="claude:search" content="A slide-by-slide review tool for Hangul glyphs of a variable font. Each slide shows a few randomly chosen syllables at random weight, roundness and optical size; click a spot to pin a flag with a note, then copy all flags as a Markdown table for a coding agent. Clean, minimal, white layout with large black glyphs." /></svelte:head>

<div class="app">
	<header>
		<div class="brand">
			<span class="title">Allo review</span>
			<button class="seed num" onclick={() => (panel = 'settings')} aria-label="Seed {session.seed}, open settings">{session.seed}</button>
		</div>
		<div class="tools">
			<button class="text" aria-label="Outlines" class:on={session.outline} aria-pressed={session.outline} onclick={() => (session.outline = !session.outline)}>
				<Icon name="outline" size={18} /><span class="lbl">Outlines</span>
			</button>
			<button class="text" aria-label="Flags, {session.flags.length}" onclick={() => (panel = 'flags')}>
				<Icon name="flags" size={18} /><span class="lbl">Flags</span><span class="count num">{session.flags.length}</span>
			</button>
			<button class="icon" onclick={() => (panel = 'settings')} aria-label="Settings"><Icon name="gear" /></button>
			<button class="icon hide-touch" onclick={() => (panel = 'help')} aria-label="Keyboard shortcuts"><Icon name="help" /></button>
		</div>
	</header>

	<main class="stage" class:focus={focusGi !== null} bind:clientWidth={sw} bind:clientHeight={sh} onpointerdown={sdown} onpointerup={sup} onpointercancel={() => (swipe = null)}>
		{#if loadError}
			<p class="status">{loadError}</p>
		{:else if !font}
			<p class="status">Loading font</p>
		{:else}
			{#key `${session.seed}/${session.slide}/${session.count}/${session.fontKey}/${focusGi}`}
				<div class="grid" style="--cols:{layout.cols}; --w:{layout.w}px">
					{#each shown as { g, i } (i)}
						<div class="item" style="--i:{i}">
							<GlyphView
								bind:this={views[i]}
								{g}
								gi={i}
								flags={perGlyph[i] ?? []}
								wholeFlag={perGlyph[i]?.find((x) => x.flag.whole) ?? null}
								draft={draftFor(i)}
								{selectedId}
								outline={session.outline}
								zoomable={focusGi !== null}
								onpin={pin}
								onselect={select}
								onflagglyph={flagGlyph}
								onexpand={expand}
								oncommit={commit}
								oncancel={cancel}
								ondelete={remove}
							/>
						</div>
					{/each}
				</div>
			{/key}
		{/if}
	</main>

	<footer>
		<button class="nav" onclick={() => go(session.slide - 1)} disabled={session.slide <= 1} aria-label="Previous slide"><Icon name="prev" size={22} /></button>
		<span class="num slide" aria-live="polite">Slide {session.slide}</span>
		<button class="nav" onclick={() => go(session.slide + 1)} aria-label="Next slide"><Icon name="next" size={22} /></button>
	</footer>
</div>

{#if toast}
	<div class="toast" role="status">
		<span>{toast.text}</span>
		{#if toast.undo}<button onclick={toast.undo}>Undo</button>{/if}
	</div>
{/if}

<Sheet open={panel === 'flags'} onclose={() => (panel = null)} title="Flags">
	{#if session.flags.length === 0}
		<p class="muted">No flags yet</p>
	{:else}
		<ol class="flaglist">
			{#each session.flags as f, i (f.id)}
				<li>
					<button class="item-btn" onclick={() => jumpTo(f)}>
						<span class="badge num">{i + 1}</span>
						<span class="ch" lang="ko">{f.ch}</span>
						<span class="detail">
							<span class="num">{f.wght}, {f.rond}, {f.opsz}{f.whole ? ' · glyph' : ` · ${f.x}, ${f.y}`}</span>
							{#if f.note}<span class="note">{f.note}</span>{/if}
						</span>
						<span class="num slide-ref">{f.slide}</span>
					</button>
					<button class="icon" onclick={() => remove(f.id)} aria-label="Delete flag {i + 1}"><Icon name="trash" size={18} /></button>
				</li>
			{/each}
		</ol>
	{/if}
	<div class="actions">
		<button class="primary" onclick={copyMd} disabled={!session.flags.length}>Copy Markdown</button>
		{#if !HOSTED}
			<button class="secondary" onclick={downloadMd} disabled={!session.flags.length}>Download .md</button>
			<button class="secondary" onclick={downloadJson} disabled={!session.flags.length}>Download .json</button>
		{/if}
		<button class="secondary quiet" onclick={clearFlags} disabled={!session.flags.length}>Clear flags</button>
	</div>
</Sheet>

<Sheet open={panel === 'settings'} onclose={() => (panel = null)} title="Settings">
	<div class="settings">
		<div class="field">
			<label for="seed">Seed</label>
			<div class="inline">
				<input id="seed" class="num" value={session.seed} onchange={(e) => { const v = e.currentTarget.value.trim(); if (v) { session.seed = v; go(1); } }} autocomplete="off" autocapitalize="off" spellcheck="false" />
				<button class="secondary" onclick={reshuffle}>Reshuffle</button>
			</div>
		</div>
		<div class="field">
			<span class="label">Glyphs per slide</span>
			<div class="seg" role="group" aria-label="Glyphs per slide">
				{#each [1, 2, 3, 4, 5, 6, 8] as n}
					<button class="num" class:on={session.count === n} aria-pressed={session.count === n} onclick={() => { session.count = n; editor = null; focusGi = null; }}>{n}</button>
				{/each}
			</div>
		</div>
		{#if !HOSTED}
		<div class="field">
			<span class="label">Font</span>
			<div class="seg wide" role="group" aria-label="Font">
				{#each Object.entries(FONTS) as [key, f]}
					<button class:on={session.fontKey === key} aria-pressed={session.fontKey === key} onclick={() => { session.fontKey = key; editor = null; focusGi = null; }}>{f.label}</button>
				{/each}
			</div>
			<p class="muted num">{fontFile}</p>
		</div>
		{/if}
	</div>
</Sheet>

<Sheet open={panel === 'help'} onclose={() => (panel = null)} title="Shortcuts">
	<dl class="keys">
		{#each [['→  Space', 'Next slide'], ['←', 'Previous slide'], ['Click', 'Pin a spot'], ['Enter', 'Confirm note'], ['Esc', 'Cancel'], ['Backspace', 'Delete selected pin'], ['1–9', 'Flag whole glyph'], ['O', 'Outlines'], ['Z', 'Zoom glyph'], ['E', 'Copy Markdown'], ['F', 'Flag list'], ['R', 'Reshuffle'], ['?', 'This list']] as [k, d]}
			<dt><kbd>{k}</kbd></dt>
			<dd>{d}</dd>
		{/each}
	</dl>
</Sheet>

<style>
	.app {
		display: grid;
		grid-template-rows: auto minmax(0, 1fr) auto;
		height: 100dvh;
	}
	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 10px 16px 6px 20px;
		padding-top: max(10px, env(safe-area-inset-top));
	}
	.brand {
		display: flex;
		align-items: baseline;
		gap: 12px;
	}
	.title {
		font-weight: 600;
		letter-spacing: -0.01em;
	}
	.seed {
		color: var(--ink-2);
		padding: 2px 6px;
		margin-inline-start: -6px;
	}
	.tools {
		display: flex;
		align-items: center;
		gap: 2px;
	}
	.text {
		height: 36px;
		padding: 0 12px;
		color: var(--ink-2);
	}
	.text.on {
		color: var(--ink);
		background: var(--hover);
	}
	.count {
		min-width: 18px;
		color: var(--ink);
		font-weight: 600;
	}
	.icon {
		width: 36px;
		height: 36px;
		color: var(--ink-2);
	}
	.stage {
		min-height: 0;
		overflow: hidden;
		overscroll-behavior: contain;
		padding: 8px 20px 12px;
		display: grid;
		place-items: center;
		touch-action: pan-y;
	}
	.stage.focus {
		overflow: hidden;
	}
	.grid {
		display: grid;
		grid-template-columns: repeat(var(--cols), var(--w));
		gap: 20px;
		justify-content: center;
		align-content: center;
		margin: auto;
	}
	.item {
		animation: enter 260ms var(--ease) both;
		animation-delay: calc(var(--i) * 30ms);
	}
	@keyframes enter {
		from {
			opacity: 0;
			transform: translateY(6px);
		}
	}
	.status {
		color: var(--ink-2);
		margin: 0;
	}
	footer {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 8px;
		padding: 4px 16px max(8px, env(safe-area-inset-bottom));
	}
	.nav {
		width: 44px;
		height: 44px;
		border-radius: 12px;
	}
	.slide {
		min-width: 9ch;
		text-align: center;
		color: var(--ink-2);
	}
	.num {
		font-variant-numeric: tabular-nums;
	}
	.toast {
		position: fixed;
		inset-inline: 0;
		bottom: calc(64px + env(safe-area-inset-bottom));
		margin-inline: auto;
		width: max-content;
		max-width: calc(100vw - 32px);
		display: flex;
		align-items: center;
		gap: 12px;
		padding: 10px 14px;
		background: var(--ink);
		color: var(--bg);
		border-radius: 12px;
		z-index: 50;
		animation: enter 200ms var(--ease) both;
	}
	.toast button {
		color: var(--bg);
		text-decoration: underline;
		text-underline-offset: 3px;
		padding: 4px 6px;
		margin: -4px -6px;
		font-weight: 500;
	}

	/* sheets */
	.muted {
		color: var(--ink-2);
		margin: 8px 0;
	}
	.flaglist {
		list-style: none;
		margin: 0 -8px;
		padding: 0;
	}
	.flaglist li {
		display: flex;
		align-items: center;
		gap: 2px;
	}
	.item-btn {
		flex: 1;
		min-width: 0;
		justify-content: flex-start;
		text-align: start;
		gap: 12px;
		padding: 10px 8px;
		min-height: 52px;
	}
	.badge {
		flex: none;
		background: var(--accent);
		color: white;
		font-size: 12px;
		font-weight: 600;
		min-width: 22px;
		height: 22px;
		border-radius: 11px;
		display: grid;
		place-items: center;
		padding: 0 6px;
	}
	.ch {
		font-size: 22px;
		font-weight: 600;
		flex: none;
		min-width: 1.2em;
	}
	.detail {
		display: grid;
		min-width: 0;
		flex: 1;
	}
	.detail .num {
		color: var(--ink-2);
		font-size: 13px;
	}
	.note {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
	.slide-ref {
		color: var(--ink-3);
		flex: none;
	}
	.actions {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 8px;
		margin-top: 20px;
	}
	.primary,
	.secondary {
		height: 40px;
		padding: 0 14px;
		border-radius: 10px;
		font-weight: 500;
	}
	.primary {
		grid-column: 1 / -1;
		background: var(--ink);
		color: var(--bg);
	}
	@media (hover: hover) {
		.primary:hover:not(:disabled) {
			background: oklch(0.32 0 0);
		}
	}
	.secondary {
		box-shadow: 0 0 0 1px var(--line);
		background: var(--surface);
	}
	.quiet {
		grid-column: 1 / -1;
		box-shadow: none;
		background: none;
		color: var(--ink-2);
	}
	.settings {
		display: grid;
		gap: 24px;
		padding-top: 8px;
	}
	.field {
		display: grid;
		gap: 8px;
	}
	.field > label,
	.label {
		font-weight: 500;
	}
	.field .muted {
		margin: 0;
		font-size: 13px;
	}
	.inline {
		display: flex;
		gap: 8px;
	}
	.inline input {
		flex: 1;
		min-width: 0;
		height: 40px;
		padding: 0 12px;
		border-radius: 10px;
		border: 0;
		box-shadow: 0 0 0 1px var(--line);
		background: var(--surface);
		font-size: 16px;
		color: var(--ink);
	}
	.seg {
		display: flex;
		background: var(--hover);
		border-radius: 10px;
		padding: 2px;
		gap: 2px;
	}
	.seg button {
		flex: 1;
		height: 36px;
		border-radius: 8px;
		color: var(--ink-2);
	}
	.seg button.on {
		background: var(--surface);
		color: var(--ink);
		box-shadow: 0 0 0 1px var(--line);
	}
	.keys {
		display: grid;
		grid-template-columns: auto 1fr;
		gap: 10px 20px;
		margin: 8px 0 0;
		align-items: center;
	}
	.keys dt,
	.keys dd {
		margin: 0;
	}
	kbd {
		font: 500 13px var(--font);
		background: var(--surface);
		box-shadow: 0 0 0 1px var(--line);
		border-radius: 6px;
		padding: 3px 8px;
		white-space: nowrap;
	}

	@media (max-width: 700px) {
		.title,
		.seed,
		.lbl {
			display: none;
		}
		header {
			justify-content: flex-end;
		}
		.text {
			padding: 0 10px;
			height: 44px;
		}
		.icon {
			width: 44px;
			height: 44px;
		}
		.stage {
			padding-inline: 12px;
			overflow: auto;
		}
		.stage.focus {
			overflow: hidden;
		}
		.grid {
			gap: 20px 10px;
		}
		.nav {
			width: 56px;
			height: 48px;
		}
		.toast {
			bottom: calc(76px + env(safe-area-inset-bottom));
		}
	}
	@media (pointer: coarse) {
		.hide-touch {
			display: none;
		}
	}
</style>
