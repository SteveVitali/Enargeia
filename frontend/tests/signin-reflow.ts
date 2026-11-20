import { expect, type Page } from "@playwright/test";

export async function checkSignInLayout(
  page: Page,
  state: "form" | "retry" | "success",
  requestLabel?: string,
) {
  await page.waitForFunction(() =>
    Boolean(
      document.querySelector<HTMLLinkElement>('link[rel="stylesheet"]')?.sheet
        ?.cssRules.length,
    ),
  );
  for (const [width, scale] of [
    [320, 1],
    [800, 2],
  ] as const) {
    await page.setViewportSize({ width, height: 900 });
    await page.evaluate((factor) => {
      if (factor === 1)
        document.documentElement.style.removeProperty("font-size");
      else document.documentElement.style.fontSize = "200%";
    }, scale);
    const layout = await page.evaluate(() => ({
      font: getComputedStyle(document.body).fontSize,
      viewport: innerWidth,
      documentWidth: document.documentElement.scrollWidth,
    }));
    expect(layout.font).toBe(16 * scale + "px");
    expect(layout.viewport).toBe(width);
    expect
      .soft(layout.documentWidth, state + " document width at " + width)
      .toBe(width);
    if (requestLabel) {
      const alert = page.getByRole("alert");
      const identifier = alert.getByText(requestLabel, { exact: true });
      await expect(identifier).toBeVisible();
      await expect(identifier).toHaveCSS("font-size", layout.font);
      const contained = await identifier.evaluate((span) => {
        const box = span.closest('[role="alert"]')!.getBoundingClientRect();
        const text = document.createRange();
        text.selectNodeContents(span);
        const lines = [...text.getClientRects()];
        return (
          lines.length > 0 &&
          lines.every(
            (line) =>
              line.width > 0 &&
              line.left >= box.left &&
              line.right <= box.right &&
              line.top >= box.top &&
              line.bottom <= box.bottom,
          )
        );
      });
      expect
        .soft(contained, "complete request ID inside the alert at " + width)
        .toBe(true);
    }
  }
}
