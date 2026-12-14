const $ = (id) => document.getElementById(id);
const paths = {
  book: "M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15",
  github:
    "M9 22v-4c-4 1-4-2-6-2m12 6v-4q0-1-1-2c5-1 7-3 7-7 0-1-.4-2-1.4-3 .4-1 .4-2-.1-3-1 0-2 .4-3.4 1a14 14 0 0 0-8.2 0C6.5 3.4 5.5 3 4.5 3 4 4 4 5 4.4 6 3.4 7 3 8 3 9q0 6 7 7-1 1-1 2",
  external: "M6 18 18 6M7 6h11v11",
  settings:
    "M3 6h4m4 0h10M3 18h10m4 0h4M3 12h11m4 0h3M7 4v4h4V4ZM14 10v4h4v-4ZM13 16v4h4v-4Z",
  reset: "M3 4v6h6M3 10a9 9 0 1 1 2 8",
  globe:
    "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M2 12h20M12 2q-9 10 0 20 9-10 0-20",
  search: "M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5",
  filter: "M3 4h18v2l-7 8v5l-4 2v-7L3 6z",
  down: "M6 9l6 6 6-6",
  play: "M6 4v16l14-8Z",
  stop: "M5 5h14v14H5z",
  files: "M8 3h8l5 5v10H8ZM16 3v6h5M4 7v15h13M11 12h6m-6 3h4",
  database:
    "M3 6a9 3.5 0 1 1 18 0 9 3.5 0 1 1-18 0v12a9 3.5 0 0 0 18 0V6M3 12a9 3.5 0 0 0 18 0",
  check: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7.5 12l3 3 6-6",
  table: "M3 4h18v16H3ZM3 9h18M3 15h18M10 9v11",
  download: "M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
  flask: "M9 3h6m-5 0v7L4 20q0 1 2 1h12q2 0 2-1l-6-10V3M8 14h8",
  shield: "M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM9 12l2 2 4-5",
};
for (const el of document.querySelectorAll("i[data-icon]")) {
  el.innerHTML =
    '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' +
    paths[el.dataset.icon] +
    '"/></svg>';
}
let activeConfig;
let key,
  rows = [],
  index = 0,
  running = false;
const size = 8;
const terms = (id) =>
  $(id)
    .value.split(",")
    .map((s) => s.trim())
    .filter(Boolean);
