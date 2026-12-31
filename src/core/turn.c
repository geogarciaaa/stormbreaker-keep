/* turn.c - see turn.h */
#include "turn.h"

int turn_phase;
void turn_to(int next, const char *why)
{
  static const char *const names[] = { "idle", "connecting once more", "connecting", "waiting", "ours", "lent" };
  if (next == turn_phase) return;
  LOG("[car] the screen: %s -> %s; %s", names[turn_phase], names[next], why);
  turn_phase = next;
}
const u8 turn_no = 0;
u32 turn_said;
static int lent_to_car(u32 owner) { return owner >= OWNER_LENT && owner < dipo_at->phone; }


/* An iPhone that has connected tells DiPO.exe who has the screen: the car. Until that has come, nothing may be noted or asked: DiPO.exe would take our
 * note back, and have the menu switch to its own CarPlay page at the phone's next word (turn_ahead() notes it all the same, and again after each such word). DiPO.exe keeps something of each such word at input + 0x40: 0, 1
 * or 2. Only its keys use it, and look for 1 and 2. So a 3 put there while the iPhone connects is gone once its first word has come. */
#define NOT_YET 3u
u32 turn_connected;                                  /* since when; 0: it was when the app started, or it has been asked since */
void turn_await_word(void)                           /* at each look, whether or not the page wants the picture just then */
{
  static int put, before = -1;
  if (dipo.session == 4 && before != 4) turn_connected = before >= 0 ? GetTickCount() | 1 : 0;
  before = (int)dipo.session;
  if (dipo.session != 2 && dipo.session != 3) { if (dipo.session != 4) put = 0; return; }
  if (!put && dipo.input && dipo_at->kind->words) put = dipo_poke_word(dipo.input + 0x40, NOT_YET);
}
int turn_word_came(void) { return !dipo.input || dipo_word(dipo.input + 0x40) != NOT_YET; }

void turn_who_has(void)                              /* what the menu said last, and who has the screen */
{
  dipo.status = dipo_word(dipo_at->status); dipo.owner = dipo.screen ? dipo_word(dipo.screen + 0x1C) : 0;
  if (dipo_at->kind->left_over && turn_phase != OURS) dipo_at->kind->left_over();      /* the screen is not left over from a loan while it is ours: that is the camera, whose word comes in a moment */
}

u32 turn_wait_status(u32 v, u32 from)                       /* a call is only noted down; its one thread for all of this comes to it later. Gives v or NOT_TAKEN_IN, or what the menu said meanwhile, if that is not `from` and nothing else would tell of it */
{
  u32 t = GetTickCount();
  for (; GetTickCount() - t < 3000; Sleep(5)) {
    if (v == SAID_CARPLAY && !dipo_at->kind->wiped && lent_to_car(dipo_word(dipo.screen + 0x1C))) return NOT_TAKEN_IN;      /* the camera or a call was quicker: turn_take() goes on from there */
    u32 now = dipo_word(dipo_at->status);
    if (now == v) { LOG("[car] %u taken in after %u ms", v, GetTickCount() - t); return v; }
    if (dipo_at->kind->wiped && now != from) { LOG("[car] the menu said %u just before our %u", now, v); return now; }
  }
  LOGE("[car] %u is not taken in", v);
  return NOT_TAKEN_IN;
}

int turn_car_takes(void)                                    /* the menu says that something else is on the screen; that is news, as CarPlay is noted as what it said last */
{
  if (!dipo_poke_word(dipo_at->status, SAID_CARPLAY) || !menu_say(SAID_OTHER, 0)) return 0;
  u32 now = turn_wait_status(SAID_OTHER, SAID_CARPLAY);
  if (now == SAID_OTHER && dipo_word(dipo_at->status) == SAID_OTHER) dipo_poke_word(dipo_at->status, turn_said);      /* anything else is the menu's own word, and stays. Not taken in yet: it has to be news still when it is */
  if (now != SAID_OTHER && now != NOT_TAKEN_IN) dipo_at->kind->wiped(SAID_OTHER, now);
  return now == SAID_OTHER;
}


/* While the camera, a call or a dark screen has the screen that was ours, it is lent to the car. If the menu says "CarPlay" at the end, DiPO.exe asks
 * the phone, and when that answers, has the menu switch to its own CarPlay page, which ends this app. Nothing done after that word would be sure to
 * come before the answer. But DiPO.exe passes over a word that it has noted already. So "CarPlay" is noted while the screen is still lent: then only
 * another word gives the screen back, and of "CarPlay" there remains the mark at input + 0x38, which stays. Both can be read at any later time. */

