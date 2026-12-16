<script>
	import Icon from './Icon.svelte';
	let { open = $bindable(false), title, children } = $props();
	let dlg = $state();
	$effect(() => {
		if (!dlg) return;
		if (open && !dlg.open) dlg.showModal();
		if (!open && dlg.open) dlg.close();
	});
	function backdrop(e) {
		if (e.target === dlg) open = false;
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog bind:this={dlg} onclose={() => (open = false)} onclick={backdrop} aria-label={title}>
	{#if open}
		<header>
			<h2>{title}</h2>
			<button class="icon" onclick={() => (open = false)} aria-label="Close"><Icon name="close" /></button>
		</header>
		<div class="body">{@render children()}</div>
	{/if}
</dialog>

<style>
	dialog {
		margin: 0;
		margin-inline-start: auto;
		height: 100dvh;
		max-height: none;
		width: min(440px, 100vw);
		border: 0;
		padding: 0;
		background: var(--bg);
		color: var(--ink);
		box-shadow: 0 0 0 1px var(--line);
		overscroll-behavior: contain;
		flex-direction: column;
		font: inherit;
	}
	dialog[open] {
		display: flex;
		animation: slide 220ms cubic-bezier(0.23, 1, 0.32, 1) both;
	}
	dialog::backdrop {
		background: oklch(0.2 0 0 / 0.18);
		animation: fade 200ms ease-out both;
	}
	@keyframes slide {
		from {
			transform: translateX(24px);
			opacity: 0;
		}
	}
	@keyframes fade {
		from {
			opacity: 0;
		}
	}
	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 12px 12px 12px 20px;
	}
	h2 {
		margin: 0;
		font-size: 17px;
		font-weight: 600;
		letter-spacing: -0.01em;
	}
	.body {
		flex: 1;
		overflow: auto;
		overscroll-behavior: contain;
		padding: 4px 20px calc(20px + env(safe-area-inset-bottom));
	}
	.icon {
		width: 40px;
		height: 40px;
	}
	@media (max-width: 700px) {
		dialog {
			margin: auto 0 0;
			width: 100vw;
			height: auto;
			max-height: 88dvh;
			border-radius: 16px 16px 0 0;
		}
		dialog[open] {
			animation-name: rise;
		}
		@keyframes rise {
			from {
				transform: translateY(24px);
				opacity: 0;
			}
		}
	}
	@media (prefers-reduced-motion: reduce) {
		dialog[open],
		dialog::backdrop {
			animation: none;
		}
	}
</style>
