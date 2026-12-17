import assert from "node:assert/strict";
import test from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

test("assistant renders financial markdown without raw HTML or remote images", async () => {
  const vite = await createServer({
    configFile: false,
    server: { middlewareMode: true, hmr: false, watch: null },
    esbuild: { jsx: "automatic" },
    optimizeDeps: { noDiscovery: true },
  });
  try {
    const { default: Answer } = await vite.ssrLoadModule(
      "/src/MarkdownAnswer.tsx",
    );
    const answer = [
      "## Итоги",
      "",
      "**Прибыль**",
      "",
      "| Товар | ₽ |",
      "|---|---:|",
      "| А | 850 |",
      "",
      "- Расходы",
      "",
      "```sql",
      "SELECT 1",
      "```",
      "",
      "[ссылка](https://example.org)",
      "[bad](javascript:alert(1))",
      "![alt](https://example.org/pixel)",
      "",
      "<script>alert(1)</script>",
    ].join("\n");
    const html = renderToStaticMarkup(createElement(Answer, { answer }));
    for (const tag of ["h2", "strong", "table", "td", "li", "pre", "code"])
      assert.ok(html.includes("<" + tag), tag);
    assert.match(html, /href="https:\/\/example.org"/);
    assert.doesNotMatch(html, /<script|<img|javascript:/i);
  } finally {
    await vite.close();
  }
});
