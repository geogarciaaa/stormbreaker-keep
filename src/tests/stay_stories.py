"""stay_stories.py - the camera or a call comes and goes: when CarPlay or this app's page is there after it, and when it is the car's own page that comes. With all that the iPhone may do meanwhile: end its session
and begin another one, be pulled out, be back only a moment before. test_unit.py runs these stories; it is not a program of its own. Most are from Mjolnir 0.1.30."""


def stays_after(first, name):
    """the camera or a call comes and goes while the page is there without CarPlay. The menu says "CarPlay" after it: seen in this car three times with Stormbreaker, the last two on 29 December 2026"""
    n, menus, allowed = len(Car.says), len(Car.asked_menu), Car.relaxed; Car.menu(first); advance(4000)
    check(name + ": it has the screen, and the menu is told nothing", Car.camera_on(first) and Car.says[n:] == [], (Car.get(Car.STATUS), Car.says[n:]))
    Car.menu(3); advance(4000)
    check(name + " is over: the car's own page is not called up, and this one stays", len(Car.asked_menu) == menus and not Car.stream and (Car.says[n:], Car.relaxed - allowed) == (([], 1) if Car.never else ([Car.OTHER], 0)) and Car.get(Car.SCREEN + 0x1C) == 0
          and Car.get(Car.STATUS) == Car.OTHER and props["live"] == 0 and "exit" not in the_log() and "this page stays" in the_log(), (Car.asked_menu, Car.says[n:], Car.get(Car.STATUS), props))


def stays():
    Car.takes_ms = 60; connected()
    for first, name in ((0, "the camera"), (1, "a call"), (0, "the camera once more")): stays_after(first, name)
    live(); check("and CarPlay comes with a tap as ever", props["live"] == 2 and not Car.asked_menu, props)
    n = len(Car.says); press(2, 0); advance(1500); stays_after(0, "the camera after CarPlay was stopped")
    Car.menu(0); advance(2000); Car.menu(2); advance(1500); check("the radio after it: the menu's word counts", Car.get(Car.STATUS) == 2 and not Car.asked_menu and not Car.stream, (Car.get(Car.STATUS), Car.says[n:]))
    place(2); Car.menu(3); advance(1500); check("the car's own CarPlay page still comes when the driver opens it", Car.stream and Car.asked_menu)


def staysaway():
    """the same with the home screen, where the app is a tile"""
    Car.takes_ms = 60; connected(); place(3); advance(500); stays_after(0, "the camera, on the home screen")


def staystheirs():
    """the car's own CarPlay page is up, and this app is only there in the background: after the camera that page comes back as ever"""
    Car.takes_ms = 60; connected(); place(2); Car.menu(Car.OTHER); advance(500); Car.menu(3); advance(3000); check("the car's own page has the picture", Car.stream and len(Car.asked_menu) == 1, Car.asked_menu)
    for first, name in ((0, "the camera"), (1, "a call")):
        n, menus = len(Car.says), len(Car.asked_menu); Car.menu(first); advance(3000); check(name + ": nothing is noted by us", Car.get(Car.STATUS) == first and not Car.stream, Car.get(Car.STATUS))
        Car.menu(3); advance(3000); check(name + " is over: the car's own page has its picture again", Car.stream and len(Car.asked_menu) == menus + 1 and Car.says[n:] == [], (Car.stream, Car.asked_menu, Car.says[n:]))
    Car.menu(Car.OTHER); advance(1500); place(4); advance(500); stays_after(0, "the camera, with our page there again")


def staysopen():
    """CarPlay is asked for while the camera is on"""
    Car.takes_ms = 60; connected(); Car.menu(0); advance(2000); press(2, 1); advance(2000)
    check("the camera has the screen, and the phone is not asked", Car.camera_on() and not Car.stream and props["live"] == 1 and not Car.says, (props, Car.says))
    Car.menu(3); check("after it CarPlay comes, here", until(lambda: props["live"] == 2, 6000) and not Car.asked_menu, (props, Car.says))


def staysclosed():
    """the app is closed while the camera is on"""
    connected(); Car.menu(0); advance(2000); n = len(Car.says); closes()
    check("closed: the camera is noted again, and the menu is told nothing", Car.get(Car.STATUS) == 0 and Car.get(Car.SCREEN + 0x1C) == 1 and Car.says[n:] == [], (Car.get(Car.STATUS), Car.says[n:]))
    Car.menu(3); advance(1500); check("the car's own CarPlay page is there after it as ever", Car.stream and Car.asked_menu)


