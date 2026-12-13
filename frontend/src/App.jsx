
import { useState } from "react";
import {
  registerUser,
  loginUser,
  logoutUser,
} from "./api";

import Preferences from "./Preferences";
import Jobs from "./Jobs";
import "./App.css";

function App() {
  const [isLoggedIn, setIsLoggedIn] = useState(
    !!localStorage.getItem("access_token")
  );

  const [isLogin, setIsLogin] = useState(true);
  const [activeTab, setActiveTab] = useState("Overview");

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleAuth(e) {
    e.preventDefault();
    setMessage("");
    setLoading(true);

    try {
      if (isLogin) {
        const data = await loginUser({ email, password });

        localStorage.setItem("access_token", data.access_token);
        setIsLoggedIn(true);
      } else {
        const data = await registerUser({
          name,
          email,
          password,
        });

        setMessage(data.message + " Please log in.");
        setIsLogin(true);
      }
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    logoutUser();
    setIsLoggedIn(false);
    setActiveTab("Overview");
    setMessage("");
  }

  if (!isLoggedIn) {
    return (
      <div className="auth-page">
        <div className="auth-background-glow"></div>

        <div className="auth-card">
          <div className="brand-logo">
            <span className="brand-icon">✦</span>
            CareerPilot<span>AI</span>
          </div>

          <div className="auth-heading">
            <span className="eyebrow">YOUR CAREER. YOUR FUTURE.</span>
            <h1>
              Navigate your
              <br />
              <span>next opportunity.</span>
            </h1>
            <p>
              Discover relevant jobs, understand your skill gaps
              and build a stronger career with AI.
            </p>
          </div>

          <div className="auth-tabs">
            <button
              className={isLogin ? "active" : ""}
              onClick={() => {
                setIsLogin(true);
                setMessage("");
              }}
            >
              Sign In
            </button>

            <button
              className={!isLogin ? "active" : ""}
              onClick={() => {
                setIsLogin(false);
                setMessage("");
              }}
            >
              Create Account
            </button>
          </div>

          <form onSubmit={handleAuth}>
            {!isLogin && (
              <div className="form-group">
                <label>Full Name</label>
                <input
                  type="text"
                  placeholder="Enter your name"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  minLength={2}
                  required
                />
              </div>
            )}

            <div className="form-group">
              <label>Email Address</label>
              <input
                type="email"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="form-group">
              <label>Password</label>
              <input
                type="password"
                placeholder="Minimum 8 characters"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={8}
                required
              />
            </div>

            <button
              className="primary-button auth-submit"
              type="submit"
              disabled={loading}
            >
              {loading
                ? "Please wait..."
                : isLogin
                ? "Sign In to CareerPilot →"
                : "Create My Account →"}
            </button>
          </form>

          {message && <div className="auth-message">{message}</div>}

          <div className="auth-footer">
            Intelligent career discovery, made personal.
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <div className="brand-logo sidebar-brand">
          <span className="brand-icon">✦</span>
          CareerPilot<span>AI</span>
        </div>

        <div className="sidebar-label">WORKSPACE</div>

        {[
          { name: "Overview", icon: "◈" },
          { name: "Discover Jobs", icon: "⌕" },
          { name: "My Preferences", icon: "⚙" },
          { name: "Resume Analysis", icon: "▤" },
        ].map((item) => (
          <button
            key={item.name}
            className={`nav-item ${
              activeTab === item.name ? "selected" : ""
            }`}
            onClick={() => setActiveTab(item.name)}
          >
            <span>{item.icon}</span>
            {item.name}
          </button>
        ))}

        <div className="sidebar-bottom">
          <div className="sidebar-tip">
            <span>✧</span>
            <h4>Your next opportunity starts here.</h4>
            <p>Keep your profile updated to discover better matches.</p>
          </div>

          <button className="logout-button" onClick={handleLogout}>
            ↗ Sign Out
          </button>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="topbar-caption">CAREER WORKSPACE</span>
            <h2>{activeTab}</h2>
          </div>

          <div className="profile-avatar">
            {email ? email.charAt(0).toUpperCase() : "U"}
          </div>
        </header>

        {activeTab === "Overview" && (
          <section className="dashboard-content">
            <div className="welcome-banner">
              <div>
                <span className="eyebrow">YOUR CAREER JOURNEY</span>
                <h1>Discover opportunities that move you forward.</h1>
                <p>
                  Your personal assistant for finding jobs and
                  building a career that matches your skills.
                </p>

                <button
                  className="primary-button"
                  onClick={() => setActiveTab("Discover Jobs")}
                >
                  Explore Opportunities →
                </button>
              </div>

              <div className="welcome-art">✦</div>
            </div>

            <div className="section-heading">
              <div>
                <h2>Your workspace</h2>
                <p>Everything you need for your next career move.</p>
              </div>
            </div>

            <div className="stats-grid">
              <div className="stat-card">
                <div className="stat-icon purple">⌕</div>
                <span>Job Discovery</span>
                <h3>Explore</h3>
                <p>Find opportunities from different sources.</p>
              </div>

              <div className="stat-card">
                <div className="stat-icon cyan">◎</div>
                <span>Profile Preferences</span>
                <h3>Personalize</h3>
                <p>Tell us which roles and skills matter to you.</p>
              </div>

              <div className="stat-card">
                <div className="stat-icon pink">✧</div>
                <span>Resume Intelligence</span>
                <h3>Analyze</h3>
                <p>Understand how well your resume fits a job.</p>
              </div>
            </div>

            <div className="section-heading">
              <div>
                <h2>Get started</h2>
                <p>Complete these steps to personalize your experience.</p>
              </div>
            </div>

            <div className="quick-actions">
              <button
                className="action-card"
                onClick={() => setActiveTab("My Preferences")}
              >
                <span>⚙</span>
                <div>
                  <h3>Set your preferences</h3>
                  <p>Choose your domains, roles and skills.</p>
                </div>
                <span className="action-arrow">→</span>
              </button>

              <button
                className="action-card"
                onClick={() => setActiveTab("Discover Jobs")}
              >
                <span>⌕</span>
                <div>
                  <h3>Discover jobs</h3>
                  <p>Start exploring opportunities.</p>
                </div>
                <span className="action-arrow">→</span>
              </button>
            </div>
          </section>
        )}

        {activeTab === "My Preferences" && <Preferences />}

       {activeTab === "Discover Jobs" && <Jobs />}

        {activeTab === "Resume Analysis" && (
          <section className="placeholder-section">
            <div className="placeholder-icon">✧</div>
            <span className="eyebrow">RESUME INTELLIGENCE</span>
            <h1>Make your resume work smarter.</h1>
            <p>
              Resume upload, skill extraction, job matching
              and improvement suggestions will be available here.
            </p>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
