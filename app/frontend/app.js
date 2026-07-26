async function fetchJson(url, options = {}) {
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) headers.set("Content-Type", "application/json");
  if (state.auth.accessToken) headers.set("Authorization", `Bearer ${state.auth.accessToken}`);
  const response = await fetch(url, {
    ...options,
    headers,
  });
  if (response.status === 401 && state.auth.enabled) {
    await state.auth.client.auth.signOut();
    state.auth.accessToken = null;
    renderLogin();
    throw new Error("登录已失效，请重新登录");
  }
  if (!response.ok) {
    let message = `请求失败：${response.status}`;
    try {
      const payload = await response.json();
      message = payload.detail?.message || payload.detail || message;
    } catch {
      message = await response.text() || message;
    }
    throw new Error(message);
  }
  if (response.status === 204) return null;
  return response.json();
}

const appView = document.getElementById("app-view");
const providerPill = document.getElementById("provider-pill");
const toast = document.getElementById("toast");

const state = {
  jobs: [],
  detail: null,
  detailTab: "info",
  jobFilter: "all",
  jobSearch: "",
  reviewDraft: null,
  reviewDraftJobId: null,
  reviewComposerOpen: false,
  importModalOpen: false,
  deleteModalOpen: false,
  deleteTarget: null,
  calendarMonth: null,
  selectedInterviewEventId: null,
  auth: {
    enabled: false,
    accessToken: null,
    client: null,
    redirectUrl: null,
  },
};

const statusFlow = ["待评估", "待投递", "已投递", "笔试/测评", "一面", "二面", "业务终面", "HR面", "Offer"];
const allowedTransitions = {
  待评估: ["待投递", "放弃"],
  待投递: ["已投递", "放弃"],
  已投递: ["笔试/测评", "一面", "无反馈", "拒绝"],
  "笔试/测评": ["一面", "拒绝", "无反馈"],
  一面: ["二面", "业务终面", "HR面", "拒绝"],
  二面: ["业务终面", "HR面", "拒绝"],
  业务终面: ["HR面", "Offer", "拒绝"],
  HR面: ["Offer", "拒绝"],
  无反馈: ["放弃"],
};

window.addEventListener("hashchange", route);
document.addEventListener("click", (event) => {
  const routeLink = event.target.closest("[data-candidate-link]");
  if (routeLink) {
    state.detailTab = routeLink.dataset.detailTab || "info";
    window.location.hash = `#/jobs/${routeLink.dataset.candidateLink}`;
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && state.importModalOpen) closeImportModal();
  if (event.key === "Escape" && state.deleteModalOpen) closeDeleteModal();
});

bootstrap();

async function bootstrap() {
  const configResponse = await fetch("/auth/config");
  const config = await configResponse.json();
  state.auth.enabled = Boolean(config.enabled);
  state.auth.redirectUrl = config.redirect_url || `${window.location.origin}/`;
  if (!state.auth.enabled) {
    loadProvider();
    if (!window.location.hash) window.location.hash = "#/dashboard";
    route();
    return;
  }

  if (!window.supabase || !config.supabase_url || !config.publishable_key) {
    renderLogin("登录服务暂不可用，请联系管理员检查 Supabase 配置。");
    return;
  }

  state.auth.client = window.supabase.createClient(config.supabase_url, config.publishable_key);
  const { data } = await state.auth.client.auth.getSession();
  state.auth.accessToken = data.session?.access_token || null;
  state.auth.client.auth.onAuthStateChange((_event, session) => {
    state.auth.accessToken = session?.access_token || null;
    if (state.auth.accessToken) {
      if (!window.location.hash || !window.location.hash.startsWith("#/")) window.location.hash = "#/dashboard";
      loadProvider();
      route();
    } else {
      renderLogin();
    }
  });
  if (state.auth.accessToken) {
    if (!window.location.hash || !window.location.hash.startsWith("#/")) window.location.hash = "#/dashboard";
    loadProvider();
    route();
  } else {
    renderLogin();
  }
}

function renderLogin(message = "") {
  appView.innerHTML = `<section class="panel auth-panel"><div class="auth-guide"><img src="/static/assets/job-guide-pixel-v1.png" alt="求职小精灵" /><div><span class="label">求职冒险</span><h2>登录后，继续你的求职地图</h2><p>你的岗位、面试记录与 PDF 简历将只对你自己可见。</p></div></div><form id="magic-link-form" class="auth-form"><label><span>邮箱</span><input name="email" type="email" autocomplete="email" placeholder="name@example.com" required /></label><button class="primary-button" type="submit">发送登录链接</button><p class="muted">${escapeHtml(message || "我们会向该邮箱发送一个安全登录链接。")}</p></form></section>`;
  document.getElementById("magic-link-form")?.addEventListener("submit", sendMagicLink);
}

async function sendMagicLink(event) {
  event.preventDefault();
  const email = event.currentTarget.elements.email.value.trim();
  try {
    const { error } = await state.auth.client.auth.signInWithOtp({
      email,
      options: { emailRedirectTo: state.auth.redirectUrl },
    });
    if (error) throw error;
    renderLogin("登录链接已发送，请前往邮箱完成登录。");
  } catch (error) {
    renderLogin(error.message || "登录链接发送失败，请稍后重试。");
  }
}

async function loadProvider() {
  try {
    const providers = await fetchJson("/system/providers");
    providerPill.textContent = `LLM: ${providers.effective_llm_provider} / Sink: ${providers.effective_spreadsheet_sink}`;
    if (state.auth.enabled) {
      const logout = document.createElement("button");
      logout.type = "button";
      logout.className = "auth-logout";
      logout.textContent = "退出登录";
      logout.addEventListener("click", () => state.auth.client.auth.signOut());
      providerPill.append(" · ", logout);
    }
  } catch {
    providerPill.textContent = "后端连接失败";
  }
}

