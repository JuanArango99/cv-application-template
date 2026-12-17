#!/usr/bin/env bash
set -e

# Determine project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CALL_DIR="$(pwd)"

cd "$SCRIPT_DIR"

# Auto-detect applicant name from instructions/master_profile_data.json if not set
resolve_applicant_name() {
    if [ -n "${APPLICANT_NAME:-}" ]; then
        echo "$APPLICANT_NAME"
        return
    fi

    local profile_json="instructions/master_profile_data.json"
    if [ -f "$profile_json" ] && command -v python3 >/dev/null 2>&1; then
        local detected
        detected=$(python3 - "$profile_json" <<'PYEOF' 2>/dev/null || true
import json, re, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
name = (data.get("personal_info") or {}).get("name", "").strip()
if name and not name.startswith("<"):
    safe = re.sub(r"\s+", "_", name)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "", safe)
    if safe:
        print(safe)
PYEOF
        )
        if [ -n "$detected" ]; then
            echo "$detected"
            return
        fi
    fi

    echo "Applicant"
}

APPLICANT_NAME="$(resolve_applicant_name)"

print_prereq_help() {
    echo ""
    echo "How to install LaTeX (pdflatex) and pdfinfo:"
    echo "  Ubuntu / Debian:  sudo apt update && sudo apt install -y texlive-latex-recommended texlive-fonts-extra texlive-latex-extra poppler-utils"
    echo "  macOS (Homebrew): brew install --cask mactex && brew install poppler"
    echo "  Windows (WSL):    Use the Ubuntu/Debian command inside WSL, or install MiKTeX"
}

check_prereqs() {
    local missing=0
    if ! command -v pdflatex >/dev/null 2>&1; then
        echo "Error: 'pdflatex' is not installed or not on PATH."
        missing=1
    fi
    if [ "$missing" -ne 0 ]; then
        print_prereq_help
        exit 1
    fi
}

run_check() {
    echo "=========================================="
    echo "  Workspace Readiness Check"
    echo "=========================================="
    local ok=1
    if command -v pdflatex >/dev/null 2>&1; then
        echo "[OK] pdflatex found: $(command -v pdflatex)"
    else
        echo "[MISSING] pdflatex"
        ok=0
    fi

    if command -v pdfinfo >/dev/null 2>&1; then
        echo "[OK] pdfinfo found: $(command -v pdfinfo)"
    else
        echo "[OPTIONAL] pdfinfo not found (used only to print PDF page counts)"
    fi

    if [ -f "instructions/master_profile_data.json" ]; then
        echo "[OK] instructions/master_profile_data.json exists (Applicant: $APPLICANT_NAME)"
    else
        echo "[SETUP NEEDED] instructions/master_profile_data.json not found yet."
        echo "               Ask your AI assistant to set up your master profile, or copy"
        echo "               instructions/master_profile_data.example.json to instructions/master_profile_data.json."
    fi

    if [ -f "cv/sections/heading.tex" ] && grep -q "Your Name" "cv/sections/heading.tex"; then
        echo "[SETUP NEEDED] cv/sections/ still contains template placeholders."
    elif [ -f "cv/sections/heading.tex" ]; then
        echo "[OK] cv/sections/heading.tex is generated."
    else
        echo "[INFO] cv/sections/ will be generated automatically when you run ./build.sh."
    fi

    if [ "$ok" -eq 0 ]; then
        print_prereq_help
        exit 1
    fi
}

print_page_count() {
    local label="$1"
    local pdf_path="$2"
    if [ -f "$pdf_path" ] && command -v pdfinfo >/dev/null 2>&1; then
        local pages
        pages=$(pdfinfo "$pdf_path" 2>/dev/null | grep "Pages:" || true)
        if [ -n "$pages" ]; then
            echo "  ${label}${pages}"
        fi
    fi
}

run_pdflatex() {
    local work_dir="$1"
    local out_dir="$2"
    local tex_file="$3"
    local tex_inputs="$4"
    local log_out="$out_dir/pdflatex_stdout.log"

    if ! (
        cd "$work_dir"
        if [ -n "$tex_inputs" ]; then
            TEXINPUTS="$tex_inputs" pdflatex -interaction=nonstopmode -halt-on-error -output-directory="$out_dir" "$tex_file" > "$log_out" 2>&1
        else
            pdflatex -interaction=nonstopmode -halt-on-error -output-directory="$out_dir" "$tex_file" > "$log_out" 2>&1
        fi
    ); then
        echo ""
        echo "Error: LaTeX compilation failed for '$work_dir/$tex_file'."
        echo "Last 30 lines of compiler output:"
        echo "------------------------------------------"
        tail -n 30 "$log_out" || true
        echo "------------------------------------------"
        rm -rf "$out_dir"
        exit 1
    fi
}

