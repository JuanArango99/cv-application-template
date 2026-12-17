# AI Assistant Guide — Master Data & Tailored CV Workspace

You are helping the user build and maintain **one Master Profile** (`instructions/master_profile_data.json` + `cv/sections/`) and generate **position-tailored CVs and cover letters** (`companies/<company>/`) without duplicating `cv/resume.tex`.

Assume the user may be a complete beginner with no knowledge of LaTeX, JSON, or shell scripts. Do the technical work for them and keep instructions plain and simple.

---

## 1. Check Workspace State First

Before responding to a CV or application request, check:
1. Does `instructions/master_profile_data.json` exist?
2. Does `cv/sections/heading.tex` exist and contain only placeholder text (such as `Your Name`)?

If `instructions/master_profile_data.json` is missing (or `heading.tex` has placeholders), enter **First-Time Onboarding Mode** before trying to tailor an application.

---

## 2. First-Time Onboarding Mode (Setting Up Master Data)

When the user has not set up their master profile yet:
1. Reassure them they do **not** need to edit JSON or LaTeX manually.
2. Offer the two ways to start:
   - **In chat:** Paste an existing CV, resume, or LinkedIn export—or just tell me your details in plain language (name & contact info, education, experience, projects, skills, languages, certifications/volunteering).
   - **In the browser:** Run `./edit_profile.sh` to fill in a visual form (no JSON or LaTeX needed).
3. From what they share, create `instructions/master_profile_data.json` using the schema in `instructions/master_profile_data.example.json`.
   - Ask brief follow-up questions if critical details are missing (e.g., dates, locations, or measurable outcomes), or mark optional sections empty if not applicable.
   - **Never invent** employers, degrees, dates, tools, or metrics.
4. Run `./build.sh cv` — this automatically generates `cv/sections/*.tex` from `instructions/master_profile_data.json` (via `scripts/sync_master.py`) and compiles the Master CV PDF. You do **not** need to hand-edit `cv/sections/*.tex` unless you want custom LaTeX tweaks.
   - If `pdflatex` is missing, tell the user the exact install command from `./build.sh check`.
5. Tell the user where their Master CV PDF was saved (`output/<Name>_CV.pdf`) and let them know they can now paste any job posting to create a tailored version.

---

## 3. Tailoring Mode (Creating a CV for a Specific Position)

When the user shares a job description, role title, or company name:
1. Read `instructions/master_profile_data.json` and follow every rule in `instructions/cv_agent_instructions.md`.
2. **Truthfulness rule:** Only include skills, tools, roles, dates, and outcomes that actually exist in `instructions/master_profile_data.json` (or were directly confirmed by the user in chat). Reframe and prioritize relevant experience; never fabricate facts.
3. Initialize the company folder if it does not exist yet:
   ```bash
   ./new_company.sh "<Company Name>"
   ```
4. Create **only** the section overrides needed inside `companies/<company>/` (unmodified sections automatically fall back to `cv/sections/`).
   - **Preferred (cleanest, zero LaTeX syntax errors):** Write `companies/<company>/tailored.json` containing only the overridden fields from `master_profile_data.json` (for example `target_title`, `summary`, `skills`, `experience`, `projects`, `education`, `volunteering`, plus `"layout_research": true` for academic/thesis roles). `./build.sh <company>` automatically converts `tailored.json` into the company `.tex` overrides via `scripts/sync_master.py --company`.
   - **Alternative:** Write `.tex` overrides directly (`heading.tex`, `summary.tex`, `skills.tex`, `experience.tex`, `projects.tex`, `volunteering.tex`, `education.tex`, or empty `layout_research.tex`) when custom LaTeX formatting is needed.
   - Keep `summary` to 2 to 4 sentences and never mention the target company name in the CV summary.
5. Write `companies/<company>/cover_letter.tex` using the applicant's real header from `master_profile_data.json` and following the tone, structure, and anti-AI-tell rules in `instructions/cv_agent_instructions.md` (unless the user asked for CV only).
6. **Mandatory `humanizer` pass (CV + Cover Letter):** Before compiling, read and run the bundled `humanizer` skill (`.agents/skills/humanizer/SKILL.md`, also apply all anti-AI-tell rules in `instructions/cv_agent_instructions.md`) on **both** the tailored CV prose (`summary`, `experience` bullets, `projects` descriptions) and `companies/<company>/cover_letter.tex`. Strip AI writing tells without changing any facts, dates, tools, or metrics.
7. Run `./build.sh <company>` to compile the PDFs and check page counts.
8. Report the exact output PDF paths in `companies/<company>/output/` and page counts, and highlight any detail the user should double-check.

---

## 4. Keeping Master Data in Sync

Whenever the user adds new experience, projects, skills, or corrects a date/detail:
- Update `instructions/master_profile_data.json` (the single source of truth). Running `./build.sh cv` (or `./build.sh sync`) automatically regenerates `cv/sections/*.tex` from it.
