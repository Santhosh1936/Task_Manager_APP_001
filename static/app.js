const state = {
  token: localStorage.getItem("task_manager_token") || "",
  user: null,
  projects: [],
  currentProjectId: null,
  currentProject: null,
};

const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");
const loginTab = document.getElementById("login-tab");
const signupTab = document.getElementById("signup-tab");
const loginForm = document.getElementById("login-form");
const signupForm = document.getElementById("signup-form");
const authMessage = document.getElementById("auth-message");
const appMessage = document.getElementById("app-message");

document.addEventListener("DOMContentLoaded", init);

function init() {
  bindAuthTabs();
  bindForms();

  if (state.token) {
    bootstrapApp().catch(() => showAuth());
  } else {
    showAuth();
  }
}

function bindAuthTabs() {
  loginTab.addEventListener("click", () => {
    loginTab.classList.add("active");
    signupTab.classList.remove("active");
    loginForm.classList.remove("hidden");
    signupForm.classList.add("hidden");
    authMessage.textContent = "";
  });

  signupTab.addEventListener("click", () => {
    signupTab.classList.add("active");
    loginTab.classList.remove("active");
    signupForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
    authMessage.textContent = "";
  });
}

function bindForms() {
  loginForm.addEventListener("submit", handleLogin);
  signupForm.addEventListener("submit", handleSignup);
  document.getElementById("project-form").addEventListener("submit", handleCreateProject);
  document.getElementById("member-form").addEventListener("submit", handleAddMember);
  document.getElementById("task-form").addEventListener("submit", handleCreateTask);
  document.getElementById("refresh-btn").addEventListener("click", bootstrapApp);
  document.getElementById("reload-project-btn").addEventListener("click", () => loadProjectDetails(state.currentProjectId));
  document.getElementById("task-filter-status").addEventListener("change", renderProjectTasks);
  document.getElementById("logout-btn").addEventListener("click", logout);
}

async function handleLogin(event) {
  event.preventDefault();
  authMessage.textContent = "Logging in...";
  const formData = new FormData(event.currentTarget);

  try {
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(formData)),
      includeAuth: false,
    });
    applyAuth(data);
    await bootstrapApp();
  } catch (error) {
    authMessage.textContent = error.message;
  }
}

async function handleSignup(event) {
  event.preventDefault();
  authMessage.textContent = "Creating your account...";
  const formData = new FormData(event.currentTarget);

  try {
    const data = await apiFetch("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(Object.fromEntries(formData)),
      includeAuth: false,
    });
    applyAuth(data);
    await bootstrapApp();
  } catch (error) {
    authMessage.textContent = error.message;
  }
}

function applyAuth(data) {
  state.token = data.access_token;
  state.user = data.user;
  localStorage.setItem("task_manager_token", state.token);
}

async function bootstrapApp() {
  showApp();
  appMessage.textContent = "Loading workspace...";

  const [user, projects, dashboard] = await Promise.all([
    apiFetch("/api/me"),
    apiFetch("/api/projects"),
    apiFetch("/api/dashboard"),
  ]);

  state.user = user;
  state.projects = projects;
  document.getElementById("welcome-text").textContent = `${user.name} (${user.email})`;
  renderProjects();
  renderDashboard(dashboard);

  if (state.projects.length > 0) {
    if (!state.currentProjectId || !state.projects.some((project) => project.id === state.currentProjectId)) {
      state.currentProjectId = state.projects[0].id;
    }
    await loadProjectDetails(state.currentProjectId);
  } else {
    clearProjectPanel();
  }

  appMessage.textContent = "Workspace ready.";
}

function showAuth() {
  authView.classList.remove("hidden");
  appView.classList.add("hidden");
}

function showApp() {
  authView.classList.add("hidden");
  appView.classList.remove("hidden");
}

