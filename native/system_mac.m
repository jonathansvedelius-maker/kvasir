// What Blood 0.0.25 has no call for on a Mac: the list of fonts, default apps, how macOS is set, and the files that macOS asks
// the app to open: from Finder, "Open With", the Dock icon or `open -a`.
// Blood's window code has no hook for this, so the method is added to its application delegate.
#import <Cocoa/Cocoa.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>
#import <objc/message.h>
#import <objc/runtime.h>
#include <stdint.h>
#include <string.h>

static NSMutableArray<NSString *> *g_files;

static void open_files(id self, SEL cmd, NSApplication *app, NSArray<NSString *> *names) {
    (void)self;
    (void)cmd;
    [g_files addObjectsFromArray:names];
    [app replyToOpenOrPrint:NSApplicationDelegateReplySuccess];
}

// The toolbar lies over the tabs and the top of the text. A right click there opens the menu of the toolbar in macOS,
// so it goes to Blood's view instead, the way that view sends clicks further down itself. So does a click with Control.
static NSEvent *right_click(NSEvent *e) {
    bool right = e.type == NSEventTypeRightMouseDown;
    if (!right && !(e.modifierFlags & NSEventModifierFlagControl)) return e;
    NSWindow *w = e.window;
    if (!w || w.attachedSheet || e.locationInWindow.y < NSMaxY(w.contentLayoutRect)) return e;
    for (NSUInteger i = NSWindowCloseButton; i <= NSWindowZoomButton; i++) {
        NSButton *b = [w standardWindowButton:i];
        if (b && NSPointInRect([b convertPoint:e.locationInWindow fromView:nil], b.bounds)) return e;
    }
    SEL push = NSSelectorFromString(@"pushNonPanelMouseDown:button:");
    for (NSView *v in w.contentView.subviews) {
        if (![v isKindOfClass:NSClassFromString(@"UiMetalView")] || ![v respondsToSelector:push]) continue;
        if (!NSPointInRect([v convertPoint:e.locationInWindow fromView:nil], v.bounds)) return e;
        // The button is the one that comes up later: 0 is left and 1 is right.
        if (!w.isKeyWindow) [w makeKeyAndOrderFront:nil];
        ((void (*)(id, SEL, NSEvent *, uint32_t))objc_msgSend)(v, push, e, right ? 1 : 0);
        return nil;
    }
    return e;
}

// Stage 0 runs before the window opens, because macOS hands over the first files during launch.
uint64_t kvasir_watch_files(uint64_t stage) {
    if (stage != 0) {
        [NSEvent addLocalMonitorForEventsMatchingMask:NSEventMaskRightMouseDown | NSEventMaskLeftMouseDown
                                              handler:^NSEvent *(NSEvent *e) { return right_click(e); }];
        return 1;
    }
    g_files = [NSMutableArray array];
    Class c = objc_getClass("UiAppDelegate");
    return c && class_addMethod(c, @selector(application:openFiles:), (IMP)open_files, "v@:@@") ? 1 : 0;
}

// Copies the next path as UTF-8 and returns its length, or 0 when there is none.
uint64_t kvasir_next_file(uint8_t *out, size_t cap) {
    @autoreleasepool {
        while (g_files.count > 0) {
            NSString *name = g_files.firstObject;
            [g_files removeObjectAtIndex:0];
            const char *s = name.fileSystemRepresentation;
            size_t n = s ? strlen(s) : 0;
            if (n > 0 && n <= cap) {
                memcpy(out, s, n);
                return n;
            }
        }
        return 0;
    }
}

// Writes the names of the installed fonts with fixed width, one on each line, and returns the length.
uint64_t kvasir_fonts(uint8_t *out, size_t cap) {
    @autoreleasepool {
        NSFontManager *fonts = NSFontManager.sharedFontManager;
        size_t used = 0;
        for (NSString *family in fonts.availableFontFamilies) {
            NSFont *font = [fonts fontWithFamily:family traits:0 weight:5 size:13];
            if (!font.fixedPitch || [family hasPrefix:@"."]) continue;
            const char *s = family.UTF8String;
            size_t n = s ? strlen(s) : 0;
            if (n == 0 || used + n + 1 > cap) continue;
            memcpy(out + used, s, n);
            out[used + n] = '\n';
            used += n + 1;
        }
        return used;
    }
}

static uint64_t g_default;

// One type at a time, so that macOS never shows several questions at once.
static void set_default(NSArray<UTType *> *types, NSUInteger i, NSUInteger failed) {
    if (i == types.count) {
        g_default = failed == 0 ? 1 : 5;
        return;
    }
    [NSWorkspace.sharedWorkspace setDefaultApplicationAtURL:NSBundle.mainBundle.bundleURL
                                          toOpenContentType:types[i]
                                          completionHandler:^(NSError *error) {
        if (error) NSLog(@"Kvasir is not the default app for %@: %@", types[i].identifier, error);
        dispatch_async(dispatch_get_main_queue(), ^{ set_default(types, i + 1, failed + (error ? 1 : 0)); });
    }];
}

// Makes this app the default for the extensions in its Info.plist. 1 starts it, 0 asks for the result:
// 0 not done yet, 1 all done, 4 the app is not installed, 5 some types were refused.
uint64_t kvasir_make_default(uint64_t start) {
    @autoreleasepool {
        if (!start) return g_default;
        g_default = 0;
        NSString *place = NSBundle.mainBundle.bundlePath;
        // An app that runs from the disk image, or from where macOS isolates downloads, is gone later.
        if (![place hasSuffix:@".app"] || [place hasPrefix:@"/Volumes/"] || [place containsString:@"/AppTranslocation/"]) return g_default = 4;
        NSMutableOrderedSet<UTType *> *types = [NSMutableOrderedSet orderedSet];
        for (NSDictionary *type in [NSBundle.mainBundle objectForInfoDictionaryKey:@"UTImportedTypeDeclarations"]) {
            for (NSString *ext in type[@"UTTypeTagSpecification"][@"public.filename-extension"]) {
                UTType *t = [UTType typeWithFilenameExtension:ext];
                if (t) [types addObject:t];
            }
        }
        // A name such as .env has no extension on a Mac, so it only counts as plain data.
        [types addObject:UTTypeData];
        set_default(types.array, 0, 0);
        return 0;
    }
}

// macOS sends files to the app that is already open, so there is nothing to hand over.
uint64_t kvasir_hand_over(const uint8_t *home, size_t home_n, const uint8_t *files, size_t files_n) {
    (void)home, (void)home_n, (void)files, (void)files_n;
    return 0;
}

// How macOS is set: 1 for dark mode, 2 for reduced motion, and 4 when no window can be seen.
uint64_t kvasir_system(void) {
    @autoreleasepool {
        uint64_t flags = 0;
        if ([[NSUserDefaults.standardUserDefaults stringForKey:@"AppleInterfaceStyle"] isEqualToString:@"Dark"]) flags |= 1;
        if (NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion) flags |= 2;
        if (NSApp && NSApp.windows.count > 0 && !(NSApp.occlusionState & NSApplicationOcclusionStateVisible)) flags |= 4;
        return flags;
    }
}
