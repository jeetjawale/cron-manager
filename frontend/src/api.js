import axios from "axios";

// In dev, Vite proxies /api → http://localhost:5000, so no CORS issues.
// In prod, set VITE_API_URL to your backend URL (e.g. http://myserver:5000).
const BASE = import.meta.env.VITE_API_URL
  ? `${import.meta.env.VITE_API_URL}/api`
  : "/api";

const api = axios.create({ baseURL: BASE });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("cm_token");
  if (token) config.headers["Authorization"] = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem("cm_token");
      localStorage.removeItem("cm_user");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);

// Nodes
export const getNodes = () => api.get("/nodes/");
export const createNode = (d) => api.post("/nodes/", d);
export const updateNode = (id, d) => api.put(`/nodes/${id}`, d);
export const deleteNode = (id) => api.delete(`/nodes/${id}`);
export const testNode = (id) => api.post(`/nodes/${id}/test`);

// Auth
export const loginUser = (d) => api.post("/auth/login", d);
export const registerUser = (d) => api.post("/auth/register", d);
export const getMe = () => api.get("/auth/me");
export const getUsers = () => api.get("/auth/users");
export const deleteUser = (id) => api.delete(`/auth/users/${id}`);

// Jobs
export const getJobs = (tag) =>
  api.get("/jobs/", { params: tag ? { tag } : {} });
export const createJob = (d) => api.post("/jobs/", d);
export const updateJob = (id, d) => api.put(`/jobs/${id}`, d);
export const deleteJob = (id) => api.delete(`/jobs/${id}`);
export const toggleJob = (id) => api.post(`/jobs/${id}/toggle`);
export const runJobNow = (id, params = {}) => api.post(`/jobs/${id}/run`, null, { params });
export const getAllTags = () => api.get("/jobs/tags");
export const bulkAction = (action, ids) =>
  api.post("/jobs/bulk", { action, ids });

// Executions
export const searchExecutions = (params) => api.get("/executions/", { params });
export const getJobExecutions = (id) => api.get(`/executions/job/${id}`);

// AI
export const generateCron = (text) => api.post("/ai/cron", { text });

// Status
export const getAllStatus = () => api.get("/status/jobs");
export const getBadgeUrl = (id) => `${BASE}/status/badge/${id}`;

// Backup
export const exportBackup = () => api.get("/backup/export");
export const importBackup = (d) => api.post("/backup/import", d);

// Webhooks
export const generateWebhook = (id) => api.post(`/webhooks/generate/${id}`);
export const revokeWebhook = (id) => api.delete(`/webhooks/revoke/${id}`);

// Analytics
export const getAnalyticsSummary = () => api.get("/analytics/summary");
export const getRunsPerHour = () => api.get("/analytics/runs_per_hour");
export const getRunsPerDay = () => api.get("/analytics/runs_per_day");
export const getJobStats = () => api.get("/analytics/job_stats");
export const getRecentFailures = () => api.get("/analytics/recent_failures");
export const getSparkline = (id) => api.get(`/analytics/sparkline/${id}`);

// Pipelines
export const getPipelines = () => api.get("/pipelines/");
export const createPipeline = (d) => api.post("/pipelines/", d);
export const updatePipeline = (id, d) => api.put(`/pipelines/${id}`, d);
export const deletePipeline = (id) => api.delete(`/pipelines/${id}`);
export const runPipeline = (id) => api.post(`/pipelines/${id}/run`);
export const getPipelineRuns = (id) => api.get(`/pipelines/${id}/runs`);

export const updateUserRole = (id, role) =>
  api.put(`/auth/users/${id}/role`, { role });
export const checkCommand = (command) =>
  api.post("/jobs/check-command", { command });

export const completeOnboarding = () => api.post("/auth/onboarding/complete");
export const resetOnboarding = (uid) =>
  api.post(`/auth/onboarding/reset/${uid}`);
export const logoutUser = () => api.post("/auth/logout");

// Notification settings
export const getNotificationSettings = () => api.get("/auth/me/notifications");
export const updateNotificationSettings = (d) => api.put("/auth/me/notifications", d);