# Format company directory name into TitleCase (customize special casings here if needed)
format_company_name() {
    local raw="$1"
    echo "$raw" | awk -F'_' 'BEGIN { OFS="_" } {
        for (i=1; i<=NF; i++) {
            $i = toupper(substr($i,1,1)) substr($i,2)
        }
        $1=$1; print
    }'
}

has_company_overrides() {
    local comp_dir="$1"
    local override_files=(
        "heading.tex"
        "summary.tex"
        "skills.tex"
        "experience.tex"
        "education.tex"
        "projects.tex"
        "languages.tex"
        "certificates.tex"
        "volunteering.tex"
        "interests.tex"
        "layout_research.tex"
        "resume.tex"
        "tailored.json"
    )
    for f in "${override_files[@]}"; do
        if [ -f "$comp_dir/$f" ]; then
            return 0
        fi
    done
    return 1
}

sync_company_sections() {
    local comp_dir="$1"
    local tailored_json="$comp_dir/tailored.json"
    local sync_marker="$comp_dir/.synced_from_json"
    local master_json="instructions/master_profile_data.json"

    if [ ! -f "$tailored_json" ] || ! command -v python3 >/dev/null 2>&1; then
        return 0
    fi

    if [ ! -f "$sync_marker" ] || [ "$tailored_json" -nt "$sync_marker" ] || { [ -f "$master_json" ] && [ "$master_json" -nt "$sync_marker" ]; }; then
        python3 scripts/sync_master.py --company "$comp_dir"
        touch "$sync_marker"
    fi
}

sync_master_sections() {
    local force="${1:-0}"
    local profile_json="instructions/master_profile_data.json"
    local example_json="instructions/master_profile_data.example.json"
    local sync_marker="cv/sections/.synced_from_json"

    if [ ! -f "$profile_json" ]; then
        if [ "$force" -eq 1 ]; then
            echo "Error: '$profile_json' not found. Create it from instructions/master_profile_data.example.json first."
            exit 1
        fi
        if [ ! -f "cv/sections/heading.tex" ] && [ -f "$example_json" ] && command -v python3 >/dev/null 2>&1; then
            python3 scripts/sync_master.py "$example_json"
        fi
        return 0
    fi

    if ! command -v python3 >/dev/null 2>&1; then
        if [ "$force" -eq 1 ]; then
            echo "Error: 'python3' is required for syncing master_profile_data.json."
            exit 1
        fi
        return 0
    fi

    if [ "$force" -eq 1 ] || [ ! -f "$sync_marker" ] || [ "$profile_json" -nt "$sync_marker" ]; then
        python3 scripts/sync_master.py "$profile_json"
        touch "$sync_marker"
    fi
}

# ----------------------------------------------------
# Build Master CV
# ----------------------------------------------------
build_cv() {
    check_prereqs
    sync_master_sections 0
    echo "=========================================="
    echo "  Building Master CV"
    echo "=========================================="
    mkdir -p output

    local temp_build_dir
    temp_build_dir=$(mktemp -d "/tmp/cv_build_master_XXXXXX")

    run_pdflatex "cv" "$temp_build_dir" "resume.tex" ""
    run_pdflatex "cv" "$temp_build_dir" "resume.tex" ""

    cp -f "$temp_build_dir/resume.pdf" "output/${APPLICANT_NAME}_CV.pdf"
    cp -f "$temp_build_dir/resume.pdf" "${APPLICANT_NAME}_CV.pdf"
    rm -rf "$temp_build_dir"
    rm -rf cv/output

    echo "==> Master CV ready: output/${APPLICANT_NAME}_CV.pdf"
    print_page_count "" "output/${APPLICANT_NAME}_CV.pdf"
    echo ""
}

