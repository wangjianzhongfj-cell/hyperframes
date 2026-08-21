/* 电商价格采集对比 — 前端逻辑
 *
 * 职责:
 *   - 页面加载:GET /api/sample 获取初始化示例数据并渲染
 *   - 提交搜索:POST /api/search 现场调用 pipeline.run,渲染结果
 *   - 图表:纯 Canvas 绘制(无外部 CDN 依赖)
 */

const PLATFORM_COLORS = { jd: "#e1251b", taobao: "#ff7400", pdd: "#e02e24" };
const PLATFORM_LABELS = { jd: "京东", taobao: "淘宝", pdd: "拼多多" };
const TAG_LABELS = {
  best_value: "🏆 性价比最佳",
  good_value: "✓ 性价比优",
  low_price: "¥ 低价段",
  hot_pick: "🔥 热销",
};

const $ = (sel) => document.querySelector(sel);

const els = {
  form: $("#search-form"),
  keyword: $("#keyword"),
  limit: $("#limit"),
  demoOnly: $("#demo-only"),
  runBtn: $("#run-btn"),
  status: $("#status"),
  summary: $("#summary"),
  sources: $("#sources"),
  mTotal: $("#m-total"),
  mMin: $("#m-min"),
  mMax: $("#m-max"),
  mMedian: $("#m-median"),
  mElapsed: $("#m-elapsed"),
  comparisonBody: document.querySelector("#comparison-table tbody"),
  productsBody: document.querySelector("#products-table tbody"),
  recommend: $("#recommend-list"),
  chartPlatform: $("#chart-platform"),
  chartDistribution: $("#chart-distribution"),
};

// ---- 工具函数 ----------------------------------------------------------
function showStatus(msg, kind = "info", loading = false) {
  els.status.hidden = false;
  els.status.className = "status " + kind + (loading ? " loading" : "");
  els.status.textContent = msg;
}
function hideStatus() { els.status.hidden = true; }

function fmtMoney(v) {
  const n = Number(v) || 0;
  return "¥" + n.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}
function fmtInt(v) { return (Number(v) || 0).toLocaleString("zh-CN"); }
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

// ---- 渲染:概览 --------------------------------------------------------
function renderSummary(result) {
  const s = result.summary;
  const t = result.trends || {};
  els.summary.hidden = false;
  els.mTotal.textContent = s.total_products;
  els.mMin.textContent = fmtMoney(s.min_price);
  els.mMax.textContent = fmtMoney(s.max_price);
  els.mMedian.textContent = fmtMoney(t.overall_median);
  els.mElapsed.textContent = s.elapsed_seconds + "s";
}

// ---- 渲染:数据来源徽标 -----------------------------------------------
function renderSources(sources) {
  els.sources.hidden = false;
  els.sources.innerHTML = sources.map((s) => {
    const cls = "badge badge-" + s.platform + (s.demo ? " badge-demo" : " badge-real");
    const tag = s.demo ? "演示" : "真实抓取";
    return `<span class="${cls}">${PLATFORM_LABELS[s.platform] || s.platform} · ${tag}<small>${s.count}条</small></span>`;
  }).join(" ") +
    (sources.some(s => !s.demo) ? "" :
      ` <span class="badge" style="background:#888">全部演示数据(真实抓取失败自动降级)</span>`);
}

// ---- 渲染:平台横向对比表 ---------------------------------------------
function renderComparison(comparison) {
  const stats = comparison.stats || [];
  els.comparisonBody.innerHTML = stats.map((s) => `
    <tr>
      <td><span class="badge badge-${s.platform}">${PLATFORM_LABELS[s.platform] || s.platform}</span></td>
      <td>${s.count}</td>
      <td class="price">${fmtMoney(s.min_price)}</td>
      <td class="price">${fmtMoney(s.avg_price)}</td>
      <td class="price">${fmtMoney(s.median_price)}</td>
      <td class="price">${fmtMoney(s.max_price)}</td>
      <td>${fmtInt(s.total_sales)}</td>
      <td>${(s.avg_shop_score || 0).toFixed(2)}</td>
    </tr>`).join("");
}

// ---- 渲染:商品详情表 -------------------------------------------------
function renderProducts(products) {
  if (!products.length) {
    els.productsBody.innerHTML = `<tr><td colspan="9" style="text-align:center;color:#888;padding:30px">无商品数据</td></tr>`;
    return;
  }
  els.productsBody.innerHTML = products.map((p, i) => {
    const tagsHtml = (p.recommendations || []).map(
      (t) => `<span class="tag tag-${t}">${TAG_LABELS[t] || t}</span>`
    ).join("");
    const discount = p.original_price > p.price
      ? `<span class="discount">${fmtMoney(p.original_price)}</span>` : "";
    return `
      <tr class="platform-${p.platform}">
        <td class="rank">${i + 1}</td>
        <td><span class="badge badge-${p.platform}">${PLATFORM_LABELS[p.platform] || p.platform}</span></td>
        <td class="title"><a href="${escapeHtml(p.url)}" target="_blank" rel="noopener" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</a></td>
        <td class="price">${fmtMoney(p.price)}${discount}</td>
        <td>${escapeHtml(p.sales_text || p.sales)}</td>
        <td>${escapeHtml(p.shop_name)}</td>
        <td>${(p.shop_score || 0).toFixed(2)}</td>
        <td class="score">${(p.value_score || 0).toFixed(3)}</td>
        <td>${tagsHtml}</td>
      </tr>`;
  }).join("");
}

