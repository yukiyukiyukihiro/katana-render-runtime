import type { Page } from "playwright";
export async function waitForAnchorSettled(page: Page, expectedHash: string): Promise<void> {
  await page.waitForFunction((hash) => {
    if (window.location.hash !== hash) return false;
    const target = document.getElementById(decodeURIComponent(hash.slice(1)));
    if (!target) return false;
    const scrolling = document.scrollingElement;
    const margin = Number.parseFloat(getComputedStyle(target).scrollMarginTop) || 0;
    const padding = scrolling
      ? Number.parseFloat(getComputedStyle(scrolling).scrollPaddingTop) || 0
      : 0;
    const maximum = Math.max(0, (scrolling?.scrollHeight ?? 0) - window.innerHeight);
    const destination = Math.round(
      Math.min(
        maximum,
        Math.max(0, target.getBoundingClientRect().top + window.scrollY - margin - padding),
      ),
    );
    return Math.abs(window.scrollY - destination) <= 1;
  }, expectedHash);
  await page.evaluate(async () => {
    const id = decodeURIComponent(window.location.hash.replace(/^#/, ""));
    const target = id ? document.getElementById(id) : null;
    const visible = (): boolean => {
      if (target === null) return true;
      const rect = target.getBoundingClientRect();
      return rect.bottom >= 0 && rect.top <= window.innerHeight;
    };
    let previous = window.scrollY;
    for (;;) {
      await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
      const current = window.scrollY;
      if (visible() && Math.abs(current - previous) <= 0.01) {
        await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
        if (visible() && Math.abs(window.scrollY - current) <= 0.01) return;
      }
      previous = current;
    }
  });
}
