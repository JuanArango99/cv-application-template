#!/usr/bin/env python3
"""Local browser-based editor for instructions/master_profile_data.json.

Zero external dependencies (Python 3 stdlib only). Lets non-technical users
fill in their Master Profile via simple form fields, sync cv/sections/, and
compile their Master CV PDF in one click.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
PROFILE_JSON = ROOT_DIR / "instructions" / "master_profile_data.json"
EXAMPLE_JSON = ROOT_DIR / "instructions" / "master_profile_data.example.json"
SYNC_SCRIPT = ROOT_DIR / "scripts" / "sync_master.py"
BUILD_SCRIPT = ROOT_DIR / "build.sh"
NEW_COMPANY_SCRIPT = ROOT_DIR / "new_company.sh"


def _strip_placeholders(obj: Any) -> Any:
    """Recursively clear '<...>' placeholder strings from example JSON."""
    if isinstance(obj, str):
        s = obj.strip()
        return "" if (s.startswith("<") and s.endswith(">")) or "<yourhandle>" in s else obj
    if isinstance(obj, list):
        cleaned = [_strip_placeholders(x) for x in obj]
        return [x for x in cleaned if x not in ("", {}, [])]
    if isinstance(obj, dict):
        return {k: _strip_placeholders(v) for k, v in obj.items()}
    return obj


def load_profile_data() -> dict[str, Any]:
    """Load master_profile_data.json if present, else a clean empty skeleton."""
    if PROFILE_JSON.is_file():
        with PROFILE_JSON.open("r", encoding="utf-8") as f:
            return json.load(f)
    if EXAMPLE_JSON.is_file():
        with EXAMPLE_JSON.open("r", encoding="utf-8") as f:
            return _strip_placeholders(json.load(f))
    return {"personal_info": {}, "education": [], "experience": [], "projects": [], "skills": {}}


def resolve_master_pdf() -> Path | None:
    """Return the compiled Master CV PDF path if present in output/."""
    out_dir = ROOT_DIR / "output"
    if not out_dir.is_dir():
        return None
    pdfs = sorted(out_dir.glob("*_CV.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    return pdfs[0] if pdfs else None


def save_and_sync(data: dict[str, Any]) -> str:
    """Write master_profile_data.json and regenerate cv/sections/*.tex."""
    PROFILE_JSON.parent.mkdir(parents=True, exist_ok=True)
    PROFILE_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, str(SYNC_SCRIPT), str(PROFILE_JSON)],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "sync_master.py failed")
    marker = ROOT_DIR / "cv" / "sections" / ".synced_from_json"
    marker.touch()
    return proc.stdout.strip()


def build_master_cv() -> tuple[bool, str, str | None]:
    """Run ./build.sh cv and return (ok, output_log, pdf_filename)."""
    proc = subprocess.run(
        ["bash", str(BUILD_SCRIPT), "cv"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    pdf = resolve_master_pdf()
    return proc.returncode == 0, combined, (pdf.name if pdf else None)


def sanitize_company_dir(company_name: str) -> str:
    """Match new_company.sh directory sanitization."""
    return re.sub(r"[^a-z0-9]+", "_", company_name.lower()).strip("_")


def resolve_company_cv_pdf(dir_name: str) -> Path | None:
    """Return the compiled company CV PDF path if present."""
    out_dir = ROOT_DIR / "companies" / dir_name / "output"
    if not out_dir.is_dir():
        return None
    pdfs = sorted(out_dir.glob("*_CV_*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    return pdfs[0] if pdfs else None


def build_tailored_cv(company_name: str, tailored: dict[str, Any]) -> tuple[bool, str, str, str | None]:
    """Initialize company folder if needed, write tailored.json, and compile PDF."""
    dir_name = sanitize_company_dir(company_name)
    if not dir_name:
        return False, "", "Please enter a valid company name.", None

    comp_dir = ROOT_DIR / "companies" / dir_name
    if not comp_dir.is_dir():
        init_proc = subprocess.run(
            ["bash", str(NEW_COMPANY_SCRIPT), company_name.strip()],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
        )
        if init_proc.returncode != 0:
            return False, dir_name, (init_proc.stdout + "\n" + init_proc.stderr).strip(), None

    tailored_path = comp_dir / "tailored.json"
    tailored_path.write_text(json.dumps(tailored, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    proc = subprocess.run(
        ["bash", str(BUILD_SCRIPT), dir_name],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    combined = (proc.stdout + "\n" + proc.stderr).strip()
    pdf = resolve_company_cv_pdf(dir_name)
    return proc.returncode == 0, dir_name, combined, (pdf.name if pdf else None)


HTML_PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Master CV Profile Editor</title>
<style>
  :root {
    --bg: #f6f8fb; --card: #ffffff; --ink: #172030; --muted: #5b667a;
    --border: #dde3ee; --accent: #1d4ed8; --accent-hover: #1e40af;
    --ok-bg: #ecfdf5; --ok-ink: #065f46; --err-bg: #fef2f2; --err-ink: #991b1b;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: var(--bg); color: var(--ink); line-height: 1.45;
  }
  header {
    position: sticky; top: 0; z-index: 10; background: #fff;
    border-bottom: 1px solid var(--border); padding: 14px 20px;
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
  }
  header h1 { margin: 0; font-size: 18px; }
  header p { margin: 2px 0 0; font-size: 13px; color: var(--muted); }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  button, .btn-link {
    border: 1px solid var(--border); background: #fff; color: var(--ink);
    padding: 9px 14px; border-radius: 8px; font-size: 13.5px; font-weight: 600;
    cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 6px;
  }
  button:hover, .btn-link:hover { background: #f1f5f9; }
  button.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
  button.primary:hover { background: var(--accent-hover); }
  button.danger { color: #b91c1c; border-color: #fecaca; background: #fff5f5; padding: 5px 10px; font-size: 12px; }
  button.small { padding: 6px 11px; font-size: 12.5px; }
  main { max-width: 920px; margin: 22px auto 60px; padding: 0 16px; }
  #status {
    display: none; margin-bottom: 16px; padding: 12px 14px; border-radius: 8px;
    font-size: 13.5px; white-space: pre-wrap;
  }
  #status.ok { display: block; background: var(--ok-bg); color: var(--ok-ink); border: 1px solid #a7f3d0; }
  #status.err { display: block; background: var(--err-bg); color: var(--err-ink); border: 1px solid #fecaca; }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px 20px; margin-bottom: 16px;
  }
  .card-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; gap: 10px; }
  .card-head h2 { margin: 0; font-size: 16px; }
  .hint { font-size: 12.5px; color: var(--muted); margin: 0 0 12px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
  label { display: block; font-size: 12.5px; font-weight: 600; color: #334155; margin-bottom: 4px; }
  input, textarea {
    width: 100%; padding: 8px 10px; border: 1px solid var(--border); border-radius: 7px;
    font: inherit; font-size: 13.5px; background: #fff;
  }
  input:focus, textarea:focus { outline: 2px solid #93c5fd; border-color: var(--accent); }
  textarea { min-height: 78px; resize: vertical; }
  .subcard {
    border: 1px solid var(--border); border-radius: 9px; padding: 14px;
    margin-bottom: 12px; background: #fafcff;
  }
  .subcard-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
  .subcard-top strong { font-size: 13.5px; color: var(--muted); }
  .tip-box {
    background: #eff6ff; border: 1px solid #bfdbfe; color: #1e3a8a;
    border-radius: 10px; padding: 14px 16px; font-size: 13.5px;
  }
  .tabs { display: flex; gap: 6px; margin-top: 8px; }
  .tab {
    padding: 7px 14px; border-radius: 8px; border: 1px solid var(--border);
    background: #f8fafc; color: var(--muted); font-size: 13.5px; font-weight: 600; cursor: pointer;
  }
  .tab.active { background: var(--accent); color: #fff; border-color: var(--accent); }
  .badge {
    display: inline-block; padding: 2px 7px; border-radius: 999px;
    font-size: 11px; font-weight: 700; background: #dbeafe; color: #1e40af; margin-left: 6px;
  }
  .check-row { display: flex; align-items: flex-start; gap: 8px; margin: 6px 0; font-size: 13.5px; }
  .check-row input[type="checkbox"] { width: auto; margin-top: 3px; }
  code { background: rgba(15,23,42,0.07); padding: 1px 5px; border-radius: 4px; font-size: 12.5px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>CV Generator</h1>
    <p>1. Save your Master Profile once &rarr; 2. Tailor a CV for each job description.</p>
    <div class="tabs">
      <button type="button" id="tabMasterBtn" class="tab active" onclick="switchTab('master')">1. Master Profile</button>
      <button type="button" id="tabTailorBtn" class="tab" onclick="switchTab('tailor')">2. Tailor CV for a Job</button>
    </div>
  </div>
  <div class="actions" id="masterActions">
    <button type="button" onclick="saveProfile(false)">Save Only</button>
    <button type="button" class="primary" onclick="saveProfile(true)">Save &amp; Build Master CV PDF</button>
    <a id="pdfLink" class="btn-link" href="/pdf/master" target="_blank" style="display:none;">Open Master CV PDF</a>
  </div>
  <div class="actions" id="tailorActions" style="display:none;">
    <button type="button" onclick="copyAiPrompt()">Copy AI Prompt</button>
    <button type="button" class="primary" onclick="buildTailored()">Build Tailored CV PDF</button>
    <a id="tailorPdfLink" class="btn-link" href="#" target="_blank" style="display:none;">Open Tailored CV PDF</a>
  </div>
</header>

<main>
  <div id="status"></div>
  <div id="masterPanel">

  <div class="card">
    <div class="card-head"><h2>1. Personal Info</h2></div>
    <div class="grid">
      <div><label>Full Name</label><input id="pi_name" placeholder="Alex Rivera"></div>
      <div><label>Current / Target Title</label><input id="pi_title" placeholder="Data Analyst | B.Sc. Informatics"></div>
      <div><label>Email</label><input id="pi_email" placeholder="alex@example.com"></div>
      <div><label>Phone</label><input id="pi_phone" placeholder="+49 170 0000000"></div>
      <div><label>Location</label><input id="pi_location" placeholder="Berlin, Germany"></div>
      <div><label>Work Authorization (optional)</label><input id="pi_visa" placeholder="EU Citizen / Work Permit"></div>
      <div><label>LinkedIn (optional)</label><input id="pi_linkedin" placeholder="linkedin.com/in/handle"></div>
      <div><label>GitHub (optional)</label><input id="pi_github" placeholder="github.com/handle"></div>
      <div><label>Website / Portfolio (optional)</label><input id="pi_website" placeholder="yoursite.com"></div>
      <div><label>Availability (optional)</label><input id="pi_avail" placeholder="Full-time / Immediate"></div>
    </div>
  </div>

  <div class="card">
    <div class="card-head"><h2>2. Professional Summary</h2></div>
    <p class="hint">2 to 4 sentences about your background, experience, and the problems you focus on.</p>
    <textarea id="summary" placeholder="Write a concise summary..."></textarea>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>3. Work Experience</h2>
      <button type="button" class="small" onclick="addExperience()">+ Add Job</button>
    </div>
    <p class="hint">List roles in reverse chronological order. Enter one bullet point per line in Responsibilities.</p>
    <div id="exp_list"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>4. Education</h2>
      <button type="button" class="small" onclick="addEducation()">+ Add Degree</button>
    </div>
    <div id="edu_list"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>5. Projects</h2>
      <button type="button" class="small" onclick="addProject()">+ Add Project</button>
    </div>
    <div id="proj_list"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>6. Skills</h2>
      <button type="button" class="small" onclick="addSkillGroup()">+ Add Category</button>
    </div>
    <p class="hint">Group your skills by category (comma-separated items).</p>
    <div id="skill_list"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>7. Languages</h2>
      <button type="button" class="small" onclick="addLanguage()">+ Add Language</button>
    </div>
    <div id="lang_list"></div>
  </div>

  <div class="card">
    <div class="card-head">
      <h2>8. Certifications &amp; Volunteering (Optional)</h2>
      <div class="actions">
        <button type="button" class="small" onclick="addCert()">+ Add Certificate</button>
        <button type="button" class="small" onclick="addVol()">+ Add Volunteering</button>
      </div>
    </div>
    <div id="cert_list"></div>
    <div id="vol_list"></div>
    <div style="margin-top:10px;">
      <label>Interests (optional, comma-separated)</label>
      <input id="interests" placeholder="Open Source, Trail Running, Photography">
    </div>
  </div>

  <div class="tip-box">
    <strong>Ready for Step 2:</strong> Switch to the <strong>2. Tailor CV for a Job</strong> tab above, or paste a job description into your AI assistant.
  </div>
  </div><!-- /masterPanel -->

  <div id="tailorPanel" style="display:none;">
    <div class="card">
      <div class="card-head"><h2>Job Details</h2></div>
      <div class="grid">
        <div><label>Company Name</label><input id="t_company" placeholder="Acme Corp"></div>
        <div><label>Target Role Title (optional override)</label><input id="t_title" placeholder="Data Analyst | SQL &amp; Python"></div>
      </div>
      <label class="check-row" style="margin-top:10px;">
        <input type="checkbox" id="t_research">
        <span>Academic / Research / Thesis layout (places Education &amp; Projects before Work Experience)</span>
      </label>
      <div style="margin-top:10px;">
        <div class="card-head" style="margin-bottom:4px;">
          <label style="margin:0;">Job Description</label>
          <button type="button" class="small" onclick="matchJobDescription()">Highlight Matches from Master Profile</button>
        </div>
        <textarea id="t_jd" style="min-height:110px;" placeholder="Paste the job posting here, then click 'Highlight Matches from Master Profile' to auto-select relevant items below."></textarea>
      </div>
    </div>

    <div class="card">
      <div class="card-head"><h2>Tailored Summary</h2></div>
      <p class="hint">2 to 4 sentences tailored for this role (never mention the target company name in the CV summary).</p>
      <textarea id="t_summary"></textarea>
    </div>

    <div class="card">
      <div class="card-head"><h2>Select Matching Experience</h2></div>
      <div id="t_exp_list"></div>
    </div>

    <div class="card">
      <div class="card-head"><h2>Select Matching Projects</h2></div>
      <div id="t_proj_list"></div>
    </div>

    <div class="card">
      <div class="card-head"><h2>Tailored Skills</h2></div>
      <p class="hint">Keep only the skill categories and items relevant to this job.</p>
      <div id="t_skill_list"></div>
    </div>
  </div>
</main>

<script>
let state = {};

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function setStatus(ok, msg) {
  const el = document.getElementById("status");
  el.className = ok ? "ok" : "err";
  el.textContent = msg;
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderAll() {
  const pi = state.personal_info || {};
  document.getElementById("pi_name").value = pi.name || "";
  document.getElementById("pi_title").value = pi.target_title || "";
  document.getElementById("pi_email").value = pi.email || "";
  document.getElementById("pi_phone").value = pi.phone || "";
  document.getElementById("pi_location").value = Array.isArray(pi.location) ? pi.location.join(", ") : (pi.location || "");
  document.getElementById("pi_visa").value = pi.visa_status || "";
  document.getElementById("pi_linkedin").value = pi.linkedin || "";
  document.getElementById("pi_github").value = pi.github || "";
  document.getElementById("pi_website").value = pi.website || "";
  document.getElementById("pi_avail").value = pi.availability || "";
  document.getElementById("summary").value = state.summary || "";
  document.getElementById("interests").value = (state.interests || []).join(", ");

  renderExp();
  renderEdu();
  renderProj();
  renderSkills();
  renderLangs();
  renderCerts();
  renderVols();
}

function renderExp() {
  const items = state.experience || [];
  document.getElementById("exp_list").innerHTML = items.map((e, i) => `
    <div class="subcard">
      <div class="subcard-top">
        <strong>Role #${i+1}</strong>
        <button type="button" class="danger" onclick="removeItem('experience', ${i}, renderExp)">Remove</button>
      </div>
      <div class="grid">
        <div><label>Job Title</label><input value="${esc(e.title)}" oninput="state.experience[${i}].title=this.value"></div>
        <div><label>Company</label><input value="${esc(e.company)}" oninput="state.experience[${i}].company=this.value"></div>
        <div><label>Dates (e.g. July 2024 -- Present)</label><input value="${esc(e.dates)}" oninput="state.experience[${i}].dates=this.value"></div>
        <div><label>Location</label><input value="${esc(e.location)}" oninput="state.experience[${i}].location=this.value"></div>
      </div>
      <div style="margin-top:10px;">
        <label>Responsibilities / Achievements (one per line)</label>
        <textarea oninput="state.experience[${i}].responsibilities=this.value.split(/\\n/).map(x=>x.trim()).filter(Boolean)">${esc((e.responsibilities||[]).join("\n"))}</textarea>
      </div>
    </div>`).join("");
}

function renderEdu() {
  const items = state.education || [];
  document.getElementById("edu_list").innerHTML = items.map((e, i) => `
    <div class="subcard">
      <div class="subcard-top">
        <strong>Degree #${i+1}</strong>
        <button type="button" class="danger" onclick="removeItem('education', ${i}, renderEdu)">Remove</button>
      </div>
      <div class="grid">
        <div><label>Degree</label><input value="${esc(e.degree)}" oninput="state.education[${i}].degree=this.value"></div>
        <div><label>Institution</label><input value="${esc(e.institution)}" oninput="state.education[${i}].institution=this.value"></div>
        <div><label>Dates</label><input value="${esc(e.dates)}" oninput="state.education[${i}].dates=this.value"></div>
        <div><label>Location</label><input value="${esc(e.location)}" oninput="state.education[${i}].location=this.value"></div>
        <div><label>Focus (optional)</label><input value="${esc(e.focus)}" oninput="state.education[${i}].focus=this.value"></div>
        <div><label>Grade / GPA (optional)</label><input value="${esc(e.gpa_or_grade)}" oninput="state.education[${i}].gpa_or_grade=this.value"></div>
        <div><label>Thesis (optional)</label><input value="${esc(e.thesis)}" oninput="state.education[${i}].thesis=this.value"></div>
        <div><label>Coursework (comma-separated, optional)</label><input value="${esc((e.coursework||[]).join(', '))}" oninput="state.education[${i}].coursework=this.value.split(',').map(x=>x.trim()).filter(Boolean)"></div>
      </div>
    </div>`).join("");
}

function renderProj() {
  const items = state.projects || [];
  document.getElementById("proj_list").innerHTML = items.map((p, i) => `
    <div class="subcard">
      <div class="subcard-top">
        <strong>Project #${i+1}</strong>
        <button type="button" class="danger" onclick="removeItem('projects', ${i}, renderProj)">Remove</button>
      </div>
      <div class="grid">
        <div><label>Project Name</label><input value="${esc(p.name)}" oninput="state.projects[${i}].name=this.value"></div>
        <div><label>Tools / Stack (comma-separated)</label><input value="${esc((p.tech_stack||[]).join(', '))}" oninput="state.projects[${i}].tech_stack=this.value.split(',').map(x=>x.trim()).filter(Boolean)"></div>
        <div><label>Date or Context (optional)</label><input value="${esc(p.context_or_date)}" oninput="state.projects[${i}].context_or_date=this.value"></div>
        <div><label>Link (optional)</label><input value="${esc(p.url)}" oninput="state.projects[${i}].url=this.value"></div>
      </div>
      <div style="margin-top:10px;">
        <label>Description / Outcomes (one bullet per line)</label>
        <textarea oninput="state.projects[${i}].description=this.value.split(/\\n/).map(x=>x.trim()).filter(Boolean)">${esc((p.description||[]).join("\n"))}</textarea>
      </div>
    </div>`).join("");
}

function renderSkills() {
  const entries = Object.entries(state.skills || {});
  document.getElementById("skill_list").innerHTML = entries.map(([cat, vals], i) => `
    <div class="subcard">
      <div class="grid" style="align-items:end;">
        <div><label>Category</label><input value="${esc(cat)}" onchange="renameSkillCat(${i}, this.value)"></div>
        <div><label>Skills (comma-separated)</label><input value="${esc((vals||[]).join(', '))}" oninput="updateSkillVals(${i}, this.value)"></div>
        <div><button type="button" class="danger" onclick="removeSkillCat(${i})">Remove</button></div>
      </div>
    </div>`).join("");
}

function renderLangs() {
  const items = state.languages || [];
  document.getElementById("lang_list").innerHTML = items.map((l, i) => `
    <div class="subcard">
      <div class="grid" style="align-items:end;">
        <div><label>Language</label><input value="${esc(l.language)}" oninput="state.languages[${i}].language=this.value"></div>
        <div><label>Proficiency Level</label><input value="${esc(l.level)}" oninput="state.languages[${i}].level=this.value" placeholder="Native / C1 / B2"></div>
        <div><button type="button" class="danger" onclick="removeItem('languages', ${i}, renderLangs)">Remove</button></div>
      </div>
    </div>`).join("");
}

function renderCerts() {
  const items = state.certifications || [];
  document.getElementById("cert_list").innerHTML = items.map((c, i) => `
    <div class="subcard">
      <div class="subcard-top">
        <strong>Certificate #${i+1}</strong>
        <button type="button" class="danger" onclick="removeItem('certifications', ${i}, renderCerts)">Remove</button>
      </div>
      <div class="grid">
        <div><label>Certificate Name</label><input value="${esc(c.name)}" oninput="state.certifications[${i}].name=this.value"></div>
        <div><label>Issuer</label><input value="${esc(c.issuer)}" oninput="state.certifications[${i}].issuer=this.value"></div>
        <div><label>Date (e.g. 05.2024)</label><input value="${esc(c.date)}" oninput="state.certifications[${i}].date=this.value"></div>
      </div>
    </div>`).join("");
}

function renderVols() {
  const items = state.volunteering || [];
  document.getElementById("vol_list").innerHTML = items.map((v, i) => `
    <div class="subcard">
      <div class="subcard-top">
        <strong>Volunteering #${i+1}</strong>
        <button type="button" class="danger" onclick="removeItem('volunteering', ${i}, renderVols)">Remove</button>
      </div>
      <div class="grid">
        <div><label>Role or Organization</label><input value="${esc(v.role_or_organization)}" oninput="state.volunteering[${i}].role_or_organization=this.value"></div>
        <div><label>Location</label><input value="${esc(v.location)}" oninput="state.volunteering[${i}].location=this.value"></div>
        <div><label>Dates</label><input value="${esc(v.dates)}" oninput="state.volunteering[${i}].dates=this.value"></div>
      </div>
      <div style="margin-top:10px;"><label>Description</label><input value="${esc(v.description)}" oninput="state.volunteering[${i}].description=this.value"></div>
    </div>`).join("");
}

function removeItem(key, idx, rerender) { state[key].splice(idx, 1); rerender(); }
function addExperience() { (state.experience ||= []).push({title:"",company:"",dates:"",location:"",responsibilities:[]}); renderExp(); }
function addEducation() { (state.education ||= []).push({degree:"",institution:"",dates:"",location:"",focus:"",gpa_or_grade:"",thesis:"",coursework:[]}); renderEdu(); }
function addProject() { (state.projects ||= []).push({name:"",tech_stack:[],context_or_date:"",url:"",description:[]}); renderProj(); }
function addLanguage() { (state.languages ||= []).push({language:"",level:""}); renderLangs(); }
function addCert() { (state.certifications ||= []).push({name:"",issuer:"",date:""}); renderCerts(); }
function addVol() { (state.volunteering ||= []).push({role_or_organization:"",location:"",dates:"",description:""}); renderVols(); }

function addSkillGroup() {
  state.skills ||= {};
  let name = "Skills"; let n = 2;
  while (name in state.skills) { name = "Category " + (n++); }
  state.skills[name] = [];
  renderSkills();
}
function renameSkillCat(idx, newName) {
  const entries = Object.entries(state.skills || {});
  const next = {};
  entries.forEach(([k, v], i) => { next[i === idx ? (newName.trim() || k) : k] = v; });
  state.skills = next;
  renderSkills();
}
function updateSkillVals(idx, valStr) {
  const key = Object.keys(state.skills || {})[idx];
  if (key !== undefined) state.skills[key] = valStr.split(",").map(x => x.trim()).filter(Boolean);
}
function removeSkillCat(idx) {
  const key = Object.keys(state.skills || {})[idx];
  if (key !== undefined) { delete state.skills[key]; renderSkills(); }
}

function collectPayload() {
  const locStr = document.getElementById("pi_location").value.trim();
  state.personal_info = {
    name: document.getElementById("pi_name").value.trim(),
    target_title: document.getElementById("pi_title").value.trim(),
    email: document.getElementById("pi_email").value.trim(),
    phone: document.getElementById("pi_phone").value.trim(),
    location: locStr ? [locStr] : [],
    visa_status: document.getElementById("pi_visa").value.trim(),
    linkedin: document.getElementById("pi_linkedin").value.trim(),
    github: document.getElementById("pi_github").value.trim(),
    website: document.getElementById("pi_website").value.trim(),
    availability: document.getElementById("pi_avail").value.trim(),
  };
  state.summary = document.getElementById("summary").value.trim();
  state.interests = document.getElementById("interests").value.split(",").map(x => x.trim()).filter(Boolean);
  return state;
}

async function saveProfile(andBuild) {
  const endpoint = andBuild ? "/api/build" : "/api/save";
  setStatus(true, andBuild ? "Saving profile and compiling Master CV PDF..." : "Saving profile...");
  try {
    const res = await fetch(endpoint, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(collectPayload()),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      setStatus(false, data.error || data.log || "Failed to save/build.");
      return;
    }
    if (data.pdf) {
      const link = document.getElementById("pdfLink");
      link.style.display = "inline-flex";
      link.href = "/pdf/master?t=" + Date.now();
    }
    setStatus(true, data.message + (data.pdf ? "\nPDF ready: output/" + data.pdf : ""));
  } catch (err) {
    setStatus(false, "Request error: " + err);
  }
}

(async function init() {
  const res = await fetch("/api/profile");
  const payload = await res.json();
  state = payload.data || {};
  if (payload.has_pdf) {
    document.getElementById("pdfLink").style.display = "inline-flex";
  }
  renderAll();
  initTailorFromMaster();
})();

function switchTab(tab) {
  const isMaster = tab === "master";
  document.getElementById("masterPanel").style.display = isMaster ? "block" : "none";
  document.getElementById("masterActions").style.display = isMaster ? "flex" : "none";
  document.getElementById("tailorPanel").style.display = isMaster ? "none" : "block";
  document.getElementById("tailorActions").style.display = isMaster ? "none" : "flex";
  document.getElementById("tabMasterBtn").classList.toggle("active", isMaster);
  document.getElementById("tabTailorBtn").classList.toggle("active", !isMaster);
  if (!isMaster) initTailorFromMaster();
}

let tailorState = { initialized: false, expChecks: [], projChecks: [], skills: {}, expScores: [], projScores: [] };

function initTailorFromMaster(forceReset = false) {
  collectPayload();
  const exps = state.experience || [];
  const projs = state.projects || [];
  const masterSkills = state.skills || {};

  if (forceReset || !tailorState.initialized) {
    document.getElementById("t_title").value = (state.personal_info || {}).target_title || "";
    document.getElementById("t_summary").value = state.summary || "";
    tailorState.expChecks = exps.map(e => ({
      on: true,
      bullets: (e.responsibilities || []).map(() => true),
    }));
    tailorState.projChecks = projs.map(() => true);
    tailorState.skills = Object.fromEntries(
      Object.entries(masterSkills).map(([k, v]) => [k, { on: true, text: (v || []).join(", ") }])
    );
    tailorState.expScores = [];
    tailorState.projScores = [];
    tailorState.initialized = true;
  } else {
    if (!document.getElementById("t_title").value) {
      document.getElementById("t_title").value = (state.personal_info || {}).target_title || "";
    }
    if (!document.getElementById("t_summary").value) {
      document.getElementById("t_summary").value = state.summary || "";
    }
    tailorState.expChecks = exps.map((e, i) => {
      const prev = tailorState.expChecks[i];
      const bullets = (e.responsibilities || []).map((_, bi) =>
        prev && prev.bullets && bi < prev.bullets.length ? prev.bullets[bi] : true
      );
      return { on: prev ? prev.on : true, bullets };
    });
    tailorState.projChecks = projs.map((_, i) =>
      i < tailorState.projChecks.length ? tailorState.projChecks[i] : true
    );
    const nextSkills = {};
    Object.entries(masterSkills).forEach(([k, v]) => {
      nextSkills[k] = tailorState.skills[k] || { on: true, text: (v || []).join(", ") };
    });
    tailorState.skills = nextSkills;
  }
  renderTailorLists();
}

function toggleTailorSkill(idx, checked) {
  const key = Object.keys(tailorState.skills || {})[idx];
  if (key !== undefined) tailorState.skills[key].on = checked;
}

function updateTailorSkillText(idx, value) {
  const key = Object.keys(tailorState.skills || {})[idx];
  if (key !== undefined) tailorState.skills[key].text = value;
}

function jdTokens(text) {
  const stop = new Set(["with","that","this","from","your","have","will","work","team","role","years","experience","using","skills","able","good","more","into","such","they","their","about","other"]);
  return new Set(
    (text.toLowerCase().match(/[a-z0-9+#.]{3,}/g) || []).filter(w => !stop.has(w))
  );
}

function scoreText(text, tokens) {
  if (!tokens.size) return 0;
  const words = new Set((text || "").toLowerCase().match(/[a-z0-9+#.]{2,}/g) || []);
  let hits = 0;
  tokens.forEach(t => { if (words.has(t)) hits++; });
  return hits;
}

function matchJobDescription() {
  const jd = document.getElementById("t_jd").value.trim();
  if (!jd) { setStatus(false, "Paste a job description first."); return; }
  const tokens = jdTokens(jd);

  tailorState.expScores = (state.experience || []).map((e, i) => {
    const bulletScores = (e.responsibilities || []).map(b => scoreText(b, tokens));
    const roleScore = scoreText((e.title || "") + " " + (e.company || ""), tokens) + bulletScores.reduce((a, b) => a + b, 0);
    if (tailorState.expChecks[i]) {
      tailorState.expChecks[i].on = roleScore > 0 || (state.experience || []).length <= 2;
      tailorState.expChecks[i].bullets = bulletScores.map(s => s > 0 || bulletScores.every(x => x === 0));
    }
    return roleScore;
  });

  tailorState.projScores = (state.projects || []).map((p, i) => {
    const sc = scoreText((p.name || "") + " " + (p.tech_stack || []).join(" ") + " " + (p.description || []).join(" "), tokens);
    tailorState.projChecks[i] = sc > 0 || (state.projects || []).length <= 2;
    return sc;
  });

  renderTailorLists();
  setStatus(true, "Highlighted matching experience and projects from your Master Profile. Adjust checkboxes as needed, then click Build Tailored CV PDF.");
}

function renderTailorLists() {
  const exps = state.experience || [];
  document.getElementById("t_exp_list").innerHTML = exps.length ? exps.map((e, i) => {
    const chk = tailorState.expChecks[i] || { on: true, bullets: [] };
    const sc = tailorState.expScores[i] || 0;
    const badge = sc > 0 ? `<span class="badge">${sc} keyword match${sc > 1 ? "es" : ""}</span>` : "";
    const bulletsHtml = (e.responsibilities || []).map((b, bi) => `
      <label class="check-row" style="margin-left:22px;">
        <input type="checkbox" ${chk.bullets[bi] ? "checked" : ""} onchange="tailorState.expChecks[${i}].bullets[${bi}]=this.checked">
        <span>${esc(b)}</span>
      </label>`).join("");
    return `<div class="subcard">
      <label class="check-row">
        <input type="checkbox" ${chk.on ? "checked" : ""} onchange="tailorState.expChecks[${i}].on=this.checked">
        <span><strong>${esc(e.title)}</strong> at ${esc(e.company)} (${esc(e.dates)})${badge}</span>
      </label>
      ${bulletsHtml}
    </div>`;
  }).join("") : "<p class='hint'>No experience entries in your Master Profile yet.</p>";

  const projs = state.projects || [];
  document.getElementById("t_proj_list").innerHTML = projs.length ? projs.map((p, i) => {
    const sc = tailorState.projScores[i] || 0;
    const badge = sc > 0 ? `<span class="badge">${sc} keyword match${sc > 1 ? "es" : ""}</span>` : "";
    return `<label class="check-row subcard">
      <input type="checkbox" ${tailorState.projChecks[i] ? "checked" : ""} onchange="tailorState.projChecks[${i}]=this.checked">
      <span><strong>${esc(p.name)}</strong> (${esc((p.tech_stack||[]).join(", "))})${badge}<br><small style="color:var(--muted)">${esc((p.description||[]).join(" "))}</small></span>
    </label>`;
  }).join("") : "<p class='hint'>No projects in your Master Profile yet.</p>";

  const skillEntries = Object.entries(tailorState.skills || {});
  document.getElementById("t_skill_list").innerHTML = skillEntries.length ? skillEntries.map(([cat, obj], i) => `
    <div class="subcard">
      <label class="check-row">
        <input type="checkbox" ${obj.on ? "checked" : ""} onchange="toggleTailorSkill(${i}, this.checked)">
        <strong>${esc(cat)}</strong>
      </label>
      <input value="${esc(obj.text)}" oninput="updateTailorSkillText(${i}, this.value)">
    </div>`).join("") : "<p class='hint'>No skills in your Master Profile yet.</p>";
}

function collectTailoredPayload() {
  const tailored = {
    target_title: document.getElementById("t_title").value.trim(),
    summary: document.getElementById("t_summary").value.trim(),
    layout_research: document.getElementById("t_research").checked,
  };
  const exps = (state.experience || []).map((e, i) => {
    const chk = tailorState.expChecks[i];
    if (!chk || !chk.on) return null;
    const bullets = (e.responsibilities || []).filter((_, bi) => chk.bullets[bi]);
    return { ...e, responsibilities: bullets };
  }).filter(Boolean);
  tailored.experience = exps;

  const projs = (state.projects || []).filter((_, i) => tailorState.projChecks[i]);
  tailored.projects = projs;

  const skills = {};
  Object.entries(tailorState.skills || {}).forEach(([cat, obj]) => {
    if (obj.on) {
      const vals = obj.text.split(",").map(x => x.trim()).filter(Boolean);
      if (vals.length) skills[cat] = vals;
    }
  });
  tailored.skills = skills;
  return tailored;
}

async function buildTailored() {
  const company = document.getElementById("t_company").value.trim();
  if (!company) { setStatus(false, "Please enter a Company Name first."); return; }
  setStatus(true, "Building tailored CV for " + company + "...");
  try {
    const res = await fetch("/api/tailor", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ company, tailored: collectTailoredPayload() }),
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      setStatus(false, data.error || "Failed to build tailored CV.");
      return;
    }
    if (data.pdf && data.dir) {
      const link = document.getElementById("tailorPdfLink");
      link.style.display = "inline-flex";
      link.href = "/pdf/company/" + encodeURIComponent(data.dir) + "?t=" + Date.now();
    }
    setStatus(true, data.message + (data.pdf ? "\nPDF ready: companies/" + data.dir + "/output/" + data.pdf : ""));
  } catch (err) {
    setStatus(false, "Request error: " + err);
  }
}

async function copyAiPrompt() {
  const company = document.getElementById("t_company").value.trim() || "<Company>";
  const jd = document.getElementById("t_jd").value.trim() || "<Paste job description here>";
  const prompt = `Tailor my CV and cover letter for ${company} using instructions/master_profile_data.json and instructions/cv_agent_instructions.md.\n\nJob Description:\n${jd}`;
  try {
    await navigator.clipboard.writeText(prompt);
    setStatus(true, "Copied AI prompt to clipboard.");
  } catch {
    setStatus(false, "Could not copy automatically. Copy your job description into your AI assistant instead.");
  }
}
</script>
</body>
</html>
"""


class ProfileHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the local Master Profile Editor."""

    def _send_json(self, status: int, obj: dict[str, Any]) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, format: str, *args: Any) -> None:
        return  # Keep terminal clean for beginners.

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/":
            raw = HTML_PAGE.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/profile":
            self._send_json(
                HTTPStatus.OK,
                {"data": load_profile_data(), "has_pdf": resolve_master_pdf() is not None},
            )
        elif path == "/pdf/master":
            pdf = resolve_master_pdf()
            if not pdf or not pdf.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "No compiled Master CV PDF found yet."})
                return
            raw = pdf.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'inline; filename="{pdf.name}"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path.startswith("/pdf/company/"):
            dir_name = sanitize_company_dir(path.removeprefix("/pdf/company/"))
            pdf = resolve_company_cv_pdf(dir_name) if dir_name else None
            if not pdf or not pdf.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "No compiled company CV PDF found yet."})
                return
            raw = pdf.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", f'inline; filename="{pdf.name}"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        else:
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in ("/api/save", "/api/build", "/api/tailor"):
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/tailor":
            company = str(body.get("company") or "")
            tailored = body.get("tailored") or {}
            ok, dir_name, log, pdf_name = build_tailored_cv(company, tailored)
            if not ok:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"ok": False, "error": log})
                return
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "dir": dir_name,
                    "pdf": pdf_name,
                    "message": f"Built tailored CV for {company}.",
                },
            )
            return

        try:
            sync_msg = save_and_sync(body)
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return

        if path == "/api/save":
            self._send_json(
                HTTPStatus.OK,
                {"ok": True, "message": f"Saved master_profile_data.json.\n{sync_msg}"},
            )
            return

        ok, log, pdf_name = build_master_cv()
        if not ok:
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"ok": False, "error": f"Saved profile, but PDF compilation failed:\n{log}"},
            )
            return
        self._send_json(
            HTTPStatus.OK,
            {"ok": True, "message": "Master profile saved and Master CV PDF compiled.", "pdf": pdf_name},
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Launch local Master CV Profile editor")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind on 127.0.0.1 (0 = auto)")
    parser.add_argument("--no-browser", action="store_true", help="Do not auto-open the web browser")
    args = parser.parse_args()

    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), ProfileHandler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), ProfileHandler)

    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"
    print("==========================================")
    print("  Master CV Profile Editor Running")
    print("==========================================")
    print(f"  Open in browser: {url}")
    print("  Press Ctrl+C to stop when finished.")
    print("")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n==> Stopped profile editor.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
