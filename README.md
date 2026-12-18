# Tailored CV generator

Instead of editing a LaTeX resume from scratch for every application, keep one master profile with all of your experience, projects, education, and skills. When you apply for a role, your AI assistant or the built-in web UI selects the matching parts of that profile and builds a tailored CV and cover letter PDF.

## Preview

| Tailored CV | Cover Letter |
| :---: | :---: |
| <img src="assets/cv-preview.png" alt="Sample tailored CV" width="400" /> | <img src="assets/cover-letter-preview.png" alt="Sample cover letter" width="400" /> |

*(Sample preview; generated cover letters can be longer, typically 4 to 5 paragraphs filling up to a full page.)*

## How to use it

Pick one column and follow the two steps:

| Step | With an AI assistant | With the Web UI (`./edit_profile.sh`) |
| :--- | :--- | :--- |
| 1. Save your master profile (once) | Open this folder, paste your old CV, and ask to save your profile. | Fill in the Master Profile tab and click Save & Build Master CV PDF. |
| 2. Tailor for a job (per application) | Paste a job description and ask for a tailored CV and cover letter for that company. | Use the Tailor CV for a Job tab, paste the job description, and click Build Tailored CV PDF (also prepares `cover_letter.tex`). |

> **Note:** Only edit your master profile (`instructions/master_profile_data.json`) when your background changes, such as starting a new job, finishing a project, or fixing a detail. Leave it untouched for individual applications.

## Where your files go

```text
.
├── edit_profile.sh                        # Launch the web UI (Master Profile + Tailor CV)
├── instructions/
│   └── master_profile_data.json           # Your saved master profile
├── output/
│   └── <Name>_CV.pdf                      # Base all-purpose Master CV PDF (not job-specific)
└── companies/
    └── <company>/
        └── output/
            ├── <Name>_CV_<Company>.pdf            # Final Tailored CV PDF
            └── <Name>_Cover_Letter_<Company>.pdf  # Final Cover Letter PDF
```

## Requirements

Building PDFs requires `pdflatex`. Check if your machine is ready:

```bash
./build.sh check
```

<details>
<summary>If pdflatex is missing, install it once</summary>

- Ubuntu / Debian / WSL:
  ```bash
  sudo apt update && sudo apt install -y texlive-latex-recommended texlive-fonts-extra texlive-latex-extra poppler-utils
  ```
- macOS (Homebrew):
  ```bash
  brew install --cask mactex && brew install poppler
  ```

</details>

<details>
<summary>Advanced / Manual CLI</summary>

- Your master profile lives in `instructions/master_profile_data.json` (git-ignored).
- `scripts/sync_master.py` converts that JSON into `cv/sections/*.tex` automatically when `./build.sh` runs, so you never need to edit LaTeX files by hand.
- Company folders in `companies/<company>/` only store what changes for that role (`tailored.json` or `.tex` section overrides plus `cover_letter.tex`). Unchanged sections fall back to your master profile.
- For academic or thesis roles, add `"layout_research": true` to `tailored.json` (or create an empty `layout_research.tex`) to place education and projects before work experience.

```bash
./build.sh cv              # Sync master data and build Master CV PDF
./new_company.sh "Acme"    # Create a new company folder
./build.sh acme            # Build CV and cover letter for Acme
./build.sh all             # Build Master CV and all companies
./build.sh clean           # Clean temporary build files
```

</details>