def staysdeaf():
    """DiPO.exe does not answer after the camera"""
    connected(); Car.menu(0); advance(2000)
    said = Car.said
    def once(v): said(v); Car.said = said; Car.answers = False
    Car.said = once; Car.menu(3); advance(30000)
    n, lent = the_log().count("does not get free"), the_log().count("and the menu says CarPlay"); advance(15000)
    check("it is tried some times, and then left alone", "the car's own page may come" in the_log() and (the_log().count("does not get free"), the_log().count("and the menu says CarPlay")) == (n, lent) and props["live"] == 0, (n, lent, props))
    Car.answers = True; Car.menu(2); advance(4000); check("(it answers again, and the radio has the screen)", Car.get(Car.STATUS) == 2 and Car.get(Car.SCREEN + 0x1C) == 0, (Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C)))
    n = the_log().count("CarPlay is not on show here"); Car.menu(0); advance(2000); check("the next camera is as ever: the screen is lent", the_log().count("CarPlay is not on show here") == n + 1 and Car.camera_on(0), Car.get(Car.STATUS))


def stayspulled():
    """the iPhone is pulled while the camera is on"""
    connected(); Car.menu(0); advance(2000); Car.unplug(); advance(2000)
    check("the camera is noted again", Car.get(Car.STATUS) == 0, Car.get(Car.STATUS)); n = len(Car.says)
    Car.menu(3); advance(3000); check("after it nothing is said, and the page is still there", Car.says[n:] == [] and not Car.asked_menu and "exit" not in the_log(), Car.says[n:])


def staysconnects():
    """the iPhone connects while the camera is on"""
    Car.takes_ms = 60; start(); place(4); advance(900); Car.mem[Car.ASK_NOT] = 0; Car.menu(0); advance(1000); Car.connect(); advance(3000)      # DiPO.exe may ask, as it does once the menu has said anything with an iPhone there
    check("the camera has the screen", Car.camera_on(), Car.get(Car.STATUS))
    Car.menu(3); advance(4000); check("after it the car's own page does not come", not Car.asked_menu and not Car.stream and props["live"] == 0 and "exit" not in the_log(), (Car.says, props))


def begins_anew(gaps):
    """the iPhone ends its session and begins another one: so many ms for each. That makes the car the owner of the screen, though the camera has it"""
    for wait, v in gaps: advance(wait); Car.new_session(v)


AT_ONCE, SOON, LATE = ((1, 2), (0, 4)), ((1, 2), (300, 4)), ((1, 2), (1500, 4))
FLAPS = ((70, 2), (250, 4), (1080, 4), (460, 2), (2760, 4))                       # as in rejoinflaps(), seen in a car


def session_anew(gaps=AT_ONCE):
    Car.takes_ms = 60; Car.menu(0); advance(2000); check("the camera is on, and the screen is lent", Car.camera_on(0), Car.get(Car.STATUS)); n = len(Car.asked_phone); begins_anew(gaps); advance(6000)
    check("that is not the end of the camera: nobody asks the phone, and nothing says that it is over", Car.camera_on(0) and len(Car.asked_phone) == n and "it is over" not in the_log() and "is over, and" not in the_log(), (Car.get(Car.STATUS), Car.asked_phone[n:], the_log()[-400:]))


def pulled_anew():
    """the cable is pulled while the camera is on, and put back"""
    Car.takes_ms = 60; Car.menu(0); advance(2000); Car.unplug(); advance(1000); Car.connect(); advance(3000); check("the camera is still on, and the screen is lent again", Car.camera_on(0), Car.get(Car.STATUS))


def back_after_all():
    Car.menu(3); check("after the camera CarPlay comes, and the car's own page does not", until(lambda: props["live"] == 2, 15000) and not Car.asked_menu, (props, Car.asked_menu)); advance(3000); check("nor later", not Car.asked_menu and props["live"] == 2, props)


def camerasessionlater(gaps=AT_ONCE): connected(); live(); advance(1500); session_anew(gaps); check("CarPlay waits", props["live"] in (1, 3), props); back_after_all()
def cameragap(): camerasessionlater(SOON)
def cameragaplong(): camerasessionlater(LATE)
def cameraflaps(): camerasessionlater(FLAPS)
def cameraplug(): connected(); live(); advance(1500); pulled_anew(); back_after_all()


def this_page_stays():
    Car.menu(3); advance(4000); check("after the camera this page stays", not Car.asked_menu and not Car.stream and props["live"] == 0 and "exit" not in the_log(), (Car.asked_menu, props))


