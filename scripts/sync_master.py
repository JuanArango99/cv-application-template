#!/usr/bin/env python3
"""Generate cv/sections/*.tex from instructions/master_profile_data.json.

Allows non-LaTeX users to maintain one JSON master profile while keeping
the modular LaTeX section fallback mechanism intact.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_JSON = ROOT_DIR / "instructions" / "master_profile_data.json"
SECTIONS_DIR = ROOT_DIR / "cv" / "sections"

_LATEX_REPLACEMENTS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    "|": r"\textbar{}",
}
_LATEX_PATTERN = re.compile("|".join(re.escape(k) for k in _LATEX_REPLACEMENTS))


def tex_escape(text: Any) -> str:
    """Escape LaTeX special characters in plain text."""
    if text is None:
        return ""
    return _LATEX_PATTERN.sub(lambda m: _LATEX_REPLACEMENTS[m.group(0)], str(text).strip())


def tex_dates(text: Any) -> str:
    """Escape dates and normalize single spaced hyphens to LaTeX en-dashes."""
    escaped = tex_escape(text)
    return re.sub(r"\s+-\s+", " -- ", escaped)


def is_placeholder(text: str) -> bool:
    """Return True if a value still looks like an angle-bracket template placeholder."""
    stripped = text.strip()
    return not stripped or (stripped.startswith("<") and stripped.endswith(">"))


def clean_str(val: Any) -> str:
    """Return trimmed string or empty string if missing/placeholder."""
    if not isinstance(val, str):
        return ""
    s = val.strip()
    return "" if is_placeholder(s) else s


def clean_list(val: Any) -> list[str]:
    """Filter a list to non-empty, non-placeholder strings."""
    if not isinstance(val, list):
        return []
    out: list[str] = []
    for item in val:
        s = clean_str(item) if isinstance(item, str) else ""
        if s:
            out.append(s)
    return out


def normalize_url(raw: str) -> tuple[str, str]:
    """Return (href_url, display_text) for a web/profile URL."""
    stripped = raw.strip()
    href = stripped if re.match(r"^https?://", stripped, re.I) else f"https://{stripped}"
    display = re.sub(r"^https?://", "", stripped, flags=re.I).rstrip("/")
    # In hyperref \href, # and % should be escaped; display text is fully escaped.
    href_safe = href.replace("#", r"\#").replace("%", r"\%")
    return href_safe, tex_escape(display)


def format_skill_category(key: str) -> str:
    """Convert snake_case JSON skill keys into readable section labels."""
    if " " in key or any(c.isupper() for c in key):
        label = key.strip()
    else:
        words = key.strip().split("_")
        small = {"and", "or", "of", "in", "for", "to"}
        formatted = []
        for idx, word in enumerate(words):
            if word.lower() == "and":
                formatted.append("&")
            elif idx > 0 and word.lower() in small:
                formatted.append(word.lower())
            else:
                formatted.append(word.capitalize())
        label = " ".join(formatted)
    return tex_escape(label)


def render_heading(data: dict[str, Any]) -> str:
    info = data.get("personal_info") or {}
    name = clean_str(info.get("name")) or "Your Name"
    title = clean_str(info.get("target_title"))

    loc_raw = info.get("location")
    if isinstance(loc_raw, list):
        location = ", ".join(clean_list(loc_raw))
    else:
        location = clean_str(loc_raw)

    visa = clean_str(info.get("visa_status"))
    phone = clean_str(info.get("phone"))
    email = clean_str(info.get("email"))

    line1_parts = [tex_escape(p) for p in (location, visa, phone) if p]

    line2_parts: list[str] = []
    if email:
        line2_parts.append(rf"\href{{mailto:{email}}}{{\underline{{{tex_escape(email)}}}}}")
    for key in ("linkedin", "github", "website"):
        raw_url = clean_str(info.get(key))
        if raw_url:
            href, display = normalize_url(raw_url)
            line2_parts.append(rf"\href{{{href}}}{{\underline{{{display}}}}}")

    lines = [
        "%----------HEADING----------%",
        r"\begin{center}",
        rf"    \textbf{{\LARGE \scshape {tex_escape(name)}}} \\ \vspace{{2pt}}",
    ]
    if title:
        lines.append(rf"    \textbf{{\large {tex_escape(title)}}} \\ \vspace{{3pt}}")
    lines.append(r"    \small")
    if line1_parts:
        lines.append("    " + r" \quad $\vert$ \quad ".join(line1_parts))
    if line1_parts and line2_parts:
        lines.append(r"    \\ \vspace{3pt}")
    if line2_parts:
        lines.append("    " + r" \quad $\vert$ \quad ".join(line2_parts))
    lines.append(r"\end{center}")
    return "\n".join(lines) + "\n"


def render_summary(data: dict[str, Any]) -> str:
    summary = clean_str(data.get("summary"))
    if not summary:
        return "% No summary configured in master_profile_data.json\n"
    return tex_dates(summary) + "\n"


def render_skills(data: dict[str, Any]) -> str:
    skills = data.get("skills")
    if not isinstance(skills, dict):
        return "% No skills configured in master_profile_data.json\n"

    items: list[str] = []
    for raw_cat, raw_vals in skills.items():
        vals = clean_list(raw_vals)
        if vals:
            cat = format_skill_category(str(raw_cat))
            joined = ", ".join(tex_escape(v) for v in vals)
            items.append(rf"  \item \textbf{{{cat}:}} {joined}")

    if not items:
        return "% No skills configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------SKILLS-----------%",
        r"\section{Skills}",
        r"\begin{itemize}[leftmargin=1.5em, labelsep=0.5em, itemsep=2pt]",
        *items,
        r"\end{itemize}",
    ]) + "\n"


def render_experience(data: dict[str, Any]) -> str:
    entries = data.get("experience")
    if not isinstance(entries, list):
        return "% No experience configured in master_profile_data.json\n"

    blocks: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        title = clean_str(entry.get("title"))
        company = clean_str(entry.get("company"))
        if not (title or company):
            continue
        dates = tex_dates(clean_str(entry.get("dates")))
        location = tex_escape(clean_str(entry.get("location")))
        bullets = clean_list(entry.get("responsibilities"))

        block = [
            r"    \resumeSubheading",
            rf"      {{{tex_escape(company)}}}{{{dates}}}",
            rf"      {{{tex_escape(title)}}}{{{location}}}",
        ]
        if bullets:
            block.append(r"      \resumeItemListStart")
            for b in bullets:
                block.append(rf"        \resumeItem{{{tex_dates(b)}}}")
            block.append(r"      \resumeItemListEnd")
        blocks.append("\n".join(block))

    if not blocks:
        return "% No experience configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------EXPERIENCE-----------%",
        r"\section{Professional Experience}",
        r"  \resumeSubHeadingListStart",
        "",
        "\n\n".join(blocks),
        "",
        r"  \resumeSubHeadingListEnd",
    ]) + "\n"


def render_education(data: dict[str, Any]) -> str:
    entries = data.get("education")
    if not isinstance(entries, list):
        return "% No education configured in master_profile_data.json\n"

    blocks: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        degree = clean_str(entry.get("degree"))
        institution = clean_str(entry.get("institution"))
        if not (degree or institution):
            continue
        location = tex_escape(clean_str(entry.get("location")))
        dates = tex_dates(clean_str(entry.get("dates")))

        details: list[str] = []
        focus = clean_str(entry.get("focus"))
        grade = clean_str(entry.get("gpa_or_grade"))
        thesis = clean_str(entry.get("thesis"))
        coursework = clean_list(entry.get("coursework"))
        if focus:
            details.append(rf"        \resumeItem{{Focus: {tex_escape(focus)}}}")
        if grade:
            details.append(rf"        \resumeItem{{Grade / GPA: {tex_escape(grade)}}}")
        if thesis:
            details.append(rf"        \resumeItem{{Thesis: {tex_escape(thesis)}}}")
        if coursework:
            details.append(
                rf"        \resumeItem{{Relevant Coursework: {', '.join(tex_escape(c) for c in coursework)}}}"
            )

        block = [
            r"    \resumeSubheading",
            rf"      {{{tex_escape(institution)}}}{{{location}}}",
            rf"      {{{tex_escape(degree)}}}{{{dates}}}",
        ]
        if details:
            block.append(r"      \resumeItemListStart")
            block.extend(details)
            block.append(r"      \resumeItemListEnd")
        blocks.append("\n".join(block))

    if not blocks:
        return "% No education configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------EDUCATION-----------%",
        r"\section{Education}",
        r"  \resumeSubHeadingListStart",
        "\n\n".join(blocks),
        r"  \resumeSubHeadingListEnd",
    ]) + "\n"


def render_projects(data: dict[str, Any]) -> str:
    entries = data.get("projects")
    if not isinstance(entries, list):
        return "% No projects configured in master_profile_data.json\n"

    blocks: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        name = clean_str(entry.get("name"))
        if not name:
            continue
        stack = clean_list(entry.get("tech_stack"))
        url = clean_str(entry.get("url"))
        context = tex_dates(clean_str(entry.get("context_or_date")))
        desc = clean_list(entry.get("description"))

        heading_parts = [rf"\textbf{{{tex_escape(name)}}}"]
        if stack:
            heading_parts.append(rf"\emph{{{', '.join(tex_escape(s) for s in stack)}}}")
        if url:
            href, _ = normalize_url(url)
            link_label = "GitHub" if "github.com" in url.lower() else "Link"
            heading_parts.append(rf"\href{{{href}}}{{\underline{{{link_label}}}}}")

        heading = " $|$ ".join(heading_parts)
        block = [
            r"      \resumeProjectHeading",
            rf"          {{{heading}}}{{{context}}}",
        ]
        if desc:
            block.append(r"          \resumeItemListStart")
            for d in desc:
                block.append(rf"            \resumeItem{{{tex_dates(d)}}}")
            block.append(r"          \resumeItemListEnd")
        blocks.append("\n".join(block))

    if not blocks:
        return "% No projects configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------PROJECTS-----------%",
        r"\section{Projects \& Academic Work}",
        r"    \resumeSubHeadingListStart",
        "",
        "\n\n".join(blocks),
        "",
        r"    \resumeSubHeadingListEnd",
    ]) + "\n"


def render_languages(data: dict[str, Any]) -> str:
    entries = data.get("languages")
    if not isinstance(entries, list):
        return "% No languages configured in master_profile_data.json\n"

    parts: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        lang = clean_str(entry.get("language"))
        level = clean_str(entry.get("level"))
        if lang:
            if level:
                parts.append(rf"\textbf{{{tex_escape(lang)}:}} {tex_escape(level)}")
            else:
                parts.append(rf"\textbf{{{tex_escape(lang)}}}")

    if not parts:
        return "% No languages configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------LANGUAGES-----------%",
        r"\section{Languages}",
        r"\begin{itemize}[leftmargin=1.5em, labelsep=0.5em, itemsep=2pt]",
        "  \\item " + r" \quad $|$ \quad ".join(parts),
        r"\end{itemize}",
    ]) + "\n"


def render_certificates(data: dict[str, Any]) -> str:
    entries = data.get("certifications")
    if not isinstance(entries, list):
        return "% No certifications configured in master_profile_data.json\n"

    lines: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        name = clean_str(entry.get("name"))
        if not name:
            continue
        issuer = clean_str(entry.get("issuer"))
        date = tex_dates(clean_str(entry.get("date")))
        entry_str = rf"     \textbf{{{tex_escape(name)}}}"
        if issuer:
            entry_str += f" -- {tex_escape(issuer)}"
        if date:
            entry_str += rf" \hfill {date}"
        lines.append(entry_str)

    if not lines:
        return "% No certifications configured in master_profile_data.json\n"

    body = " \\\\\n".join(lines)
    return "\n".join([
        "%-----------CERTIFICATES-----------%",
        r"\section{Certificates}",
        r" \begin{itemize}[leftmargin=0.15in, label={}]",
        r"    \small{\item{",
        body,
        r"    }}",
        r" \end{itemize}",
    ]) + "\n"


def render_volunteering(data: dict[str, Any]) -> str:
    entries = data.get("volunteering")
    if not isinstance(entries, list):
        return "% No volunteering configured in master_profile_data.json\n"

    items: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        role = clean_str(entry.get("role_or_organization"))
        if not role:
            continue
        location = clean_str(entry.get("location"))
        dates = clean_str(entry.get("dates"))
        desc = clean_str(entry.get("description"))

        meta_parts = [tex_dates(p) for p in (location, dates) if p]
        meta = r" $\vert$ ".join(meta_parts)
        line = rf"    \item \textbf{{{tex_escape(role)}}}"
        if meta:
            line += rf" \hfill \textit{{{meta}}}"
        if desc:
            line += " \\\\\n    " + tex_dates(desc)
        items.append(line)

    if not items:
        return "% No volunteering configured in master_profile_data.json\n"

    return "\n".join([
        "%-----------VOLUNTEERING & COMMUNITY-----------%",
        r"\section{Volunteering \& Community}",
        r"  \begin{itemize}[leftmargin=1.5em, labelsep=0.5em, itemsep=2pt]",
        *items,
        r"  \end{itemize}",
    ]) + "\n"


def render_interests(data: dict[str, Any]) -> str:
    interests = clean_list(data.get("interests"))
    if not interests:
        return "% No interests configured in master_profile_data.json\n"
    return "\n".join([
        "%-----------INTERESTS-----------%",
        r"\section{Interests}",
        r"\begin{itemize}[leftmargin=1.5em, labelsep=0.5em, itemsep=2pt]",
        "  \\item " + ", ".join(tex_escape(i) for i in interests),
        r"\end{itemize}",
    ]) + "\n"


SECTION_RENDERERS = [
    ("personal_info", "heading.tex", render_heading),
    ("summary", "summary.tex", render_summary),
    ("skills", "skills.tex", render_skills),
    ("experience", "experience.tex", render_experience),
    ("education", "education.tex", render_education),
    ("projects", "projects.tex", render_projects),
    ("languages", "languages.tex", render_languages),
    ("certifications", "certificates.tex", render_certificates),
    ("volunteering", "volunteering.tex", render_volunteering),
    ("interests", "interests.tex", render_interests),
]


def sync_from_json(json_path: Path, sections_dir: Path) -> list[Path]:
    """Read master JSON and write all cv/sections/*.tex files."""
    with json_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    sections_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for _, filename, fn in SECTION_RENDERERS:
        target = sections_dir / filename
        target.write_text(fn(data), encoding="utf-8")
        written.append(target)
    return written


def sync_company_overrides(
    comp_dir: Path, out_dir: Path | None = None, master_json: Path = DEFAULT_JSON
) -> list[Path]:
    """Generate only the tailored .tex overrides specified in <comp_dir>/tailored.json."""
    tailored_path = comp_dir / "tailored.json"
    if not tailored_path.is_file():
        return []

    target_dir = out_dir or comp_dir
    target_dir.mkdir(parents=True, exist_ok=True)

    with tailored_path.open("r", encoding="utf-8") as f:
        tailored = json.load(f)

    master: dict[str, Any] = {}
    if master_json.is_file():
        with master_json.open("r", encoding="utf-8") as f:
            master = json.load(f)

    written: list[Path] = []
    if "personal_info" in tailored or "target_title" in tailored:
        merged_info = dict(master.get("personal_info") or {})
        merged_info.update(tailored.get("personal_info") or {})
        if "target_title" in tailored:
            merged_info["target_title"] = tailored["target_title"]
        heading_target = target_dir / "heading.tex"
        heading_target.write_text(render_heading({"personal_info": merged_info}), encoding="utf-8")
        written.append(heading_target)

    for json_key, filename, fn in SECTION_RENDERERS:
        if json_key == "personal_info" or json_key not in tailored:
            continue
        target = target_dir / filename
        target.write_text(fn(tailored), encoding="utf-8")
        written.append(target)

    if "layout_research" in tailored or "layout" in tailored:
        is_research = bool(tailored.get("layout_research")) or tailored.get("layout") == "research"
        marker = target_dir / "layout_research.tex"
        if is_research:
            marker.touch()
            written.append(marker)
        elif marker.exists():
            marker.unlink()

    return written


def main() -> int:
    if len(sys.argv) >= 3 and sys.argv[1] == "--company":
        comp_dir = Path(sys.argv[2]).resolve()
        out_dir = None
        if len(sys.argv) >= 5 and sys.argv[3] == "--out-dir":
            out_dir = Path(sys.argv[4]).resolve()
        written = sync_company_overrides(comp_dir, out_dir=out_dir)
        print(f"==> Synced {len(written)} tailored override(s) in '{comp_dir.name}' from tailored.json.")
        return 0

    json_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_JSON
    if not json_path.is_file():
        print(f"Error: Profile JSON not found at '{json_path}'.", file=sys.stderr)
        return 1

    written = sync_from_json(json_path, SECTIONS_DIR)
    try:
        display_json = json_path.relative_to(ROOT_DIR)
    except ValueError:
        display_json = json_path
    print(f"==> Synced {len(written)} sections in '{SECTIONS_DIR.relative_to(ROOT_DIR)}' from '{display_json}'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