/* Where the loan is. The first five are turn_phase LENT, and carplay_lent is 1:
 *   LASTS       the car needs the screen
 *   OURS_COMES  the same, but our own "CarPlay" is still on its way to DiPO.exe: the next mark is that one's -> LASTS
 *   ENDS        without an iPhone DiPO.exe leaves no mark. The menu has said something else, and at the next look DiPO.exe has come to it, too
 *   HELD        it is over, but the menu has said something just then, which DiPO.exe is to note first -> LASTS
 * and PAST: the screen is the car's or the phone's again, and the page is told so for a while (carplay_lent 2). */
enum { NO_LOAN, LASTS, OURS_COMES, ENDS, HELD, PAST };
static struct {
  int state;
  u32 since;                                           /* in this state */
  u32 word;                                            /* what the menu said when it began */
  int alone;                                           /* the iPhone was away meanwhile: it may be too soon to ask it afterwards */
} loan;
static void loan_to(int state)
{
  loan.state = state; loan.since = GetTickCount();
  carplay_lent = state == NO_LOAN ? 0 : state == PAST ? 2 : 1;
}
int turn_is_lent(void) { return lent_to_car(dipo.owner); }
void turn_lend(void)
{
  turn_to(LENT, "the car needs it for a while"); loan.word = dipo.status; loan_to(LASTS);
  if (dipo.input) dipo_poke_word(dipo.input + 0x38, 0);         /* DiPO.exe does the same, but only after it has noted the word: until then the mark is an old one */
  LOG("[car] the screen is lent; \"CarPlay\" is noted meanwhile: %d", dipo_poke_word(dipo_at->status, SAID_CARPLAY));
}
void turn_lend_alone(void) { loan.alone = 1; turn_lend(); }
void turn_ours_comes(void) { loan_to(OURS_COMES); }
int turn_was_alone(void) { int was = loan.alone; loan.alone = 0; return was; }
void turn_loan_past(u32 now) { if (loan.state == PAST && (int)(now - loan.since) > PAST_MS) loan_to(NO_LOAN); }
void turn_loan_forget(void) { loan_to(NO_LOAN); }

/* As the screen is already noted as the phone's, DiPO.exe asks the phone but does not ask the menu to switch to its own CarPlay page,
 * which would end this one. Then its note of what the menu said is put back, so that the menu's next word counts as news. */
static u8 it_asks;                                     /* 0: the phone has the screen already, and DiPO.exe only gets the touches ready with our word */
static int ahead;                                      /* see turn_ahead() */
static int take_notes(void)                            /* see menu_say(): all that DiPO.exe is to find when it comes to our word */
{
  u32 owner = dipo_word(dipo.screen + 0x1C);
  if (dipo_word(dipo_at->status) != turn_said || (owner != dipo.owner && !(ahead && owner == OWNER_CAR)) || menu_unheard(turn_said)) return SAY_NOT;      /* what carplay_look() saw may be 40 ms old, and the camera's word would be lost */
  return dipo_poke_word(dipo.screen + 0x1C, OWNER_PHONE) && dipo_poke_word(dipo_at->ask_kind, 0) && dipo_poke(dipo_at->ask_not, &turn_no, 1) && dipo_poke(dipo_at->ask, &it_asks, 1) ? SAY_DONE : SAY_FAILED;
}
int turn_take(u32 no_after, int back)                /* TAKE_... see car.allow */
{
  turn_said = dipo.status;
  if (!dipo.screen) return TAKE_FAILED;
  u32 had = ahead ? OWNER_CAR : dipo.owner;
  int may = dipo_at->kind->allow ? dipo_at->kind->allow(no_after, back) : TAKE_DONE;
  if (may != TAKE_DONE && may != TAKE_HAS) return may;
  it_asks = may != TAKE_HAS;
  if (!it_asks) had = OWNER_PHONE;
  LOG(it_asks ? "[car] asking the phone for its screen; the menu said %u" : "[car] the phone has its screen already; the menu said %u", turn_said);
  log_sync();
  int done = menu_say(SAID_CARPLAY, take_notes);
  ahead = 0;
  if (done != SAY_DONE) {
    if (done == SAY_FAILED) dipo_poke(dipo_at->ask, &turn_no, 1);
    if (dipo_word(dipo.screen + 0x1C) == OWNER_PHONE) dipo_poke_word(dipo.screen + 0x1C, had);      /* allow() may have noted it, too */
    return done == SAY_NOT ? TAKE_AGAIN : TAKE_FAILED;
  }
  turn_to(OURS, "the phone has been asked");
  return dipo_at->kind->taken(turn_wait_status(SAID_CARPLAY, turn_said));
}

/* Between being asked and taking the screen an iPhone may say once more that the car has it: seen once in a car, 44 ms after it was asked. That takes back the note of take_notes(), so its taking the screen would be news
 * after all, and the menu would switch to the car's own CarPlay page, which ends this app. If it is the car that takes the screen, the menu has just said something else, and nothing is done */
