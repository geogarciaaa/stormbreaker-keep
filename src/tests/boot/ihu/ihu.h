/* a unit with nothing but files, a clock and one event, for tests/boot_test.c */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <stdio.h>
#include <wchar.h>
#include <stdarg.h>
typedef uint32_t DWORD; typedef int32_t LONG; typedef int BOOL; typedef void *HANDLE; typedef const wchar_t *LPCWSTR;
#define INVALID_HANDLE_VALUE ((HANDLE)-1)
#define GENERIC_READ 0x80000000u
#define GENERIC_WRITE 0x40000000u
#define FILE_SHARE_READ 1
#define FILE_SHARE_WRITE 2
#define CREATE_ALWAYS 2
#define OPEN_EXISTING 3
#define OPEN_ALWAYS 4
#define FILE_ATTRIBUTE_NORMAL 0x80
#define FILE_ATTRIBUTE_DIRECTORY 0x10
#define FILE_BEGIN 0
#define FILE_END 2
typedef struct { DWORD lo, hi; } FILETIME;
typedef struct { DWORD dwFileAttributes; FILETIME ftLastWriteTime; wchar_t cFileName[260]; } WIN32_FIND_DATAW;
HANDLE CreateFileW(LPCWSTR, DWORD, DWORD, void *, DWORD, DWORD, HANDLE);
BOOL ReadFile(HANDLE, void *, DWORD, DWORD *, void *); BOOL WriteFile(HANDLE, const void *, DWORD, DWORD *, void *);
DWORD SetFilePointer(HANDLE, LONG, LONG *, DWORD); DWORD GetFileSize(HANDLE, DWORD *);
BOOL FlushFileBuffers(HANDLE); BOOL CloseHandle(HANDLE); BOOL DeleteFileW(LPCWSTR); BOOL FindClose(HANDLE);
HANDLE FindFirstFileW(LPCWSTR, WIN32_FIND_DATAW *); BOOL FindNextFileW(HANDLE, WIN32_FIND_DATAW *);
HANDLE CreateEventW(void *, BOOL, BOOL, LPCWSTR); void SetLastError(DWORD); DWORD GetLastError(void); DWORD GetTickCount(void); void Sleep(DWORD);
int wsprintfW(wchar_t *, LPCWSTR, ...);
