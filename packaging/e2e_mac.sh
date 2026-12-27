#!/bin/bash
# Checks the real Mac app with made-up files: open from Finder, type, save, and keep the bytes.
# Needs permission to control the computer, which GitHub's machines give. Usage: e2e_mac.sh App.app out
set -euo pipefail
app=$(cd "$1" && pwd)
out=$2
mkdir -p "$out"
d=$(mktemp -d)
trap 'pkill -x kvasir || true' EXIT
printf '# demo\nPORT=3000\n' > "$d/.env"
printf '{"a": 1}\n' > "$d/late.json"

title() { osascript -e 'tell application "System Events" to get name of window 1 of process "kvasir"' 2>/dev/null || true; }
until_title() {
  for _ in $(seq 60); do [[ "$(title)" == "$1" ]] && { echo "ok   $2"; return; }; sleep 0.25; done
  echo "FAIL $2: the title is '$(title)'"
  screencapture -x "$out/fail.png" || true
  exit 1
}
press() { osascript -e "tell application \"System Events\" to $1"; sleep 0.4; }

open -a "$app" "$d/.env"
until_title ".env - Kvasir" "a file opened from Finder is there at launch"
sleep 1
screencapture -x "$out/mac.png" || true
press 'keystroke "X"'
until_title "• .env - Kvasir" "typing marks the tab as unsaved"
press 'keystroke "s" using command down'
until_title ".env - Kvasir" "Command+S saves"
[[ "$(cat "$d/.env")" == "$(printf 'X# demo\nPORT=3000')" ]] || { echo "FAIL the saved bytes"; exit 1; }
echo "ok   only the typed character changed"
open -a "$app" "$d/late.json"
until_title "late.json - Kvasir" "a second file opens in the running app"
press 'keystroke "w" using command down'
until_title ".env - Kvasir" "Command+W closes the tab and not the window"
press 'keystroke "p" using {command down, shift down}'
screencapture -x "$out/mac-palette.png" || true
press 'key code 53'
printf 'Here you are:\n{"name": "From AI", "type": "light", "colors": {"background": "#F0F4F8"}}\n' | pbcopy
press 'keystroke "," using command down'
screencapture -x "$out/mac-settings.png" || true
press 'keystroke "add theme"'
press 'key code 36'
kept="$HOME/Library/Application Support/Kvasir"
for _ in $(seq 20); do grep -qs '"theme": "From AI"' "$kept/settings.json" && break; sleep 0.25; done
grep -q '"theme": "From AI"' "$kept/settings.json" && [[ -f "$kept/themes/from-ai.json" ]] || { echo "FAIL the theme from the clipboard"; exit 1; }
echo "ok   Command+comma opens the settings, and a theme is added from the clipboard"
press 'keystroke "," using command down'
press 'keystroke "change font"'
press 'key code 36'
sleep 0.5
screencapture -x "$out/mac-fonts.png" || true
press 'keystroke "menlo"'
press 'key code 36'
for _ in $(seq 20); do grep -qs '"font": "Menlo"' "$kept/settings.json" && break; sleep 0.25; done
grep -q '"font": "Menlo"' "$kept/settings.json" || { echo "FAIL the font"; exit 1; }
echo "ok   a font from the list is used and kept"
press 'keystroke "q" using command down'
for _ in $(seq 40); do pgrep -x kvasir >/dev/null || { echo "ok   Command+Q quits"; echo PASS; exit 0; }; sleep 0.25; done
echo "FAIL Command+Q"
exit 1
