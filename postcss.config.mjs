/**
 * This configuration allows Next.js to process the preview stylesheet with
 * Tailwind at build time. The plugin scans the route source and emits the
 * utility rules referenced by the preview components, along with Tailwind's
 * base styles. Next.js then serves the generated stylesheet as a local build
 * asset, so the browser does not need a CDN or a remote styling service.
 * No application functions are declared in this module. Its default export
 * is the PostCSS plugin map, which intentionally contains only the plugin
 * needed to compile the preview entry point. Component styles live with the
 * markup that uses them.
 */
export default { plugins: { tailwindcss: {} } };
