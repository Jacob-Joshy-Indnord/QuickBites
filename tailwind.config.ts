/**
 * This configuration tells Tailwind where to find utility class references for
 * the preview. The content glob covers the Next.js App Router tree, including
 * the shared layout, the preview route, and route-local React components. Test
 * sources and generated output are intentionally excluded so they cannot affect
 * the CSS shipped to the browser. The preview uses standard Tailwind utilities
 * and local color values without external plugins or runtime styling dependencies.
 * No application functions are declared here. The typed default export is read
 * by the build tooling when it expands the directives in the global stylesheet
 * into a local CSS asset.
 */
import type { Config } from 'tailwindcss';

export default {
  content: ['./app/**/*.{ts,tsx}'],
} satisfies Config;