void turn_hold(u32 ms)
{
  enum { ANSWERS_MS = 2000 };                          /* its stream has begun within half a second in cars, each time */
  if (dipo.stream || ms > ANSWERS_MS || dipo_word(dipo.screen + 0x1C) != OWNER_CAR || dipo_word(dipo_at->status) != turn_said || (menu_was_last() && menu_word() != (int)turn_said)) return;
  LOG("[car] once more its word is that the car has the screen, %u ms after it was asked: that stays noted as the phone's", ms);
  dipo_poke_word(dipo.screen + 0x1C, OWNER_PHONE);
}

int turn_give_back(void)
{
  if (turn_phase != OURS) return 0;
  turn_to(WAITING, "it is given back");
  dipo.status = dipo_word(dipo_at->status); dipo.owner = dipo_word(dipo.screen + 0x1C);
  LOG("[car] giving the screen back; the menu said %u, owner %u", dipo.status, dipo.owner);
  if (dipo.status != turn_said) return 0;                     /* the menu has done it */
  dipo_poke(dipo_at->ask, &turn_no, 1);                                   /* if it has not asked yet, it must not: the phone's answer would bring up the unit's own CarPlay */
  return dipo.owner >= dipo_at->phone && turn_car_takes();
}

/* An adapter for CarPlay without a cable takes the screen without being asked (see adapter.h). If the car is noted as its owner then, that is news, and the menu switches to the car's own CarPlay page. So the
 * phone is noted before that. The phone's word that the car has the screen takes the note back, and so does the car when it takes the screen: then it is noted anew, unless the menu has said something for that */
int turn_ahead(void)
{
  u32 owner = dipo.screen ? dipo_word(dipo.screen + 0x1C) : OWNER_LENT;
  if (owner != OWNER_CAR) return owner == OWNER_PHONE;
  if (dipo_word(dipo_at->status) != dipo.status || (menu_was_last() && menu_word() != (int)dipo.status) || !dipo_poke_word(dipo.screen + 0x1C, OWNER_PHONE)) return 0;
  dipo.owner = OWNER_PHONE;
  return ahead = 1;
}
/* If the car's own CarPlay page has been opened meanwhile, DiPO.exe has not asked the phone for it, as that had the screen by our note */
void turn_not_ahead(int there)
{
  int was = ahead;
  ahead = 0;
  if (!was || !there || !dipo.screen || (dipo.session == 4 && dipo.stream)) return;
  if (dipo_word(dipo.screen + 0x1C) == OWNER_PHONE) dipo_poke_word(dipo.screen + 0x1C, dipo.owner = OWNER_CAR);      /* first of all: what the menu or the phone says from now on is news again */
  if (dipo.session < 3 || dipo_word(dipo_at->status) != SAID_CARPLAY || dipo_word(dipo.screen + 0x1C) != OWNER_CAR) return;
  LOG("[car] the car's own CarPlay has been opened meanwhile: the menu's word for that is said once more, so that the phone is asked");
  if (dipo_poke_word(dipo_at->status, SAID_OTHER)) menu_say(SAID_CARPLAY, 0);
}
int turn_leave(void)
{
  if (turn_phase != OURS || (turn_said != SAID_MEDIA && turn_said != SAID_OTHER) || dipo_word(dipo_at->status) != turn_said || dipo_word(dipo.screen + 0x1C) != OWNER_PHONE) return 0;
  turn_to(WAITING, "it keeps the screen");
  return 1;
}
/* This app was ended by force while it had the picture, or an adapter has kept the screen: a stream has a whole picture only at its start */
int turn_anew(void)
{
  if (turn_phase != WAITING || !dipo.stream || (dipo.status != SAID_MEDIA && dipo.status != SAID_OTHER) || dipo_word(dipo.screen + 0x1C) != OWNER_PHONE) return 0;
  LOG("[car] its stream runs already, and the only whole picture has gone by: it has to begin anew");
  turn_said = dipo.status;
  turn_to(OURS, "its stream runs already");
  return turn_give_back();
}

/* "CarPlay" was the menu's last word before the phone was asked, and is it still. So the car's own CarPlay page may be what comes now, and DiPO.exe would pass over the menu's "CarPlay" for it: if the
 * car took the screen here, that page would stay black. Not on a 3.0: this app's picture has ended the unit's own player there, and DiPO.exe loads that only before a stream's first picture (see graph30.c).
 * The phone's stream would go on without that player, so the page would stay black all the same, and the ring would fill up. NOT seen in a car, only in the emulator, with a stand-in that was changed to do that */
