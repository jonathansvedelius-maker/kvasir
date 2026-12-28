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

# A trackpad gesture that goes down and a little to the side. The click after it must land far down in the file.
for i in $(seq 0 399); do echo "let v$i = 1"; done > "$d/tall.txt"
open -a "$app" "$d/tall.txt"
until_title "tall.txt - Kvasir" "a file for scrolling opens"
box=$(osascript -e 'tell application "System Events" to tell window 1 of process "kvasir" to get {position, size}' | tr -d ' ')
cat > "$d/scroll.swift" <<'SWIFT'
import CoreGraphics
import Foundation
let b = CommandLine.arguments[1].split(separator: ",").map { Double($0)! }
let at = CGPoint(x: b[0] + b[2] / 2, y: b[1] + b[3] / 2)
func send(_ e: CGEvent?) { e?.location = at; e?.post(tap: .cghidEventTap); usleep(20_000) }
send(CGEvent(mouseEventSource: nil, mouseType: .mouseMoved, mouseCursorPosition: at, mouseButton: .left))
for _ in 0..<40 { send(CGEvent(scrollWheelEvent2Source: nil, units: .pixel, wheelCount: 2, wheel1: -30, wheel2: -3, wheel3: 0)) }
usleep(500_000)
send(CGEvent(mouseEventSource: nil, mouseType: .leftMouseDown, mouseCursorPosition: at, mouseButton: .left))
send(CGEvent(mouseEventSource: nil, mouseType: .leftMouseUp, mouseCursorPosition: at, mouseButton: .left))
SWIFT
swift "$d/scroll.swift" "$box"
screencapture -x "$out/mac-scroll.png" || true
press 'keystroke "Z"'
press 'keystroke "s" using command down'
until_title "tall.txt - Kvasir" "the scrolled file is saved"
line=$(grep -n Z "$d/tall.txt" | cut -d: -f1)
[[ "${line:-0}" -gt 40 ]] || { echo "FAIL the trackpad did not scroll down: line ${line:-none}"; exit 1; }
echo "ok   a trackpad scrolls down although it also moves sideways"

# The right-click menu, with the right button and with Control and a click. The second line of it copies.
# The toolbar of macOS lies over the first line, but not over the second.
printf 'first line\nsecond line\n' > "$d/menu.txt"
open -a "$app" "$d/menu.txt"
until_title "menu.txt - Kvasir" "a file for the right-click menu opens"
cat > "$d/menu.swift" <<'SWIFT'
import CoreGraphics
import Foundation
let b = CommandLine.arguments[1].split(separator: ",").map { Double($0)! }
let right = CommandLine.arguments[2] == "right"
let at = CGPoint(x: b[0] + Double(CommandLine.arguments[3])!, y: b[1] + Double(CommandLine.arguments[4])!)
for type in [CGEventType.mouseMoved, right ? .rightMouseDown : .leftMouseDown, right ? .rightMouseUp : .leftMouseUp] {
    let e = CGEvent(mouseEventSource: nil, mouseType: type, mouseCursorPosition: at, mouseButton: right ? .right : .left)
    if !right && type != .mouseMoved { e?.flags = .maskControl }
    e?.post(tap: .cghidEventTap)
    usleep(100_000)
}
SWIFT
for try in "right 48 first" "control 48 first" "right 72 second" "control 72 second"; do
  read -r way y line <<< "$try"
  printf 'nothing' | pbcopy
  swift "$d/menu.swift" "$box" "$way" 200 "$y"
  sleep 0.5
  screencapture -x "$out/mac-menu-$way-$line.png" || true
  press 'key code 125'
  press 'key code 125'
  press 'key code 36'
  for _ in $(seq 20); do [[ "$(pbpaste)" == "$line line" ]] && break; sleep 0.25; done
  [[ "$(pbpaste)" == "$line line" ]] || { echo "FAIL the menu ($way, $line line): the clipboard has '$(pbpaste)'"; exit 1; }
  echo "ok   the right-click menu copies ($way, $line line)"
done
swift "$d/menu.swift" "$box" right 130 20
until_title ".env - Kvasir" "a right click on a tab brings it to the front"
sleep 0.5
screencapture -x "$out/mac-menu-tab.png" || true
press 'key code 53'

printf '# Kvasir\n\nText with **bold**, *slanted* and `code`.\n\n- [x] done\n- a [link](https://example.com)\n\n| A | B |\n|---|---|\n| 1 | 2 |\n' > "$d/note.md"
open -a "$app" "$d/note.md"
until_title "note.md - Kvasir" "a Markdown file opens"
sleep 1
screencapture -x "$out/mac-page.png" || true
press 'keystroke "x"'
until_title "note.md - Kvasir" "typing on the page does not change the text"
press 'key code 53'
press 'keystroke "x"'
until_title "• note.md - Kvasir" "Escape goes back to the text, which can be edited"
press 'keystroke "s" using command down'
until_title "note.md - Kvasir" "the Markdown file is saved"

press 'keystroke "," using command down'
press 'keystroke "make kvasir"'
press 'key code 36'
sleep 8
screencapture -x "$out/mac-default.png" || true
for name in a.ts a.js a.css a.vue .env.local .npmrc; do
  echo "x" > "$d/$name"
  open "$d/$name"
  until_title "$name - Kvasir" "$name opens in Kvasir without naming the app"
done
press 'keystroke "q" using command down'
for _ in $(seq 40); do pgrep -x kvasir >/dev/null || { echo "ok   Command+Q quits"; echo PASS; exit 0; }; sleep 0.25; done
echo "FAIL Command+Q"
exit 1
