<script>
	import '@evidence-dev/tailwind/fonts.css';
	import '../app.css';
	import { EvidenceDefaultLayout } from '@evidence-dev/core-components';
	export let data;
</script>

<svelte:head>
	<link rel="preconnect" href="https://fonts.googleapis.com" />
	<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin="anonymous" />
	<link
		rel="stylesheet"
		href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap"
	/>
</svelte:head>

<EvidenceDefaultLayout
	{data}
	title="Setor Elétrico em Dados"
	homePageName="Início"
	githubRepo="https://github.com/PCarvalho04/ons-energy-lakehouse"
>
	<slot slot="content" />
</EvidenceDefaultLayout>

<style>
	:global(body),
	:global(.markdown),
	:global(h1),
	:global(h2),
	:global(h3) {
		font-family: 'IBM Plex Sans', system-ui, sans-serif;
	}
	:global(code),
	:global(pre) {
		font-family: 'IBM Plex Mono', ui-monospace, monospace;
	}
	:global(table) {
		font-variant-numeric: tabular-nums;
	}
</style>