// ---- 渲染:推荐卡 ----------------------------------------------------
function renderRecommendations(products) {
  const top5 = products.slice(0, 5);
  if (!top5.length) {
    els.recommend.innerHTML = `<div style="color:#888">无推荐数据</div>`;
    return;
  }
  els.recommend.innerHTML = top5.map((p, i) => {
    const best = p.recommendations && p.recommendations.includes("best_value");
    const tagsHtml = (p.recommendations || []).map(
      (t) => `<span class="tag tag-${t}">${TAG_LABELS[t] || t}</span>`
    ).join("");
    return `
      <div class="recommend-card ${best ? "best_value" : ""}">
        <div class="rc-rank">#${i + 1} · ${PLATFORM_LABELS[p.platform] || p.platform}</div>
        <div class="rc-title">${escapeHtml(p.title)}</div>
        <div class="rc-price">${fmtMoney(p.price)}</div>
        <div class="rc-meta">销量 ${escapeHtml(p.sales_text || p.sales)} · 评分 ${(p.shop_score||0).toFixed(2)} · 性价比 ${(p.value_score||0).toFixed(3)}</div>
        <div class="rc-tags">${tagsHtml}</div>
      </div>`;
  }).join("");
}

// ---- 图表:平台价格对比柱状 ------------------------------------------
function drawPlatformChart(comparison) {
  const canvas = els.chartPlatform;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth || 700;
  const cssH = 280;
  canvas.width = cssW * dpr; canvas.height = cssH * dpr;
  canvas.style.height = cssH + "px";
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, cssW, cssH);

  const stats = comparison.stats || [];
  const padL = 56, padR = 16, padT = 14, padB = 44;
  const plotW = cssW - padL - padR;
  const plotH = cssH - padT - padB;

  if (!stats.length) {
    ctx.fillStyle = "#888";
    ctx.font = "13px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText("无数据", cssW / 2, cssH / 2);
    return;
  }

  const maxVal = Math.max(...stats.map(s => s.max_price)) || 1;

  // Y 轴
  ctx.strokeStyle = "#eee";
  ctx.fillStyle = "#888";
  ctx.font = "10px sans-serif";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const v = maxVal * (1 - i / 4);
    const y = padT + (plotH * i) / 4;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(cssW - padR, y); ctx.stroke();
    ctx.fillText("¥" + Math.round(v), padL - 6, y + 3);
  }

  // 柱
  const groupW = plotW / stats.length;
  const barW = groupW * 0.18;
  stats.forEach((s, i) => {
    const x0 = padL + i * groupW + (groupW - barW * 3 - 8) / 2;
    const color = PLATFORM_COLORS[s.platform] || "#888";
    const label = PLATFORM_LABELS[s.platform] || s.platform;
    [
      { key: "min", val: s.min_price, alpha: 0.5 },
      { key: "avg", val: s.avg_price, alpha: 0.8 },
      { key: "max", val: s.max_price, alpha: 1.0 },
    ].forEach((b, j) => {
      const h = (b.val / maxVal) * plotH;
      const x = x0 + j * (barW + 2);
      const y = padT + plotH - h;
      ctx.fillStyle = color; ctx.globalAlpha = b.alpha;
      ctx.fillRect(x, y, barW, h);
      ctx.globalAlpha = 1;
      // 数值
      ctx.fillStyle = "#555"; ctx.font = "9px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("¥" + Math.round(b.val), x + barW / 2, y - 3);
    });
    // 平台标签
    ctx.fillStyle = "#444"; ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    ctx.fillText(label, x0 + barW * 1.5, padT + plotH + 16);
  });

  // 图例
  const legX = cssW - 90;
  ["最低", "平均", "最高"].forEach((lbl, i) => {
    const y = padT + i * 14 + 4;
    ctx.fillStyle = "#666"; ctx.globalAlpha = 0.5 + i * 0.25;
    ctx.fillRect(legX, y - 7, 10, 8); ctx.globalAlpha = 1;
    ctx.fillStyle = "#666"; ctx.font = "10px sans-serif"; ctx.textAlign = "left";
    ctx.fillText(lbl, legX + 14, y);
  });
}

