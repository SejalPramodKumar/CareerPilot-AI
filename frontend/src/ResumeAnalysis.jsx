
import { useEffect, useState } from "react";
import {
  getResumes,
  uploadResume,
  deleteResume,
  getResumeAnalyses,
  analyzeResume,
  getJobs,
  getDiscoveredJobs,
  sendAnalysisMessage,
  getAnalysisChatHistory,
} from "./api";
import "./ResumeAnalysis.css";

// Safely converts different API response formats into an array.
function getItems(response) {
  if (Array.isArray(response)) return response;
  return response?.items || response?.jobs || response?.resumes || response?.analyses || [];
}

// Displays a list of skills in a reusable section.
function SkillList({ title, skills, emptyMessage }) {
  return (
    <div className="analysis-skill-section">
      <h4>{title}</h4>
      {skills?.length ? (
        <div className="analysis-skill-list">
          {skills.map((skill, index) => (
            <span className="analysis-skill-tag" key={`${skill}-${index}`}>
              {skill}
            </span>
          ))}
        </div>
      ) : (
        <p className="analysis-muted">{emptyMessage}</p>
      )}
    </div>
  );
}

export default function ResumeAnalysis() {
  const [resumes, setResumes] = useState([]);
  const [jobs, setJobs] = useState([]);
  const [analyses, setAnalyses] = useState([]);

  const [selectedResume, setSelectedResume] = useState("");
  const [selectedJob, setSelectedJob] = useState("");

  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [currentAnalysis, setCurrentAnalysis] = useState(null);

  // Chat state for asking questions about the selected analysis.
  const [messages, setMessages] = useState([]);
  const [chatInput, setChatInput] = useState("");
  const [sendingMessage, setSendingMessage] = useState(false);

  // Load resumes, jobs and previous analyses belonging to the logged-in user.
  async function loadData() {
    setLoading(true);
    setError("");

    try {
      const results = await Promise.allSettled([
        getResumes(),
        getJobs(),
        getDiscoveredJobs(),
        getResumeAnalyses(),
      ]);

      if (results[0].status === "fulfilled") {
        const resumeItems = getItems(results[0].value);
        setResumes(resumeItems);

        if (!selectedResume && resumeItems.length) {
          const defaultResume = resumeItems.find((item) => item.is_default);
          setSelectedResume(String(defaultResume?.id || resumeItems[0].id));
        }
      }

      const manualJobs =
        results[1].status === "fulfilled"
          ? getItems(results[1].value)
          : [];

      const discoveredJobs =
        results[2].status === "fulfilled"
          ? getItems(results[2].value)
          : [];

      setJobs([
        ...manualJobs.map((job) => ({
          ...job,
          job_type: "manual",
        })),
        ...discoveredJobs.map((job) => ({
          ...job,
          job_type: "discovered",
        })),
      ]);

      if (results[3].status === "fulfilled") {
        setAnalyses(getItems(results[3].value));
      }
    } catch (err) {
      setError(err.message || "Unable to load resume data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadData();
    // Initial load when the page is opened.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Upload a PDF or DOCX resume.
  async function handleUpload(event) {
    const file = event.target.files?.[0];
    if (!file) return;

    setUploading(true);
    setError("");
    setSuccess("");

    try {
      const result = await uploadResume(file);
      setSuccess("Resume uploaded successfully.");
      await loadData();

      if (result?.id) {
        setSelectedResume(String(result.id));
      }
    } catch (err) {
      setError(err.message || "Resume upload failed.");
    } finally {
      setUploading(false);
      event.target.value = "";
    }
  }

  // Delete only the resume selected by the user.
  async function handleDeleteResume(resumeId) {
    const confirmed = window.confirm(
      "Are you sure you want to delete this resume?"
    );

    if (!confirmed) return;

    try {
      await deleteResume(resumeId);

      if (String(selectedResume) === String(resumeId)) {
        setSelectedResume("");
      }

      setSuccess("Resume deleted.");
      setCurrentAnalysis(null);
      setMessages([]);
      await loadData();
    } catch (err) {
      setError(err.message || "Unable to delete resume.");
    }
  }

  // Analyze the selected resume against the selected job.
  async function handleAnalyze() {
    if (!selectedResume || !selectedJob) {
      setError("Please select both a resume and a job.");
      return;
    }

    setAnalyzing(true);
    setError("");
    setSuccess("");
    setMessages([]);

    try {
      const job = jobs.find(
        (item) => String(item.id) === String(selectedJob)
      );

      // The backend currently supports manual jobs through its
      // resume analysis service. Discovered-job support will be
      // enabled in the backend integration step.
      if (job?.job_type === "discovered") {
        setError(
          "Please select a manually added job for now. Discovered-job analysis will be connected in the next integration step."
        );
        return;
      }

      const result = await analyzeResume({
        resume_id: Number(selectedResume),
        job_id: Number(selectedJob),
      });

      const analysis = result?.analysis || result;
      setCurrentAnalysis(analysis);
      setSuccess("Resume analysis completed.");

      await loadData();
    } catch (err) {
      setError(err.message || "Resume analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  // Open a previous analysis from the analysis history.
  async function openAnalysis(analysis) {
    setCurrentAnalysis(analysis);
    setMessages([]);

    try {
      const history = await getAnalysisChatHistory(analysis.id);
      setMessages(getItems(history));
    } catch {
      // An empty chat history is acceptable for a new conversation.
    }
  }

  // Send a question to the AI assistant about this analysis.
  async function handleSendMessage(event) {
    event.preventDefault();

    const question = chatInput.trim();
    if (!question || !currentAnalysis || sendingMessage) return;

    setSendingMessage(true);
    setChatInput("");
    setError("");

    const temporaryMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: question,
    };

    setMessages((previous) => [...previous, temporaryMessage]);

    try {
      const response = await sendAnalysisMessage(
        currentAnalysis.id,
        question
      );

      const answer =
        response?.answer ||
        response?.content ||
        response?.message ||
        "I could not generate an answer.";

      setMessages((previous) => [
        ...previous,
        {
          id: `answer-${Date.now()}`,
          role: "assistant",
          content: answer,
        },
      ]);
    } catch (err) {
      setError(err.message || "Unable to send your question.");
    } finally {
      setSendingMessage(false);
    }
  }

  // Support different response formats from the analysis service.
  const findings = currentAnalysis?.findings || {};

  const matchedSkills =
    findings.matched_skills ||
    findings.matchedSkills ||
    [];

  const missingSkills =
    findings.missing_skills ||
    findings.missingSkills ||
    [];

  const suggestions =
    findings.suggestions ||
    findings.improvement_suggestions ||
    [];

  if (loading) {
    return (
      <div className="resume-analysis-page">
        <div className="analysis-loading">Loading resume workspace...</div>
      </div>
    );
  }

  return (
    <div className="resume-analysis-page">
      <div className="resume-analysis-header">
        <div>
          <p className="analysis-eyebrow">CAREER INTELLIGENCE</p>
          <h1>Resume Analysis</h1>
          <p>
            Understand how your resume aligns with a job and identify
            areas you can improve.
          </p>
        </div>

        <label className="resume-upload-button">
          {uploading ? "Uploading..." : "+ Upload Resume"}
          <input
            type="file"
            accept=".pdf,.docx"
            onChange={handleUpload}
            disabled={uploading}
            hidden
          />
        </label>
      </div>

      {error && <div className="analysis-alert error">{error}</div>}
      {success && <div className="analysis-alert success">{success}</div>}

      <div className="resume-analysis-stats">
        <div className="analysis-stat-card">
          <span>Total Resumes</span>
          <strong>{resumes.length}</strong>
        </div>

        <div className="analysis-stat-card">
          <span>Available Jobs</span>
          <strong>{jobs.length}</strong>
        </div>

        <div className="analysis-stat-card">
          <span>Previous Analyses</span>
          <strong>{analyses.length}</strong>
        </div>
      </div>

      <section className="resume-workspace-card">
        <div className="analysis-section-heading">
          <div>
            <h2>Start a New Analysis</h2>
            <p>Select the exact resume and job you want to compare.</p>
          </div>
        </div>

        <div className="analysis-selection-grid">
          <div className="analysis-field">
            <label htmlFor="resume-select">Select Resume</label>
            <select
              id="resume-select"
              value={selectedResume}
              onChange={(event) => setSelectedResume(event.target.value)}
            >
              <option value="">Choose a resume</option>
              {resumes.map((resume) => (
                <option key={resume.id} value={resume.id}>
                  {resume.file_name || resume.filename}
                  {resume.is_default ? " (Default)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="analysis-field">
            <label htmlFor="job-select">Select Job</label>
            <select
              id="job-select"
              value={selectedJob}
              onChange={(event) => setSelectedJob(event.target.value)}
            >
              <option value="">Choose a job</option>
              {jobs.map((job) => (
                <option
                  key={`${job.job_type}-${job.id}`}
                  value={job.id}
                >
                  {job.title} - {job.company}
                  {job.job_type === "discovered" ? " (Discovered)" : ""}
                </option>
              ))}
            </select>
          </div>
        </div>

        <button
          className="analysis-primary-button"
          onClick={handleAnalyze}
          disabled={analyzing || !resumes.length || !jobs.length}
        >
          {analyzing ? "Analyzing Resume..." : "Analyze Resume"}
        </button>

        {!resumes.length && (
          <p className="analysis-muted">
            Upload your first resume to get started.
          </p>
        )}

        {!jobs.length && (
          <p className="analysis-muted">
            Add a job in Discover Jobs before starting an analysis.
          </p>
        )}
      </section>

      <section className="resume-workspace-card">
        <div className="analysis-section-heading">
          <div>
            <h2>My Resumes</h2>
            <p>Manage the resumes uploaded to your account.</p>
          </div>
        </div>

        {resumes.length ? (
          <div className="resume-file-list">
            {resumes.map((resume) => (
              <div className="resume-file-item" key={resume.id}>
                <div className="resume-file-icon">PDF</div>

                <div className="resume-file-info">
                  <strong>{resume.file_name || resume.filename}</strong>
                  <span>
                    Uploaded{" "}
                    {resume.uploaded_at
                      ? new Date(resume.uploaded_at).toLocaleDateString()
                      : "recently"}
                  </span>
                </div>

                {resume.is_default && (
                  <span className="resume-default-label">Default</span>
                )}

                <button
                  className="resume-delete-button"
                  onClick={() => handleDeleteResume(resume.id)}
                >
                  Delete
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="analysis-empty-state">
            No resumes uploaded yet.
          </div>
        )}
      </section>

      {currentAnalysis && (
        <section className="resume-workspace-card">
          <div className="analysis-section-heading">
            <div>
              <p className="analysis-eyebrow">ANALYSIS REPORT</p>
              <h2>
                {currentAnalysis.job_title || "Resume Analysis"}
              </h2>
              <p>{currentAnalysis.company || "Selected company"}</p>
            </div>

            <span className="analysis-readiness-label">
              {currentAnalysis.readiness_label || "Review completed"}
            </span>
          </div>

          <p className="analysis-summary">
            {currentAnalysis.summary ||
              "Your resume analysis is ready. Review the findings below."}
          </p>

          <div className="analysis-findings-grid">
            <SkillList
              title="Matched Skills"
              skills={matchedSkills}
              emptyMessage="No matched skills were identified."
            />

            <SkillList
              title="Missing / Not Evidenced"
              skills={missingSkills}
              emptyMessage="No missing skills were identified."
            />
          </div>

          <div className="analysis-skill-section">
            <h4>Improvement Suggestions</h4>

            {suggestions.length ? (
              <ul className="analysis-suggestions">
                {suggestions.map((suggestion, index) => (
                  <li key={index}>
                    {typeof suggestion === "string"
                      ? suggestion
                      : suggestion.message || suggestion.description}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="analysis-muted">
                No additional suggestions are available.
              </p>
            )}
          </div>

          <div className="analysis-chat-section">
            <h3>Ask About Your Analysis</h3>
            <p>
              Ask questions about your resume, the job requirements,
              or how to improve your application.
            </p>

            <div className="analysis-chat-messages">
              {messages.map((message, index) => (
                <div
                  key={message.id || index}
                  className={`analysis-chat-message ${
                    message.role === "user" ? "user" : "assistant"
                  }`}
                >
                  <span>
                    {message.role === "user" ? "You" : "CareerPilot AI"}
                  </span>
                  <p>{message.content}</p>
                </div>
              ))}

              {sendingMessage && (
                <div className="analysis-muted">AI is preparing an answer...</div>
              )}

              {!messages.length && (
                <div className="analysis-muted">
                  Start by asking a question about this analysis.
                </div>
              )}
            </div>

            <form
              className="analysis-chat-form"
              onSubmit={handleSendMessage}
            >
              <input
                value={chatInput}
                onChange={(event) => setChatInput(event.target.value)}
                placeholder="Ask a question about your resume..."
                disabled={sendingMessage}
              />

              <button
                type="submit"
                disabled={sendingMessage || !chatInput.trim()}
              >
                Send
              </button>
            </form>
          </div>
        </section>
      )}

      <section className="resume-workspace-card">
        <div className="analysis-section-heading">
          <div>
            <h2>Analysis History</h2>
            <p>Open an earlier report to review its findings and chat.</p>
          </div>
        </div>

        {analyses.length ? (
          <div className="resume-file-list">
            {analyses.map((analysis) => (
              <button
                className="analysis-history-item"
                key={analysis.id}
                onClick={() => openAnalysis(analysis)}
              >
                <span>
                  <strong>{analysis.job_title || "Job Analysis"}</strong>
                  <small>{analysis.company || "Company not specified"}</small>
                </span>

                <span>
                  {analysis.created_at
                    ? new Date(analysis.created_at).toLocaleDateString()
                    : "View report"}
                </span>
              </button>
            ))}
          </div>
        ) : (
          <div className="analysis-empty-state">
            Your completed analyses will appear here.
          </div>
        )}
      </section>
    </div>
  );
}
