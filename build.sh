#!/usr/bin/env bash
set -e

# Determine project root directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CALL_DIR="$(pwd)"

cd "$SCRIPT_DIR"

# Customize output filename prefix (override via: APPLICANT_NAME="First_Last" ./build.sh)
APPLICANT_NAME="${APPLICANT_NAME:-Applicant}"

# Format company directory name into TitleCase (customize special casings here if needed)
format_company_name() {
    local raw="$1"
    echo "$raw" | awk -F'_' '{
        for (i=1; i<=NF; i++) {
            $i = toupper(substr($i,1,1)) substr($i,2)
        }
        OFS="_"; print
    }'
}

# ----------------------------------------------------
# Build Master CV
# ----------------------------------------------------
build_cv() {
    echo "=========================================="
    echo "  Building Master CV"
    echo "=========================================="
    mkdir -p output

    local temp_build_dir
    temp_build_dir=$(mktemp -d "/tmp/cv_build_master_XXXXXX")

    (
        cd cv
        pdflatex -interaction=nonstopmode -output-directory="$temp_build_dir" resume.tex > /dev/null
        pdflatex -interaction=nonstopmode -output-directory="$temp_build_dir" resume.tex > /dev/null
    )

    cp -f "$temp_build_dir/resume.pdf" "output/${APPLICANT_NAME}_CV.pdf"
    cp -f "$temp_build_dir/resume.pdf" "${APPLICANT_NAME}_CV.pdf"
    rm -rf "$temp_build_dir"
    rm -rf cv/output

    echo "==> Master CV ready: output/${APPLICANT_NAME}_CV.pdf"
    pdfinfo "output/${APPLICANT_NAME}_CV.pdf" | grep "Pages:" | sed 's@^@  @'
    echo ""
}

# ----------------------------------------------------
# Build Single Company Application
# ----------------------------------------------------
build_company() {
    local comp_dir="$1"
    local comp_key="$(basename "$comp_dir")"
    local comp_name="$(format_company_name "$comp_key")"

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
        (
            cd "$comp_dir"
            pdflatex -interaction=nonstopmode -output-directory="$temp_build_dir" cover_letter.tex > /dev/null
        )
        if [ -f "$temp_build_dir/cover_letter.pdf" ]; then
            cp -f "$temp_build_dir/cover_letter.pdf" "$cl_target"
        fi
    else
        echo "Warning: No cover_letter.tex found in $comp_dir"
    fi

    # 2. Compile CV (Tailored or Master)
    local cv_target="$out_dir/${APPLICANT_NAME}_CV_${comp_name}.pdf"
    if [ -f "$comp_dir/summary.tex" ] || [ -f "$comp_dir/skills.tex" ] || [ -f "$comp_dir/projects.tex" ] || [ -f "$comp_dir/volunteering.tex" ] || [ -f "$comp_dir/resume.tex" ] || [ -f "$comp_dir/heading.tex" ]; then
        echo "==> Compiling $comp_name Tailored CV (custom sections detected)..."
        (
            cd "$comp_dir"
            local resume_src="../../cv/resume.tex"
            [ -f "resume.tex" ] && resume_src="resume.tex"
            TEXINPUTS=".:../../cv:../../cv/sections:" pdflatex -interaction=nonstopmode -output-directory="$temp_build_dir" "$resume_src" > /dev/null
        )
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
    [ -f "$cl_target" ] && pdfinfo "$cl_target" | grep "Pages:" | sed "s@^@  Cover Letter: @"
    [ -f "$cv_target" ] && pdfinfo "$cv_target" | grep "Pages:" | sed "s@^@  CV:           @"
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
TARGET="$1"

if [ -z "$TARGET" ]; then
    if [[ "$CALL_DIR" == *"/companies/"* ]]; then
        TARGET="$(basename "$CALL_DIR")"
    else
        TARGET="all"
    fi
fi

case "$TARGET" in
    clean)
        clean_temp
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
