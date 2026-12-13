
import { useEffect, useState } from "react";
import "./Jobs.css";

const API_URL = "/api";

function getToken() {
  return localStorage.getItem("access_token");
}

async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${getToken()}`,
      ...options.headers,
    },
  });

  const text = await response.text();
  let data = {};

  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    throw new Error("Invalid response from server.");
  }

  if (!response.ok) {
    if (response.status === 401) {
      localStorage.removeItem("access_token");
    }

    throw new Error(data.detail || "Something went wrong.");
  }

  return data;
}

const emptyForm = {
  title: "",
  company: "",
  location: "",
  description: "",
  application_url: "",
  source: "Manual",
};

export default function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [showForm, setShowForm] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");

  async function loadJobs() {
    setLoading(true);
    setError("");

    try {
      const data = await apiRequest("/jobs");
      setJobs(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadJobs();
  }, []);

  function handleChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await apiRequest("/jobs", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          company: form.company.trim() || "Not specified",
          location: form.location.trim() || "Not specified",
          application_url: form.application_url.trim() || null,
        }),
      });

      setForm(emptyForm);
      setShowForm(false);
      setSuccess("Job added successfully!");
      await loadJobs();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(jobId) {
    const confirmed = window.confirm(
      "Are you sure you want to delete this job?"
    );

    if (!confirmed) return;

    setError("");
    setSuccess("");

    try {
      await apiRequest(`/jobs/${jobId}`, {
        method: "DELETE",
      });

      setJobs((previous) =>
        previous.filter((job) => job.id !== jobId)
      );

      setSuccess("Job deleted successfully.");
    } catch (err) {
      setError(err.message);
    }
  }

  const filteredJobs = jobs.filter((job) => {
    const query = search.toLowerCase();

    return (
      job.title.toLowerCase().includes(query) ||
      job.company.toLowerCase().includes(query) ||
      job.location.toLowerCase().includes(query)
    );
  });

  return (
    <div className="jobs-page">
      <div className="jobs-heading">
        <div>
          <span className="section-eyebrow">CAREER OPPORTUNITIES</span>
          <h1>Discover Jobs</h1>
          <p>
            Collect opportunities and organize your job search in one place.
          </p>
        </div>

        <button
          className="add-job-button"
          onClick={() => {
            setShowForm(!showForm);
            setError("");
            setSuccess("");
          }}
        >
          {showForm ? "Close Form" : "+ Add Job"}
        </button>
      </div>

      <div className="jobs-stats">
        <div className="job-stat-card">
          <span className="job-stat-icon">▤</span>
          <div>
            <strong>{jobs.length}</strong>
            <span>Saved Jobs</span>
          </div>
        </div>

        <div className="job-stat-card">
          <span className="job-stat-icon">✦</span>
          <div>
            <strong>
              {jobs.reduce(
                (total, job) => total + (job.skills?.length || 0),
                0
              )}
            </strong>
            <span>Skills Detected</span>
          </div>
        </div>
      </div>

      {error && <div className="jobs-alert error">{error}</div>}
      {success && <div className="jobs-alert success">{success}</div>}

      {showForm && (
        <form className="job-form" onSubmit={handleSubmit}>
          <div className="job-form-heading">
            <div>
              <h2>Add a new opportunity</h2>
              <p>Enter the job details below.</p>
            </div>
          </div>

          <div className="job-form-grid">
            <div className="job-field">
              <label>Job Title *</label>
              <input
                name="title"
                value={form.title}
                onChange={handleChange}
                placeholder="e.g. Software Engineer"
                minLength={2}
                maxLength={250}
                required
              />
            </div>

            <div className="job-field">
              <label>Company</label>
              <input
                name="company"
                value={form.company}
                onChange={handleChange}
                placeholder="e.g. Google"
                maxLength={250}
              />
            </div>

            <div className="job-field">
              <label>Location</label>
              <input
                name="location"
                value={form.location}
                onChange={handleChange}
                placeholder="e.g. Bengaluru / Remote"
                maxLength={250}
              />
            </div>

            <div className="job-field">
              <label>Application URL</label>
              <input
                type="url"
                name="application_url"
                value={form.application_url}
                onChange={handleChange}
                placeholder="https://company.com/careers/..."
              />
            </div>
          </div>

          <div className="job-field">
            <label>Job Description *</label>
            <textarea
              name="description"
              value={form.description}
              onChange={handleChange}
              placeholder="Paste the complete job description here..."
              rows={7}
              minLength={10}
              required
            />
          </div>

          <div className="job-form-footer">
            <span>Skills will be extracted automatically.</span>

            <button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Job"}
            </button>
          </div>
        </form>
      )}

      <div className="jobs-list-heading">
        <div>
          <h2>Your Opportunities</h2>
          <p>{jobs.length} jobs saved in your workspace</p>
        </div>

        <input
          className="job-search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search jobs..."
        />
      </div>

      {loading ? (
        <div className="jobs-empty">
          <div className="jobs-loader" />
          <p>Loading your opportunities...</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="jobs-empty">
          <div className="empty-job-icon">⌕</div>
          <h3>{jobs.length ? "No matching jobs" : "No jobs added yet"}</h3>
          <p>
            {jobs.length
              ? "Try searching with another title, company or location."
              : "Start building your personal job collection by adding your first opportunity."}
          </p>

          {!jobs.length && (
            <button
              className="add-job-button"
              onClick={() => setShowForm(true)}
            >
              + Add Your First Job
            </button>
          )}
        </div>
      ) : (
        <div className="jobs-grid">
          {filteredJobs.map((job) => (
            <article className="job-card" key={job.id}>
              <div className="job-card-top">
                <div className="company-avatar">
                  {job.company?.charAt(0)?.toUpperCase() || "J"}
                </div>

                <button
                  className="delete-job-button"
                  onClick={() => handleDelete(job.id)}
                  title="Delete job"
                  aria-label={`Delete ${job.title}`}
                >
                  ×
                </button>
              </div>

              <div className="job-card-content">
                <span className="job-source">{job.source || "Manual"}</span>
                <h3>{job.title}</h3>
                <p className="job-company">{job.company}</p>

                <p className="job-location">
                  <span>⌖</span> {job.location}
                </p>

                <p className="job-description">
                  {job.description.length > 180
                    ? `${job.description.slice(0, 180)}...`
                    : job.description}
                </p>

                <div className="job-skills">
                  {job.skills?.length > 0 ? (
                    job.skills.slice(0, 6).map((skill) => (
                      <span key={skill}>{skill}</span>
                    ))
                  ) : (
                    <span>No skills detected</span>
                  )}
                </div>
              </div>

              <div className="job-card-footer">
                <span>
                  {job.created_at
                    ? new Date(job.created_at).toLocaleDateString()
                    : "Recently added"}
                </span>

                {job.application_url ? (
                  <a
                    href={job.application_url}
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Apply Now ↗
                  </a>
                ) : (
                  <span className="no-link">No application link</span>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
