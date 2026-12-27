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