def stayssession(gaps=AT_ONCE): connected(); session_anew(gaps); this_page_stays(); live(); check("and CarPlay comes with a tap as ever", props["live"] == 2 and not Car.asked_menu, props)
def staysgap(): stayssession(SOON)
def staysgaplong(): stayssession(LATE)
def staysflaps(): stayssession(FLAPS)
def staysplug(): connected(); pulled_anew(); this_page_stays()


def their_page_opens(why):
    """the driver opens the car's own page. A false word of ours would leave it without a picture"""
    place(2); Car.menu(3); advance(3000); check("the car's own CarPlay page gets its picture when the driver opens it" + why, Car.stream and Car.asked_menu, (Car.stream, Car.asked_menu, Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C)))


def stayssessiontheirs(): connected(); session_anew(); this_page_stays(); their_page_opens(" after it")
def stayssessionjust(): connected(); session_anew(); Car.said(3); closes(); advance(2000); their_page_opens(", though this app was closed just when the camera was over")


def stayssessionend():
    """another session of the iPhone right before the camera is over"""
    Car.takes_ms = 60; connected(); Car.menu(0); advance(2000); begins_anew(AT_ONCE); advance(30); this_page_stays(); their_page_opens(" after it")


def back_just_before(up, ms):
    """the iPhone is back only so many ms before the camera is over"""
    Car.takes_ms = 60; connected()
    if up: live(); advance(1500)
    Car.menu(0); advance(2000); begins_anew(SOON); advance(ms); back_after_all() if up else this_page_stays()


def cameragap80(): back_just_before(True, 80)
def cameragap170(): back_just_before(True, 170)
def cameragap400(): back_just_before(True, 400)
def staysgap80(): back_just_before(False, 80)
def staysgap250(): back_just_before(False, 250)


def over_without(up):
    """the menu's "CarPlay" comes right after the iPhone's session has gone, before the app has looked: that is no camera any more"""
    Car.takes_ms = 60; connected()
    if up: live(); advance(1500)
    Car.menu(0); advance(2000); Car.new_session(2); Car.menu(3); advance(300); Car.new_session(4)
    if up: advance(100); check("CarPlay is back, here", until(lambda: props["live"] == 2, 15000) and not Car.asked_menu, (props, Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C)))
    else: advance(3000); check("no false camera is noted", Car.get(Car.SCREEN + 0x1C) == 0 and not Car.asked_menu, (Car.get(Car.STATUS), Car.get(Car.SCREEN + 0x1C)))


def cameragone(): over_without(True)
def staysgone(): over_without(False)


def camera_at_other(up):
    """another session, the camera is over at once, and it is back right before "other" is noted"""
    Car.takes_ms = 60; connected()
    if up: live(); advance(1500)
    Car.menu(0); advance(2000); begins_anew(AT_ONCE); advance(30); before = Car.before_write
    def write(a, new):
        if a == Car.STATUS and new[0] == Car.OTHER: Car.before_write = before; Car.said(0)
    Car.before_write = write; Car.menu(3); advance(3000); check("it came at that moment, and stays noted", Car.before_write is before and Car.camera_on(0), Car.get(Car.STATUS)); back_after_all() if up else this_page_stays()


def cameraother2(): camera_at_other(True)
def staysother(): camera_at_other(False)


def stayssessionaway():
    """as stayssessionend, on the home screen: it is seen at once, and not after the two seconds that the car's own page may need"""
    connected(); place(3); advance(500); Car.menu(0); advance(2000); begins_anew(AT_ONCE); advance(30); Car.menu(3); advance(500); check("it is over", "this page stays" in the_log() and Car.get(Car.STATUS) == Car.OTHER, Car.get(Car.STATUS))


def staysunit():
    """the unit has started the app by itself, and our page is there while the camera is on from the first moment: backwards out of the garage"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 0), Car.put(Car.SCREEN + 0x1C, 1), Car.mem.__setitem__(Car.ASK_NOT, 0)); Car.takes_ms = 60; start(before=Car.connect, opened=False); place(4); advance(3000); this_page_stays()


def staysodd():
    """the size in the settings is not one that we know, so the page says "out of reach": then nothing at all is changed"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.CLIENT + 0x160, 640, 400, 100, 60, 8, 60)); start(); place(4); press(1, 1); advance(600); Car.connect(); advance(1000)
    Car.menu(0); advance(1000); begins_anew(SOON); advance(2000); check("nothing is written", not [a for a, _ in Car.written if a in (Car.STATUS, Car.SCREEN + 0x1C)], Car.written[-4:])