function logout() {
  localStorage.removeItem("task_manager_token");
  state.token = "";
  state.user = null;
  state.projects = [];
  state.currentProjectId = null;
  state.currentProject = null;
  showAuth();
}

function renderProjects() {
  const projectList = document.getElementById("project-list");
  document.getElementById("project-count").textContent = state.projects.length;
  projectList.innerHTML = "";

  if (state.projects.length === 0) {
    projectList.innerHTML = `<p class="muted">No projects yet. Create one to get started.</p>`;
    return;
  }

  for (const project of state.projects) {
    const card = document.createElement("button");
    card.type = "button";
    card.className = `project-card ${project.id === state.currentProjectId ? "active" : ""}`;
    card.innerHTML = `
      <h4>${escapeHtml(project.name)}</h4>
      <p class="muted">${escapeHtml(project.description || "No description")}</p>
      <div class="task-tags">
        <span class="pill">${formatRole(project.current_role)}</span>
        <span class="pill neutral">${project.summary.total_tasks} tasks</span>
        <span class="pill neutral">${project.summary.overdue_tasks} overdue</span>
      </div>
    `;
    card.addEventListener("click", async () => {
      state.currentProjectId = project.id;
      renderProjects();
      await loadProjectDetails(project.id);
    });
    projectList.appendChild(card);
  }
}

function renderDashboard(dashboard) {
  document.getElementById("stat-projects").textContent = dashboard.total_projects;
  document.getElementById("stat-total-tasks").textContent = dashboard.total_tasks;
  document.getElementById("stat-progress").textContent = dashboard.in_progress_tasks;
  document.getElementById("stat-overdue").textContent = dashboard.overdue_tasks;

  const myTaskList = document.getElementById("my-task-list");
  myTaskList.innerHTML = "";

  if (dashboard.my_tasks.length === 0) {
    myTaskList.innerHTML = `<p class="muted">No tasks assigned yet.</p>`;
    return;
  }

  for (const task of dashboard.my_tasks) {
    const card = document.createElement("div");
    card.className = "task-card";
    card.innerHTML = `
      <h4>${escapeHtml(task.title)}</h4>
      <div class="task-tags">
        <span class="pill">${formatStatus(task.status)}</span>
        <span class="pill neutral">${escapeHtml(task.project_name)}</span>
        <span class="pill neutral">${formatPriority(task.priority)}</span>
      </div>
      <p class="muted">${task.due_date ? `Due ${task.due_date}` : "No due date"}</p>
    `;
    myTaskList.appendChild(card);
  }
}

async function loadProjectDetails(projectId) {
  if (!projectId) {
    clearProjectPanel();
    return;
  }

  appMessage.textContent = "Loading project details...";
  const project = await apiFetch(`/api/projects/${projectId}`);
  state.currentProject = project;
  state.currentProjectId = project.id;

  document.getElementById("project-title").textContent = project.name;
  document.getElementById("project-role").textContent = formatRole(project.current_role);
  document.getElementById("project-description").textContent = project.description || "No description provided.";
  document.getElementById("project-due").textContent = project.due_date ? `Due ${project.due_date}` : "No due date";
  document.getElementById("project-task-summary").textContent =
    `${project.summary.completed_tasks}/${project.summary.total_tasks} completed`;
  document.getElementById("member-count").textContent = project.members.length;

  renderMembers();
  renderTaskAssigneeOptions();
  renderProjectTasks();
  toggleAdminControls(project.current_role === "admin");
  appMessage.textContent = `Viewing ${project.name}`;
}

function clearProjectPanel() {
  state.currentProject = null;
  document.getElementById("project-title").textContent = "Select a project";
  document.getElementById("project-role").textContent = "No role";
  document.getElementById("project-description").textContent = "Create a project from the sidebar to get started.";
  document.getElementById("project-due").textContent = "No due date";
  document.getElementById("project-task-summary").textContent = "0 tasks";
  document.getElementById("member-count").textContent = "0";
  document.getElementById("member-list").innerHTML = `<p class="muted">No team members yet.</p>`;
  document.getElementById("project-task-list").innerHTML = `<p class="muted">No tasks yet.</p>`;
  document.getElementById("task-assignee").innerHTML = `<option value="">Unassigned</option>`;
  toggleAdminControls(false);
}