// ---- 图表:价格分布直方 ----------------------------------------------
function drawDistributionChart(trends) {
  const canvas = els.chartDistribution;
  const ctx = canvas.getContext("2d");
  const dpr = window.devicePixelRatio || 1;
  const cssW = canvas.clientWidth || 700;
  const cssH = 280;
  canvas.width = cssW * dpr; canvas.height = cssH * dpr;
  canvas.style.height = cssH + "px";
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, cssW, cssH);

  const bins = trends.bins || [];
  const padL = 56, padR = 16, padT = 14, padB = 60;
  const plotW = cssW - padL - padR;
  const plotH = cssH - padT - padB;

  if (!bins.length) {
    ctx.fillStyle = "#888"; ctx.font = "13px sans-serif"; ctx.textAlign = "center";
    ctx.fillText("无数据", cssW / 2, cssH / 2);
    return;
  }

  const platformsOrder = ["jd", "taobao", "pdd"];
  const maxCount = Math.max(...bins.map(b => Object.values(b.platforms).reduce((a, b) => a + b, 0))) || 1;
  const n = bins.length;
  const slotW = plotW / n;
  const barW = slotW * 0.78;

  // Y 轴
  ctx.strokeStyle = "#eee"; ctx.fillStyle = "#888"; ctx.font = "10px sans-serif"; ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const v = Math.round(maxCount * (1 - i / 4));
    const y = padT + (plotH * i) / 4;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(cssW - padR, y); ctx.stroke();
    ctx.fillText(String(v), padL - 6, y + 3);
  }

  // 柱(堆叠)
  bins.forEach((b, i) => {
    const x = padL + i * slotW + (slotW - barW) / 2;
    let bottomY = padT + plotH;
    platformsOrder.forEach((pf) => {
      const cnt = b.platforms[pf] || 0;
      if (cnt === 0) return;
      const h = (cnt / maxCount) * plotH;
      const y = bottomY - h;
      ctx.fillStyle = PLATFORM_COLORS[pf] || "#888";
      ctx.globalAlpha = 0.85;
      ctx.fillRect(x, y, barW, h);
      ctx.globalAlpha = 1;
      bottomY = y;
    });
    // 区间标签(倾斜)
    ctx.fillStyle = "#888"; ctx.font = "10px sans-serif"; ctx.textAlign = "center";
    ctx.save();
    ctx.translate(x + barW / 2, padT + plotH + 10);
    ctx.rotate(-Math.PI / 7);
    ctx.fillText("¥" + Math.round(b.range[0]) + "+", 0, 0);
    ctx.restore();
  });

  // 图例
  platformsOrder.forEach((pf, i) => {
    const x = cssW - 90;
    const y = padT + i * 14 + 4;
    ctx.fillStyle = PLATFORM_COLORS[pf] || "#888";
    ctx.globalAlpha = 0.85;
    ctx.fillRect(x, y - 7, 10, 8); ctx.globalAlpha = 1;
    ctx.fillStyle = "#666"; ctx.font = "10px sans-serif"; ctx.textAlign = "left";
    ctx.fillText(PLATFORM_LABELS[pf] || pf, x + 14, y);
  });
}

// ---- 主渲染入口 ------------------------------------------------------
function renderResult(result) {
  renderSummary(result);
  renderSources(result.sources || []);
  renderComparison(result.comparison || {});
  renderProducts(result.products || []);
  renderRecommendations(result.products || []);
  drawPlatformChart(result.comparison || {});
  drawDistributionChart(result.trends || {});
}

// ---- 数据加载 --------------------------------------------------------
async function loadSample() {
  showStatus("加载初始化示例数据…", "info", true);
  try {
    const resp = await fetch("/api/sample");
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const data = await resp.json();
    hideStatus();
    renderResult(data);
    showStatus(`已加载示例数据 — 关键词 "${data.keyword}",共 ${data.summary.total_products} 条商品。在上方输入新关键词可现场运行脚本。`, "info");
    setTimeout(hideStatus, 5000);
  } catch (e) {
    showStatus("示例数据加载失败:" + e.message, "error");
  }
}

async function runSearch(payload) {
  els.runBtn.disabled = true;
  els.runBtn.textContent = "运行中…";
  showStatus(`正在现场运行脚本:关键词 "${payload.keyword}"…`, "info", true);
  try {
    const resp = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) throw new Error("HTTP " + resp.status);
    const data = await resp.json();
    renderResult(data);
    const realCount = (data.sources || []).filter(s => !s.demo).length;
    const mode = realCount > 0 ? "真实抓取" : "演示数据(真实抓取失败自动降级)";
    showStatus(`完成 ✓ ${mode} · 共 ${data.summary.total_products} 条 · 耗时 ${data.summary.elapsed_seconds}s`, "info");
    setTimeout(hideStatus, 6000);
  } catch (e) {
    showStatus("运行失败:" + e.message, "error");
  } finally {
    els.runBtn.disabled = false;
    els.runBtn.textContent = "现场运行";
  }
}

// ---- 事件绑定 --------------------------------------------------------
els.form.addEventListener("submit", (e) => {
  e.preventDefault();
  const keyword = els.keyword.value.trim();
  if (!keyword) return;
  const platforms = Array.from(document.querySelectorAll(".platform-picker input:checked"))
    .map((c) => c.value);
  if (platforms.length === 0) {
    showStatus("请至少选择一个平台", "error");
    return;
  }
  runSearch({
    keyword,
    platforms,
    limit: Math.max(1, Math.min(50, parseInt(els.limit.value, 10) || 10)),
    demo_only: els.demoOnly.checked,
  });
});

// 页面加载即拉取示例数据
window.addEventListener("DOMContentLoaded", loadSample);
