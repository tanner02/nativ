/* iOS: how a launched app finds itself. platform.h's POSIX side (platform_posix.c) is the iPhone's too; what differs is the
 * start. A program on a Mac is started by vitarecomp or the launcher with its arguments and its settings, in the folder
 * vitarecomp built it in; iOS starts the app with no arguments, no settings and a read-only bundle. So the build bakes the
 * arguments and the settings in (RECOMP_BUILTIN_ARGS, RECOMP_BUILTIN_ENV: main.c), and the app's bundle holds the game as
 * that folder does on a Mac -- game.img, the modules' .img, shaders.txt, fs/app0 -- all read-only. ios_prepare() makes the
 * bundle the working folder, and what a played session writes (saves, ux0:data, settings) goes to the app's Documents:
 * <Documents>/fs, named by RECOMP_FS (io.c), whose app0.link points back into the bundle (io.c host_app0 reads it).
 * stderr and stdout, which nothing else sees on a device, are appended to <Documents>/session.log: a bug report's
 * (docs/debugging.md); RECOMP_IOS_CONSOLE=1 in Xcode's scheme leaves them on the console. (vitarecomp ipa makes the bundle.) */
#include "platform.h"
#include <TargetConditionals.h>
#if TARGET_OS_IPHONE
#include <SDL3/SDL_filesystem.h>
#include <SDL3/SDL.h>
#include <CoreFoundation/CoreFoundation.h>
#include <dirent.h>
#include <errno.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int ios_prepare(void) {
	char base[PATH_MAX], docs[PATH_MAX], fs[PATH_MAX + 3];
	/* the bundle's folder, with its trailing slash as SDL gives it (the executable's own, else) */
	const char *b = SDL_GetBasePath();
	if (b && *b && strlen(b) < sizeof base) snprintf(base, sizeof base, "%s", b);
	else {	uint32_t n = sizeof base;
		if (_NSGetExecutablePath(base, &n)) return -1;
		char *sl = strrchr(base, '/'); if (sl) sl[1] = 0;
	}
	/* the app's own container: its Documents folder, where a played session writes */
	const char *home = getenv("HOME");
	snprintf(docs, sizeof docs, "%s/Documents", home && *home ? home : "/");
	if (mkdir(docs, 0755) && errno != EEXIST) return -1;
	snprintf(fs, sizeof fs, "%s/fs", docs);
	if (mkdir(fs, 0755) && errno != EEXIST) return -1;
	/* app0: the bundle's copy, read-only as on the console -- app0.link names it (io.c), written when it isn't that already
	 * (the app moved, a restore from a backup: iOS renumbers the container's folder) */
	char link[PATH_MAX], want[PATH_MAX + 4], have[PATH_MAX + 4] = "";
	snprintf(link, sizeof link, "%s/app0.link", fs);
	snprintf(want, sizeof want, "%sfs/app0\n", base);
	FILE *f = fopen(link, "rb");
	if (f) { if (!fgets(have, sizeof have, f)) have[0] = 0; fclose(f); }
	if (strcmp(have, want)) { if (!(f = fopen(link, "wb")) || !fputs(want, f)) return -1; fclose(f); }
	if (!getenv("RECOMP_FS")) setenv("RECOMP_FS", fs, 0);
	/* the shader cache (gfx_gpu.c: shader_cache/ in the working directory, the bundle here, read-only -- every shader was
	 * translated anew on the first phone) and the recipes play records, in Documents too.
	 * Seed Documents/shader_cache from any precompiled MSL files bundled in <app>/shader_cache. */
	char sc[PATH_MAX]; snprintf(sc, sizeof sc, "%s/shader_cache", docs); mkdir(sc, 0755);
	{	char bsc[PATH_MAX]; snprintf(bsc, sizeof bsc, "%sshader_cache", base);
		DIR *d = opendir(bsc);
		if (d) {
			struct dirent *e;
			while ((e = readdir(d))) {
				if (e->d_name[0] == '.') continue;
				char src[PATH_MAX], dst[PATH_MAX];
				snprintf(src, sizeof src, "%s/%s", bsc, e->d_name);
				snprintf(dst, sizeof dst, "%s/%s", sc, e->d_name);
				struct stat st;
				if (stat(dst, &st) != 0) symlink(src, dst);
			}
			closedir(d);
		}
	}
	if (!getenv("RECOMP_SHADER_CACHE")) setenv("RECOMP_SHADER_CACHE", sc, 0);
	/* F12 / the menu capture button must write outside the read-only app bundle. */
	char captures[PATH_MAX]; snprintf(captures, sizeof captures, "%s/captures", docs); mkdir(captures, 0755);
	if (!getenv("RECOMP_CAPTURE_DIR")) setenv("RECOMP_CAPTURE_DIR", captures, 0);
	/* Two presents include a complete render cycle even when the display queue
	 * presents halfway through the render thread's first captured scene. */
	if (!getenv("RECOMP_CAPTURE_FRAMES")) setenv("RECOMP_CAPTURE_FRAMES", "2", 0);
	if (!getenv("RECOMP_CAPTURE_WAIT_DRAW")) setenv("RECOMP_CAPTURE_WAIT_DRAW", "1", 0);
	/* the window's name (window.c), as vitarecomp run gives it: the app's own */
	CFBundleRef bundle = CFBundleGetMainBundle();
	CFTypeRef name = bundle ? CFBundleGetValueForInfoDictionaryKey(bundle, CFSTR("CFBundleDisplayName")) : NULL;
	char nm[256];
	if (name && !getenv("RECOMP_GAME_NAME") && CFStringGetCString(name, nm, sizeof nm, kCFStringEncodingUTF8)) setenv("RECOMP_GAME_NAME", nm, 0);
	if (b) SDL_free((void *)b);
	if (!getenv("RECOMP_IOS_CONSOLE")) {
		char log[PATH_MAX + 16]; snprintf(log, sizeof log, "%s/session.log", docs);
		int err = dup(fileno(stderr));
		if (err >= 0 && freopen(log, "a", stderr)) { dup2(err, fileno(stdout)); setvbuf(stderr, NULL, _IOLBF, 0); }
		if (err >= 0) close(err);
	}
	if (chdir(base)) return -1;
	return 0;
}
/* Optional diagnostic capture, configured after main.c applies the built-in environment.
 * The files are the game's PCM before SDL, alongside session.log in Files/On My iPhone. */