function options() {
  if ($("preset").value === "github")
    return {github_builds: true, url: "https://github.com/"};
  if ($("preset").value === "cache")
    return {
      all_builds: true,
      cache_only: true,
      keywords: terms("localWords"),
      url: "https://dorahacks.io/build",
    };
  if ($("preset").value === "dora")
    return {
      all_builds: true,
      url: "https://dorahacks.io/build",
      browser: $("browser").value,
      delay: 2,
    };
  const cfg = {
    match: $("config").elements.match.value,
    keywords: terms("keywords"),
    exclude: terms("exclude"),
    pages: +$("pages").value,
    delay: +$("delay").value,
  };
  for (const id of [
    "goal",
    "browser",
    "mode",
    "item",
    "url",
    "text",
    "title",
    "link",
    "scope",
    "url_contains",
    "pagination",
    "next_selector",
  ])
    cfg[id] = $(id).value.trim();
  return cfg;
}
$("preset").onchange = () => {
  if ($("preset").value === "dora") $("browser").value = "chromium";
  toggle();
};
function toggle() {
  const offline = $("preset").value === "cache";
  const github = $("preset").value === "github";
  $("githubHint").hidden = !github;
  const dora = offline || github || $("preset").value === "dora";
  $("cacheHint").hidden = !offline;
  $("browser").hidden = $("browserLabel").hidden = offline || github;
  $("standard").hidden = $("filters").hidden = dora;
  $("doraHint").hidden = !dora || offline || github;
  for (const control of $("standard").querySelectorAll("input,select,textarea"))
    control.disabled = dora;
  $("manualHint").hidden = offline || github || $("browser").value === "hidden";
  $("selectors").hidden = $("mode").value !== "custom";
  $("item").required = !$("selectors").hidden;
  $("nextBox").hidden = $("pagination").value === "scroll";
}
function fill(cfg) {
  $("config").reset();
  for (const [k, v] of Object.entries(cfg)) {
    if (k === "all_builds") $("preset").value = v ? "dora" : "standard";
    else if (k === "match") $("config").elements.match.value = v;
    else if ($(k)) $(k).value = Array.isArray(v) ? v.join(", ") : v;
  }
  if (cfg.github_builds) $("preset").value = "github";
  if (cfg.cache_only) {
    $("preset").value = "cache";
    $("localWords").value = (cfg.keywords || []).join(", ");
  }
  toggle();
}
function sample() {
  $("guide").close();
  fill({
    url: "https://quotes.toscrape.com/js/",
    keywords: ["life"],
    pages: 2,
    delay: 1,
    mode: "custom",
    item: ".quote",
    title: ".author",
    text: ".text",
  });
  $("url").focus();
}
$("browser").onchange = $("mode").onchange = $("pagination").onchange = toggle;
$("config").onreset = () => {
  setTimeout(toggle);
  $("filters").open = false;
  $("formError").hidden = true;
};
$("minus").onclick = () => $("pages").stepDown();
$("plus").onclick = () => $("pages").stepUp();
$("help").onclick = () => $("guide").showModal();
$("close").onclick = () => $("guide").close();
$("dismiss").onclick = () => $("detail").close();
$("demo").onclick = $("sample").onclick = sample;
function element(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}
function anchor(url, caption) {
  if (!/^https?:\/\//i.test(url)) return element("span", "—");
  const el = element("a", caption || url);
  el.href = url;
  el.target = "_blank";
  el.rel = "noopener noreferrer";
  el.title = url;
  return el;
}
function detail(row) {
  const article = $("content");
  article.replaceChildren(
    element("h3", row.title || "Không có tiêu đề"),
    element("p", row.text || "—"),
  );
  if (row.github_status) {
    article.append(
      element("h3", "Phân loại"),
      element(
        "p",
        [
          row.agent_payment === "1" ? "Agent Payment" : "",
          row.agent_identity === "1" ? "Agent Identity" : "",
        ]
          .filter(Boolean)
          .join(" · "),
      ),
      element("h3", "GitHub"),
    );
    if (row.github)
      for (const url of row.github.split(" | ")) article.append(anchor(url));
    else
      article.append(
        element(
          "p",
          row.github_status === "not_listed"
            ? "Không thấy repo trên trang"
            : "Chưa đọc được chi tiết",
        ),
      );
  }
  if (row.url) article.append(element("h3", "Liên kết"), anchor(row.url));
  article.append(element("h3", "Trang nguồn"), anchor(row.source));
  $("detail").showModal();
}
function render() {
  const body = document.querySelector("tbody");
  body.replaceChildren();
  const start = index * size;
  rows.slice(start, start + size).forEach((row, i) => {
    const tr = document.createElement("tr");
    const btn = element("button", "");
    btn.append(element("span", row.title || "Xem chi tiết"));
    for (const cell of [
      element("span", start + i + 1),
      btn,
      element("span", row.text || "—"),
      anchor(row.url, row.url.split("/")[2]),
    ]) {
      const td = document.createElement("td");
      td.append(cell);
      tr.append(td);
    }
    tr.onclick = (e) => {
      if (!e.target.closest("a")) detail(row);
    };
    body.append(tr);
  });
  $("range").textContent =
    start +
    1 +
    "–" +
    Math.min(start + size, rows.length) +
    " / " +
    rows.length +
    " kết quả";
  $("prev").disabled = !index;
  $("next").disabled = start + size >= rows.length;
  $("data").hidden = !rows.length;
  $("empty").hidden = !!rows.length;
  $("matched").textContent = rows.length;
  $("json").disabled = $("csv").disabled = !rows.length || (running && !activeConfig?.all_builds && !activeConfig?.github_builds);
}
$("prev").onclick = () => {
  index--;
  render();
};
$("next").onclick = () => {
  index++;
  render();
};
for (const fmt of ["csv", "json"])
  $(fmt).onclick = () => {
    location.href = "/api/jobs/" + key + "/export/" + fmt;
  };
function displayReport(report) {
  const box = $("report");
  box.hidden = !report?.trials?.length;
  if (box.hidden) return;
  box.replaceChildren(
    element("h3", "Bộ lọc AI đề xuất"),
    element(
      "p",
      report.tested +
        " cấu hình trên " +
        report.size +
        " mục · AI đánh giá " +
        report.relevant +
        " mục liên quan.",
    ),
  );
  const scopes = {
    title: "Tiêu đề",
    text: "Nội dung",
    all: "Mọi trường",
    url: "URL",
  };
  for (const [i, t] of report.trials.entries()) {
    const entry = element("div", "");
    const copy = element("button", "Dùng lại");
    copy.type = "button";
    copy.disabled = running;
    copy.onclick = () => {
      const cfg = activeConfig;
      fill({
        ...cfg,
        goal: "",
        keywords: t.keywords,
        match: t.match,
        scope: t.scope,
      });
      $("filters").open = true;
      $("keywords").focus();
    };
    const description = element("div", "");
    description.append(
      element(
        "strong",
        (i === 0 ? "Đang áp dụng · " : "") + t.keywords.join(", "),
      ),
      element(
        "p",
        scopes[t.scope] +
          " · " +
          (t.match === "all" ? "Tất cả" : "Bất kỳ") +
          " · " +
          t.count +
          " mục · F1 " +
          t.score +
          "/100",
      ),
    );
    entry.append(description, copy);
    box.append(entry);
  }
  box.append(
    element(
      "p",
      "F1 đo mức khớp với đánh giá AI trên mẫu này. Hãy kiểm tra vài dòng trước khi dùng lại bộ lọc.",
    ),
  );
}
function update({ status, pages, scanned, note, report }) {
  running = ["running", "verification", "analyzing"].includes(status);
  displayReport(report);
  $("controls").disabled =
    $("resetForm").disabled =
    $("demo").disabled =
    $("run").hidden =
      running;
  $("stop").hidden = !running;
  $("scannedPages").textContent = pages;
  $("scanned").textContent = scanned;
  $("status").className = "status " + status;
  $("status").textContent = {
    verification: "Chờ xác minh",
    analyzing: "Phân tích AI",
    running: "Đang quét",
    done: "Hoàn tất",
    error: "Có lỗi",
    stopped: "Đã dừng",
  }[status];
  $("sample").hidden = running;
  $("headline").textContent = {
    verification: "Cần bạn xác minh trong trình duyệt",
    analyzing: "AI đang thử các bộ lọc",
    running: "Đang thu thập dữ liệu…",
    done: "Không có kết quả khớp",
    error: "Không thể thu thập",
    stopped: "Đã dừng thu thập",
  }[status];
  $("message").textContent =
    note ||
    (running
      ? "Đang tải trang và áp dụng bộ lọc."
      : "Hãy thử điều chỉnh từ khóa hoặc bộ lọc.");
  $("note").hidden = !note || !rows.length;
  $("note").textContent = note || "";
  render();
}
async function api(path, method = "GET", data) {
  const res = await fetch("/api/jobs" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Studio": "1" },
    body: JSON.stringify(data),
  });
  const msg = await res.json();
  if (!res.ok)
    throw Error(
      typeof msg.detail === "string"
        ? msg.detail
        : "Kiểm tra URL, số trang, selector và từ khóa đã nhập.",
    );
  return msg;
}
function error(msg) {
  $("formError").textContent = msg;
  $("formError").hidden = false;
}
async function poll() {
  try {
    const data = await api("/" + key + "?offset=" + rows.length);
    rows.push(...data.rows);
    update(data);
    if (running) setTimeout(poll, 850);
  } catch (e) {
    update({
      status: "error",
      pages: $("scannedPages").textContent,
      scanned: $("scanned").textContent,
      note: e.message,
    });
  }
}
$("config").onsubmit = async (e) => {
  e.preventDefault();
  if (running) return;
  $("formError").hidden = true;
  $("run").disabled = true;
  try {
    const cfg = options();
    const job = await api("", "POST", cfg);
    activeConfig = cfg;
    key = job.id;
    rows = [];
    index = 0;
    update({ status: "running", pages: 0, scanned: 0 });
    try {
      sessionStorage.setItem("last", JSON.stringify({ key, cfg }));
    } catch {}
    poll();
    if (innerWidth <= 870)
      document.querySelector(".output").scrollIntoView({ behavior: "smooth" });
  } catch (e) {
    error(e.message);
  } finally {
    $("run").disabled = false;
  }
};
$("stop").onclick = async () => {
  try {
    await api("/" + key, "DELETE");
  } catch (e) {
    error(e.message);
  }
};
try {
  const last = JSON.parse(sessionStorage.getItem("last"));
  if (last) {
    activeConfig = last.cfg;
    key = last.key;
    fill(last.cfg);
    update({ status: "running", pages: 0, scanned: 0 });
    poll();
  }
} catch {}
