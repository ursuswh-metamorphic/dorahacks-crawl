// Only CSS selectors are supplied by the client. Never execute user-provided code.
(cfg) => {
  const clean = (value) => (value || "").replace(/\s+/g, " ").trim();
  const visible = (el) =>
    el.getClientRects().length && getComputedStyle(el).visibility !== "hidden";
  const link = (el) => {
    const href = el?.getAttribute("href");
    if (!href || href.startsWith("#")) return "";
    try {
      const u = new URL(href, document.baseURI);
      return /^https?:$/.test(u.protocol) && !u.username && !u.password
        ? u.href
        : "";
    } catch {
      return "";
    }
  };
  const root = document.querySelector('main,[role="main"]') || document.body;
  const links = "a[href]";
  const headings = 'h1,h2,h3,h4,h5,h6,[role="heading"]';
  const select = (base, css) =>
    Array.from(base.querySelectorAll(css)).filter(visible);
  let nodes;
  if (cfg.mode === "custom") {
    nodes = select(document, cfg.item);
  } else if (cfg.mode === "links") {
    nodes = select(document, links);
  } else {
    for (const css of [
      "article",
      '.card,.quote,.product,.post,.result,[role="listitem"]',
      "table tbody tr",
      "li:has(a[href])",
      links,
    ]) {
      nodes = select(root, css).filter(
        (n) => !n.closest("nav,footer,header,[role=navigation]"),
      );
      if (nodes.length >= 2) break;
    }
    if (nodes.length < 2 && root.innerText.trim()) nodes = [root];
  }
  const rows = [];
  for (const node of nodes.slice(0, 1000)) {
    const custom = cfg.mode === "custom";
    const get = (css) => (node.matches(css) ? node : node.querySelector(css));
    const anchor = get(custom && cfg.link ? cfg.link : links);
    const title = clean(
      custom && cfg.title
        ? get(cfg.title)?.innerText
        : get(headings)?.innerText ||
            anchor?.innerText ||
            anchor?.getAttribute("aria-label") ||
            node.innerText.split("\n")[0],
    );
    const body = clean(
      custom && cfg.text ? get(cfg.text)?.innerText : node.innerText,
    );
    const url = link(anchor);
    if (cfg.mode === "links" && !url) continue;
    if (!title && !body && !url) continue;
    rows.push({
      title: title.slice(0, 300),
      text: body.slice(0, 5000),
      url: url.slice(0, 2048),
      source: location.href.slice(0, 2048),
    });
  }
  return rows;
};
