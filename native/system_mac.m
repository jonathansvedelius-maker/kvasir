// Files that macOS asks the app to open: from Finder, "Open With", the Dock icon or `open -a`.
// Blood's window code has no hook for this, so the method is added to its application delegate.
#import <Cocoa/Cocoa.h>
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

// Stage 0 runs before the window opens, because macOS hands over the first files during launch.
uint64_t kvasir_watch_files(uint64_t stage) {
    if (stage != 0) return 1;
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
