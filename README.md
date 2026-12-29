<img src="assets/kvasir.png" alt="" width="96">

# Kvasir

**A code editor and Markdown reader for Windows and Mac. Written in [Blood](https://github.com/anomalyco/blood).**

In Norse myth, Kvasir was so wise that he had an answer to every question. Two dwarves killed him, drained his blood into three vessels and mixed it with honey. Whoever drank of it became a poet or a scholar.

This Kvasir is also made of Blood, but nobody has to die. You open a file, and it is ready to read or edit:

- **Write code.** 35 file formats in colour, with search, formatting and a minimap.
- **Read Markdown.** Files open as pages, with pictures, tables and code you can copy with one click.
- **Stop the bleeding in `.env` files.** Kvasir marks the mistakes and can hide the secrets while you share your screen.
- **Right-click for the usual.** Cut, copy, paste and more, in the text, on a page and on a tab.
- **Leave no scars.** Every file you save keeps its encoding and line endings.

![A Markdown file about the mead of poetry, shown as a page in Kvasir](assets/page.png)

## Install

Download the latest version from [Releases](https://github.com/jonathansvedelius-maker/kvasir/releases/latest).

**Windows 10 and 11.** Run the `setup.exe` file. It needs no administrator rights. The app is not signed, so Windows may warn you. Choose **More info**, then **Run anyway**.

**Mac with Apple Silicon, macOS 15 or later.** Open the `.dmg` file and drag Kvasir to Applications. The app is not signed by a registered Apple developer, so macOS stops it the first time. Open **System Settings > Privacy & Security** and choose **Open Anyway**.

The blood is still fresh: this is an early version, and Blood is itself a pre-release. Keep backups of important files.

## Markdown

A Markdown file opens as a page, without the marks. Press Escape to edit the text, and Ctrl+Shift+V (⇧⌘V on a Mac) to go back to the page. To open these files as text instead, turn off **Open Markdown files as pages** in the settings.

- Shows headings, lists, tables, quotes, code and pictures from your own files.
- Links open in the browser, and links to other files open in a tab.
- You can search the page, and select and copy from it. Every code block has a button that copies the code.
- When another program changes the file, the page changes too.
- The themes Aurora and Aurora Light have moving northern lights behind the page.

## .env files

- Recognises `.env`, `.env.local`, `.env.production` and similar names.
- Marks duplicate keys, spaces around `=`, and values with spaces that lack quotes. F8 goes to the next problem.
- Hides the values when you want to, for example when you share your screen.

![A .env file in Kvasir, with three problems marked](assets/screenshot.png)

## Default app

Kvasir can open code and text files when you double-click them, such as `.env`, `.ts`, `.js`, `.css` and `.json`. The whole list is in [`extensions.txt`](extensions.txt).

**Windows:** the installer links the file types. If you have picked another program for a type before, Windows keeps that choice. Open the settings with Ctrl+Comma, choose **Make Kvasir the default app for code files**, and pick Kvasir in the window that opens.

**Mac:** move Kvasir to Applications, open the settings with ⌘Comma and choose **Make Kvasir the default app for code files**. To a Mac, `.env` has no extension, so this also covers other files without one. To change a type back, select a file in Finder, choose **Get Info** and pick another app under **Open with**.

Web pages, SVG images, Python files and files that Windows runs, such as `.bat` and `.reg`, keep the app they have. You can still choose Kvasir for them yourself. Double-clicking a `.js` file opens it in Kvasir, and `cscript` can still run it.

## Formatting

Undo takes a format back in one step.

- JSON is laid out again.
- `.env` files are cleaned up.
- CSS, SCSS, JavaScript, TypeScript, Rust, Blood, C, C++, C#, Java, Go, Swift and Kotlin get new indentation from their brackets. Line breaks stay where they are.
- Markdown and Diff have no formatter. In all other formats only spaces at the end of lines are removed.

## Themes and fonts

Open the settings with Ctrl+Comma, or ⌘Comma on a Mac. The app remembers what you choose.

- **Font:** choose any installed font with fixed width. To use a font file that is not installed, write its path as `font` in the settings file.
- **Theme:** choose Kvasir Dark, which is the blood-red one, Kvasir Light, Aurora, Aurora Light, Aquilora, Claude or Codex, or make your own. The list shows each theme as you move through it.
- **Light and dark:** Kvasir can follow the light or dark mode of the computer, with one theme for each.
- **Make a theme with an AI:** choose **Copy theme instructions for an AI**, paste the text to an AI and write what you want. Copy the answer and choose **Add theme from clipboard**. Kvasir tells you if a text colour is hard to read.
- **Edit a theme yourself:** choose **Edit this theme as a file**. The colours change when you save.

Settings and themes are JSON files in `%APPDATA%\Kvasir` on Windows and `~/Library/Application Support/Kvasir` on a Mac.

## Shortcuts

| Action | Windows | Mac |
|---|---|---|
| All commands | F1 or Ctrl+Shift+P | F1 or ⇧⌘P |
| Settings | Ctrl+Comma | ⌘Comma |
| Open, save, save as | Ctrl+O, Ctrl+S, Ctrl+Shift+S | ⌘O, ⌘S, ⇧⌘S |
| New tab, close tab | Ctrl+N, Ctrl+W | ⌘N, ⌘W |
| Open the last closed tab again | Ctrl+Shift+T | ⇧⌘T |
| Next tab, tab by number | Ctrl+Tab, Ctrl+1 to 9 | ⌃Tab, ⌘1 to 9 |
| Find, replace | Ctrl+F, Ctrl+H | ⌘F, ⌥⌘F |
| Next match, previous match | F3, Shift+F3 | ⌘G, ⇧⌘G |
| Find the word at the caret | Ctrl+F3 | ⌘E |
| Go to line | Ctrl+G | ⌃G |
| Go to the matching bracket | Ctrl+B | ⌘B |
| Format file | Alt+Shift+F | ⇧⌘F |
| Comment on or off | Ctrl+Q or Ctrl+/ | ⌘/ |
| Duplicate line, delete line | Ctrl+D, Ctrl+L | ⌘D, ⇧⌘K |
| Move line up or down | Alt+Up or Down | ⌥↑ or ⌥↓ |
| Join lines | Ctrl+J | ⌘J |
| New line below, above | Ctrl+Enter, Ctrl+Shift+Enter | ⌘↩, ⇧⌘↩ |
| Delete to line start | Ctrl+Shift+Backspace | ⌘⌫ |
| Lower case, upper case | Ctrl+U, Ctrl+Shift+U | ⌘U, ⇧⌘U |
| Show Markdown as a page or as text | Ctrl+Shift+V | ⇧⌘V |
| Hide or show `.env` values | Alt+H | ⇧⌘H |
| Text size | Ctrl+Plus, Ctrl+Minus, Ctrl+0 | ⌘+, ⌘-, ⌘0 |

## Limits

- No word wrap, multiple cursors, bookmarks, plugins or restored sessions.
- On Windows, files you open go to the window that is already open. Starting Kvasir without a file opens a new window.
- Pages show pictures in PNG, JPEG, GIF, WebP, BMP and SVG. Pictures from the web are shown by their name, and HTML in the file is left out.
- Markdown files over 5 MB open as text.
- On a Mac, drop files on the Dock icon.
- Files over 64 MB and binary files are refused.
- Screen readers get little information about the text area.

## Build and test

Needs Blood 0.0.25.

    blood pkg fetch
    blood check
    blood lint
    blood test
    blood build kvasir.main --release -o kvasir.exe
    python e2e.py kvasir.exe

`e2e.py` starts the real Windows program with made-up files in a temporary folder. `packaging/e2e_mac.sh` does the same on a Mac. GitHub runs all of it and builds the installers, see `.github/workflows/build.yml`.

## License

[MIT](LICENSE). Kvasir contains parts of Blood's libraries, see the [notices](packaging/blood-notices.md).
