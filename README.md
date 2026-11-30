<!--
This guide explains how to open and verify the standalone QuickBite frontend
preview. It lists the local setup commands, the direct route to review, and the
browser acceptance tests that can be run without a backend. It does not define
application functions; instead, the structure section points to the files that
render the welcome page and manage the sample description toggle. Reviewers can
use the development server for a quick visual check or use the automated suite
to exercise the production build. The preview intentionally does not implement
ordering or catalogue integration, and the instructions do not require sign-in,
API credentials, or remote test fixtures.
-->
# QuickBite frontend preview

This demo serves a standalone preview with one static menu item. It does not require sign-in or connect to application APIs.

## Run locally

Use Node.js 22 or later and npm. From the repository root:

```bash
npm ci
npm run dev
```

Open <http://localhost:3000/preview>. Tab to **Sample details** and press Enter to show or hide the description.

## Verify the acceptance scenarios

```bash
npx playwright install chromium
npm test
```

If your Linux environment lacks browser libraries, use `npx playwright install --with-deps chromium` instead. The tests build and serve the production route, check direct signed-out access and request traffic, exercise the disclosure by keyboard, and check the expanded layout at 320 and 1280 CSS pixels.

## Structure

- `app/preview/page.tsx` — welcome page and static menu card.
- `app/preview/sample-details.tsx` — client-side disclosure with keyboard and screen-reader support.
- `tests/preview.spec.ts` — browser acceptance scenarios.

## License

TBD
