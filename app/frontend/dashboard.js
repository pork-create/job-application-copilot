const state = {
  overview: null,
};

const metricsGrid = document.getElementById("metrics-grid");
const funnelGrid = document.getElementById("funnel-grid");
const priorityGrid = document.getElementById("priority-grid");
const todoList = document.getElementById("todo-list");
const highPriorityList = document.getElementById("high-priority-list");
const candidateList = document.getElementById("candidate-list");
const providerPill = document.getElementById("provider-pill");
const heroTitle = document.getElementById("hero-title");
const heroSubtitle = document.getElementById("hero-subtitle");
const importForm = document.getElementById("import-form");
const importFeedback = document.getElementById("import-feedback");
const refreshButton = document.getElementById("refresh-button");

document.querySelectorAll("[data-scroll]").forEach((button) => {
  button.addEventListener("click", () => {
    const target = document.getElementById(button.dataset.scroll);
    target?.scrollIntoView({ behavior: "smooth", block: "start" });
  });
});

refreshButton.addEventListener("click", () => loadDashboard());
importForm.addEventListener("submit", handleImport);

async function fetchJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `请求失败: ${response.status}`);
  }
  return response.json();
}

async function loadDashboard() {
  try {
    providerPill.textContent = "正在读取系统配置...";
    const [providers, overview] = await Promise.all([
      fetchJson("/system/providers"),
      fetchJson("/dashboard/overview"),
    ]);
    state.overview = overview;
    renderProvider(providers);
    renderOverview(overview);
  } catch (error) {
    heroTitle.textContent = "页面加载失败";
    heroSubtitle.textContent = "当前无法读取后端数据，请检查服务是否正常启动。";
    providerPill.textContent = "后端连接失败";
    console.error(error);
  }
}

async function handleImport(event) {
  event.preventDefault();
  const formData = new FormData(importForm);
  const payload = Object.fromEntries(formData.entries());

  importFeedback.textContent = "正在解析 JD ...";
  try {
    const response = await fetchJson("/candidate-jobs/import", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    importFeedback.textContent = `已导入：${response.candidate_job.company} - ${response.candidate_job.job_title}`;
    importForm.reset();
    importForm.querySelector("input[name='source']").value = "manual";
    await loadDashboard();
  } catch (error) {
    importFeedback.textContent = "导入失败，请检查 JD 是否完整。";
    console.error(error);
  }
}

function renderProvider(providers) {
  providerPill.textContent = `LLM: ${providers.effective_llm_provider} / Sink: ${providers.effective_spreadsheet_sink}`;
}

function renderOverview(overview) {
  const summary = overview.summary;
  const inProgress = summary.in_progress;

  heroTitle.textContent = summary.job_total
    ? `你现在有 ${summary.job_total} 个正式岗位，${summary.to_apply} 个待投递，${inProgress} 个流程进行中。`
    : "先录入一个岗位 JD，把这个指挥台跑起来。";
  heroSubtitle.textContent = summary.job_total
    ? `候选池目前有 ${summary.candidate_total} 个岗位；Offer ${summary.offer_count} 个，拒绝 ${summary.rejected_count} 个，无反馈 ${summary.no_feedback_count} 个。`
    : "首页会自动汇总候选池、投递漏斗、优先级分布和待处理清单。";

  renderMetrics(summary);
  renderFunnel(overview.funnel);
  renderPriority(overview.priority_distribution);
  renderActionItems(overview.action_items);
  renderHighPriority(overview.high_priority_jobs);
  renderCandidates(overview.recent_candidates);
}

function renderMetrics(summary) {
  const cards = [
    ["候选池", summary.candidate_total],
    ["正式岗位", summary.job_total],
    ["待投递", summary.to_apply],
    ["流程中", summary.in_progress],
    ["Offer", summary.offer_count],
    ["无反馈", summary.no_feedback_count],
  ];
  metricsGrid.innerHTML = cards
    .map(
      ([label, value]) => `
        <article class="metric-card">
          <span>${label}</span>
          <strong>${value}</strong>
        </article>
      `,
    )
    .join("");
}

function renderFunnel(funnel) {
  funnelGrid.innerHTML = Object.entries(funnel)
    .map(
      ([label, value]) => `
        <article class="funnel-card">
          <span>${label}</span>
          <strong>${value}</strong>
        </article>
      `,
    )
    .join("");
}

function renderPriority(priorityDistribution) {
  priorityGrid.innerHTML = Object.entries(priorityDistribution)
    .map(
      ([label, value]) => `
        <article class="priority-card">
          <span>优先级 ${label}</span>
          <strong>${value}</strong>
        </article>
      `,
    )
    .join("");
}

function renderActionItems(items) {
  if (!items.length) {
    todoList.innerHTML = emptyCard("还没有待处理岗位", "先导入 JD，或者把候选岗位确认进入主表。");
    return;
  }

  todoList.innerHTML = items
    .map(
      (item) => `
        <article class="stack-card">
          <header>
            <div>
              <h4>${item.company} · ${item.job_title}</h4>
              <small>${item.status}</small>
            </div>
            <div class="pill priority-${item.priority.toLowerCase()}">${item.priority}</div>
          </header>
          <p>${item.next_action || "建议尽快补充下一步动作。"}</p>
        </article>
      `,
    )
    .join("");
}

function renderHighPriority(items) {
  if (!items.length) {
    highPriorityList.innerHTML = emptyCard("还没有高优岗位", "当评分达到 A/S 时，这里会自动突出显示。");
    return;
  }

  highPriorityList.innerHTML = items
    .map(
      (item) => `
        <article class="stack-card">
          <header>
            <div>
              <h4>${item.company} · ${item.job_title}</h4>
              <small>当前状态：${item.status}</small>
            </div>
            <div class="pill priority-${item.priority.toLowerCase()}">${item.priority}</div>
          </header>
          <p>匹配度 ${item.fit_score}，当前进展 ${item.status}。</p>
        </article>
      `,
    )
    .join("");
}

function renderCandidates(items) {
  if (!items.length) {
    candidateList.innerHTML = emptyCard("候选池还是空的", "把岗位 JD 粘贴进左侧表单后，这里会出现最新候选岗位。");
    return;
  }

  candidateList.innerHTML = items
    .map(
      (item) => `
        <article class="stack-card">
          <header>
            <div>
              <h4>${item.company} · ${item.job_title}</h4>
              <small>${item.recommendation}</small>
            </div>
            <div class="pill priority-${item.priority.toLowerCase()}">${item.priority}</div>
          </header>
          <p>当前匹配度 ${item.fit_score}，可在候选池中进一步确认。</p>
        </article>
      `,
    )
    .join("");
}

function emptyCard(title, body) {
  return `
    <article class="stack-card">
      <header><h4>${title}</h4></header>
      <p>${body}</p>
    </article>
  `;
}

loadDashboard();