# ----------------------------------------------------
# Build Single Company Application
# ----------------------------------------------------
build_company() {
    check_prereqs
    sync_master_sections 0
    local comp_dir="$1"
    sync_company_sections "$comp_dir"
    local comp_key
    comp_key="$(basename "$comp_dir")"
    local comp_name
    comp_name="$(format_company_name "$comp_key")"

    if [ ! -d "$comp_dir" ] || [ "$comp_key" = "_template" ]; then
        return
    fi

    echo "=========================================="
    echo "  Building Application: $comp_name"
    echo "=========================================="

    local out_dir="$comp_dir/output"
    mkdir -p "$out_dir"

    local temp_build_dir
    temp_build_dir=$(mktemp -d "/tmp/cv_build_${comp_key}_XXXXXX")

    # 1. Compile Cover Letter
    local cl_target="$out_dir/${APPLICANT_NAME}_Cover_Letter_${comp_name}.pdf"
    if [ -f "$comp_dir/cover_letter.tex" ]; then
        echo "==> Compiling $comp_name Cover Letter..."
        run_pdflatex "$comp_dir" "$temp_build_dir" "cover_letter.tex" ""
        if [ -f "$temp_build_dir/cover_letter.pdf" ]; then
            cp -f "$temp_build_dir/cover_letter.pdf" "$cl_target"
        fi
    else
        echo "Warning: No cover_letter.tex found in $comp_dir"
    fi

    # 2. Compile CV (Tailored or Master)
    local cv_target="$out_dir/${APPLICANT_NAME}_CV_${comp_name}.pdf"
    if has_company_overrides "$comp_dir"; then
        echo "==> Compiling $comp_name Tailored CV (custom sections detected)..."
        local resume_src="../../cv/resume.tex"
        [ -f "$comp_dir/resume.tex" ] && resume_src="resume.tex"
        run_pdflatex "$comp_dir" "$temp_build_dir" "$resume_src" ".:../../cv:../../cv/sections:"
        run_pdflatex "$comp_dir" "$temp_build_dir" "$resume_src" ".:../../cv:../../cv/sections:"
        if [ -f "$temp_build_dir/resume.pdf" ]; then
            cp -f "$temp_build_dir/resume.pdf" "$cv_target"
        fi
    else
        echo "==> Using Master CV (no company-specific overrides found)..."
        if [ ! -f "output/${APPLICANT_NAME}_CV.pdf" ]; then
            build_cv
        fi
        cp -f "output/${APPLICANT_NAME}_CV.pdf" "$cv_target"
    fi

    # 3. Clean up temp build files
    rm -rf "$temp_build_dir"
    find "$out_dir" -type f \( -name "*.aux" -o -name "*.log" -o -name "*.out" -o -name "*.fls" -o -name "*.fdb_latexmk" -o -name "*.synctex.gz" -o -name "cover_letter.pdf" -o -name "resume.pdf" \) -delete

    echo "==> Done! PDFs ready in $comp_dir/output/:"
    print_page_count "Cover Letter: " "$cl_target"
    print_page_count "CV:           " "$cv_target"
    echo ""
}

# ----------------------------------------------------
# Clean Temporary Files
# ----------------------------------------------------
clean_temp() {
    echo "==> Cleaning LaTeX auxiliary files and intermediate outputs..."
    find . -type f \( -name "*.aux" -o -name "*.log" -o -name "*.out" -o -name "*.fls" -o -name "*.fdb_latexmk" -o -name "*.synctex.gz" -o -name "cover_letter.pdf" -o -name "resume.pdf" \) -delete
    rm -f texput.log
    rm -rf cv/output
    echo "==> Clean complete."
}

# ----------------------------------------------------
# Target Resolution
# ----------------------------------------------------
TARGET="${1:-}"

if [ -z "$TARGET" ]; then
    if [[ "$CALL_DIR" == *"/companies/"* ]]; then
        TARGET="$(basename "$CALL_DIR")"
    else
        TARGET="all"
    fi
fi

case "$TARGET" in
    check|doctor)
        run_check
        exit 0
        ;;
    sync)
        sync_master_sections 1
        exit 0
        ;;
    clean)
        clean_temp
        exit 0
        ;;
    cv|base)
        build_cv
        ;;
    all)
        build_cv
        for dir in companies/*; do
            if [ -d "$dir" ] && [ "$(basename "$dir")" != "_template" ]; then
                build_company "$dir"
            fi
        done
        ;;
    *)
        TARGET_DIR="companies/$TARGET"
        if [ -d "$TARGET_DIR" ]; then
            if [ ! -f "output/${APPLICANT_NAME}_CV.pdf" ]; then
                build_cv
            fi
            build_company "$TARGET_DIR"
        else
            echo "Error: Unknown target '$TARGET'"
            echo ""
            echo "Usage:"
            echo "  $0 check          # Check LaTeX tools and profile setup"
            echo "  $0 sync           # Regenerate cv/sections/ from master_profile_data.json"
            echo "  $0                # Build master CV and all company applications"
            echo "  $0 all            # Build master CV and all company applications"
            echo "  $0 cv             # Build master CV only"
            echo "  $0 <company>      # Build specific company (e.g. $0 acme)"
            echo "  $0 clean          # Remove all temporary auxiliary files"
            exit 1
        fi
        ;;
esac

echo "==> All builds completed successfully!"
