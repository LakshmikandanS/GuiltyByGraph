import asyncio

import pytest

from chanakya.play import classroom

Q = [
    "Page 39 is followed by page 41, is it not?", "Who tore the page out?", "Who told you the date and the amount?", "Do you attend every Tuesday?",
    "How many shops do you work for?", "Does the cash book show the four lakhs?", "Have you ever met Sita?",
]  # fmt: skip


@pytest.fixture
def room(web, player, monkeypatch):
    async def idle():
        await asyncio.sleep(3600)

    class Clock:
        t = 1_800_000_000.0

    monkeypatch.setattr(classroom, "now", lambda: Clock.t)
    monkeypatch.setattr(classroom, "_moving", {})
    prof = player("Professor")
    made = prof.post("/class", caseId="meena-books", side="a", minutes=15).json()

    class Room:
        code, key = made["code"], made["key"]
        where = f"/class/{made['code']}"
        r = classroom.find(made["code"])

        def do(self, what, **more):
            return prof.post(f"{self.where}/do", key=self.key, what=what, **more).json()

        def on(self, seconds=0):
            """Turns the clock, then lets the room take one step."""
            Clock.t += seconds
            web.portal.call(classroom._advance, self.r)
            return web.get(f"/api{self.where}").json()

    classroom._live.pop(made["code"])  # the server’s own clock must not move it
    x = Room()
    monkeypatch.setattr(classroom, "find", lambda code: x.r if code == made["code"] else pytest.fail(code))
    x.r["seat"]["state"]["damaging"] = ["page"]
    yield x


def crowd(player, room, n):
    out = [player(f"S {'abcdefghij'[i]}") for i in range(n)]
    for p in out:
        assert p.post(f"{room.where}/join").status_code == 200
    return out


def test_a_round_with_a_class(web, player, room):
    people = crowd(player, room, 7)
    room.do("start")
    assert room.on(1)["phase"] == "reading"
    s = room.on(180)
    assert (s["phase"], s["step"], s["round"], s["rounds"]) == ("round", "propose", 1, 6)
    for p, q in zip(people, Q):
        assert p.post(f"{room.where}/propose", text=q).json()["refused"] is None
    assert people[0].post(f"{room.where}/propose", text="Another one for you?").status_code == 409
    s = room.on(30)
    assert s["step"] == "pick" and Q[0] not in str(s)
    for p, own in zip(people, Q):
        deal = p.get(f"{room.where}/me").json()["you"]["deal"]
        assert len(deal) == 3 and own not in [d["text"] for d in deal]
        want = next((d for d in deal if d["text"] == Q[1]), deal[0])
        p.post(f"{room.where}/pick", id=want["id"])
    s = room.on(15)
    assert s["step"] == "vote" and len(s["options"]) == 3 and Q[1] in [o["text"] for o in s["options"]]
    two = next(o["id"] for o in s["options"] if o["text"] == Q[1])
    for p in people:
        mine = p.post(f"{room.where}/vote", id=two).json()
        assert all(o["votes"] is None for o in mine["options"]), "counts stay hidden while the vote is open"
    s = room.on(15)
    assert s["step"] == "answer" and s["last"]["question"] == Q[1] and s["last"]["kind"] == "answer"
    assert next(o["votes"] for o in s["options"] if o["id"] == two) == 7
    assert "I wrote that page again" not in str(s) and "The page that is not there" not in str(s)
    s = room.on(30)
    assert s["step"] == "propose" and s["round"] == 2
    people[1].post(f"{room.where}/propose", text=Q[0])
    s = room.on(30)
    assert s["step"] == "answer" and s["last"]["kind"] == "opened" and s["opened"] == 1
    room.do("end")
    me = people[1].get(f"{room.where}/me").json()
    assert me["phase"] == "done" and me["reveal"][0]["opened"] and me["you"]["earned"]["xp"] == 10
    assert people[6].get(f"{room.where}/me").json()["you"]["earned"]["xp"] == 10, "one of two rounds"


def test_five_people_go_straight_to_the_vote(player, room):
    people = crowd(player, room, 5)
    room.do("start"), room.do("next"), room.on()
    for p, q in zip(people, Q):
        p.post(f"{room.where}/propose", text=q)
    s = room.on(30)
    assert s["step"] == "vote" and len(s["options"]) == 5


def test_the_filter(player, room):
    a, b, c = crowd(player, room, 3)
    room.do("start"), room.do("next"), room.on()
    say = lambda p, t: p.post(f"{room.where}/propose", text=t).json()["refused"]  # noqa: E731
    assert "court" in say(a, "You are a liar, are you not?") and "120" in say(a, "word " * 40)
    assert say(a, Q[0]) is None
    assert "just proposed" in say(b, "Page 39 is followed by page 41, is it not")
    assert say(b, Q[2]) is None
    room.on(30)
    room.on(15)
    s = room.on(30)
    assert s["round"] == 2
    assert "already asked" in say(c, Q[0])