def staysdenied():
    """nothing can be written: it is not tried again at each look"""
    Car.denies = True; start(); place(4); press(1, 1); advance(600); Car.connect(); advance(700); Car.menu(0); advance(1000); n = the_log().count("failed, error"); Car.new_session(2); advance(10000); check("the log does not fill", the_log().count("failed, error") - n < 20, the_log().count("failed, error") - n)


def staysclosejust():
    """another session of the iPhone; the menu's "CarPlay" is answered and not noted yet when the app is closed"""
    Car.takes_ms = 60; connected(); Car.menu(0); advance(2000); begins_anew(AT_ONCE); timers.clear(); threads.append(gui); gui.wake, gui.then = now, lambda: 0; Car.menu(3, 12); advance(16000); their_page_opens(" after it")


def staysbetween():
    """DiPO.exe notes the owner first, and then the menu's word: that is not another session"""
    connected(); Car.menu(0); advance(2000); Car.put(Car.SCREEN + 0x1C, 0); advance(60); Car.put(Car.STATUS, Car.OTHER); advance(1000); check("the car has the screen", Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == Car.OTHER, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def staysjustover():
    """the menu's word comes just when the owner is noted once more"""
    connected(); Car.menu(0); advance(2000); before = Car.before_write
    def write(a, new):
        if a == Car.SCREEN + 0x1C and new[0] == 1: Car.before_write = before; Car.put(Car.STATUS, Car.OTHER)
    Car.before_write = write; begins_anew(AT_ONCE); advance(2000); check("the car has the screen", Car.before_write is before and Car.get(Car.SCREEN + 0x1C) == 0 and Car.get(Car.STATUS) == Car.OTHER, (Car.get(Car.SCREEN + 0x1C), Car.get(Car.STATUS)))


def answers_no_more(up, queue):
    """DiPO.exe does not answer after the camera, or its queue is not free; when it does again, the driver opens the car's own page"""
    connected()
    if up: live(); advance(1500)
    Car.menu(0); advance(2000); said = Car.said
    def once(v): said(v); Car.said = said; Car.answers = False; queue and w32(Car.QUEUE + 16, 2)
    Car.said = once; Car.menu(3); advance(120000 if queue else 45000); check("it is given up", props["live"] <= 0 and ("given up" if up else "the car's own page may come") in the_log(), props)
    if queue: w32(Car.QUEUE + 16, 0)
    Car.answers = True; advance(3000); their_page_opens(" when it answers again")


def staysdeaftheirs(): answers_no_more(False, False)
def staysdeafqueue(): answers_no_more(False, True)
def cameradeaftheirs(): answers_no_more(True, False)
def cameradeafqueue(): answers_no_more(True, True)
def their_page(): connected(); place(2); Car.menu(Car.OTHER); advance(500); Car.menu(3); advance(3000); check("the car's own page has the picture", Car.stream and len(Car.asked_menu) == 1, Car.asked_menu)
def their_page_back(): Car.menu(3); advance(4000); check("after the camera the car's own page has its picture", Car.stream and Car.OTHER not in Car.says, (Car.get(Car.STATUS), Car.says))


def theirsquick(ms=120):
    """into reverse, out of it and into it again: the camera is back before the iPhone has answered"""
    their_page(); Car.menu(0); advance(3000); Car.menu(3); advance(ms); Car.menu(0); advance(3000); their_page_back()


def theirslater(): theirsquick(255)


def theirsopen():
    """the driver opens the car's own page, and shifts into reverse before the iPhone has answered"""
    connected(); place(2); Car.menu(Car.OTHER); advance(500); Car.menu(3); advance(260); Car.menu(0); advance(3000); their_page_back()


def theirssession(gaps=AT_ONCE): their_page(); Car.menu(0); advance(2000); begins_anew(gaps); advance(1000); Car.menu(1); advance(2000); their_page_back()
def theirsgap(): theirssession(LATE)


def theirsstart():
    """the unit starts the app by itself, in the background, while the camera is on over the car's own page"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 0), Car.put(Car.SCREEN + 0x1C, 1), Car.mem.__setitem__(Car.ASK_NOT, 0)); Car.takes_ms = 60
    start(before=Car.connect, opened=False); place(2); advance(3000); their_page_back(); Car.menu(Car.OTHER); advance(1500); place(4); advance(500); stays_after(0, "the next camera, with our page there")


def staysstart():
    """opened by a tap right when the camera comes"""
    begin = Car.begin; Car.begin = lambda: (begin(), Car.put(Car.STATUS, 0), Car.put(Car.SCREEN + 0x1C, 1), Car.mem.__setitem__(Car.ASK_NOT, 0)); Car.takes_ms = 60
    start(before=Car.connect); advance(1000); Car.menu(3); advance(300); check("the car's own page does not come after it", not Car.asked_menu, (Car.asked_menu, Car.says))


def staysstale():
    """the menu said "CarPlay" after an earlier camera, without an iPhone: seen in a car. That is not the car's own page"""
    Car.takes_ms = 60; start(); place(3); advance(900); Car.menu(0); advance(2000); Car.menu(3); advance(3000); Car.connect(); advance(3000); check("nobody has asked the phone", not Car.stream and not Car.asked_menu and Car.get(Car.STATUS) == 3, Car.get(Car.STATUS))
    stays_after(0, "the camera")


def staysradio():
    """the radio is in front, and this app is in the background"""
    connected(); place(2); Car.menu(2); advance(1000); Car.menu(0); advance(3000); Car.menu(2); advance(3000); check("after the camera the radio has the screen, and nothing is said", Car.get(Car.STATUS) == 2 and Car.get(Car.SCREEN + 0x1C) == 0 and not Car.says, Car.says); their_page_opens("")


def staysshort():
    """into reverse and out of it again, several times, as in camerashort"""
    Car.takes_ms = 60; connected(); advance(20)
    for stay in (60, 200, 15, 1000, 5): Car.menu(0); advance(600); Car.menu(3); advance(stay)
    Car.menu(0); advance(2000); check("the camera is on", Car.camera_on(0) and not Car.asked_menu, Car.get(Car.STATUS)); this_page_stays()


def stayscall():
    """a call begins and ends within a moment during the camera, and then both are over: it is lent again in time"""
    Car.takes_ms = 60; connected()
    for ms in (47, 51, 58, 137, 233): Car.menu(0); advance(2000); Car.menu(1); advance(ms); Car.menu(3); advance(2000); check("%d ms: the page stays" % ms, not Car.asked_menu and not Car.stream, Car.asked_menu)


def staysnoinput():
    """DiPO.exe has nothing for touches yet, so nothing can be noted"""
    connected(); Car.put(Car.GLOBALS + 0x20, 0); n = len(the_log()); Car.menu(0); advance(60000); check("the log does not fill", len(the_log()) - n < 3000, len(the_log()) - n)


def stayssessionclosed():
    """the same, and the app is closed while the camera is still on: no false word stays"""
    connected(); session_anew(); closes(); check("the camera's word is noted", Car.get(Car.STATUS) == 0, Car.get(Car.STATUS))


def staysanswered():
    """CarPlay is asked for while the camera is on, and then the home screen comes before the camera is over"""
    Car.takes_ms = 60; connected(); Car.menu(0); advance(2000); press(2, 2); advance(1000); check("it waits", props["live"] == 1 and Car.camera_on(0), props); press(2, 0); place(3); advance(1000); this_page_stays()


def joins():
    """the iPhone was there first, and is just being made to connect once more for the full size"""
    Car.takes_ms = 60; start(before=lambda: (Car.has_code(), Car.connect()), opened=False); place(4); advance(500); Car.mem[Car.ASK_NOT] = 0; press(2, 2); check("it has begun", until(lambda: Car.lib == ["stop"], 9000), Car.lib)


def camerajoins():
    """the car goes backwards meanwhile, and the camera is there for longer"""
    joins(); advance(100); Car.menu(0); advance(12000); check("the camera is on, and the iPhone is back", Car.camera_on(0) and Car.phone() and not Car.stream, (Car.lib, Car.get(Car.STATUS))); back_after_all()


def camerajoinsshort():
    """the camera comes and goes meanwhile"""
    joins(); advance(1000); Car.menu(0); advance(2000); Car.menu(3); check("CarPlay comes, here, and the iPhone is not made to connect a third time", until(lambda: props["live"] == 2, 15000) and not Car.asked_menu and Car.lib == ["stop", "start"], (props, Car.asked_menu, Car.lib))


expected_errors |= {"staysdeaf", "staysdenied", "staysodd", "staysdeaftheirs", "staysdeafqueue", "cameradeaftheirs", "cameradeafqueue"}