function renderMembers() {
  const memberList = document.getElementById("member-list");
  memberList.innerHTML = "";

  if (!state.currentProject || state.currentProject.members.length === 0) {
    memberList.innerHTML = `<p class="muted">No team members yet.</p>`;
    return;
  }

  for (const member of state.currentProject.members) {
    const card = document.createElement("div");
    card.className = "member-card";
    card.innerHTML = `
      <strong>${escapeHtml(member.name)}</strong>
      <p class="muted">${escapeHtml(member.email)}</p>
      <span class="pill">${formatRole(member.role)}</span>
    `;
    memberList.appendChild(card);
  }
}

function renderTaskAssigneeOptions() {
  const assigneeSelect = document.getElementById("task-assignee");
  assigneeSelect.innerHTML = `<option value="">Unassigned</option>`;

  if (!state.currentProject) {
    return;
  }

  for (const member of state.currentProject.members) {
    const option = document.createElement("option");
    option.value = member.user_id;
    option.textContent = `${member.name} (${formatRole(member.role)})`;
    assigneeSelect.appendChild(option);
  }
}

function renderProjectTasks() {
  const taskList = document.getElementById("project-task-list");
  taskList.innerHTML = "";

  if (!state.currentProject) {
    taskList.innerHTML = `<p class="muted">Select a project to view tasks.</p>`;
    return;
  }

  const filterValue = document.getElementById("task-filter-status").value;
  const filteredTasks = state.currentProject.tasks.filter((task) => filterValue === "all" || task.status === filterValue);

  if (filteredTasks.length === 0) {
    taskList.innerHTML = `<p class="muted">No tasks match the selected filter.</p>`;
    return;
  }

  for (const task of filteredTasks) {
    const canDelete = state.currentProject.current_role === "admin";
    const isAssignedToUser = task.assignee_id === state.user.id;
    const canUpdateStatus = canDelete || isAssignedToUser;

    const card = document.createElement("div");
    card.className = "task-card";
    card.innerHTML = `
      <div class="section-head">
        <h4>${escapeHtml(task.title)}</h4>
        <span class="pill">${formatStatus(task.status)}</span>
      </div>
      <p class="muted">${escapeHtml(task.description || "No description")}</p>
      <div class="task-tags">
        <span class="pill neutral">${formatPriority(task.priority)}</span>
        <span class="pill neutral">${task.assignee_name ? `Assigned to ${escapeHtml(task.assignee_name)}` : "Unassigned"}</span>
        <span class="pill neutral">${task.due_date ? `Due ${task.due_date}` : "No due date"}</span>
        <span class="pill neutral">Created by ${escapeHtml(task.creator_name || "Unknown")}</span>
      </div>
      <div class="task-actions">
        <select data-task-status="${task.id}" ${canUpdateStatus ? "" : "disabled"}>
          <option value="todo" ${task.status === "todo" ? "selected" : ""}>To Do</option>
          <option value="in_progress" ${task.status === "in_progress" ? "selected" : ""}>In Progress</option>
          <option value="done" ${task.status === "done" ? "selected" : ""}>Done</option>
        </select>
        ${canDelete ? `<button type="button" class="ghost-btn" data-delete-task="${task.id}">Delete</button>` : ""}
      </div>
    `;
    taskList.appendChild(card);
  }

  taskList.querySelectorAll("[data-task-status]").forEach((select) => {
    select.addEventListener("change", async (event) => {
      const taskId = event.currentTarget.getAttribute("data-task-status");
      try {
        await apiFetch(`/api/tasks/${taskId}`, {
          method: "PATCH",
          body: JSON.stringify({ status: event.currentTarget.value }),
        });
        await refreshCurrentProject();
      } catch (error) {
        appMessage.textContent = error.message;
      }
    });
  });

  taskList.querySelectorAll("[data-delete-task]").forEach((button) => {
    button.addEventListener("click", async (event) => {
      const taskId = event.currentTarget.getAttribute("data-delete-task");
      try {
        await apiFetch(`/api/tasks/${taskId}`, { method: "DELETE" });
        await refreshCurrentProject();
      } catch (error) {
        appMessage.textContent = error.message;
      }
    });
  });
}

