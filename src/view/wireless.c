/* wireless.c - what this unit has that CarPlay without a cable would need. It is only looked at and written into the log, when the logs are saved on a stick: nothing is opened, changed or sent, and no address, name or password is noted.
 *
 * Why: klusekP's SensusCarPlay (1.0.16-beta, December 2026) tries it on an IHU 3.2. There an iPhone finds the car over Bluetooth, accepts the proof of the car's chip, takes the name and password of the car's hotspot and joins it, and then
 * does not reach the head unit from there: the hotspot is the connectivity module's, and that lets its guests through to the head unit only in some cases. Whether a 3.0 is built the same way is not known, and this is to tell. */
#include "unit.h"

static const char *kind_of(u32 a)                      /* a: as the network has it */
{
  u32 b0 = a & 255, b1 = a >> 8 & 255, b2 = a >> 16 & 255;
  return !a ? "none" : b0 == 127 ? "itself" : b0 == 192 && b1 == 168 && b2 == 55 ? "the car's hotspot" : b0 == 198 && (b1 & 254) == 18 ? "inside the car" : b0 == 172 && b1 == 20 && b2 == 10 ? "an iPhone's hotspot"
       : b0 == 10 || (b0 == 172 && (b1 & 240) == 16) || (b0 == 192 && b1 == 168) ? "private" : b0 == 169 && b1 == 254 ? "without a server" : "another";
}
static u32 address(const char *t)
{
  u32 out = 0;
  for (int i = 0; i < 4; i++) { u32 v = 0; while (*t >= '0' && *t <= '9') v = v * 10 + (u32)(*t++ - '0'); out |= (v & 255) << 8 * i; if (*t) t++; }
  return out;
}
static void networks(void)
{
  enum { INFOS = 16384, OWN = 0x1B0, GATE = 0x1D8, TYPE = 0x1A0, ROUTES = 64, ROW = 14 };      /* IP_ADAPTER_INFO and MIB_IPFORWARDTABLE */
  HANDLE d = LoadLibraryW(L"iphlpapi.dll");
  DWORD (*infos)(void *, DWORD *) = d ? (DWORD (*)(void *, DWORD *))GetProcAddressW(d, L"GetAdaptersInfo") : 0;
  DWORD (*table)(void *, DWORD *, BOOL) = d ? (DWORD (*)(void *, DWORD *, BOOL))GetProcAddressW(d, L"GetIpForwardTable") : 0;
  u8 *room = ihu_alloc(INFOS);
  DWORD size = INFOS, e;
  if (!room) return;
  if (!infos || (e = infos(room, &size)) != 0) LOG("[wireless] the unit's networks cannot be read");
  else {
    int left = 24;
    for (const u8 *a = room; a && left--; a = *(u8 *const *)(const void *)a)
      LOG("[wireless] a network of kind %u: the address is %s, the way out is %s", *(const u32 *)(const void *)(a + TYPE), kind_of(address((const char *)a + OWN)), kind_of(address((const char *)a + GATE)));
  }
  size = INFOS;
  if (table && !table(room, &size, 1)) {
    const u32 *t = (const u32 *)(const void *)room;
    for (u32 i = 0; i < t[0] && i < ROUTES; i++) {
      const u32 *r = t + 1 + ROW * i;
      if ((r[0] & 255) == 127 || (r[0] & 240) == 224 || r[0] == ~0u) continue;      /* the same in every unit */
      LOG("[wireless] a way to %s by %s, cost %u", r[0] ? kind_of(r[0]) : "anywhere", kind_of(r[3]), r[9]);
    }
  }
  LocalFree(room);
}
void wireless_look(void)
{
  static const wchar_t *const FILES[] = { L"btapi4.dll", L"btdrt.dll", L"IPILib.dll", L"fwpuclnt.dll", L"dnssd.dll", L"DipoClient.dll", L"WLAN.exe", L"Telematics.exe" };
  wchar_t path[80];
  for (unsigned i = 0; i < sizeof FILES / sizeof *FILES; i++) {
    static const wchar_t *const PLACES[] = { L"\\Windows\\", L"\\SD2\\APL\\", L"\\SD\\APL\\" };
    int at = -1;
    for (int k = 0; k < 3 && at < 0; k++) { wsprintfW(path, L"%s%s", PLACES[k], FILES[i]); if (GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES) at = k; }
    LOG("[wireless] %S: %s", FILES[i], at < 0 ? "not where it was looked for" : at ? "with the unit's programs" : "part of the system");
  }
  networks();
}
