#!/usr/bin/env bash
set -euo pipefail

BUMP_TYPE="${1:-patch}"

PROJECT_ROOT="$(git rev-parse --show-toplevel)"
VERSION_FILE="$PROJECT_ROOT/VERSION"
CHANGELOG="$PROJECT_ROOT/CHANGELOG.md"

# ----------------------------------------
# Get current version
# ----------------------------------------
if [[ -f "$VERSION_FILE" ]]; then
  CURRENT_VERSION=$(cat "$VERSION_FILE")
else
  echo "VERSION file not found. Initializing to 0.0.0"
  CURRENT_VERSION="0.0.0"
fi

echo "Current version: v$CURRENT_VERSION"

BASE=$(echo "$CURRENT_VERSION" | sed 's/-.*//')
IFS='.' read -r MAJOR MINOR PATCH <<< "$BASE"

# ----------------------------------------
# Bump version
# ----------------------------------------
case "$BUMP_TYPE" in
  major)
    MAJOR=$((MAJOR + 1))
    MINOR=0
    PATCH=0
    ;;
  minor)
    MINOR=$((MINOR + 1))
    PATCH=0
    ;;
  patch)
    PATCH=$((PATCH + 1))
    ;;
  *)
    echo "Invalid bump type"
    exit 1
    ;;
esac

NEXT_VERSION="$MAJOR.$MINOR.$PATCH"

echo "Next version: v$NEXT_VERSION"

TODAY=$(date +%Y-%m-%d)

# ----------------------------------------
# Determine commit range
# ----------------------------------------
if git describe --tags --abbrev=0 >/dev/null 2>&1; then
  PREVIOUS_TAG=$(git describe --tags --abbrev=0)
  RANGE="$PREVIOUS_TAG..HEAD"
else
  echo "No previous tag found. Generating changelog from all commits..."
  RANGE=""
fi

# ----------------------------------------
# Get commits
# ----------------------------------------
RAW_COMMITS=$(git log $RANGE --pretty=format:"%s (%h)" --no-merges)

FEATURES=""
CHORES=""
JIRA=""
OTHERS=""

while IFS= read -r commit; do
  if [[ "$commit" =~ ^feat(\(.*\))?: ]]; then
    FEATURES+="- ${commit#feat*: }\n"
  elif [[ "$commit" =~ ^chore(\(.*\))?: ]]; then
    CHORES+="- ${commit#chore*: }\n"
  elif [[ "$commit" =~ [A-Z]+-[0-9]+ ]]; then
    JIRA+="- $commit\n"
  else
    OTHERS+="- $commit\n"
  fi
done <<< "$RAW_COMMITS"

# ----------------------------------------
# Build release notes
# ----------------------------------------
RELEASE_NOTES="## [v$NEXT_VERSION] — $TODAY

"

[[ -n "$FEATURES" ]] && RELEASE_NOTES+="### Features\n\n$FEATURES\n"
[[ -n "$CHORES" ]] && RELEASE_NOTES+="### Chores\n\n$CHORES\n"
[[ -n "$JIRA" ]] && RELEASE_NOTES+="### Jira Tickets\n\n$JIRA\n"
[[ -n "$OTHERS" ]] && RELEASE_NOTES+="### Other Changes\n\n$OTHERS\n"

echo "═══════════════════════════════════════"
echo "  Release Notes"
echo "═══════════════════════════════════════"
echo
echo -e "$RELEASE_NOTES"

# ----------------------------------------
# Update files
# ----------------------------------------
echo "$NEXT_VERSION" > "$VERSION_FILE"

if [[ -f "$CHANGELOG" ]]; then
  EXISTING=$(cat "$CHANGELOG")
  echo -e "# Changelog\n\n$RELEASE_NOTES\n$EXISTING" > "$CHANGELOG"
else
  echo -e "# Changelog\n\n$RELEASE_NOTES" > "$CHANGELOG"
fi

# ----------------------------------------
# Commit & tag
# ----------------------------------------
git add VERSION CHANGELOG.md
git commit -m "chore(release): v$NEXT_VERSION"

git tag -a "v$NEXT_VERSION" -m "Release v$NEXT_VERSION"

echo "Release v$NEXT_VERSION created"