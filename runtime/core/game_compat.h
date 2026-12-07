/* WRC4 PCSE00411: its BackToMain action can finish loading CarSelection before
 * the UI thread installs EventToTransitionBehaviour. The live trace shows the
 * completion five frames before registration. Keep it until the listener is ready;
 * do not delay resource work or impose a frame/time limit. Exact vtable checks
 * restrict the hook to the executable inspected for this compatibility fix. */
#define WRC_HOOK_BASE 0xfffd1000u
static const uint32_t wrc_slots[4] = {0x8256aa84, 0x82552ab4, 0x825767d0, 0x82576fc0};
static const uint32_t wrc_functions[4] = {0x815421fc, 0x813d944a, 0x816d8434, 0x8206a578};
static int wrc_hooks;
static pthread_mutex_t wrc_menu_mutex = PTHREAD_MUTEX_INITIALIZER;
static struct { uint32_t vm, node; int ready, completion, delivered; } wrc_menu;
static int wrc_back_to_main(uint32_t vm, uint32_t node) {
	return node && RD32(vm + 0x64) == node && RD32(node + 8) == 0x8b08870a && RD32(node + 12) == 0xd15e737b;
}
static int wrc_car_loaded(uint32_t key) {
	return key && RD32(key) == 0x997bd4a1 && RD32(key + 4) == 0x284cfcee;
}
static int wrc_listener_matches(uint32_t object) {
	uint32_t count = RD32(object + 0x70), entries = RD32(object + 0x78);
	for (uint32_t i = 0; i < count; i++) if (wrc_car_loaded(entries + i * 0x60)) return 1;
	return 0;
}
static void wrc_menu_flush(Cpu *c) {
	int replay = 0;
	pthread_mutex_lock(&wrc_menu_mutex);
	if (wrc_menu.vm && wrc_menu.ready && wrc_menu.completion && !wrc_menu.delivered &&
	    wrc_back_to_main(wrc_menu.vm, wrc_menu.node)) {
		wrc_menu.delivered = 1;
		replay = 1;
	}
	pthread_mutex_unlock(&wrc_menu_mutex);
	if (replay) {
		/* Use the game's event dispatcher, preserving the intercepted call's CPU
		 * result and caller registers. Its normal listener sends PROCEED. */
		Cpu event = *c;
		event.r[1] = 0x824cc0bc; /* CarSelection/Loaded */
		guest_lookup(0x818ff6c4)(&event);
		fprintf(stderr, "    WRC4: delivered menu resource completion after listener registration\n");
	}
}
static void game_compat_install(void) {
	const char *title = getenv("RECOMP_TITLE");
	if (!title || strcmp(title, "PCSE00411")) return;
	for (int i = 0; i < 4; i++) if (RD32(wrc_slots[i]) != (wrc_functions[i] | 1u) || !guest_lookup(wrc_functions[i])) return;
	if (!guest_lookup(0x818ff6c4)) return;
	for (int i = 0; i < 4; i++) WR32(wrc_slots[i], (WRC_HOOK_BASE + i * 8u) | 1u);
	wrc_hooks = 1;
}
static int game_compat_call(Cpu *c, uint32_t address) {
	uint32_t a = address & ~1u;
	if (!wrc_hooks || a < WRC_HOOK_BASE || a >= WRC_HOOK_BASE + 32 || (a - WRC_HOOK_BASE) % 8) return 0;
	unsigned kind = (a - WRC_HOOK_BASE) / 8;
	uint32_t object = c->r[0], vm = 0, node = 0;
	int completion = kind == 1 && c->r[1] && RD32(c->r[1]) == 0x789c1fc2 && RD32(c->r[1] + 4) == 0x49e3ea85;
	if (kind == 0) {
		vm = RD32(object + 4);
		node = vm ? RD32(vm + 0x64) : 0;
		if (vm && wrc_back_to_main(vm, node)) {
			pthread_mutex_lock(&wrc_menu_mutex);
			wrc_menu.vm = vm; wrc_menu.node = node;
			wrc_menu.ready = wrc_menu.completion = wrc_menu.delivered = 0;
			pthread_mutex_unlock(&wrc_menu_mutex);
		}
	} else if (kind == 2) {
		vm = RD32(object + 0x18);
	} else if (kind == 3 && wrc_car_loaded(c->r[1])) {
		uint32_t owner = RD32(object + 0x1c);
		vm = owner ? RD32(owner + 0x18) : 0;
		pthread_mutex_lock(&wrc_menu_mutex);
		if (vm && vm == wrc_menu.vm && wrc_back_to_main(vm, wrc_menu.node)) wrc_menu.delivered = 1;
		pthread_mutex_unlock(&wrc_menu_mutex);
	}
	guest_lookup(wrc_functions[kind])(c);
	if (c->stop) return 1;
	if (completion || (kind == 2 && wrc_listener_matches(object))) {
		pthread_mutex_lock(&wrc_menu_mutex);
		if (wrc_menu.vm && wrc_back_to_main(wrc_menu.vm, wrc_menu.node)) {
			if (completion) wrc_menu.completion = 1;
			if (kind == 2 && vm == wrc_menu.vm) wrc_menu.ready = 1;
		}
		pthread_mutex_unlock(&wrc_menu_mutex);
		wrc_menu_flush(c);
	}
	return 1;
}
