/* service.h - what NordlysStart.exe does, once a second. Nothing of Qt is here: tests/boot_test.c runs it on a PC */
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
int service_begin(void);                               /* at once. 0: there is nothing to do in this run */
void service_look(void);                               /* about once a second */
int service_ends(void);                                /* 1: an update of the app waits, and this program has to make room */
int open_app(const wchar_t *id);                       /* start/open.c: 1 the unit was asked; it does not wait for the answer */
int open_busy(void);                                   /* an earlier request has not come back */
HANDLE work_thread(DWORD (*fn)(void *));               /* start/open.c */
int camera_or_call(void);                              /* start/camera.c: 1 the reversing camera or a call has the screen; 0 no, or that cannot be known */
#ifdef __cplusplus
}
#endif