async function handleCreateProject(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const formData = new FormData(form);
  appMessage.textContent = "Creating project...";

  try {
    await apiFetch("/api/projects", {
      method: "POST",
      body: JSON.stringify(cleanPayload(formData)),
    });
    form.reset();
    await bootstrapApp();
  } catch (error) {
    appMessage.textContent = error.message;
  }
}

async function handleAddMember(event) {
  event.preventDefault();
  if (!state.currentProjectId) {
    appMessage.textContent = "Create or select a project first.";
    return;
  }

  const form = event.currentTarget;
  const formData = new FormData(form);
  appMessage.textContent = "Adding member...";

  try {
    await apiFetch(`/api/projects/${state.currentProjectId}/members`, {
      method: "POST",
      body: JSON.stringify(cleanPayload(formData)),
    });
    form.reset();
    await refreshCurrentProject();
  } catch (error) {
    appMessage.textContent = error.message;
  }
}

async function handleCreateTask(event) {
  event.preventDefault();
  if (!state.currentProjectId) {
    appMessage.textContent = "Create or select a project first.";
    return;
  }

  const form = event.currentTarget;
  const formData = new FormData(form);
  const payload = cleanPayload(formData);
  if (payload.assignee_id) {
    payload.assignee_id = Number(payload.assignee_id);
  }

  appMessage.textContent = "Creating task...";

  try {
    await apiFetch(`/api/projects/${state.currentProjectId}/tasks`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    form.reset();
    document.getElementById("task-assignee").value = "";
    await refreshCurrentProject();
  } catch (error) {
    appMessage.textContent = error.message;
  }
}

async function refreshCurrentProject() {
  await Promise.all([loadProjectDetails(state.currentProjectId), refreshSidebarAndDashboard()]);
}

async function refreshSidebarAndDashboard() {
  const [projects, dashboard] = await Promise.all([apiFetch("/api/projects"), apiFetch("/api/dashboard")]);
  state.projects = projects;
  renderProjects();
  renderDashboard(dashboard);
}

function toggleAdminControls(isAdmin) {
  document.getElementById("member-form").querySelectorAll("input, select, button").forEach((element) => {
    element.disabled = !isAdmin;
  });
}

async function apiFetch(url, options = {}) {
  const { includeAuth = true, ...fetchOptions } = options;
  const headers = {
    "Content-Type": "application/json",
    ...(fetchOptions.headers || {}),
  };

  if (includeAuth && state.token) {
    headers.Authorization = `Bearer ${state.token}`;
  }

  const response = await fetch(url, {
    ...fetchOptions,
    headers,
  });

  if (response.status === 204) {
    return null;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401) {
      logout();
    }
    throw new Error(data.detail || "Something went wrong");
  }

  return data;
}

function cleanPayload(formData) {
  const payload = Object.fromEntries(formData.entries());
  Object.keys(payload).forEach((key) => {
    if (payload[key] === "") {
      delete payload[key];
    }
  });
  return payload;
}

function formatRole(role) {
  return role === "admin" ? "Admin" : "Member";
}

function formatStatus(status) {
  if (status === "in_progress") return "In Progress";
  if (status === "done") return "Done";
  return "To Do";
}

function formatPriority(priority) {
  return `${priority.charAt(0).toUpperCase()}${priority.slice(1)} Priority`;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
