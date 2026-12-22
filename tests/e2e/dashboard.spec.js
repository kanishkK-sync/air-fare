import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

test.describe('VayuIndex Dashboard E2E', () => {
  test('loads cleanly, filters update chart/table, CSV downloads, and passes WCAG axe scan', async ({ page }) => {
    const consoleErrors = [];
    const serverErrors = [];

    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });
    page.on('pageerror', (err) => {
      consoleErrors.push(String(err));
    });
    page.on('response', (res) => {
      if (res.status() >= 500) {
        serverErrors.push(`${res.status()} ${res.url()}`);
      }
    });

    await page.goto('/');

    // 1. Verify header, badge, and KPI strip render
    await expect(page.getByRole('heading', { name: 'VayuIndex' })).toBeVisible();
    await expect(page.getByTestId('data-mode-badge')).toHaveText(/LIVE|CACHED SNAPSHOT/);
    const cpiText = await page.getByTestId('national-cpi-value').textContent();
    expect(Number(cpiText)).toBeGreaterThan(80);

    // 2. Verify India Corridor Map renders all 10 routes & interactive filtering works
    const mapContainer = page.getByTestId('india-corridor-map');
    await expect(mapContainer).toBeVisible();
    await expect(page.locator('[data-testid^="map-corridor-chip-"]')).toHaveCount(10);
    await expect(mapContainer.locator('path.leaflet-interactive')).toHaveCount(20); // 10 corridors + 10 airport circleMarkers

    // Click a corridor chip and verify Reset to National Basket appears & chart updates
    const mapFilterPromise = page.waitForResponse(
      (res) => res.url().includes('/api/index/timeseries') && res.url().includes('route=BOM-BLR') && res.status() === 200
    );
    await page.getByTestId('map-corridor-chip-BOM-BLR').click();
    await mapFilterPromise;
    await expect(page.getByRole('button', { name: /Reset to National Basket \(BOM-BLR\)/i })).toBeVisible();
    await page.getByRole('button', { name: /Reset to National Basket \(BOM-BLR\)/i }).click();

    // 3. Verify DGCA Back-Test pills render valid numbers & CPI Impact Simulator updates on preset click
    const pearsonVal = Number(await page.getByTestId('backtest-pearson-r').textContent());
    const rmseVal = Number(await page.getByTestId('backtest-rmse').textContent());
    const dirText = await page.getByTestId('backtest-dir-acc').textContent();
    expect(pearsonVal).toBeGreaterThan(0.5);
    expect(rmseVal).toBeGreaterThanOrEqual(0);
    expect(dirText).toMatch(/\d+\.\d+%/);

    const simPromise = page.waitForResponse(
      (res) => res.url().includes('/api/simulator/cpi-impact') && res.status() === 200
    );
    await page.getByRole('button', { name: 'Diwali Rush +25%' }).click();
    await simPromise;
    await expect(page.getByTestId('sim-headline-bps')).toHaveText('+11.25 bps');

    // 4. Verify route table renders 10 domestic routes
    const routeTable = page.getByRole('table');
    await expect(routeTable.getByText('DEL-BOM', { exact: true })).toBeVisible();
    await expect(routeTable.getByText('HYD-VGA', { exact: true })).toBeVisible();

    // 3. Test chart filters trigger API updates cleanly
    const tsPromise = page.waitForResponse(
      (res) => res.url().includes('/api/index/timeseries') && res.url().includes('route=DEL-BOM') && res.status() === 200
    );
    await page.getByLabel('Filter chart by route').selectOption('DEL-BOM');
    await tsPromise;

    const winPromise = page.waitForResponse(
      (res) => res.url().includes('/api/index/timeseries') && res.url().includes('T%2B7') && res.status() === 200
    );
    await page.getByRole('button', { name: 'T+7', exact: true }).click();
    await winPromise;

    // 4. Test route search & tier filter
    await page.getByLabel('Search routes by code or city').fill('Kochi');
    await expect(routeTable.getByText('BLR-COK', { exact: true })).toBeVisible();
    await expect(routeTable.getByText('DEL-BOM', { exact: true })).toHaveCount(0);
    await page.getByLabel('Search routes by code or city').fill('');

    // 5. Open & close Methodology drawer
    await page.getByRole('button', { name: 'Methodology' }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.getByText('MOSPI Airfare CPI Methodology')).toBeVisible();
    await page.getByRole('button', { name: 'Close methodology drawer' }).click();
    await expect(page.getByRole('dialog')).toHaveCount(0);

    // 6. Trigger Replay Scrape button and verify audit status updates
    const scrapePromise = page.waitForResponse(
      (res) => res.url().includes('/api/scrape/trigger') && res.status() === 200
    );
    await page.getByRole('button', { name: 'Run Replay Snapshot' }).click();
    await scrapePromise;
    await expect(page.getByText(/120 fares collected/i)).toBeVisible();

    // 7. Verify CSV export download produces a valid MOSPI CSV file
    const [download] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('link', { name: 'Export MOSPI CPI CSV' }).click(),
    ]);
    expect(download.suggestedFilename()).toBe('vayuindex-mospi-cpi-report.csv');
    const csvStream = await download.createReadStream();
    let csvContent = '';
    for await (const chunk of csvStream) {
      csvContent += chunk.toString('utf-8');
    }
    expect(csvContent).toContain('index_date,scope_type,scope_key,booking_window,cpi_index_base_100');
    expect(csvContent).toContain('NATIONAL');

    // 8. Open AI Analyst drawer, ask a grounded prompt, verify citations & PDF download
    await page.getByRole('button', { name: 'AI Analyst' }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await expect(page.getByText('MoSPI AI Policy Analyst')).toBeVisible();

    const copilotPromise = page.waitForResponse(
      (res) => res.url().includes('/api/copilot/ask') && res.status() === 200
    );
    await page.getByRole('button', { name: 'Why is BLR-COK surging?' }).click();
    await copilotPromise;

    await expect(page.getByTestId('copilot-response-card')).toBeVisible();
    await expect(page.getByTestId('copilot-answer-text')).toContainText('BLR-COK');
    await expect(page.getByTestId('copilot-citations')).toContainText('National CPI:');

    const [pdfDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('link', { name: 'Download 1-Page Briefing PDF' }).click(),
    ]);
    expect(pdfDownload.suggestedFilename()).toBe('vayuindex-mospi-briefing.pdf');
    const pdfChunks = [];
    const pdfStream = await pdfDownload.createReadStream();
    for await (const chunk of pdfStream) {
      pdfChunks.push(chunk);
    }
    const pdfBuf = Buffer.concat(pdfChunks);
    expect(pdfBuf.subarray(0, 5).toString('ascii')).toBe('%PDF-');
    expect(pdfBuf.length).toBeGreaterThan(1500);

    // Run axe accessibility check while AI Analyst drawer is open too
    const drawerAxe = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(drawerAxe.violations).toEqual([]);

    await page.getByRole('button', { name: 'Close AI analyst drawer' }).click();
    await expect(page.getByRole('dialog')).toHaveCount(0);

    // 9. Run axe accessibility check (WCAG 2 A & AA) on main dashboard
    const axeResults = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa'])
      .analyze();
    expect(axeResults.violations).toEqual([]);

    expect(consoleErrors).toEqual([]);
    expect(serverErrors).toEqual([]);
  });
});
