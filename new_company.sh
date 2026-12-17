#!/usr/bin/env bash
set -e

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

# Safely escape LaTeX special characters (& % $ # _) and sed replacement delimiters
LATEX_COMPANY_NAME="$(printf '%s\n' "$COMPANY_NAME" | sed -e 's/\\/\\\\/g' -e 's/[&%$#_]/\\&/g')"
ESCAPED_LATEX_COMPANY_NAME="$(printf '%s\n' "$LATEX_COMPANY_NAME" | sed 's/[&|\\]/\\&/g')"
if [ -f "$TARGET_DIR/cover_letter.tex" ]; then
    sed -i "s|COMPANY_NAME|$ESCAPED_LATEX_COMPANY_NAME|g" "$TARGET_DIR/cover_letter.tex"
fi
if [ -f "$TARGET_DIR/summary.tex.example" ]; then
    sed -i "s|COMPANY_NAME|$ESCAPED_LATEX_COMPANY_NAME|g" "$TARGET_DIR/summary.tex.example"
fi

echo "==> Done! New company application initialized for '$COMPANY_NAME'."
echo ""
echo "Location: $TARGET_DIR"
echo ""
echo "Next steps:"
echo "  1. Edit $TARGET_DIR/cover_letter.tex"
echo "  2. (Optional) Tailor any CV section by adding overrides in $TARGET_DIR/"
echo "       (e.g. summary.tex, skills.tex, experience.tex, projects.tex)"
echo "       Anything omitted automatically uses your master CV."
echo "  3. Build PDFs:"
echo "       ./build.sh $DIR_NAME"
echo ""
