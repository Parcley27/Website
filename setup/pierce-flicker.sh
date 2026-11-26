#!/bin/bash
# Rebuilds the FLICKER paper page from the newest paper markdown in the FLICKER GitHub repo.
# Called by pierce-beta.sh and pierce-main.sh. Safe to run any number of times, and it never
# fails the deploy: if the fetch or the build goes wrong, the page that is already there stays.
#
#   usage: pierce-flicker.sh /var/www/<site>/main/flicker
#
# Writes into that folder:  index.html (the paper page)  and  the paper .md (its "markdown" link).
#
# Installed root-owned on purpose (same pattern as pierce-sync-subsites.sh): root runs it, and the
# site checkouts are writable by www-data. After editing anything under setup/ in the repo:
#   sudo install -m 755 setup/pierce-flicker.sh /usr/local/bin/
#   sudo install -d /usr/local/share/pierce-flicker
#   sudo install -m 644 setup/flicker/build.py setup/flicker/template.html /usr/local/share/pierce-flicker/
# The page shell (head, CSS, scripts) is template.html; build.py turns the markdown into the body.
# Needs python3-markdown (apt) and curl.

REPO_RAW="https://raw.githubusercontent.com/Parcley27/FLICKER/main/paper"
PAPER="Computationally Inexpensive Exoplanet Classification using Deep Learning.md"
SHARE="/usr/local/share/pierce-flicker"
YELLOW='\033[1;33m'; GREEN='\033[0;32m'; RED='\033[0;31m'; NC='\033[0m'

DEST="$1"
if [ "$EUID" -ne 0 ]; then echo -e "${RED}Run with sudo${NC}"; exit 1; fi
if [ -z "$DEST" ] || [ ! -d "$DEST" ]; then echo -e "${RED}Usage: pierce-flicker.sh <flicker site folder>${NC}"; exit 1; fi

echo -e "${YELLOW}Updating FLICKER paper from GitHub...${NC}"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
chown www-data:www-data "$TMP"

skip() { echo -e "${RED}FLICKER paper not updated: $1 (keeping the current page)${NC}"; exit 0; }

curl -fsS --max-time 30 --retry 2 -o "$TMP/paper.md" "$REPO_RAW/${PAPER// /%20}" \
    || skip "could not download the markdown"
# A truncated or error download must not replace the real paper.
[ "$(wc -c < "$TMP/paper.md")" -gt 5000 ] && grep -q '^## 1 ' "$TMP/paper.md" \
    || skip "downloaded file does not look like the paper"
chown www-data:www-data "$TMP/paper.md"

# Build as www-data, not root: the markdown comes from outside.
sudo -u www-data python3 -I "$SHARE/build.py" "$TMP/paper.md" "$SHARE/template.html" "$TMP/index.html" \
    || skip "markdown conversion failed"

if cmp -s "$TMP/index.html" "$DEST/index.html" && cmp -s "$TMP/paper.md" "$DEST/$PAPER"; then
    echo -e "${GREEN}FLICKER paper already current${NC}"
    exit 0
fi
install -o www-data -g www-data -m 755 "$TMP/index.html" "$DEST/index.html"
install -o www-data -g www-data -m 755 "$TMP/paper.md" "$DEST/$PAPER"
echo -e "${GREEN}FLICKER paper updated${NC}"
