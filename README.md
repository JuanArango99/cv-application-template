# Modular LaTeX CV & Job Application Workspace

A modular LaTeX workflow for maintaining one **Master CV** and generating company-tailored CVs and cover letters without duplicating `resume.tex`. Includes an AI Career Agent instruction set and JSON profile schema for automated, human-sounding tailoring.

---

## Directory Structure

```text
.
├── cv/                                    # Master CV files
│   ├── resume.tex                         # Master CV entry point (supports per-company overrides)
│   ├── custom-commands.tex                # Styling & LaTeX macros
│   └── sections/                          # Modular CV building blocks
│       ├── heading.tex
│       ├── summary.tex
│       ├── skills.tex
│       ├── experience.tex
│       ├── education.tex
│       ├── projects.tex
│       ├── languages.tex
│       ├── certificates.tex
│       ├── volunteering.tex
│       └── interests.tex
│
├── companies/                             # Company-specific applications (git-ignored)
│   └── _template/                         # Starter template for new companies
│       ├── cover_letter.tex
│       └── summary.tex.example
│
├── instructions/                          # AI Career Agent rules & profile schema
│   ├── cv_agent_instructions.md           # Style, ATS, and anti-AI-tell redaction rules
│   └── master_profile_data.example.json   # Copy to master_profile_data.json (git-ignored)
│
├── new_company.sh                         # Initialize a new company application folder
└── build.sh                               # Unified pdflatex build script
```

---

## Prerequisites

- `pdflatex` (TeX Live / MacTeX with `lato`, `titlesec`, `enumitem`, `hyperref`, `fontawesome5`, `fancyhdr`)
- `pdfinfo` (`poppler-utils`) for page count verification

---

## Quick Start

### 1. Personalize Your Master CV & Profile
1. Edit the files in `cv/sections/` with your own details.
2. Copy the example profile schema and fill it in (git-ignored so your data stays local):
   ```bash
   cp instructions/master_profile_data.example.json instructions/master_profile_data.json
   ```
3. *(Optional)* Set your output PDF filename prefix:
   ```bash
   export APPLICANT_NAME="Alex_Rivera"
   ```

### 2. Initialize a New Company Application
```bash
./new_company.sh Acme
```
This creates `companies/acme/` from `companies/_template/`.

### 3. Tailor Only What You Need
- Edit `companies/acme/cover_letter.tex`.
- **Optional CV overrides:** Drop any of `heading.tex`, `summary.tex`, `skills.tex`, `projects.tex`, `experience.tex`, or `volunteering.tex` into `companies/acme/`. Anything omitted falls back to `cv/sections/`.
- **Research / Thesis section order:** Create an empty `companies/acme/layout_research.tex` to automatically place Education & Projects before Experience.

### 4. Build PDFs
```bash
# Build master CV only
./build.sh cv

# Build a single company application (Cover Letter + Tailored or Master CV)
./build.sh acme

# Build master CV and all company applications
./build.sh all

# Clean temporary LaTeX auxiliary files
./build.sh clean
```

Generated PDFs are placed in `companies/<company>/output/`.

---

## Using with an AI Coding Assistant

Point your AI assistant to `instructions/cv_agent_instructions.md` and `instructions/master_profile_data.json`, paste a job description, and ask it to initialize and tailor a new application in `companies/<company>/` and compile it with `./build.sh <company>`.
