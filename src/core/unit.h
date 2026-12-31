/* unit.h - a few things of the unit that several files need */
#pragma once
#include "internal.h"
void *unit_shared(const wchar_t *name);                /* memory that programs share, only if it is there already */
/* 1: the lock is ours. That is so with 0x80 too: a program ended while it had it. Taken for a failure, it would stay locked for all others. */
static inline int unit_locked(HANDLE it, u32 ms) { u32 r = WaitForSingleObject(it, ms); return r == 0 || r == 0x80; }
u32 unit_free_memory(void);                            /* in MB, of the whole unit */
