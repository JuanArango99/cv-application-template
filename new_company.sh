#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ -z "$1" ]; then
    echo "Usage: $0 <company_name>"
    echo "Example: $0 \"Acme Corp\""
    exit 1
fi

COMPANY_NAME="$*"
# Lowercase directory name, replacing non-alphanumeric runs with underscores
DIR_NAME="$(echo "$COMPANY_NAME" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/_/g; s/^_+//; s/_+$//')"
if [ -z "$DIR_NAME" ]; then
    echo "Error: Company name '$COMPANY_NAME' does not contain valid alphanumeric characters."
    exit 1
fi

TARGET_DIR="companies/$DIR_NAME"

if [ -d "$TARGET_DIR" ]; then
    echo "Error: Directory '$TARGET_DIR' already exists."
    exit 1
fi

echo "==> Creating new company workspace at '$TARGET_DIR'..."
mkdir -p "$TARGET_DIR"
cp -r companies/_template/* "$TARGET_DIR/"

# Safely replace COMPANY_NAME (portable across Linux and macOS) and prefill header from master profile if present
if [ -f "$TARGET_DIR/cover_letter.tex" ]; then
    if command -v python3 >/dev/null 2>&1; then
        python3 - "$TARGET_DIR/cover_letter.tex" "$COMPANY_NAME" <<'PYEOF'
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path("scripts").resolve()))
from sync_master import clean_str, render_heading, tex_escape

cl_path = Path(sys.argv[1])
company_name = sys.argv[2]
text = cl_path.read_text(encoding="utf-8")
text = text.replace("COMPANY_NAME", tex_escape(company_name))

profile_path = Path("instructions/master_profile_data.json")
if profile_path.is_file():
    try:
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        heading_tex = render_heading(data).strip()
        text = re.sub(
            r"%----------HEADER.*?\\end\{center\}",
            lambda _: heading_tex,
            text,
            count=1,
            flags=re.S,
        )
        name = clean_str((data.get("personal_info") or {}).get("name"))
        if name:
            text = text.replace(r"\textbf{Your Name}", rf"\textbf{{{tex_escape(name)}}}")
    except Exception:
        pass

cl_path.write_text(text, encoding="utf-8")
PYEOF
    else
        LATEX_COMPANY_NAME="$(printf '%s\n' "$COMPANY_NAME" | sed -e 's/\\/\\\\/g' -e 's/[&%$#_]/\\&/g')"
        ESCAPED_LATEX_COMPANY_NAME="$(printf '%s\n' "$LATEX_COMPANY_NAME" | sed 's/[&|\\]/\\&/g')"
        tmp_cl="$(mktemp)"
        sed "s|COMPANY_NAME|$ESCAPED_LATEX_COMPANY_NAME|g" "$TARGET_DIR/cover_letter.tex" > "$tmp_cl"
        mv "$tmp_cl" "$TARGET_DIR/cover_letter.tex"
    fi
fi

echo "==> Done! New company application initialized for '$COMPANY_NAME'."
echo ""
echo "Location: $TARGET_DIR"
echo ""
echo "Next steps:"
echo "  1. Add tailored.json (or edit cover_letter.tex) in $TARGET_DIR/"
echo "  2. Build PDFs:"
echo "       ./build.sh $DIR_NAME"
echo ""
