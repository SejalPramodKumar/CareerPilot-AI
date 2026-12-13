
import { useEffect, useState } from "react";
import { getProfile, updateProfile } from "./api";
import "./Preferences.css";

const domainOptions = [
  "Software Engineering",
  "AI / Machine Learning",
  "Data Science",
  "Web Development",
  "Cybersecurity",
  "Cloud Computing",
  "DevOps",
  "Product Management",
];

const roleOptions = [
  "Software Engineer",
  "Frontend Developer",
  "Backend Developer",
  "Full Stack Developer",
  "Machine Learning Engineer",
  "Data Analyst",
  "Data Scientist",
  "DevOps Engineer",
];

const employmentOptions = ["Full-time", "Part-time", "Internship", "Contract"];

function Preferences() {
  const [domains, setDomains] = useState([]);
  const [roles, setRoles] = useState([]);
  const [skills, setSkills] = useState("");
  const [locations, setLocations] = useState("");
  const [experience, setExperience] = useState("Fresher");
  const [education, setEducation] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [employmentTypes, setEmploymentTypes] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("");

  useEffect(() => {
    async function loadProfile() {
      try {
        const profile = await getProfile();

        setDomains(profile.preferred_domains || []);
        setRoles(profile.preferred_roles || []);
        setSkills((profile.skills || []).join(", "));
        setLocations((profile.locations || []).join(", "));
        setExperience(profile.experience_level || "Fresher");
        setEducation(profile.education || "");
        setMinSalary(profile.min_salary ?? "");
        setEmploymentTypes(profile.preferred_employment_types || []);
      } catch (error) {
        setMessage(error.message);
        setMessageType("error");
      } finally {
        setLoading(false);
      }
    }

    loadProfile();
  }, []);

  function toggleItem(item, list, setList) {
    setList(
      list.includes(item)
        ? list.filter((value) => value !== item)
        : [...list, item]
    );
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setMessage("");

    try {
      await updateProfile({
        preferred_domains: domains,
        preferred_roles: roles,
        skills: skills.split(",").map((s) => s.trim()).filter(Boolean),
        locations: locations.split(",").map((s) => s.trim()).filter(Boolean),
        experience_level: experience,
        education,
        min_salary: minSalary === "" ? null : Number(minSalary),
        preferred_employment_types: employmentTypes,
      });

      setMessage("Your career preferences have been saved successfully.");
      setMessageType("success");
    } catch (error) {
      setMessage(error.message);
      setMessageType("error");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return <div className="preferences-loading">Loading your career preferences...</div>;
  }

  return (
    <section className="preferences-page">
      <div className="preferences-header">
        <div>
          <span className="eyebrow">PERSONALIZATION</span>
          <h1>Build your career profile</h1>
          <p>
            Tell CareerPilot what you're looking for.
            We'll use these details to discover relevant opportunities.
          </p>
        </div>
        <div className="preferences-header-icon">✧</div>
      </div>

      <form className="preferences-form" onSubmit={handleSubmit}>
        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">01</span>
            <div>
              <h3>Career domains</h3>
              <p>Which industries or technology areas interest you?</p>
            </div>
          </div>
          <div className="preference-options">
            {domainOptions.map((item) => (
              <button
                type="button"
                key={item}
                className={`preference-chip ${domains.includes(item) ? "active" : ""}`}
                onClick={() => toggleItem(item, domains, setDomains)}
              >
                <span>{domains.includes(item) ? "✓" : "+"}</span>
                {item}
              </button>
            ))}
          </div>
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">02</span>
            <div>
              <h3>Preferred job roles</h3>
              <p>Select the positions you want to apply for.</p>
            </div>
          </div>
          <div className="preference-options">
            {roleOptions.map((item) => (
              <button
                type="button"
                key={item}
                className={`preference-chip ${roles.includes(item) ? "active" : ""}`}
                onClick={() => toggleItem(item, roles, setRoles)}
              >
                <span>{roles.includes(item) ? "✓" : "+"}</span>
                {item}
              </button>
            ))}
          </div>
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">03</span>
            <div>
              <h3>Your technical skills</h3>
              <p>Add skills separated by commas.</p>
            </div>
          </div>
          <input
            className="preference-input"
            value={skills}
            onChange={(e) => setSkills(e.target.value)}
            placeholder="Java, Python, React, SQL"
          />
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">04</span>
            <div>
              <h3>Preferred locations</h3>
              <p>Choose cities or mention remote opportunities.</p>
            </div>
          </div>
          <input
            className="preference-input"
            value={locations}
            onChange={(e) => setLocations(e.target.value)}
            placeholder="Bangalore, Pune, Hyderabad, Remote"
          />
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">05</span>
            <div>
              <h3>Experience and education</h3>
              <p>Help us identify opportunities matching your background.</p>
            </div>
          </div>
          <div className="preference-fields">
            <div>
              <label>Experience level</label>
              <select
                className="preference-input"
                value={experience}
                onChange={(e) => setExperience(e.target.value)}
              >
                <option>Fresher</option>
                <option>0-1 years</option>
                <option>1-3 years</option>
                <option>3-5 years</option>
                <option>5+ years</option>
              </select>
            </div>
            <div>
              <label>Education</label>
              <input
                className="preference-input"
                value={education}
                onChange={(e) => setEducation(e.target.value)}
                placeholder="B.Tech, M.Tech, MCA..."
              />
            </div>
          </div>
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">06</span>
            <div>
              <h3>Minimum expected salary (annual)</h3>
              <p>Enter your minimum expected annual salary in INR.</p>
            </div>
          </div>
          <input
            className="preference-input"
            type="number"
            min="0"
            value={minSalary}
            onChange={(e) => setMinSalary(e.target.value)}
            placeholder="Example: 500000"
          />
        </div>

        <div className="preference-section">
          <div className="preference-title">
            <span className="preference-number">07</span>
            <div>
              <h3>Employment type</h3>
              <p>Select the types of opportunities you prefer.</p>
            </div>
          </div>
          <div className="preference-options">
            {employmentOptions.map((item) => (
              <button
                type="button"
                key={item}
                className={`preference-chip ${employmentTypes.includes(item) ? "active" : ""}`}
                onClick={() => toggleItem(item, employmentTypes, setEmploymentTypes)}
              >
                <span>{employmentTypes.includes(item) ? "✓" : "+"}</span>
                {item}
              </button>
            ))}
          </div>
        </div>

        {message && (
          <div className={`preference-message ${messageType}`}>
            {message}
          </div>
        )}

        <div className="preference-submit">
          <p>Your preferences can be updated anytime.</p>
          <button type="submit" className="primary-button" disabled={saving}>
            {saving ? "Saving..." : "Save My Preferences →"}
          </button>
        </div>
      </form>
    </section>
  );
}

export default Preferences;
