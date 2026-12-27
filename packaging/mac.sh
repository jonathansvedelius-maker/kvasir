#!/bin/bash
# Builds dist/Kvasir.app and the disk image. Usage: packaging/mac.sh 0.1.0
set -euo pipefail
cd "$(dirname "$0")/.."
version=$1
app=dist/Kvasir.app
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
blood build kvasir.main --release -o "$app/Contents/MacOS/kvasir"
cp packaging/blood-notices.md "$app/Contents/Resources/"

icons=$(mktemp -d)/kvasir.iconset
mkdir "$icons"
for n in 16 32 128 256 512; do
  sips -z $n $n assets/kvasir-mac.png --out "$icons/icon_${n}x${n}.png" >/dev/null
  sips -z $((n * 2)) $((n * 2)) assets/kvasir-mac.png --out "$icons/icon_${n}x${n}@2x.png" >/dev/null
done
iconutil -c icns "$icons" -o "$app/Contents/Resources/kvasir.icns"

# The file types that the app can become the default for. The ones with a question mark are left out.
types=$(grep -v '^#' extensions.txt | tr -d '\r' | tr ' ' '\n' | grep -v '^?' | sed 's|.*|          <string>&</string>|')

# A file named .env has no extension, so macOS only knows it as public.data.
cat > "$app/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleExecutable</key><string>kvasir</string>
  <key>CFBundleIconFile</key><string>kvasir</string>
  <key>CFBundleIdentifier</key><string>io.github.jonathansvedelius-maker.kvasir</string>
  <key>CFBundleInfoDictionaryVersion</key><string>6.0</string>
  <key>CFBundleName</key><string>Kvasir</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$version</string>
  <key>CFBundleVersion</key><string>$version</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.developer-tools</string>
  <key>LSMinimumSystemVersion</key><string>15.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>CFBundleDocumentTypes</key>
  <array>
    <dict>
      <key>CFBundleTypeName</key><string>Text file</string>
      <key>CFBundleTypeRole</key><string>Editor</string>
      <key>LSHandlerRank</key><string>Alternate</string>
      <key>LSItemContentTypes</key>
      <array>
        <string>public.text</string>
        <string>public.source-code</string>
        <string>public.data</string>
      </array>
    </dict>
    <dict>
      <key>CFBundleTypeName</key><string>Code file</string>
      <key>CFBundleTypeRole</key><string>Editor</string>
      <key>LSHandlerRank</key><string>Default</string>
      <key>LSItemContentTypes</key>
      <array>
        <string>io.github.jonathansvedelius-maker.kvasir.code</string>
      </array>
    </dict>
  </array>
  <key>UTImportedTypeDeclarations</key>
  <array>
    <dict>
      <key>UTTypeIdentifier</key><string>io.github.jonathansvedelius-maker.kvasir.code</string>
      <key>UTTypeDescription</key><string>Code file</string>
      <key>UTTypeConformsTo</key>
      <array>
        <string>public.source-code</string>
      </array>
      <key>UTTypeTagSpecification</key>
      <dict>
        <key>public.filename-extension</key>
        <array>
$types
        </array>
      </dict>
    </dict>
  </array>
</dict>
</plist>
PLIST
plutil -lint "$app/Contents/Info.plist"

# Signed without an Apple developer account. Apple Silicon refuses to run code with no signature at all.
codesign --force --sign - "$app"
codesign --verify --strict "$app"

image=$(mktemp -d)
cp -R "$app" "$image/"
ln -s /Applications "$image/Applications"
hdiutil create -volname Kvasir -srcfolder "$image" -ov -format UDZO "dist/Kvasir-$version-mac-arm64.dmg"
