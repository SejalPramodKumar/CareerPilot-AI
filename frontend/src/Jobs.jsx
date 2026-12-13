
import { useEffect, useState } from "react";
import {
  getJobs,
  addJob,
  deleteJob,
  getJobSources,
  addJobSource,
  deleteJobSource,
  syncJobSources,
  getDiscoveredJobs,
  getGmailStatus,
  connectGmail,
  syncGmail,
} from "./api";

import "./Jobs.css";

const emptyForm = {
  title: "",
  company: "",
  location: "",
  description: "",
  application_url: "",
};

const emptySourceForm = {
  name: "",
  url: "",
  source_type: "website",
};

// Safely convert API responses into arrays.
function toArray(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.jobs)) return data.jobs;
  return [];
}

export default function Jobs() {
  // Manual jobs
  const [jobs, setJobs] = useState([]);

  // Automatically discovered jobs
  const [discoveredJobs, setDiscoveredJobs] = useState([]);

  // User-added websites
  const [sources, setSources] = useState([]);

  // Gmail connection status
  const [gmailConnected, setGmailConnected] = useState(false);

  // Form states
  const [form, setForm] = useState(emptyForm);
  const [sourceForm, setSourceForm] = useState(emptySourceForm);

  const [showForm, setShowForm] = useState(false);
  const [showSourceForm, setShowSourceForm] = useState(false);

  // UI states
  const [activeView, setActiveView] = useState("all");
  const [search, setSearch] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [syncing, setSyncing] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // Load all job-related information.
  async function loadData() {
    setLoading(true);
    setError("");

    try {
      const results = await Promise.allSettled([
        getJobs(),
        getDiscoveredJobs(),
        getJobSources(),
        getGmailStatus(),
      ]);

      const [manualResult, discoveredResult, sourcesResult, gmailResult] =
        results;

      if (manualResult.status === "fulfilled") {
        setJobs(toArray(manualResult.value));
      } else {
        throw manualResult.reason;
      }

      if (discoveredResult.status === "fulfilled") {
        setDiscoveredJobs(toArray(discoveredResult.value));
      }

      if (sourcesResult.status === "fulfilled") {
        setSources(toArray(sourcesResult.value));
      }

      if (gmailResult.status === "fulfilled") {
        setGmailConnected(
          Boolean(
            gmailResult.value?.connected ??
            gmailResult.value?.is_connected ??
            gmailResult.value?.is_active
          )
        );
      }
    } catch (err) {
      setError(err.message || "Unable to load jobs.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
  }, []);

  // Handle manual job form changes.
  function handleJobChange(event) {
    const { name, value } = event.target;

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  // Add a manually entered job.
  async function handleJobSubmit(event) {
    event.preventDefault();

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await addJob({
        ...form,
        title: form.title.trim(),
        company: form.company.trim() || "Not specified",
        location: form.location.trim() || "Not specified",
        application_url: form.application_url.trim() || null,
      });

      setForm(emptyForm);
      setShowForm(false);
      setSuccess("Job added successfully!");

      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // Delete a manually saved job.
  async function handleDeleteJob(jobId) {
    if (!window.confirm("Are you sure you want to delete this job?")) {
      return;
    }

    setError("");
    setSuccess("");

    try {
      await deleteJob(jobId);

      setJobs((previous) =>
        previous.filter((job) => job.id !== jobId)
      );

      setSuccess("Job deleted successfully.");
    } catch (err) {
      setError(err.message);
    }
  }

  // Handle website source form changes.
  function handleSourceChange(event) {
    const { name, value } = event.target;

    setSourceForm((previous) => ({
      ...previous,
      [name]: value,
    }));
  }

  // Add a website or job-feed source.
  async function handleAddSource(event) {
    event.preventDefault();

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await addJobSource({
        name: sourceForm.name.trim(),
        url: sourceForm.url.trim(),
        source_type: sourceForm.source_type,
      });

      setSourceForm(emptySourceForm);
      setShowSourceForm(false);
      setSuccess("Job source added successfully.");

      await loadData();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // Delete a website source.
  async function handleDeleteSource(sourceId) {
    if (!window.confirm("Remove this job source?")) {
      return;
    }

    setError("");

    try {
      await deleteJobSource(sourceId);

      setSources((previous) =>
        previous.filter((source) => source.id !== sourceId)
      );

      setSuccess("Job source removed.");
    } catch (err) {
      setError(err.message);
    }
  }

  // Synchronize jobs from all active website sources.
  async function handleWebsiteSync() {
    setSyncing(true);
    setError("");
    setSuccess("");

    try {
      const result = await syncJobSources();

      await loadData();

      setSuccess(
        `Website sync completed. ${result.jobs_added ?? 0} new jobs added.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  }

  // Start Gmail OAuth authorization.
  async function handleGmailConnect() {
    setError("");

    try {
      const result = await connectGmail();

      const authorizationUrl =
        result.authorization_url || result.url;

      if (!authorizationUrl) {
        throw new Error("Authorization URL was not returned by the server.");
      }

      window.location.assign(authorizationUrl);
    } catch (err) {
      setError(err.message);
    }
  }

  // Synchronize Gmail job-alert emails.
  async function handleGmailSync() {
    setSyncing(true);
    setError("");
    setSuccess("");

    try {
      const result = await syncGmail();

      await loadData();

      setSuccess(
        `Gmail sync completed. ${result.jobs_added ?? 0} new jobs added from ${result.emails_fetched ?? 0} emails.`
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setSyncing(false);
    }
  }

  // Combine manual and discovered jobs for display.
  const allJobs = [
    ...jobs.map((job) => ({
      ...job,
      display_source: job.source || "Manual",
      is_discovered: false,
    })),
    ...discoveredJobs.map((job) => ({
      ...job,
      display_source: job.source_name || "Discovered",
      is_discovered: true,
    })),
  ];

  // Apply search and selected view.
  const filteredJobs = allJobs.filter((job) => {
    const query = search.toLowerCase();

    const matchesSearch = [
      job.title,
      job.company,
      job.location,
      job.description,
    ].some((value) =>
      String(value || "").toLowerCase().includes(query)
    );

    const matchesView =
      activeView === "all" ||
      (activeView === "manual" && !job.is_discovered) ||
      (activeView === "discovered" && job.is_discovered);

    return matchesSearch && matchesView;
  });

  const skillsCount = allJobs.reduce(
    (total, job) => total + (job.skills?.length || 0),
    0
  );

  return (
    <div className="jobs-page">

      {/* Page heading */}
      <div className="jobs-heading">
        <div>
          <span className="section-eyebrow">CAREER OPPORTUNITIES</span>
          <h1>Discover Jobs</h1>
          <p>
            Discover opportunities from websites, Gmail alerts and manual entries.
          </p>
        </div>

        <button
          className="add-job-button"
          onClick={() => setShowForm(!showForm)}
        >
          {showForm ? "Close Form" : "+ Add Job"}
        </button>
      </div>

      {/* Summary cards */}
      <div className="jobs-stats">
        <div className="job-stat-card">
          <span className="job-stat-icon">▤</span>
          <div>
            <strong>{allJobs.length}</strong>
            <span>Total Jobs</span>
          </div>
        </div>

        <div className="job-stat-card">
          <span className="job-stat-icon">✦</span>
          <div>
            <strong>{discoveredJobs.length}</strong>
            <span>Discovered Jobs</span>
          </div>
        </div>

        <div className="job-stat-card">
          <span className="job-stat-icon">◎</span>
          <div>
            <strong>{skillsCount}</strong>
            <span>Skills Detected</span>
          </div>
        </div>
      </div>

      {error && <div className="jobs-alert error">{error}</div>}
      {success && <div className="jobs-alert success">{success}</div>}

      {/* Job source management */}
      <section className="job-source-section">
        <div className="jobs-list-heading">
          <div>
            <h2>Automatic Job Discovery</h2>
            <p>Connect your sources to collect job opportunities.</p>
          </div>

          <button
            className="add-job-button"
            onClick={() => setShowSourceForm(!showSourceForm)}
          >
            {showSourceForm ? "Close" : "+ Add Website"}
          </button>
        </div>

        {showSourceForm && (
          <form className="job-form" onSubmit={handleAddSource}>
            <div className="job-form-grid">
              <div className="job-field">
                <label>Source Name *</label>
                <input
                  name="name"
                  value={sourceForm.name}
                  onChange={handleSourceChange}
                  placeholder="e.g. Company Careers"
                  required
                />
              </div>

              <div className="job-field">
                <label>Website or Feed URL *</label>
                <input
                  type="url"
                  name="url"
                  value={sourceForm.url}
                  onChange={handleSourceChange}
                  placeholder="https://example.com/careers"
                  required
                />
              </div>

              <div className="job-field">
                <label>Source Type</label>
                <select
                  name="source_type"
                  value={sourceForm.source_type}
                  onChange={handleSourceChange}
                >
                  <option value="website">Website</option>
                  <option value="feed">RSS / Atom Feed</option>
                  <option value="json">JSON API</option>
                </select>
              </div>
            </div>

            <div className="job-form-footer">
              <span>
                Only accessible public pages and supported feeds can be synchronized.
              </span>

              <button type="submit" disabled={saving}>
                {saving ? "Adding..." : "Add Source"}
              </button>
            </div>
          </form>
        )}

        <div className="source-list">
          {sources.length === 0 ? (
            <p>No website sources added yet.</p>
          ) : (
            sources.map((source) => (
              <div className="source-item" key={source.id}>
                <div>
                  <strong>{source.name}</strong>
                  <p>{source.url}</p>
                  <span>
                    {source.is_active ? "Active" : "Inactive"}
                  </span>
                </div>

                <button
                  className="delete-job-button"
                  onClick={() => handleDeleteSource(source.id)}
                  title="Remove source"
                >
                  ×
                </button>
              </div>
            ))
          )}
        </div>

        <div className="source-actions">
          <button
            className="primary-button"
            onClick={handleWebsiteSync}
            disabled={syncing || sources.length === 0}
          >
            {syncing ? "Synchronizing..." : "↻ Sync Website Sources"}
          </button>

          <button
            className="primary-button"
            onClick={gmailConnected ? handleGmailSync : handleGmailConnect}
            disabled={syncing}
          >
            {gmailConnected
              ? syncing
                ? "Synchronizing..."
                : "↻ Sync Gmail Alerts"
              : "Connect Gmail"}
          </button>

          <span className="gmail-status">
            Gmail: {gmailConnected ? "Connected" : "Not connected"}
          </span>
        </div>
      </section>

      {/* Manual job form */}
      {showForm && (
        <form className="job-form" onSubmit={handleJobSubmit}>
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
                onChange={handleJobChange}
                placeholder="e.g. Software Engineer"
                required
              />
            </div>

            <div className="job-field">
              <label>Company</label>
              <input
                name="company"
                value={form.company}
                onChange={handleJobChange}
                placeholder="e.g. Google"
              />
            </div>

            <div className="job-field">
              <label>Location</label>
              <input
                name="location"
                value={form.location}
                onChange={handleJobChange}
                placeholder="e.g. Bengaluru / Remote"
              />
            </div>

            <div className="job-field">
              <label>Application URL</label>
              <input
                type="url"
                name="application_url"
                value={form.application_url}
                onChange={handleJobChange}
                placeholder="https://company.com/careers"
              />
            </div>
          </div>

          <div className="job-field">
            <label>Job Description *</label>
            <textarea
              name="description"
              value={form.description}
              onChange={handleJobChange}
              placeholder="Paste the job description..."
              rows={7}
              required
            />
          </div>

          <div className="job-form-footer">
            <span>Save a job to analyze it against your resume later.</span>

            <button type="submit" disabled={saving}>
              {saving ? "Saving..." : "Save Job"}
            </button>
          </div>
        </form>
      )}

      {/* Job list */}
      <div className="jobs-list-heading">
        <div>
          <h2>Your Opportunities</h2>
          <p>{allJobs.length} jobs in your workspace</p>
        </div>

        <input
          className="job-search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
          placeholder="Search jobs..."
        />
      </div>

      <div className="job-view-tabs">
        <button
          className={activeView === "all" ? "active" : ""}
          onClick={() => setActiveView("all")}
        >
          All Jobs
        </button>

        <button
          className={activeView === "manual" ? "active" : ""}
          onClick={() => setActiveView("manual")}
        >
          Manual Jobs
        </button>

        <button
          className={activeView === "discovered" ? "active" : ""}
          onClick={() => setActiveView("discovered")}
        >
          Discovered Jobs
        </button>
      </div>

      {loading ? (
        <div className="jobs-empty">
          <div className="jobs-loader" />
          <p>Loading your opportunities...</p>
        </div>
      ) : filteredJobs.length === 0 ? (
        <div className="jobs-empty">
          <div className="empty-job-icon">⌕</div>
          <h3>No matching jobs</h3>
          <p>
            Add a job manually or connect a source to discover opportunities.
          </p>
        </div>
      ) : (
        <div className="jobs-grid">
          {filteredJobs.map((job) => (
            <article className="job-card" key={`${job.is_discovered ? "discovered" : "manual"}-${job.id}`}>
              <div className="job-card-top">
                <div className="company-avatar">
                  {job.company?.charAt(0)?.toUpperCase() || "J"}
                </div>

                {!job.is_discovered && (
                  <button
                    className="delete-job-button"
                    onClick={() => handleDeleteJob(job.id)}
                    title="Delete job"
                  >
                    ×
                  </button>
                )}
              </div>

              <div className="job-card-content">
                <span className="job-source">
                  {job.display_source}
                </span>

                <h3>{job.title}</h3>
                <p className="job-company">{job.company}</p>

                <p className="job-location">
                  <span>⌖</span> {job.location || "Not specified"}
                </p>

                <p className="job-description">
                  {(job.description || "").length > 180
                    ? `${job.description.slice(0, 180)}...`
                    : job.description || "No description available."}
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
                  {job.discovered_at || job.created_at
                    ? new Date(
                        job.discovered_at || job.created_at
                      ).toLocaleDateString()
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
