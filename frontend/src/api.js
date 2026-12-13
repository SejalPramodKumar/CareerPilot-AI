
// Central API configuration
const API_BASE_URL = "/api";

// Get the currently logged-in user's token
function getToken() {
  return localStorage.getItem("access_token");
}

// Common API request handler
// Handles authentication, JSON responses, errors and file uploads.
async function apiRequest(endpoint, options = {}) {
  const token = getToken();

  const headers = {
    ...(options.body && !(options.body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };

  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  const text = await response.text();

  let data = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    throw new Error("Server returned an invalid response.");
  }

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem("access_token");
      window.dispatchEvent(new Event("auth-expired"));
    }

    throw new Error(
      data.detail || data.message || "Something went wrong."
    );
  }

  return data;
}

// Helper for query parameters
function queryString(params = {}) {
  const searchParams = new URLSearchParams();

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      searchParams.append(key, value);
    }
  });

  const query = searchParams.toString();
  return query ? `?${query}` : "";
}

// ==========================================
// AUTHENTICATION
// ==========================================

export async function registerUser(userData) {
  return apiRequest("/auth/register", {
    method: "POST",
    body: JSON.stringify(userData),
  });
}

export async function loginUser(credentials) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  });
}

export async function getCurrentUser() {
  return apiRequest("/auth/me");
}

export function logoutUser() {
  localStorage.removeItem("access_token");
  window.dispatchEvent(new Event("auth-expired"));
}

// ==========================================
// USER PROFILE AND PREFERENCES
// ==========================================

export async function getProfile() {
  return apiRequest("/profile");
}

export async function updateProfile(profileData) {
  return apiRequest("/profile", {
    method: "PUT",
    body: JSON.stringify(profileData),
  });
}

// ==========================================
// MANUAL JOBS
// ==========================================

export async function getJobs() {
  return apiRequest("/jobs");
}

export async function addJob(jobData) {
  return apiRequest("/jobs", {
    method: "POST",
    body: JSON.stringify(jobData),
  });
}

export async function updateJob(jobId, jobData) {
  return apiRequest(`/jobs/${jobId}`, {
    method: "PUT",
    body: JSON.stringify(jobData),
  });
}

export async function deleteJob(jobId) {
  return apiRequest(`/jobs/${jobId}`, {
    method: "DELETE",
  });
}

// ==========================================
// JOB SOURCES
// ==========================================

export async function getJobSources() {
  return apiRequest("/job-sources");
}

export async function addJobSource(sourceData) {
  return apiRequest("/job-sources", {
    method: "POST",
    body: JSON.stringify(sourceData),
  });
}

export async function deleteJobSource(sourceId) {
  return apiRequest(`/job-sources/${sourceId}`, {
    method: "DELETE",
  });
}

export async function syncJobSources() {
  return apiRequest("/job-sources/sync", {
    method: "POST",
  });
}

// ==========================================
// DISCOVERED JOBS
// ==========================================

export async function getDiscoveredJobs(params = {}) {
  return apiRequest(`/discovered-jobs${queryString(params)}`);
}

export async function getDiscoveredJob(jobId) {
  return apiRequest(`/discovered-jobs/${jobId}`);
}

// ==========================================
// GMAIL INTEGRATION
// ==========================================

export async function getGmailStatus() {
  return apiRequest("/gmail/status");
}

export async function connectGmail() {
  return apiRequest("/gmail/connect");
}

export async function syncGmail() {
  return apiRequest("/gmail/sync", {
    method: "POST",
  });
}

export async function disconnectGmail() {
  return apiRequest("/gmail/disconnect", {
    method: "POST",
  });
}

// ==========================================
// NOTIFICATIONS
// ==========================================

export async function getNotifications() {
  return apiRequest("/notifications");
}

export async function markNotificationRead(notificationId) {
  return apiRequest(`/notifications/${notificationId}/read`, {
    method: "PATCH",
  });
}

// ==========================================
// RESUME MANAGEMENT
// ==========================================

export async function getResumes() {
  return apiRequest("/resumes");
}

export async function uploadResume(file) {
  const formData = new FormData();
  formData.append("file", file);

  return apiRequest("/resumes", {
    method: "POST",
    body: formData,
  });
}

export async function deleteResume(resumeId) {
  return apiRequest(`/resumes/${resumeId}`, {
    method: "DELETE",
  });
}

export async function getResumeVersions(resumeId) {
  return apiRequest(`/resumes/${resumeId}/versions`);
}

// ==========================================
// RESUME ANALYSIS
// ==========================================

export async function analyzeResume(analysisData) {
  return apiRequest("/resume-analysis", {
    method: "POST",
    body: JSON.stringify(analysisData),
  });
}

export async function getResumeAnalyses() {
  return apiRequest("/resume-analyses");
}

export async function getResumeAnalysis(analysisId) {
  return apiRequest(`/resume-analyses/${analysisId}`);
}

// ==========================================
// AI ANALYSIS CHAT
// ==========================================

export async function sendAnalysisMessage(analysisId, message) {
  return apiRequest(`/resume-analyses/${analysisId}/chat`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export async function getAnalysisChatHistory(analysisId) {
  return apiRequest(`/resume-analyses/${analysisId}/chat`);
}

export async function getAnalysisConversations() {
  return apiRequest("/resume-analyses/conversations");
}
