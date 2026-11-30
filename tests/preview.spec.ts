/**
 * This browser suite exercises the QuickBite preview from a fresh browser
 * context, matching the way a signed-out reviewer opens the standalone route.
 * The request observer records data traffic and permits only the page document
 * and its local framework assets. The navigation helper checks that the direct
 * visit succeeds and stays at the preview URL. Each scenario asserts what a
 * reviewer can actually see or operate rather than relying on implementation
 * details. The responsive scenarios measure the viewport, content bounds, and
 * text lines after expansion at both required widths. The suite runs against the
 * production build so development traffic cannot be mistaken for API calls.
 */
import { expect, test, type Page } from '@playwright/test';

function observeUnexpectedRequests(page: Page, baseURL: string) {
  const unexpectedRequests: string[] = [];
  const origin = new URL(baseURL).origin;

  page.on('request', (request) => {
    const url = new URL(request.url());
    const localDocument = request.resourceType() === 'document' && url.pathname === '/preview';
    const localBuildAsset = ['script', 'stylesheet', 'image', 'font'].includes(request.resourceType())
      && url.pathname.startsWith('/_next/static/');

    if (url.origin !== origin || !(localDocument || localBuildAsset)) {
      unexpectedRequests.push(request.url());
    }
  });

  return unexpectedRequests;
}

async function openPreview(page: Page) {
  const response = await page.goto('/preview');
  expect(response?.status()).toBe(200);
  expect(response?.request().redirectedFrom()).toBeNull();
  await expect(page).toHaveURL(/\/preview$/);
}

test('signed-out reviewer sees the welcome page without application requests', async ({ page, baseURL }) => {
  const unexpectedRequests = observeUnexpectedRequests(page, baseURL!);

  await openPreview(page);

  await expect(page.getByRole('heading', { level: 1, name: 'Welcome to QuickBite', exact: true })).toBeVisible();
  await expect(page.getByText('Frontend preview', { exact: true })).toBeVisible();
  expect(unexpectedRequests).toEqual([]);
});

test('shows one static Veg Wrap card without ordering controls or catalogue requests', async ({ page, baseURL }) => {
  const unexpectedRequests = observeUnexpectedRequests(page, baseURL!);

  await openPreview(page);

  const card = page.getByRole('article');
  await expect(card).toHaveCount(1);
  await expect(card.getByRole('heading', { name: 'Veg Wrap', exact: true })).toBeVisible();
  await expect(card.getByText('₹149', { exact: true })).toBeVisible();
  await expect(card.getByText('Sample item', { exact: true })).toBeVisible();
  const detailButtonCount = await card.getByRole('button', { name: 'Sample details', exact: true }).count();
  await expect(page.getByRole('button')).toHaveCount(detailButtonCount);
  await expect(page.getByRole('link')).toHaveCount(0);
  await expect(page.locator('form, input, select')).toHaveCount(0);
  expect(unexpectedRequests).toEqual([]);
});

test('Tab and Enter toggle sample details in place with visible focus and no application requests', async ({ page, baseURL }) => {
  const unexpectedRequests = observeUnexpectedRequests(page, baseURL!);

  await openPreview(page);

  const button = page.getByRole('button', { name: 'Sample details', exact: true });
  const description = page.getByText('A toasted wrap with grilled vegetables.', { exact: true });
  await expect(description).toBeHidden();
  await expect(button).toHaveAttribute('aria-expanded', 'false');

  await page.keyboard.press('Tab');
  await expect(button).toBeFocused();
  await expect(button).toHaveCSS('outline-style', 'solid');
  await expect(button).toHaveCSS('outline-width', '3px');

  await page.keyboard.press('Enter');
  await expect(description).toBeVisible();
  await expect(button).toHaveAttribute('aria-expanded', 'true');
  await expect(button).toBeFocused();
  expect(await button.getAttribute('aria-controls')).toBe(await description.getAttribute('id'));

  await page.keyboard.press('Enter');
  await expect(description).toBeHidden();
  await expect(button).toHaveAttribute('aria-expanded', 'false');
  await expect(button).toBeFocused();
  await expect(page).toHaveURL(/\/preview$/);
  expect(unexpectedRequests).toEqual([]);
});

for (const width of [320, 1280]) {
  test(`expanded preview fits a ${width}px viewport without clipped text`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 });
    await openPreview(page);

    const button = page.getByRole('button', { name: 'Sample details', exact: true });
    await button.click();
    await expect(button).toHaveAttribute('aria-expanded', 'true');

    const viewportMetrics = await page.evaluate(() => ({
      width: document.documentElement.clientWidth,
      scrollWidth: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth),
    }));
    expect(viewportMetrics.width).toBe(width);
    expect(viewportMetrics.scrollWidth).toBe(width);

    const card = page.getByRole('article', { name: 'Veg Wrap' });
    const previewElements = [
      page.getByRole('heading', { name: 'Welcome to QuickBite' }),
      page.getByText('Frontend preview', { exact: true }),
      card,
      card.getByRole('heading', { name: 'Veg Wrap' }),
      card.getByText('₹149', { exact: true }),
      card.getByText('Sample item', { exact: true }),
      button,
      card.getByText('A toasted wrap with grilled vegetables.', { exact: true }),
    ];

    for (const element of previewElements) {
      await expect(element).toBeInViewport({ ratio: 1 });
      const textFits = await element.evaluate((node) => {
        let left = 0;
        let right = document.documentElement.clientWidth;
        let top = 0;
        let bottom = document.documentElement.clientHeight;

        // Font metrics can extend past a line box without being clipped.
        for (let ancestor: Element | null = node; ancestor; ancestor = ancestor.parentElement) {
          const bounds = ancestor.getBoundingClientRect();
          const style = getComputedStyle(ancestor);
          if (style.overflowX !== 'visible') {
            left = Math.max(left, bounds.left + ancestor.clientLeft);
            right = Math.min(right, bounds.left + ancestor.clientLeft + ancestor.clientWidth);
          }
          if (style.overflowY !== 'visible') {
            top = Math.max(top, bounds.top + ancestor.clientTop);
            bottom = Math.min(bottom, bounds.top + ancestor.clientTop + ancestor.clientHeight);
          }
        }

        const range = document.createRange();
        range.selectNodeContents(node);
        const lines = Array.from(range.getClientRects());
        return lines.length > 0 && lines.every((rect) => (
          rect.left >= left && rect.right <= right && rect.top >= top && rect.bottom <= bottom
        ));
      });
      expect(textFits, `${element} is readable inside the viewport`).toBe(true);
    }
  });
}
