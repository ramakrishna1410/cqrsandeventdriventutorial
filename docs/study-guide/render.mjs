// Renders the guide HTML to PDF with headless Chromium (Playwright).
// usage: node render.mjs <in.html> <out.pdf>
import { createRequire } from "module";
import { pathToFileURL } from "url";

const require = createRequire(import.meta.url);
let playwright;
try {
  playwright = require("playwright");
} catch {
  playwright = require("/opt/node22/lib/node_modules/playwright");
}

const [, , input, output, footer = "CQRS · MediatR · Redis · RabbitMQ in .NET — Study Guide"] = process.argv;
const browser = await playwright.chromium.launch();
const page = await browser.newPage();
await page.goto(pathToFileURL(input).href, { waitUntil: "load" });
await page.pdf({
  path: output,
  format: "A4",
  printBackground: true,
  outline: true,
  tagged: true,
  displayHeaderFooter: true,
  headerTemplate: "<span></span>",
  footerTemplate: `<div style="width:100%;font-size:8px;color:#64748b;padding:0 14mm;display:flex;justify-content:space-between;font-family:DejaVu Sans,Arial">
      <span>${footer.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</span>
      <span>Page <span class="pageNumber"></span> of <span class="totalPages"></span></span></div>`,
  margin: { top: "16mm", bottom: "18mm", left: "16mm", right: "16mm" },
});
await browser.close();