int turn_pass_on(void)
{
  if (turn_phase != OURS || dipo_at->kind->way->under || turn_said != SAID_CARPLAY || dipo_word(dipo_at->status) != SAID_CARPLAY) return 0;
  LOG("[car] the menu says \"CarPlay\" as before: the phone keeps the screen, for the car's own page");
  turn_to(WAITING, "it is passed on");
  return 1;
}

/* The menu said "CarPlay" at the end of the loan, which was passed over: the car takes the screen, and then the phone is asked as ever */
static int not_on_again(void) { return dipo_word(dipo_at->status) != SAID_CARPLAY || menu_unheard(SAID_CARPLAY) ? SAY_NOT : SAY_DONE; }      /* the camera may be on once more, and our word would wipe that out */
static int loan_ends(void)                             /* SAY_DONE; NOT: the menu has just said something else; FAILED: DiPO.exe could not be told */
{
  int wipes = dipo_at->kind->wiped != 0;
  int done = menu_say(SAID_OTHER, wipes ? not_on_again : 0);
  if (done != SAY_DONE) return done;
  u32 now = turn_wait_status(SAID_OTHER, SAID_CARPLAY);
  if (wipes && now != SAID_OTHER && now != NOT_TAKEN_IN) dipo_at->kind->wiped(SAID_OTHER, now);
  return SAY_DONE;
}

/* The iPhone's connection can end and come back while the camera or a call has the screen (seen in a car by mazzarin, Mjolnir 0.1.30). DiPO.exe notes the car as the owner then, though the camera is still there, and the
 * "CarPlay" at its end would bring up the car's own page, which ends this app. So a loan goes on until the menu says something else, with an iPhone or without: its last word is still in the queue's memory. */
int turn_loan_stays(void)                            /* LENT, and the iPhone is away: turn_lent_look() finds out when the loan is over. 0: it could not */
{
  if (carplay_ending || menu_word() < 0) return 0;
  if (!loan.alone) LOG("[car] the iPhone is gone; the screen stays lent until the menu says something else");
  loan.alone = 1;
  return 1;
}

/* 1: the loan is over, as far as DiPO.exe and the menu say. Else its state is brought up to date */
static int loan_over(int marked, int word)
{
  if (loan.state == HELD) {
    if ((int)(GetTickCount() - loan.since) < NOTED_MS) return 0;
    loan_to(LASTS);
  }
  if (marked) return 1;
  int ends = loan.alone && loan.state != OURS_COMES && word > SAID_CALL;
  if (ends && loan.state == ENDS) return 1;
  if (ends) loan_to(ENDS); else if (loan.state == ENDS) loan_to(LASTS);
  return 0;
}

/* LENT, after each carplay_look() */
void turn_lent_look(void)
{
  int marked = dipo.input && dipo_word(dipo.input + 0x38) == 1, word = menu_word();
  if (marked && loan.state == OURS_COMES) { loan_to(LASTS); marked = 0; dipo_poke_word(dipo.input + 0x38, 0); }
  if (turn_is_lent() && dipo.status != SAID_CARPLAY) { turn_lend(); return; }      /* a call during the camera, or the like */
  if (dipo.owner == OWNER_CAR && dipo.status == SAID_CARPLAY && !marked && word >= 0 && word <= SAID_CALL) {      /* another session has begun or ended */
    dipo_poke_word(dipo.screen + 0x1C, dipo.owner = dipo_at->phone - 1); dipo.status = loan.word;
    return;
  }
  if (turn_is_lent()) {
    int done = loan_over(marked, word) ? loan_ends() : SAY_FAILED;
    if (done == SAY_NOT) loan_to(HELD);
    if (done != SAY_DONE) { dipo.status = loan.word; return; }      /* the menu's "CarPlay" still has to be passed over: at a later look */
  } else if (dipo.status == SAID_CARPLAY && !marked) dipo_poke_word(dipo_at->status, SAID_OTHER);      /* our note came just after the menu's word */
  LOG("[car] no longer lent; the menu says %u, owner %u, \"CarPlay\" %d", dipo.status, dipo.owner, marked);
  turn_to(WAITING, "the loan is over"); loan_to(PAST);
  turn_who_has();
}

/* the app ends meanwhile: DiPO.exe is to take in the menu's next word, or the one that it passed over */
void turn_lent_end(void)
{
  if (turn_phase == LENT && dipo_word(dipo_at->status) == SAID_CARPLAY) {
    int marked = dipo.input && dipo_word(dipo.input + 0x38) == 1;
    dipo_poke_word(dipo_at->status, loan.word);
    if (marked) menu_say(SAID_CARPLAY, 0);
  }
  loan_to(NO_LOAN); loan.alone = 0;
}

int turn_news(u32 now) { return menu_spoke(now) && dipo_word(dipo_at->status) != (turn_phase == OURS ? turn_said : SAID_CARPLAY); }