async function route() {
  if (state.auth.enabled && !state.auth.accessToken) {
    renderLogin();
    return;
  }
  const segments = window.location.hash.replace(/^#\//, "").split("/").filter(Boolean);
  const page = segments[0] || "dashboard";
  setActiveNavigation(page);
  appView.innerHTML = `<section class="panel loading-panel">正在加载...</section>`;
  try {
    if (page === "jobs" && segments[1]) {
      await renderJobDetail(Number(segments[1]));
    } else if (page === "jobs") {
      await renderJobLibrary();
    } else if (page === "resumes") {
      await renderResumeLibrary();
    } else if (page === "interviews") {
      await renderInterviewCalendar();
    } else {
      await renderDashboard();
    }
  } catch (error) {
    renderError(error);
  }
}

function setActiveNavigation(page) {
  document.querySelectorAll(".nav-item").forEach((item) => {
    item.classList.toggle("active", item.dataset.route === page);
  });
}

async function renderDashboard() {
  const [overview, jobs] = await Promise.all([
    fetchJson("/dashboard/overview"),
    fetchJson("/workspace/jobs"),
  ]);
  const summary = overview.summary;
  appView.innerHTML = `
    <section class="hero">
      <div>
        <span class="label">今日重点</span>
        <h2>你有 ${summary.job_total} 个正式岗位，${summary.in_progress} 个流程进行中。</h2>
        <p>候选池 ${summary.candidate_total} 个岗位，待投递 ${summary.to_apply} 个，Offer ${summary.offer_count} 个。</p>
      </div>
      <div class="hero-actions">
        <a class="ghost-button button-link" href="#/jobs">查看岗位库</a>
        <button class="primary-button" id="focus-import">新增 JD</button>
      </div>
    </section>
    <section class="metrics-grid">
      ${metricCard("候选池", summary.candidate_total)}
      ${metricCard("正式岗位", summary.job_total)}
      ${metricCard("待投递", summary.to_apply)}
      ${metricCard("流程中", summary.in_progress)}
      ${metricCard("Offer", summary.offer_count)}
      ${metricCard("无反馈", summary.no_feedback_count)}
    </section>
    ${adventureProgressTemplate(overview.game_progress)}
    <section class="panel todo-panel">
      <div class="panel-header"><div><span class="label">行动清单</span><h3>今天待办</h3></div><span class="muted">投递、面试与复盘集中处理</span></div>
      <div class="todo-list">${renderTodoItems(overview.todo_items)}</div>
    </section>
    <section class="split-grid">
      <article class="panel">
        <div class="panel-header"><div><span class="label">投递漏斗</span><h3>当前进展分布</h3></div></div>
        <div class="funnel-grid">${Object.entries(overview.funnel).map(([label, value]) => metricMini(label, value, "funnel-card")).join("")}</div>
      </article>
      <article class="panel">
        <div class="panel-header"><div><span class="label">优先级</span><h3>S/A/B/C 分布</h3></div></div>
        <div class="priority-grid">${Object.entries(overview.priority_distribution).map(([label, value]) => metricMini(`优先级 ${label}`, value, "priority-card")).join("")}</div>
      </article>
    </section>
    <section class="split-grid">
      <article class="panel">
        <div class="panel-header"><div><span class="label">待处理</span><h3>今天最该推进</h3></div></div>
        <div class="stack-list">${renderDashboardJobs(overview.action_items, jobs)}</div>
      </article>
      <article class="panel">
        <div class="panel-header"><div><span class="label">高优先级</span><h3>重点岗位</h3></div></div>
        <div class="stack-list">${renderDashboardJobs(overview.high_priority_jobs, jobs)}</div>
      </article>
    </section>
    ${state.importModalOpen ? importModalTemplate() : ""}
  `;
  document.getElementById("focus-import").addEventListener("click", () => {
    state.importModalOpen = true;
    renderDashboard();
  });
  document.getElementById("import-form")?.addEventListener("submit", handleImport);
  document.getElementById("close-import-modal")?.addEventListener("click", closeImportModal);
  document.getElementById("cancel-import-modal")?.addEventListener("click", closeImportModal);
  document.getElementById("import-modal")?.addEventListener("click", (event) => {
    if (event.target === event.currentTarget) closeImportModal();
  });
}

async function renderJobLibrary() {
  state.jobs = await fetchJson("/workspace/jobs");
  appView.innerHTML = `
    <section class="hero compact-hero">
      <div><span class="label">岗位工作区</span><h2>岗位库</h2><p>查看候选岗位、投递状态和下一步动作。</p></div>
      <a class="primary-button button-link" href="#/dashboard">新增 JD</a>
    </section>
    <section class="panel">
      <div class="library-toolbar">
        <select id="job-status-filter" class="status-filter" aria-label="岗位状态筛选">${jobStatusFilterOptions()}</select>
        <input id="job-search" class="search-input" placeholder="搜索公司或岗位" value="${escapeHtml(state.jobSearch)}" />
      </div>
      <div id="job-library-list" class="job-library-list"></div>
    </section>
    ${state.deleteModalOpen ? deleteModalTemplate(state.deleteTarget) : ""}
  `;
  renderFilteredJobs();
  document.getElementById("job-status-filter").addEventListener("change", (event) => {
    state.jobFilter = event.target.value;
    renderFilteredJobs();
  });
  document.getElementById("job-search").addEventListener("input", (event) => {
    state.jobSearch = event.target.value;
    renderFilteredJobs();
  });
  bindDeleteModal();
}

function renderFilteredJobs() {
  const query = state.jobSearch.trim().toLowerCase();
  const filtered = state.jobs.filter((item) => {
    const matchesSearch = !query || `${item.company} ${item.job_title}`.toLowerCase().includes(query);
    const matchesFilter = matchesJobStatusFilter(item);
    return matchesSearch && matchesFilter;
  });
  const container = document.getElementById("job-library-list");
  container.innerHTML = filtered.length ? filtered.map(jobLibraryCard).join("") : emptyState("没有符合条件的岗位", "尝试切换筛选条件或清空搜索关键词。");
  bindJobDeleteButtons();
}

function jobStatusFilterOptions() {
  const options = [
    ["all", "全部状态"], ["pending", "待确认"], ["not_applied", "未投递"], ["applied", "已投递"],
    ["笔试/测评", "笔试/测评"], ["一面", "一面"], ["二面", "二面"], ["业务终面", "业务终面"], ["HR面", "HR 面"],
    ["Offer", "Offer"], ["ended", "拒绝 / 无反馈"],
  ];
  return options.map(([value, label]) => `<option value="${value}" ${state.jobFilter === value ? "selected" : ""}>${label}</option>`).join("");
}

function matchesJobStatusFilter(item) {
  const status = item.current_status;
  if (state.jobFilter === "all") return true;
  if (state.jobFilter === "pending") return !item.is_confirmed;
  if (state.jobFilter === "not_applied") return !item.is_confirmed || status === "待投递";
  if (state.jobFilter === "applied") return ["已投递", "笔试/测评", "一面", "二面", "业务终面", "HR面"].includes(status);
  if (state.jobFilter === "ended") return ["拒绝", "放弃", "无反馈"].includes(status);
  return status === state.jobFilter;
}

function bindJobDeleteButtons() {
  document.querySelectorAll("[data-delete-candidate]").forEach((button) => {
    button.addEventListener("click", async (event) => {
      event.stopPropagation();
      state.deleteTarget = { id: Number(button.dataset.deleteCandidate), company: button.dataset.deleteCompany };
      state.deleteModalOpen = true;
      await renderJobLibrary();
    });
  });
}

async function renderJobDetail(candidateId) {
  state.detail = await fetchJson(`/workspace/jobs/${candidateId}`);
  if (state.detail.job) {
    const [submissions, resumes] = await Promise.all([
      fetchJson(`/jobs/${state.detail.job.id}/submissions`),
      fetchJson("/resumes"),
    ]);
    state.detail.submissions = submissions;
    state.detail.resumes = resumes;
  }
  if (state.reviewDraftJobId !== state.detail.job?.id) {
    state.reviewDraft = null;
    state.reviewDraftJobId = state.detail.job?.id || null;
    state.reviewComposerOpen = false;
  }
  drawJobDetail(state.detail);
}

async function renderResumeLibrary() {
  const resumes = await fetchJson("/resumes");
  appView.innerHTML = `<section class="hero compact-hero"><div><span class="label">求职材料</span><h2>简历库</h2><p>上传 PDF 简历版本，并在投递记录中关联实际使用的版本。</p></div></section><section class="panel"><form id="resume-upload-form" class="import-form"><label><span>版本名称</span><input name="name" placeholder="例如：AI 产品经理版" required /></label><label><span>用途说明</span><input name="description" placeholder="例如：投递大模型与 Agent 岗位" /></label><div class="full-width resume-file-field"><span>PDF 简历（最大 10 MB）</span><input id="resume-file-input" class="resume-file-input" name="file" type="file" accept="application/pdf,.pdf" required /><label class="resume-file-picker" for="resume-file-input"><span class="resume-file-icon">▧</span><span class="resume-file-copy"><b>选择一份 PDF 简历</b><small id="resume-file-name">仅支持 PDF，最大 10 MB</small></span><span class="resume-file-action">浏览文件</span></label></div><div class="form-actions"><button class="primary-button" type="submit">上传简历</button></div></form></section><section class="resume-grid">${resumes.length ? resumes.map((resume) => `<article class="panel resume-card"><span class="label">PDF 简历</span><h3>${escapeHtml(resume.name)}</h3><p>${escapeHtml(resume.description || "暂无用途说明")}</p><small>${escapeHtml(resume.original_filename)} · ${Math.ceil(resume.file_size / 1024)} KB</small><div class="form-actions"><a class="text-link" href="/resumes/${resume.id}/download" target="_blank">下载</a><button class="text-button" type="button" data-resume-delete="${resume.id}">删除</button></div></article>`).join("") : emptyState("还没有简历版本", "上传第一份 PDF 简历后，就可以在岗位投递时关联它。")}</section>`;
  document.getElementById("resume-upload-form").addEventListener("submit", handleResumeUpload);
  document.getElementById("resume-file-input").addEventListener("change", (event) => {
    const file = event.target.files[0];
    const picker = document.querySelector(".resume-file-picker");
    document.getElementById("resume-file-name").textContent = file ? file.name : "仅支持 PDF，最大 10 MB";
    picker.classList.toggle("has-file", Boolean(file));
  });
  document.querySelectorAll("[data-resume-delete]").forEach((button) => button.addEventListener("click", () => handleResumeDelete(Number(button.dataset.resumeDelete))));
}

function drawJobDetail(detail) {
  const candidate = detail.candidate;
  const job = detail.job;
  const status = job?.current_status || "待确认";
  appView.innerHTML = `
    <section class="detail-header panel">
      <div class="breadcrumb"><a href="#/jobs">岗位库</a><span>/</span><span>${escapeHtml(candidate.company)}</span></div>
      <div class="detail-title-row">
        <div>
          <div class="title-with-pills">
            <h2>${escapeHtml(candidate.company)} · ${escapeHtml(candidate.job_title)}</h2>
            <span class="pill ${job ? "formal-pill" : "candidate-pill"}">${job ? "正式岗位" : "候选岗位"}</span>
            <span class="pill status">${escapeHtml(status)}</span>
          </div>
          <p>${escapeHtml(candidate.cities.join("、"))} · ${escapeHtml(candidate.job_directions.join("、"))} · ${escapeHtml(candidate.parsed_job.job_type)}</p>
        </div>
        <div class="hero-actions">
          ${job ? statusActionTemplate(job) : `<button class="primary-button" id="confirm-candidate">确认进入正式投递</button>`}
          <button class="danger-button" id="open-delete-modal" type="button">删除岗位</button>
        </div>
      </div>
      <div class="detail-metrics">
        ${detailMetric("匹配度", `${candidate.fit_score} / ${candidate.priority}`)}
        ${detailMetric("推荐简历", job?.recommended_resume_version || candidate.score_result.resume_version)}
        ${detailMetric("下次面试", nextInterviewLabel(detail.interview_events))}
        ${detailMetric("下一步", job?.next_action || candidate.score_result.next_action)}
      </div>
    </section>
    <section class="panel detail-panel">
      <div class="detail-tabs">
        ${tabButton("info", "岗位信息")}
        ${tabButton("progress", "面试进度")}
        ${tabButton("records", `面试记录 ${detail.question_sets.length + detail.reviews.length}`)}
      </div>
      <div id="detail-tab-content"></div>
    </section>
    ${state.deleteModalOpen ? deleteModalTemplate(candidate) : ""}
  `;
  renderDetailTab();
  document.querySelectorAll("[data-detail-tab]").forEach((button) => {
    button.addEventListener("click", () => {
      state.detailTab = button.dataset.detailTab;
      drawJobDetail(state.detail);
    });
  });
  document.getElementById("confirm-candidate")?.addEventListener("click", () => confirmCandidate(candidate.id));
  document.getElementById("status-form")?.addEventListener("submit", handleStatusUpdate);
  document.getElementById("open-delete-modal")?.addEventListener("click", () => {
    state.deleteTarget = candidate;
    state.deleteModalOpen = true;
    drawJobDetail(state.detail);
  });
  bindDeleteModal();
}

function bindDeleteModal() {
  document.getElementById("close-delete-modal")?.addEventListener("click", closeDeleteModal);
  document.getElementById("cancel-delete-modal")?.addEventListener("click", closeDeleteModal);
  document.getElementById("delete-modal")?.addEventListener("click", (event) => {
    if (event.target === event.currentTarget) closeDeleteModal();
  });
  document.getElementById("delete-confirmation")?.addEventListener("input", (event) => {
    document.getElementById("confirm-delete-button").disabled = event.currentTarget.value.trim() !== state.deleteTarget.company;
  });
  document.getElementById("delete-job-form")?.addEventListener("submit", handleJobDelete);
}

function renderDetailTab() {
  const container = document.getElementById("detail-tab-content");
  if (state.detailTab === "progress") container.innerHTML = progressTabTemplate(state.detail);
  else if (state.detailTab === "records") container.innerHTML = recordsTabTemplate(state.detail);
  else container.innerHTML = infoTabTemplate(state.detail);

  document.getElementById("event-form")?.addEventListener("submit", handleEventCreate);
  document.getElementById("job-details-form")?.addEventListener("submit", handleJobDetailsUpdate);
  document.getElementById("submission-form")?.addEventListener("submit", handleSubmissionCreate);
  document.querySelectorAll("[data-submission-delete]").forEach((button) => button.addEventListener("click", () => handleSubmissionDelete(Number(button.dataset.submissionDelete))));
  document.getElementById("review-form")?.addEventListener("submit", handleReviewCreate);
  bindReviewEditor();
}

function infoTabTemplate(detail) {
  const candidate = detail.candidate;
  const job = detail.job;
  return `
    <div class="detail-columns">
      <div class="detail-copy">
        <h3>岗位摘要</h3><p>${escapeHtml(candidate.jd_summary)}</p>
        <h3>岗位职责</h3>${listTemplate(candidate.parsed_job.responsibilities)}
        <h3>任职要求</h3>${listTemplate(candidate.parsed_job.requirements)}
        <h3>关键词</h3><div class="tag-list">${candidate.parsed_job.keywords.map((item) => `<span>${escapeHtml(item)}</span>`).join("") || "暂无关键词"}</div>
        <details class="raw-jd"><summary>查看完整 JD</summary><pre>${escapeHtml(candidate.job_text)}</pre></details>
      </div>
      <aside class="detail-aside">
        <div class="analysis-card">
          <span class="label">AI 匹配分析</span>
          <h3>优势</h3>${listTemplate(candidate.score_result.strengths)}
          <h3>风险</h3>${listTemplate(candidate.score_result.risks)}
          <h3>建议</h3><p>${escapeHtml(candidate.score_result.recommendation)}</p>
        </div>
        <div class="source-card">
          <b>岗位来源</b><p>${escapeHtml(candidate.source)}</p>
          ${candidate.job_url ? `<a href="${escapeAttribute(candidate.job_url)}" target="_blank" rel="noreferrer">打开岗位链接 ↗</a>` : ""}
          <b>导入批次</b><p>${escapeHtml(candidate.search_batch || "未设置")}</p>
        </div>
        ${job ? `<form id="job-details-form" class="compact-form form-card job-details-form">
          <h3>求职备注与下一步</h3>
          <label><span>下一步动作</span><input name="next_action" value="${escapeAttribute(job.next_action || "")}" placeholder="例如：今晚完成投递" /></label>
          <label><span>我的备注</span><textarea name="notes" rows="5" placeholder="记录内推、沟通重点或岗位判断">${escapeHtml(job.notes || "")}</textarea></label>
          <button class="secondary-button" type="submit">保存备注</button>
        </form>${submissionPanelTemplate(detail)}` : ""}
      </aside>
    </div>`;
}

function progressTabTemplate(detail) {
  if (!detail.job) return emptyState("确认岗位后开启面试进度", "该岗位目前仍在候选池，确认后可以维护投递状态和面试安排。", "确认进入正式投递", "confirm-from-progress");
  const job = detail.job;
  return `
    ${stageTracker(job.current_status)}
    <div class="detail-columns progress-columns">
      <div>
        <div class="section-title"><div><span class="label">时间线</span><h3>面试事件</h3></div></div>
        <div class="timeline-list">
          ${detail.interview_events.length ? detail.interview_events.map(eventCard).join("") : emptyState("还没有面试安排", "添加第一场面试，记录时间、轮次和准备重点。")}
        </div>
      </div>
      <aside>
        <form id="event-form" class="compact-form form-card">
          <h3>添加面试安排</h3>
          <label><span>轮次</span><input name="round" placeholder="例如：一面" required /></label>
          <label><span>面试时间</span><input name="scheduled_at" type="datetime-local" /></label>
          <label><span>面试官类型</span><input name="interviewer_type" value="业务面试官" required /></label>
          <label><span>结果</span><select name="result"><option>待进行</option><option>通过</option><option>未通过</option><option>取消</option></select></label>
          <label><span>备注</span><textarea name="notes" rows="3" placeholder="准备重点、会议链接等"></textarea></label>
          <button class="primary-button" type="submit">保存面试安排</button>
        </form>
      </aside>
    </div>`;
}

async function renderInterviewCalendar() {
  const items = await fetchJson("/workspace/interviews");
  if (!state.calendarMonth) state.calendarMonth = startOfMonth(new Date());
  const month = state.calendarMonth;
  const scheduledItems = items.filter(({ event }) => event.scheduled_at);
  const unscheduledItems = items.filter(({ event }) => !event.scheduled_at);
  const itemsByDate = scheduledItems.reduce((groups, item) => {
    const key = calendarDateKey(item.event.scheduled_at);
    groups[key] = [...(groups[key] || []), item];
    return groups;
  }, {});
  const selectedItem = items.find(({ event }) => event.id === state.selectedInterviewEventId) || null;
  appView.innerHTML = `
    <section class="hero compact-hero">
      <div><span class="label">面试准备</span><h2>面试日程</h2><p>按月查看面试安排，点击事项即可更新结果与备注。</p></div>
      <a class="ghost-button button-link" href="#/jobs">返回岗位库</a>
    </section>
    <section class="panel month-calendar-panel">
      <div class="calendar-toolbar"><div><span class="label">月视图</span><h3>${formatCalendarMonth(month)}</h3></div><div class="calendar-controls"><button class="secondary-button" id="calendar-prev" type="button">← 上月</button><button class="ghost-button" id="calendar-today" type="button">今天</button><button class="secondary-button" id="calendar-next" type="button">下月 →</button></div></div>
      <div class="month-calendar">
        ${["一", "二", "三", "四", "五", "六", "日"].map((weekday) => `<div class="calendar-weekday">周${weekday}</div>`).join("")}
        ${calendarMonthDays(month).map((day) => calendarDayTemplate(day, month, itemsByDate[calendarDateKey(day)] || [])).join("")}
      </div>
    </section>
    ${unscheduledItems.length ? `<section class="panel unscheduled-panel"><div class="panel-header"><div><span class="label">待定</span><h3>时间待定的面试</h3></div></div><div class="unscheduled-list">${unscheduledItems.map(({ event, job }) => `<button class="unscheduled-item" type="button" data-calendar-event-id="${event.id}"><span class="pill status">${escapeHtml(event.result)}</span><span><b>${escapeHtml(job.company)} · ${escapeHtml(event.round)}</b><small>${escapeHtml(event.interviewer_type)}</small></span></button>`).join("")}</div></section>` : ""}
    ${selectedItem ? calendarEditorTemplate(selectedItem) : ""}`;
  document.getElementById("calendar-prev").addEventListener("click", () => changeCalendarMonth(-1));
  document.getElementById("calendar-next").addEventListener("click", () => changeCalendarMonth(1));
  document.getElementById("calendar-today").addEventListener("click", () => {
    state.calendarMonth = startOfMonth(new Date());
    renderInterviewCalendar();
  });
  document.querySelectorAll("[data-calendar-event-id]").forEach((button) => {
    button.addEventListener("click", () => {
      state.selectedInterviewEventId = Number(button.dataset.calendarEventId);
      renderInterviewCalendar();
    });
  });
  document.querySelectorAll("[data-calendar-event-form]").forEach((form) => form.addEventListener("submit", handleCalendarEventUpdate));
}

function startOfMonth(date) { return new Date(date.getFullYear(), date.getMonth(), 1); }

function changeCalendarMonth(offset) {
  state.calendarMonth = new Date(state.calendarMonth.getFullYear(), state.calendarMonth.getMonth() + offset, 1);
  state.selectedInterviewEventId = null;
  renderInterviewCalendar();
}

function calendarMonthDays(month) {
  const firstWeekday = (month.getDay() + 6) % 7;
  const firstCell = new Date(month.getFullYear(), month.getMonth(), 1 - firstWeekday);
  return Array.from({ length: 42 }, (_, index) => new Date(firstCell.getFullYear(), firstCell.getMonth(), firstCell.getDate() + index));
}

function calendarDateKey(value) {
  const parts = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Shanghai", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date(value));
  const values = Object.fromEntries(parts.filter((part) => part.type !== "literal").map((part) => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function calendarDayTemplate(day, month, dayItems) {
  const isCurrentMonth = day.getMonth() === month.getMonth();
  const isToday = calendarDateKey(day) === calendarDateKey(new Date());
  return `<article class="calendar-day ${isCurrentMonth ? "" : "outside-month"} ${isToday ? "today" : ""}"><div class="calendar-day-number">${day.getDate()}</div><div class="calendar-events">${dayItems.map(({ event, job }) => `<button class="calendar-event event-${calendarResultClass(event.result)}" type="button" data-calendar-event-id="${event.id}" title="${escapeAttribute(`${job.company} · ${event.round}`)}"><span>${formatTime(event.scheduled_at)}</span>${escapeHtml(job.company)} · ${escapeHtml(event.round)}</button>`).join("")}</div></article>`;
}

function calendarResultClass(result) { return ({ "待进行": "pending", "通过": "passed", "未通过": "failed", "取消": "cancelled" })[result] || "pending"; }
function formatCalendarMonth(date) { return `${date.getFullYear()} 年 ${date.getMonth() + 1} 月`; }

function calendarEditorTemplate({ event, job }) {
  return `<section class="panel calendar-editor"><div class="panel-header"><div><span class="label">面试详情</span><h3>${escapeHtml(job.company)} · ${escapeHtml(job.job_title)}</h3><p>${escapeHtml(event.round)} · ${escapeHtml(event.interviewer_type)} · ${formatDateTime(event.scheduled_at)}</p></div><a class="text-link" href="#/jobs/${job.candidate_job_id}">查看岗位</a></div><form class="calendar-update-form" data-calendar-event-form data-job-id="${job.id}" data-event-id="${event.id}"><label><span>面试结果</span><select name="result">${["待进行", "通过", "未通过", "取消"].map((result) => `<option ${event.result === result ? "selected" : ""}>${result}</option>`).join("")}</select></label><label><span>面试备注</span><input name="notes" value="${escapeAttribute(event.notes || "")}" placeholder="更新面试备注" /></label><button class="primary-button" type="submit">保存更新</button></form></section>`;
}

async function confirmCandidate(candidateId) {
  await runAction(async () => {
    await fetchJson(`/jobs/from-candidate/${candidateId}`, { method: "POST" });
    showToast("已进入正式投递流程");
    await renderJobDetail(candidateId);
  });
}

async function handleStatusUpdate(event) {
  event.preventDefault();
  const form = new FormData(event.currentTarget);
  await runAction(async () => {
    await fetchJson(`/jobs/${state.detail.job.id}/status`, { method: "PATCH", body: JSON.stringify(Object.fromEntries(form.entries())) });
    showToast("岗位进度已更新");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleJobDetailsUpdate(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
  await runAction(async () => {
    await fetchJson(`/jobs/${state.detail.job.id}/details`, { method: "PATCH", body: JSON.stringify(payload) });
    showToast("岗位备注已保存");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleResumeUpload(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const file = form.elements.file.files[0];
  if (!file || file.type !== "application/pdf") return showToast("请选择 PDF 文件", true);
  if (file.size > 10 * 1024 * 1024) return showToast("简历文件不能超过 10 MB", true);
  const parameters = new URLSearchParams({ name: form.elements.name.value, filename: file.name });
  if (form.elements.description.value) parameters.set("description", form.elements.description.value);
  await runAction(async () => {
    const headers = { "Content-Type": "application/pdf" };
    if (state.auth.accessToken) headers.Authorization = `Bearer ${state.auth.accessToken}`;
    const response = await fetch(`/resumes?${parameters}`, { method: "POST", headers, body: file });
    if (!response.ok) throw new Error((await response.json()).detail?.message || "上传失败");
    showToast("简历已上传");
    await renderResumeLibrary();
  });
}

async function handleResumeDelete(versionId) {
  if (!window.confirm("确认删除这份简历吗？")) return;
  await runAction(async () => {
    await fetchJson(`/resumes/${versionId}`, { method: "DELETE" });
    showToast("简历已删除");
    await renderResumeLibrary();
  });
}

async function handleSubmissionCreate(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
  await runAction(async () => {
    await fetchJson(`/jobs/${state.detail.job.id}/submissions`, { method: "POST", body: JSON.stringify(payload) });
    showToast("投递记录已保存");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleSubmissionDelete(submissionId) {
  await runAction(async () => {
    await fetchJson(`/jobs/${state.detail.job.id}/submissions/${submissionId}`, { method: "DELETE" });
    showToast("投递记录已删除");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleJobDelete(event) {
  event.preventDefault();
  const submitButton = document.getElementById("confirm-delete-button");
  submitButton.disabled = true;
  submitButton.textContent = "正在删除...";
  try {
    await fetchJson(`/candidate-jobs/${state.deleteTarget.id}`, { method: "DELETE" });
    state.deleteModalOpen = false;
    state.deleteTarget = null;
    showToast("岗位及关联面试记录已永久删除");
    if (window.location.hash === "#/jobs") await renderJobLibrary();
    else window.location.hash = "#/jobs";
  } catch (error) {
    submitButton.disabled = false;
    submitButton.textContent = "永久删除";
    showToast(error.message, true);
  }
}

async function handleEventCreate(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
  payload.scheduled_at = payload.scheduled_at ? new Date(payload.scheduled_at).toISOString() : null;
  await runAction(async () => {
    await fetchJson(`/jobs/${state.detail.job.id}/interview-events`, { method: "POST", body: JSON.stringify(payload) });
    showToast("面试安排已保存");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleCalendarEventUpdate(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const payload = Object.fromEntries(new FormData(form).entries());
  await runAction(async () => {
    await fetchJson(`/jobs/${form.dataset.jobId}/interview-events/${form.dataset.eventId}`, { method: "PATCH", body: JSON.stringify(payload) });
    showToast("面试记录已更新");
    await renderInterviewCalendar();
  });
}

async function handleImport(event) {
  event.preventDefault();
  const payload = Object.fromEntries(new FormData(event.currentTarget).entries());
  if (!payload.job_url) delete payload.job_url;
  const submitButton = event.currentTarget.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.textContent = "正在解析...";
  try {
    const result = await fetchJson("/candidate-jobs/import", { method: "POST", body: JSON.stringify(payload) });
    state.importModalOpen = false;
    showToast("岗位已导入候选池");
    window.location.hash = `#/jobs/${result.candidate_job.id}`;
  } catch (error) {
    submitButton.disabled = false;
    submitButton.textContent = "提交并解析";
    showToast(error.message, true);
  }
}

async function runAction(action) {
  try {
    await action();
  } catch (error) {
    showToast(error.message, true);
  }
}

function createEmptyReviewDraft() {
  return {
    id: null,
    round: "一面",
    interviewer_type: "业务面试官",
    items: [{ question: "", answer: "", notes: "" }],
    result: null,
    status: "draft",
  };
}

function currentReviewDraft() {
  if (!state.reviewDraft) state.reviewDraft = createEmptyReviewDraft();
  return state.reviewDraft;
}

function reviewEditorTemplate() {
  const draft = currentReviewDraft();
  return `<form id="review-form" class="review-editor form-card">
    <div class="review-editor-header"><div><span class="label">逐题记录</span><h3>${draft.id ? "编辑面试复盘" : "新建面试复盘"}</h3></div>${draft.status === "stale" ? '<span class="pill status">问答已更新</span>' : ""}</div>
    <div class="review-meta-grid">
      <label><span>轮次</span><input name="round" value="${escapeAttribute(draft.round)}" required /></label>
      <label><span>面试官类型</span><input name="interviewer_type" value="${escapeAttribute(draft.interviewer_type)}" required /></label>
    </div>
    <div id="review-items" class="review-items">${draft.items.map(reviewItemTemplate).join("")}</div>
    <button class="ghost-button" type="button" id="review-add-item">＋ 添加一组问答</button>
    <div class="form-actions review-actions">
      <button class="text-button" type="button" id="cancel-review">取消</button>
      <button class="secondary-button" type="submit">保存草稿</button>
      <button class="primary-button" type="button" id="generate-review">${draft.result ? "重新生成复盘" : "生成整体复盘"}</button>
    </div>
  </form>`;
}

function reviewItemTemplate(item, index) {
  return `<article class="review-item" data-review-item>
    <div class="review-item-header"><strong>问题 ${index + 1}</strong>${index > 0 ? `<button class="text-button" type="button" data-review-remove="${index}">删除</button>` : ""}</div>
    <label><span>面试官的问题</span><textarea name="question" rows="2" placeholder="记录面试官提出的问题">${escapeHtml(item.question)}</textarea></label>
    <label><span>我的回答</span><textarea name="answer" rows="4" placeholder="记录你当时的回答">${escapeHtml(item.answer)}</textarea></label>
    <label><span>补充备注</span><textarea name="notes" rows="2" placeholder="例如：回答偏长、追问方向、下次优化点">${escapeHtml(item.notes)}</textarea></label>
  </article>`;
}

function reviewSummaryTemplate(review) {
  if (!review.result) {
    return `<aside class="review-summary-card"><span class="label">整体复盘</span><h3>还没有生成总结</h3><p>完成逐题记录后，点击“生成整体复盘”，系统会汇总亮点、问题和下一步行动。</p></aside>`;
  }
  const result = review.result;
  return `<aside class="review-summary-card"><span class="label">整体复盘</span><h3>本轮表现总结</h3><p>${escapeHtml(result.summary)}</p><h4>回答亮点</h4>${listTemplate(result.strengths)}<h4>主要问题</h4>${listTemplate(result.exposed_issues)}<h4>改进建议</h4>${listTemplate(result.improvement_actions)}<h4>下一步行动项</h4>${listTemplate(result.next_actions)}</aside>`;
}

function bindReviewEditor() {
  document.getElementById("new-review")?.addEventListener("click", () => {
    state.reviewDraft = createEmptyReviewDraft();
    state.reviewComposerOpen = true;
    renderDetailTab();
  });
  document.getElementById("cancel-review")?.addEventListener("click", () => {
    state.reviewDraft = null;
    state.reviewComposerOpen = false;
    renderDetailTab();
  });
  document.getElementById("review-add-item")?.addEventListener("click", () => {
    syncReviewDraftFromForm();
    currentReviewDraft().items.push({ question: "", answer: "", notes: "" });
    renderDetailTab();
  });
  document.querySelectorAll("[data-review-remove]").forEach((button) => {
    button.addEventListener("click", () => {
      if (!window.confirm("确认删除这组问答吗？")) return;
      syncReviewDraftFromForm();
      currentReviewDraft().items.splice(Number(button.dataset.reviewRemove), 1);
      if (!currentReviewDraft().items.length) currentReviewDraft().items.push({ question: "", answer: "", notes: "" });
      renderDetailTab();
    });
  });
  document.getElementById("generate-review")?.addEventListener("click", handleReviewGenerate);
  document.querySelectorAll("[data-review-edit]").forEach((button) => {
    button.addEventListener("click", () => {
      const review = state.detail.reviews.find((item) => item.id === Number(button.dataset.reviewEdit));
      if (!review) return;
      state.reviewDraft = structuredClone(review);
      state.reviewComposerOpen = true;
      renderDetailTab();
    });
  });
}

function syncReviewDraftFromForm() {
  const form = document.getElementById("review-form");
  if (!form) return;
  const draft = currentReviewDraft();
  draft.round = form.elements.round.value.trim();
  draft.interviewer_type = form.elements.interviewer_type.value.trim();
  draft.items = Array.from(form.querySelectorAll("[data-review-item]")).map((card) => ({
    question: card.querySelector('[name="question"]').value,
    answer: card.querySelector('[name="answer"]').value,
    notes: card.querySelector('[name="notes"]').value,
  }));
}

async function saveReviewDraft() {
  syncReviewDraftFromForm();
  const draft = currentReviewDraft();
  const payload = { round: draft.round, interviewer_type: draft.interviewer_type, items: draft.items };
  const url = draft.id
    ? `/jobs/${state.detail.job.id}/interview-reviews/${draft.id}`
    : `/jobs/${state.detail.job.id}/interview-reviews`;
  const response = await fetchJson(url, { method: draft.id ? "PATCH" : "POST", body: JSON.stringify(payload) });
  state.reviewDraft = response.review;
  return response.review;
}

async function handleReviewCreate(event) {
  event.preventDefault();
  await runAction(async () => {
    await saveReviewDraft();
    showToast("面试问答草稿已保存");
    await renderJobDetail(state.detail.candidate.id);
  });
}

async function handleReviewGenerate() {
  await runAction(async () => {
    const review = await saveReviewDraft();
    const response = await fetchJson(`/jobs/${state.detail.job.id}/interview-reviews/${review.id}/generate`, { method: "POST" });
    state.reviewDraft = response.review;
    showToast("整体面试复盘已生成");
    await renderJobDetail(state.detail.candidate.id);
  });
}

function recordsTabTemplate(detail) {
  if (!detail.job) return emptyState("确认岗位后开启面试记录", "确认进入正式投递后，可以开始记录每一轮真实面试。");
  const composer = state.reviewComposerOpen
    ? `<section class="review-composer-panel"><div class="review-split">${reviewEditorTemplate()}${reviewSummaryTemplate(currentReviewDraft())}</div></section>`
    : "";
  return `<div class="review-workspace">
    <section class="records-main">
      <div class="section-title review-list-title"><div><span class="label">面试准备</span><h3>历史复盘</h3></div><button class="primary-button" type="button" id="new-review">＋ 新建一轮面试</button></div>
      ${detail.reviews.length ? renderInterviewArtifacts(detail) : emptyState("还没有面试记录", "点击“新建一轮面试”开始记录面试官的问题、你的回答和备注。")}
    </section>
    ${composer}
  </div>`;
}

function renderInterviewArtifacts(detail) {
  return detail.reviews.map((item) => `
    <article class="artifact-card review-card">
      <div class="artifact-header"><div><span class="label">复盘</span><h3>${escapeHtml(item.round)} · ${escapeHtml(item.interviewer_type)}</h3></div><small>${formatDateTime(item.updated_at || item.created_at)}</small></div>
      <p>${item.result ? escapeHtml(item.result.summary) : "草稿尚未生成整体总结。"}</p>
      <div class="artifact-footer"><span class="pill status">${item.status === "generated" ? "已生成" : item.status === "stale" ? "待重新生成" : "草稿"}</span><button class="text-button" type="button" data-review-edit="${item.id}">继续编辑</button></div>
    </article>`).join("");
}

function stageTracker(currentStatus) {
  const terminal = ["拒绝", "放弃", "无反馈"].includes(currentStatus);
  const currentIndex = statusFlow.indexOf(currentStatus);
  return `
    <div class="stage-section">
      <div class="section-title"><div><span class="label">投递阶段</span><h3>${escapeHtml(currentStatus)}</h3></div></div>
      <div class="stage-tracker adventure-tracker ${terminal ? "terminal" : ""}">
        ${statusFlow.map((status, index) => `<div class="stage ${index < currentIndex ? "done" : index === currentIndex ? "current" : ""} ${["一面", "二面", "业务终面", "HR面"].includes(status) ? "boss-stage" : ""}"><span>${["一面", "二面", "业务终面", "HR面"].includes(status) ? "★" : ""}</span><small>${status}</small></div>`).join("")}
      </div>
      ${terminal ? `<p class="terminal-note">流程已结束：${escapeHtml(currentStatus)}</p>` : ""}
    </div>`;
}

function statusActionTemplate(job) {
  const options = allowedTransitions[job.current_status] || [];
  if (!options.length) return `<span class="pill status">流程已结束</span>`;
  return `<form id="status-form" class="status-form"><select name="current_status">${options.map((item) => `<option>${item}</option>`).join("")}</select><button class="primary-button" type="submit">更新进度</button></form>`;
}

function renderDashboardJobs(items, workspaceJobs) {
  if (!items.length) return emptyState("暂无岗位", "岗位进入对应阶段后会显示在这里。");
  return items.map((item) => {
    const workspaceJob = workspaceJobs.find((job) => job.job_id === item.id);
    return `<article class="stack-card clickable-card" data-candidate-link="${workspaceJob?.candidate_id || ""}"><header><div><h4>${escapeHtml(item.company)} · ${escapeHtml(item.job_title)}</h4><small>${escapeHtml(item.status)}</small></div><span class="pill priority-${item.priority.toLowerCase()}">${item.priority}</span></header><p>${escapeHtml(item.next_action || `匹配度 ${item.fit_score}`)}</p></article>`;
  }).join("");
}

function renderTodoItems(items = []) {
  if (!items.length) return emptyState("今天没有紧急待办", "可以继续补充岗位、整理复盘，或提前准备下一轮面试。");
  const typeLabel = { apply: "投递", interview: "面试", review: "复盘", followup: "跟进" };
  const detailTab = { apply: "info", interview: "progress", review: "records", followup: "info" };
  return items.map((item) => `
    <article class="todo-item clickable-card" data-candidate-link="${item.candidate_id}" data-detail-tab="${detailTab[item.type]}">
      <span class="todo-type todo-${item.type}">${typeLabel[item.type]}</span>
      <div><h4><span class="quest-label">关卡</span>${escapeHtml(item.title)} · ${escapeHtml(item.company)}</h4><p>${escapeHtml(item.job_title)} · ${escapeHtml(item.description)}</p></div>
      <div class="todo-meta"><span class="pill priority-${item.priority.toLowerCase()}">${item.priority}</span><small>${item.due_at ? formatDateTime(item.due_at) : "尽快处理"}</small></div>
    </article>`).join("");
}

function jobLibraryCard(item) {
  return `<article class="job-row clickable-card" data-candidate-link="${item.candidate_id}">
    <div class="job-main"><div class="title-with-pills"><h3>${escapeHtml(item.company)} · ${escapeHtml(item.job_title)}</h3><span class="pill priority-${item.priority.toLowerCase()}">${item.priority}</span></div><p>${escapeHtml(item.cities.join("、"))} · ${escapeHtml(item.job_directions.join("、"))}</p><div class="tag-list"><span>匹配度 ${item.fit_score}</span><span>${escapeHtml(item.recommendation)}</span></div></div>
    <div class="job-progress"><span class="pill status">${escapeHtml(item.current_status || "待确认")}</span><p>${escapeHtml(item.next_action || "等待人工确认")}</p><small>更新于 ${formatDateTime(item.updated_at)}</small></div>
    <button class="job-delete-button" type="button" data-delete-candidate="${item.candidate_id}" data-delete-company="${escapeAttribute(item.company)}">删除</button>
  </article>`;
}

function eventCard(event) {
  return `<article class="timeline-card"><div class="timeline-dot"></div><div><div class="artifact-header"><h3>${escapeHtml(event.round)} · ${escapeHtml(event.interviewer_type)}</h3><span class="pill status">${escapeHtml(event.result)}</span></div><p>${event.scheduled_at ? formatDateTime(event.scheduled_at) : "时间待定"}</p><small>${escapeHtml(event.notes || "暂无备注")}</small></div></article>`;
}

function submissionPanelTemplate(detail) {
  const submissions = detail.submissions || [];
  const resumes = detail.resumes || [];
  return `<section class="form-card submission-panel"><span class="label">投递记录</span><h3>实际投递的简历版本</h3>${resumes.length ? `<form id="submission-form" class="compact-form"><label><span>简历版本</span><select name="resume_version_id">${resumes.map((resume) => `<option value="${resume.id}">${escapeHtml(resume.name)}</option>`).join("")}</select></label><label><span>投递日期</span><input name="submitted_on" type="date" value="${new Date().toISOString().slice(0, 10)}" required /></label><label><span>投递渠道</span><input name="channel" placeholder="官网 / 内推 / 牛客" required /></label><label><span>链接或备注</span><input name="submission_url" placeholder="投递链接（选填）" /></label><button class="secondary-button" type="submit">保存投递记录</button></form>` : `<p class="muted">请先到“简历库”上传 PDF 简历。</p>`}${followupTimelineTemplate(detail.job, submissions)}<div class="submission-list">${submissions.map((submission) => `<div class="submission-item"><div><b>${escapeHtml(submission.resume_name)}</b><small>${escapeHtml(submission.submitted_on)} · ${escapeHtml(submission.channel)}</small></div><button class="text-button" type="button" data-submission-delete="${submission.id}">删除</button></div>`).join("") || ""}</div></section>`;
}

function followupTimelineTemplate(job, submissions) {
  if (!submissions.length) return "";
  const latest = submissions[0];
  const submittedAt = new Date(`${latest.submitted_on}T00:00:00`);
  const inactive = job.current_status !== "已投递";
  const steps = [[3, "检查状态"], [7, "建议跟进"], [14, "标记无反馈或放弃"]];
  return `<div class="followup-timeline"><span class="label">投递后跟进</span><p>最近一次投递：${escapeHtml(latest.submitted_on)}</p><div class="followup-steps">${steps.map(([days, label]) => {
    const due = new Date(submittedAt); due.setDate(due.getDate() + days);
    const state = inactive ? "stopped" : due <= new Date() ? "due" : "upcoming";
    return `<div class="followup-step ${state}"><b>第 ${days} 天</b><span>${label}</span><small>${due.toLocaleDateString("zh-CN", { month: "2-digit", day: "2-digit" })}</small></div>`;
  }).join("")}</div>${inactive ? `<small class="muted">当前已进入 ${escapeHtml(job.current_status)}，后续跟进节点已停止。</small>` : ""}</div>`;
}

function importModalTemplate() {
  return `<div class="modal-backdrop" id="import-modal" role="presentation">
    <section class="import-modal" role="dialog" aria-modal="true" aria-labelledby="import-modal-title">
      <div class="modal-header"><div><span class="label">新增岗位</span><h3 id="import-modal-title">快速录入岗位 JD</h3><p>粘贴岗位描述后，系统会自动解析并生成岗位卡片。</p></div><button class="modal-close" id="close-import-modal" type="button" aria-label="关闭">×</button></div>
      ${importFormTemplate()}
    </section>
  </div>`;
}

function deleteModalTemplate(candidate) {
  return `<div class="modal-backdrop" id="delete-modal" role="presentation">
    <section class="import-modal delete-modal" role="dialog" aria-modal="true" aria-labelledby="delete-modal-title">
      <div class="modal-header"><div><span class="label danger-label">危险操作</span><h3 id="delete-modal-title">永久删除岗位</h3><p>将删除岗位、面试日程、题库与复盘记录，且无法恢复。</p></div><button class="modal-close" id="close-delete-modal" type="button" aria-label="关闭">×</button></div>
      <form id="delete-job-form" class="compact-form"><label><span>输入公司名称“${escapeHtml(candidate.company)}”以确认</span><input id="delete-confirmation" autocomplete="off" placeholder="${escapeAttribute(candidate.company)}" /></label><div class="form-actions"><button class="text-button" id="cancel-delete-modal" type="button">取消</button><button class="danger-button" id="confirm-delete-button" type="submit" disabled>永久删除</button></div></form>
    </section>
  </div>`;
}

function importFormTemplate() {
  return `<form id="import-form" class="import-form"><label><span>来源</span><input name="source" value="manual" /></label><label><span>批次标签</span><input name="search_batch" placeholder="2026 秋招" /></label><label class="full-width"><span>岗位链接（选填）</span><input name="job_url" type="url" placeholder="https://example.com/job/123" /></label><label class="full-width"><span>岗位 JD</span><textarea name="job_text" rows="8" minlength="20" required placeholder="把岗位描述粘贴到这里..."></textarea></label><div class="form-actions"><button class="text-button" id="cancel-import-modal" type="button">取消</button><button class="primary-button" type="submit">提交并解析</button></div></form>`;
}

function closeImportModal() {
  state.importModalOpen = false;
  document.getElementById("import-modal")?.remove();
}

function closeDeleteModal() {
  state.deleteModalOpen = false;
  document.getElementById("delete-modal")?.remove();
}

function filterButton(value, label) {
  return `<button class="filter-button ${state.jobFilter === value ? "active" : ""}" data-job-filter="${value}">${label}</button>`;
}

function tabButton(value, label) {
  return `<button class="detail-tab ${state.detailTab === value ? "active" : ""}" data-detail-tab="${value}">${label}</button>`;
}

function metricCard(label, value) { return `<article class="metric-card"><span>${label}</span><strong>${value}</strong></article>`; }
function adventureProgressTemplate(progress) {
  return `<section class="adventure-card panel"><div class="adventure-mark">⚑</div><div class="adventure-copy"><span class="label">本周求职关卡</span><h3>Level ${progress.level} · 下一关正在开启</h3><p>完成投递、复盘和面试推进，收集你的求职金币。</p></div><div class="xp-block"><div><strong>${progress.experience} XP</strong><span>距离下一等级还差 ${progress.next_level_experience - progress.progress} XP</span></div><div class="xp-track"><i style="width:${progress.progress}%"></i></div></div><div class="adventure-stats"><span>◉ ${progress.coins} 金币</span><span>★ ${progress.active_bosses} 场 Boss 战</span></div><img class="adventure-guide" src="/static/assets/job-guide-pixel-v1.png" alt="求职小精灵" /></section>`;
}
function metricMini(label, value, className) { return `<article class="${className}"><span>${label}</span><strong>${value}</strong></article>`; }
function detailMetric(label, value) { return `<article><span>${label}</span><strong>${escapeHtml(String(value || "暂无"))}</strong></article>`; }
function listTemplate(items) { return items?.length ? `<ul class="detail-list">${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>` : `<p class="muted">暂无内容</p>`; }
function splitLines(value) { return value.split("\n").map((item) => item.trim()).filter(Boolean); }

function nextInterviewLabel(events) {
  const event = events.find((item) => item.result === "待进行");
  return event ? `${event.round} · ${event.scheduled_at ? formatMonthDay(event.scheduled_at) : "时间待定"}` : "暂无安排";
}

function emptyState(title, body) {
  return `<div class="empty-state"><h3>${escapeHtml(title)}</h3><p>${escapeHtml(body)}</p></div>`;
}

function formatDateTime(value) {
  if (!value) return "时间待定";
  return new Intl.DateTimeFormat("zh-CN", { timeZone: "Asia/Shanghai", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}
function formatMonthDay(value) { return value ? new Intl.DateTimeFormat("zh-CN", { timeZone: "Asia/Shanghai", month: "2-digit", day: "2-digit" }).format(new Date(value)) : "待定"; }
function formatTime(value) { return value ? new Intl.DateTimeFormat("zh-CN", { timeZone: "Asia/Shanghai", hour: "2-digit", minute: "2-digit" }).format(new Date(value)) : ""; }

function showToast(message, isError = false) {
  toast.textContent = message;
  toast.className = `toast visible ${isError ? "error" : ""}`;
  window.setTimeout(() => { toast.className = "toast"; }, 2800);
}

function renderError(error) {
  appView.innerHTML = `<section class="panel error-panel"><h2>页面加载失败</h2><p>${escapeHtml(error.message)}</p><button class="primary-button" id="retry-button">重试</button></section>`;
  document.getElementById("retry-button").addEventListener("click", route);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[character]);
}
function escapeAttribute(value) { return escapeHtml(value); }
