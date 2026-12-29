/* dll.c - only for the desk: makes the two files a DLL that the test bench can load as "the app" */
#include "install30.h"
__declspec(dllexport) int desk_install(const outside *o, u32 lib, const wishes *w, u32 *there, u8 *work) { return install30(o, lib, w, there, work); }
__declspec(dllexport) int desk_remove(const outside *o, u32 lib, u32 there) { return remove30(o, lib, there); }
__declspec(dllexport) int desk_still(const outside *o, u32 lib, u32 there) { return still30(o, lib, there); }
__declspec(dllexport) int desk_same(const outside *o, u32 lib, u32 there) { return same30(o, lib, there); }
__declspec(dllexport) u32 desk_find(const outside *o, u32 lib) { return find30(o, lib); }
__declspec(dllexport) const u32 desk_sizes[] = { sizeof(inside), sizeof(outside), sizeof(wishes),
#define O(x) __builtin_offsetof(inside, x)
  O(thunk), O(small), O(resize_on), O(map_on), O(fingers_on), O(second), O(fingers), O(second_reports), O(area_wanted), O(key_wanted), O(zoom_wanted), O(infos), O(sessions), O(setups), O(areas_offered), O(maps_offered), O(error), O(area_sent), O(area_now), O(tells), O(answers), O(answer), O(asked), O(came), O(ended), O(port), O(settings_bytes), O(put), O(start), O(session), O(busy), O(screen_up), O(telling), O(reading), O(listener), O(conn), O(key_set), O(settings), O(room), O(ring), O(key), O(iv), O(build), O(queue), O(changing), O(writing), O(word), O(lib), O(told), O(stop_telling), O(main_key_wanted), O(switch_ms), O(button_on), O(asks), O(ask_area), O(ask_how), O(ask_bytes), O(ask_raw), O(show_wanted), O(hide_wanted), O(url_now), O(map_url), O(told_width), O(told_fps), O(icon_on), O(dock), O(icons_offered), O(home_taps), O(told_dock), O(icon), O(told_area) };
int _DllMainCRTStartup(void *a, u32 b, void *c) { return 1; }
