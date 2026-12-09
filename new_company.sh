#!/usr/bin/env bash
set -e

if [ -z "$1" ]; then
    echo "Usage: $0 <company_name>"
    echo "Example: $0 Google"
    exit 1
fi

COMPANY_NAME="$1"
# Lowercase directory name, replacing spaces with underscores
DIR_NAME="$(echo "$COMPANY_NAME" | tr '[:upper:]' '[:lower:]' | tr ' ' '_')"
TARGET_DIR="companies/$DIR_NAME"

if [ -d "$TARGET_DIR" ]; then
    echo "Error: Directory '$TARGET_DIR' already exists."
    exit 1
fi

echo "==> Creating new company workspace at '$TARGET_DIR'..."
mkdir -p "$TARGET_DIR"
cp -r companies/_template/* "$TARGET_DIR/"

# Replace COMPANY_NAME placeholder
if [ -f "$TARGET_DIR/cover_letter.tex" ]; then
    sed -i "s/COMPANY_NAME/$COMPANY_NAME/g" "$TARGET_DIR/cover_letter.tex"
fi
if [ -f "$TARGET_DIR/summary.tex.example" ]; then
    sed -i "s/COMPANY_NAME/$COMPANY_NAME/g" "$TARGET_DIR/summary.tex.example"
fi

echo "==> Done! New company application initialized for '$COMPANY_NAME'."
echo ""
echo "Location: $TARGET_DIR"
echo ""
echo "Next steps:"
echo "  1. Edit $TARGET_DIR/cover_letter.tex"
echo "  2. (Optional) Tailor CV sections:"
echo "       - To customize summary: rename summary.tex.example -> summary.tex"
echo "       - To customize skills: create skills.tex"
echo "       - Otherwise, the master CV is automatically used."
echo "  3. Build application:"
echo "       ./build.sh $DIR_NAME"
echo ""