def test_the_remote(web, player, room):
    people = crowd(player, room, 3)
    assert web.post(f"/api{room.where}/remote", json={"key": "wrong"}).status_code == 403
    assert people[0].post(f"{room.where}/do", key="wrong", what="end").status_code == 403
    assert room.key not in str(web.get(f"/api{room.where}").json())
    room.do("lock")
    assert player("Late").post(f"{room.where}/join").status_code == 409
    room.do("start"), room.do("next"), room.on()
    before = room.on(10)["leftMs"]
    room.do("pause")
    assert room.on(500)["leftMs"] == before == 20000 and people[0].post(f"{room.where}/propose", text=Q[0]).status_code == 409
    assert room.do("more")["leftMs"] == 50000
    room.do("resume")
    for p, q in zip(people, Q):
        p.post(f"{room.where}/propose", text=q)
    assert len(room.do("block", id=1)["proposals"]) == 3
    s = room.on(50)
    assert [o["id"] for o in s["options"]] == [2, 3]
    people[0].post(f"{room.where}/vote", id=2)
    room.do("overrule", id=3)
    assert room.on()["last"]["question"] == Q[2]
    room.do("end")
    assert room.do("pause")["error"]["code"] == "not_now"


def test_raised_hands_when_the_network_fails(player, room):
    room.do("hands")
    room.do("start"), room.do("next")
    s = room.on()
    assert s["step"] == "hands" and s["leftMs"] is None
    assert room.do("ask", text="?")["refused"]
    room.do("ask", text=Q[1])
    assert room.on()["last"]["question"] == Q[1]
    assert room.on(30)["step"] == "hands"
    room.do("rounds")
    assert room.on()["step"] == "propose"


def test_an_empty_round_and_the_end(player, room):
    room.do("start"), room.do("next"), room.on()
    for n in range(1, 7):
        s = room.on(30)
        assert s["note"] and s["round"] == n
        s = room.on(5)
    assert s["phase"] == "done" and s["reveal"][0]["opened"] is False


def test_the_real_clock_moves_a_room(web, player):
    p = player()
    made = p.post("/class", caseId="first-witness", side="a", minutes=20).json()
    where = f"/class/{made['code']}"
    p.post(f"{where}/do", key=made["key"], what="start")
    p.post(f"{where}/do", key=made["key"], what="next")
    import time

    for _ in range(40):
        if web.get(f"/api{where}").json()["phase"] == "round":
            break
        time.sleep(0.1)
    else:
        pytest.fail("the room did not move")
    assert web.get(f"/api{where}/brief").json()["witness"]["name"] == "Selvam"


def test_only_the_same_question_is_a_duplicate():
    same = classroom._same
    assert same("Page 39 is followed by page 41, is it not?", "page 39 is followed by page 41 is it not")
    assert not same("Did you pay it in cash that day?", "Did you not pay it in cash that day?")
    assert not same("You did pay it in cash that day?", "You didn't pay it in cash that day?")
    assert not same("Sita signed the note before you wrote the amount, correct?", "You signed the note before Sita wrote the amount, correct?")


def test_a_question_without_an_answer_can_be_asked_again(player, room, monkeypatch):
    p = crowd(player, room, 1)[0]
    room.do("start"), room.do("next"), room.on()

    async def broken(*_):
        raise RuntimeError("no answer")

    with monkeypatch.context() as m:
        m.setattr(classroom.common, "put_question", broken)
        p.post(f"{room.where}/propose", text=Q[0])
        assert "could not answer" in room.on(30)["note"]
    room.on(30)
    assert p.post(f"{room.where}/propose", text=Q[0]).json()["refused"] is None


def test_the_end_waits_for_an_answer_on_its_way(player, room, monkeypatch):
    p = crowd(player, room, 1)[0]
    room.do("start"), room.do("next"), room.on()
    p.post(f"{room.where}/propose", text=Q[1])  # the first of two keys
    room.on(30), room.on(30)
    real = classroom.common.put_question

    async def slow(*a):
        assert classroom.command(room.r, room.key, "end", None, None)["phase"] == "round"
        return await real(*a)

    monkeypatch.setattr(classroom.common, "put_question", slow)
    p.post(f"{room.where}/propose", text=Q[0])
    s = room.on(30)
    assert s["phase"] == "done" and s["opened"] == 1 and s["reveal"][0]["opened"]


def test_after_a_restart_no_old_answer_stands_under_a_new_question(web, player, monkeypatch):
    made = player("Prof").post("/class", caseId="meena-books", side="a", minutes=15).json()
    r = classroom._live.pop(made["code"])
    r |= {"phase": "round", "step": "answer", "round": 1, "asking": True, "asked": [Q[0]]}
    classroom.save(r)

    async def once(*_):
        raise asyncio.CancelledError

    async def start():
        with monkeypatch.context() as m:
            m.setattr(classroom.asyncio, "sleep", once)
            with pytest.raises(asyncio.CancelledError):
                await classroom.clockwork()

    web.portal.call(start)
    back = classroom.find(made["code"])
    assert "could not answer" in back["note"] and back["asked"] == [] and not back["asking"]


def test_an_error_while_closing_an_old_class_stays_inside(web, player, monkeypatch):
    made = player("Prof").post("/class", caseId="meena-books", side="a", minutes=15).json()
    r = classroom._live.pop(made["code"])
    r["created"] -= classroom.OPEN_S + 1

    def locked(_):
        raise RuntimeError("database is locked")

    with monkeypatch.context() as m:
        m.setattr(classroom, "save", locked)
        web.portal.call(classroom._safe, r)
    r["phase"] = "lobby"
    web.portal.call(classroom._safe, r)
    assert r["phase"] == "done"


def test_stop_right_after_next_does_not_freeze_the_step(player, room):
    player("One").post(f"{room.where}/join")
    room.do("start")
    room.do("next")
    assert room.do("pause")["error"]["code"] == "not_now"
    assert room.on()["step"] == "propose"
    assert room.do("pause")["paused"]
