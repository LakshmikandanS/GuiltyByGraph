from chanakya import db
from chanakya.cases import library
from chanakya.play import progress


def finish_lesson(p, lesson, wrong=0):
    t = p.post("/path", lesson=lesson).json()
    items = next(x for x in library.unit().lessons if x.id == lesson).items
    for n, e in enumerate(items, 1):
        pair = list(e.pair)
        if n <= wrong:
            pair = next([a, b] for a in range(1, 5) for b in range(a + 1, 5) if (a, b) != e.pair)
        out = p.post(f"/path/{t['id']}/answer", n=n, pair=pair).json()
        assert out["right"] is (n > wrong) and out["pair"] == list(e.pair)
    return out["view"]


def test_every_exercise_is_complete():
    unit = library.unit()
    assert [len(x.items) for x in unit.lessons] == [6, 6, 6, 6] and unit.lessons[-1].check
    for x in unit.lessons:
        assert x.check or x.example
        for e in [*x.items, *([x.example] if x.example else [])]:
            assert 1 <= e.pair[0] < e.pair[1] <= len(e.lines)


def test_a_lesson(web, player):
    p = player()
    t = p.post("/path", lesson="one-witness").json()
    assert t["example"]["pair"] == [1, 3] and "pair" not in t["item"] and library.unit().lessons[0].items[0].why not in str(t)
    assert p.post(f"/path/{t['id']}/answer", n=2, pair=[1, 2]).status_code == 409
    assert p.post(f"/path/{t['id']}/answer", n=1, pair=[1, 1]).status_code == 422
    p.post(f"/path/{t['id']}/answer", n=1, pair=[2, 4])
    again = p.post(f"/path/{t['id']}/answer", n=1, pair=[1, 3]).json()
    assert again["right"] is False, "the first answer stands"
    assert p.post("/path", lesson="one-witness").json()["item"]["n"] == 2


def test_the_check_can_be_tried_first(web, player):
    p = player()
    assert p.get("/path").json()["next"] == "one-witness"
    assert finish_lesson(p, "check", wrong=2)["passed"] is False
    assert p.get("/path").json()["passed"] is False
    done = finish_lesson(p, "check", wrong=1)
    assert done["passed"] and done["right"] == 5
    assert p.get("/path").json()["passed"] and p.get("/path").json()["next"] is None


def test_lessons_pay_once_and_twice_a_day(web, player):
    p = player()
    assert finish_lesson(p, "one-witness", wrong=2)["earned"]["xp"] == 10
    assert finish_lesson(p, "one-witness")["earned"]["xp"] == 0
    assert finish_lesson(p, "the-paper")["earned"]["xp"] == 20
    assert finish_lesson(p, "numbers")["earned"]["xp"] == 0


def _seat(turns, opened=(), damaging=("entry",)):
    return {"case": "meena-books", "side": "a", "turns": turns, "state": {"opened": list(opened), "damaging": list(damaging), "explained": [], "contradiction": False}}


def turn(*met, kind="answer", reply="x"):
    return {"met": list(met), "kind": kind, "reply": reply}


def pay(p, ref, parts, mode="quick", complete=True, left=0.0, case="meena-books"):
    who = p.get("/me").json()["id"]
    progress.finished(who, mode, ref, case, parts, complete, left)
    return progress.earned(who, ref)


def test_finishing_pays_full_then_half_then_nothing(web, player):
    p = player()
    seat = [_seat([turn("entry.place"), turn("put.p1")])]
    assert [pay(p, f"r{i}", seat)["xp"] for i in range(3)] == [30, 15, 0]
    assert pay(p, "x", [_seat([turn("put.p1")])], case="other")["xp"] == 0, "nothing met a key"
    assert pay(p, "y", seat, case="third", complete=False)["xp"] == 0


def test_time_left_lowers_it_unless_half_met_a_key(web, player):
    p = player()
    weak = [turn("entry.place"), turn(), turn()]
    assert pay(p, "a", [_seat(weak)], left=0.5, case="1")["xp"] == 15
    assert pay(p, "b", [_seat(weak[:2])], left=0.5, case="2")["xp"] == 30
    opened = [turn("entry.place"), turn("entry.when_written", kind="opened"), turn(), turn(), turn()]
    assert pay(p, "c", [_seat(opened, ["entry"])], left=0.5, case="3")["xp"] == 30 + 15
    assert pay(p, "d", [_seat(opened, ["entry"])], left=0.5, case="4")["xp"] == 30, "a detail pays once"


def test_never_more_than_the_limit(web, player):
    p = player()
    for i in range(9):
        pay(p, f"r{i}", [_seat([turn("entry.place")])], case=str(i))
    who = p.get("/me").json()["id"]
    assert progress.today(who) == 200 and progress.earned(who, "r6")["xp"] == 20 and progress.earned(who, "r8")["xp"] == 0


def test_badges(web, player):
    p = player()
    good = [turn("entry.place"), turn("entry.when_written", kind="opened"), turn("cash.balance"), turn()]
    for i in range(4):
        pay(p, f"r{i}", [_seat(good, ["entry"])])
    pay(p, "short", [_seat([turn(kind="which")])])
    assert [b["name"] for b in pay(p, "r5", [_seat(good, ["entry"])])["badges"]] == ["Clean Line", "One at a Time", "Good Listener"]
    names = {b["name"]: b for b in p.get("/badges").json()["badges"]}
    assert names["First Admission"]["have"] and names["Strong Start"] == {**names["Strong Start"], "have": False, "count": 5}
    q = player("Other")
    for i in range(5):
        pay(q, f"q{i}", [_seat([*good, turn(reply="I have answered that. Yes." if i == 2 else "x")], ["entry"])])
    assert not next(b for b in q.get("/badges").json()["badges"] if b["name"] == "Good Listener")["have"]


def test_the_daily_pays_and_a_retry_does_not(web, player):
    p = player()
    run = p.post("/runs", mode="daily").json()
    for q in ("The entry of 10 March stands below three entries of 14 March, does it not?", *["Do you like tea?"] * 5):
        out = p.ask(f"/runs/{run['id']}", q)["view"]
    assert out["result"]["earned"]["xp"] in (10, 12)  # two more when that clue was innocent
    again = p.post(f"/runs/{run['id']}/retry").json()
    for _ in range(6):
        out = p.ask(f"/runs/{again['id']}", "The entry of 10 March stands below three entries of 14 March, does it not?")["view"]
    assert out["result"]["earned"] is None
    assert db.one("SELECT COUNT(*) AS n FROM plays")["n"] == 1