void ios_audio_capture_prepare(void) {
	const char *seconds = getenv("RECOMP_IOS_AUDIO_CAPTURE");
	if (!seconds || atoi(seconds) <= 0) return;
	const char *home = getenv("HOME");
	char path[PATH_MAX]; snprintf(path, sizeof path, "%s/Documents/audio-debug", home && *home ? home : "/");
	if (mkdir(path, 0755) && errno != EEXIST) { fprintf(stderr, "audio capture: cannot create %s (%s)\n", path, strerror(errno)); return; }
	setenv("RECOMP_AUDIO_WAV_DIR", path, 0);
	setenv("RECOMP_AUDIO_WAV_SECONDS", seconds, 0);
	fprintf(stderr, "    iOS audio diagnostics: PCM capture, up to %s seconds per port, in %s\n", seconds, path);
}
/* RECOMP_IOS_EXIT_NOTE=1 (a build tried by hand, where nothing can read the device): when the session ends, the last of
 * session.log in an alert on the screen -- whether the app started at all, and what it said. main.c, on the main thread,
 * after the window's loop. */
int ios_exit_note(void) {
	if (!getenv("RECOMP_IOS_EXIT_NOTE")) return 0;
	char path[PATH_MAX + 16], text[1500] = "";
	const char *home = getenv("HOME");
	snprintf(path, sizeof path, "%s/Documents/session.log", home && *home ? home : "/");
	FILE *f = fopen(path, "rb");
	if (!f) { snprintf(text, sizeof text, "No session.log at %s", path); SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_WARNING, "Project Nativ", text, NULL); return 1; }
	fseek(f, 0, SEEK_END); long size = ftell(f);
	long from = size > (long)(sizeof text - 1) ? size - (long)(sizeof text - 1) : 0;
	fseek(f, from, SEEK_SET);
	size_t got = fread(text, 1, sizeof text - 1, f); fclose(f); text[got] = 0;
	for (char *c = text; *c; c++) if (*c == '\r' || (*c != '\n' && (unsigned char)*c < 32)) *c = ' ';   /* (a line's own end only) */
	SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_INFORMATION, "Project Nativ: session.log", text, NULL);
	return 0;
}
#else
int ios_prepare(void) { return 0; }   /* (linked on iOS alone; a build naming it elsewhere starts as usual) */
int ios_exit_note(void) { return 0; }
void ios_audio_capture_prepare(void) {}
#endif
