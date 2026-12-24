import pytest

from chanakya.play import duels

A = [
    (None, "You say you withdrew the four lakhs from your savings account on 10 March 2023, correct?"),
    (None, "You have not filed any passbook showing that withdrawal, have you?"),
]


def test_first_witness(web, player):
    assert "₹" not in web.get("/api/first").json()["story"][1]
    p = player()
    run = p.post("/runs", mode="first").json()
    where = f"/runs/{run['id']}"
    assert len(run["starters"]) == 3 and run["result"] is None
    one = p.ask(where, run["starters"][0])
    assert one["turn"]["kind"] == "answer" and one["turn"]["points"] == 0
    assert "met" not in one["turn"] and "signature_he" not in str(one)
    two = p.ask(where, "That signature on the slip is yours, isn’t it?", "D1")
    assert two["turn"]["kind"] == "opened"
    done = two["view"]
    assert done["status"] == "done" and done["result"]["openedAt"] == 2 and done["result"]["marks"] == ["half", "open"]
    assert done["result"]["helpUsed"] == ["a ready-made question"]
    assert p.get("/me").json()["firstDone"] and p.get("/me").json()["practiceDays"] == 1
    log = p.get(f"/log/{run['id']}/2").json()
    assert log["sent"] is None and any("“Puts that the signature on the slip is his”" in s for s in log["decision"])
    assert "signature." not in str(log["decision"]) + str(log["offline"])
    assert p.get(f"{where}/report").json()["skills"] == []


def test_help_and_the_closest_question(web, player):
    p = player()
    run = p.post("/runs", mode="first").json()
    where = f"/runs/{run['id']}"
    view = None
    for n in range(6):
        view = p.ask(where, "You were at the site on 18 November 2024, weren’t you?" if n == 1 else "Do you like your work?")["view"]
        assert (view["help"] or {}).get("kind") == {2: "clue", 3: "clue", 4: "half"}.get(n)
        if n < 5:
            assert view["result"] is None
    assert view["result"]["opened"] is False
    assert view["result"]["closest"] == {"n": 2, "question": "You were at the site on 18 November 2024, weren’t you?",
                                         "lacked": "it fixed that he was at the site, but not whose signature is on the slip"}  # fmt: skip
    assert p.post(f"{where}/retry").json()["status"] == "open"


def test_the_same_question_sent_twice_is_used_once(web, player):
    p = player()
    run = p.post("/runs", mode="first").json()
    where = f"/runs/{run['id']}"
    a = p.ask(where, "Were you on site that day?", key="same-key-1")
    b = p.ask(where, "Were you on site that day?", key="same-key-1")
    assert a["turn"] == b["turn"] and b["view"]["questionsUsed"] == 1


def test_daily_is_one_try_a_day(web, player):
    p = player()
    run = p.post("/runs", mode="daily").json()
    assert p.post("/runs", mode="daily").json()["id"] == run["id"]
    for _ in range(6):
        out = p.ask(f"/runs/{run['id']}", "How long have you done this work?")
    assert out["view"]["status"] == "done"
    card = out["view"]["result"]["card"]
    assert card["line"] == "Not opened in 6 of 6 questions" and "Meena" not in card["text"]
    assert p.get("/home").json()["daily"]["done"] is True
    other = player("Ananya")
    assert other.get(f"/runs/{run['id']}").status_code == 404


def _start(web, player, clock, kind="live"):
    a, b = player("Farhan"), player("Ananya")
    d = a.post("/duels", kind=kind).json()
    where = f"/duels/{d['code']}"
    assert web.get(f"/api{where}/invite").json()["from"] == "Farhan"
    return a, b, where


def _known_truth(where, a, b):
    d = duels.find(where.split("/")[-1])
    d["seats"]["a"]["state"]["damaging"], d["seats"]["b"]["state"]["damaging"] = a, b
    return d


def test_a_whole_duel(web, player, clock):
    a, b, where = _start(web, player, clock)
    d = _known_truth(where, ["withdrawal", "inks", "drawer"], ["rest", "received", "application"])
    assert a.get(where).json()["phase"] == "lobby"
    v = b.post(f"{where}/join").json()
    assert v["phase"] == "reading" and v["brief"]["witness"]["name"] == "Sita" and v["you"]["side"] == "b"
    assert a.post(f"{where}/ask", key="too-early-1", text="Did you sign it?").status_code == 409
    a.post(f"{where}/ready")
    assert b.post(f"{where}/ready").json()["phase"] == "starting"
    clock.on(5.1)
    assert a.get(where).json()["phase"] == "questioning"

    clock.on(4)
    a.get(where), b.get(where)
    clock.on(4)
    b.get(where)
    out = a.ask(where, A[0][1])
    assert out["view"]["you"]["clockMs"] == pytest.approx(352_000, abs=200)
    assert out["view"]["you"]["clockRunning"] is False  # the clock stands while the answer is read
    clock.on(3.5)
    assert a.get(where).json()["you"]["clockRunning"] is True
    out = a.ask(where, A[1][1])
    assert out["turn"]["kind"] == "opened" and out["turn"]["points"] == 22 and out["view"]["you"]["score"] == 22
    seen = b.get(where).json()
    assert seen["opponent"]["admissions"] == 1 and seen["news"]["text"] == "Farhan got an admission from your witness, Ram"
    assert "withdraw it that day" not in str(seen) and "score" not in seen["opponent"]
    assert a.get(f"{where}/reveal").status_code == 409

    b.ask(where, "On 7 September you wrote “Rest after Diwali”, didn’t you?", "D8")
    for p in (a, b):
        clock.on(4)
        while p.get(where).json()["phase"] == "questioning":
            p.ask(where, "How long have you known each other?")
            clock.on(4)
    assert a.get(where).json()["phase"] == "done"

    r = a.get(f"{where}/reveal").json()
    assert r["step"] == "count" and r["card"] is None and "inks" not in str(r)
    steps = [a.post(f"{where}/reveal/next").json() for _ in range(9)]
    assert [s["step"] for s in steps] == ["extras"] + ["card"] * 6 + ["winner"] * 2
    assert [s["card"]["points"] for s in steps[1:7]] == [22, 22, 33, 33, 45, 45]
    assert steps[1]["card"]["opened"] and steps[1]["soFar"] == {"you": 22, "them": 0}
    assert steps[2]["card"]["closest"]["lacked"] == "it put her message to her, but not what the rest was"
    assert steps[-1]["winner"]["result"] == "won" and steps[-1]["winner"]["headline"] == "You won, 22 to 0"
    assert steps[-1]["winner"]["why"] == "One hidden detail against none."
    d["seats"]["a"]["step"] = 0
    assert web.get(f"/api/stage/{d['code']}").json()["winner"] is None  # the big screen waits for the reveal
    d["seats"]["a"]["step"] = 8
    assert web.get(f"/api/stage/{d['code']}").json()["winner"] == "Farhan"
    rep = a.get(f"{where}/report").json()
    assert rep["headline"] == ["You opened 1 of 3", "hidden details"] and len(rep["skills"]) == 4 and len(rep["missed"]) == 2

    new = a.post(f"{where}/rematch").json()
    assert new["you"]["side"] == "b" and new["phase"] == "lobby"
    assert b.get(where).json()["rematchCode"] == new["code"]
    assert b.post(f"/duels/{new['code']}/join").json()["phase"] == "reading"
    assert d["code"] != new["code"]


def test_a_lost_connection_holds_the_clock_for_a_minute(web, player, clock):
    a, b, where = _start(web, player, clock)
    b.post(f"{where}/join")
    a.post(f"{where}/ready"), b.post(f"{where}/ready")
    clock.on(5.1)
    a.get(where), b.get(where)
    clock.on(40)  # nothing is heard from Ananya for 40 seconds
    v = b.get(where).json()
    assert v["you"]["clockMs"] == pytest.approx(360_000, abs=300) and v["holdLeft"] == 20
    clock.on(50)
    v = b.get(where).json()
    assert v["you"]["clockMs"] == pytest.approx(330_000, abs=300) and v["holdLeft"] == 0


def test_a_question_two_seconds_late_still_counts(web, player, clock):
    a, b, where = _start(web, player, clock)
    d = _known_truth(where, ["withdrawal", "inks", "drawer"], ["rest", "received", "application"])
    b.post(f"{where}/join")
    a.post(f"{where}/ready"), b.post(f"{where}/ready")
    clock.on(5.1)
    a.get(where)
    d["seats"]["a"]["left"] = 1.0
    clock.on(1.0)
    a.get(where)
    clock.on(1.5)
    assert a.ask(where, A[0][1])["turn"]["kind"] == "answer"
    clock.on(4)
    assert a.get(where).json()["phase"] == "waiting"
    assert a.post(f"{where}/ask", key="much-too-late", text=A[1][1]).status_code == 409


def test_challenge_link(web, player, clock):
    a, b, where = _start(web, player, clock, "challenge")
    a.post(f"{where}/ready")
    clock.on(5.1)
    assert a.get(where).json()["phase"] == "questioning"
    a.ask(where, A[0][1])
    a.post(f"{where}/leave")
    clock.on(3600)
    assert a.get(where).json()["phase"] == "waiting"
    v = b.post(f"{where}/join").json()
    assert v["phase"] == "reading" and v["opponent"]["admissions"] == 0
    b.post(f"{where}/ready")
    clock.on(5.1)
    b.get(where)
    b.ask(where, "How long have you known Ram?")
    b.post(f"{where}/leave")
    assert a.get(where).json()["phase"] == "done"


def test_practice_opponent_plays_and_is_named(web, player, clock):
    p = player()
    d = p.post("/duels", kind="practice").json()
    where = f"/duels/{d['code']}"
    assert d["opponent"]["name"] == "Practice opponent" and d["opponent"]["practice"]
    p.post(f"{where}/ready")
    clock.on(5.1)
    p.get(where)
    p.ask(where, "How long have you known Sita?")
    for _ in range(80):
        clock.on(5)
        if p.get(where).json()["phase"] == "done":
            break
    v = p.get(where).json()
    assert v["phase"] == "done" and len(duels.find(d["code"])["seats"]["b"]["turns"]) == 7


def test_prepared_duel_and_big_screen(web, player, clock):
    code = web.post("/api/stage/prepared").json()["code"]
    s = web.get(f"/api/stage/{code}").json()
    assert s["seats"] == [None, None] and s["joinUrl"].endswith(f"/d/{code}")
    a, b = player("Farhan"), player("Ananya")
    a.post(f"/duels/{code}/join"), b.post(f"/duels/{code}/join")
    clock.on(10.1)
    v = a.get(f"/duels/{code}").json()
    assert v["phase"] == "questioning" and v["you"]["questionsUsed"] == 6 and v["you"]["score"] == 27
    out = a.ask(f"/duels/{code}", "You wrote that amount yourself after she had signed, didn’t you?", "D1")
    assert out["turn"]["kind"] == "opened"
    s = web.get(f"/api/stage/{code}").json()
    assert s["seats"][0]["admissions"] == 2 and s["seats"][0]["last"]["kind"] == "opened"


def test_live_connection(web, player):
    a, b = player("Farhan"), player("Ananya")
    code = a.post("/duels", kind="live").json()["code"]
    with web.websocket_connect(f"/ws/duels/{code}") as ws:
        ws.send_json({"token": a.token})
        assert ws.receive_json()["phase"] == "lobby"
        b.post(f"/duels/{code}/join")
        seen = [ws.receive_json()["phase"] for _ in range(1)]
        assert "reading" in seen


def test_the_open_sample_and_nothing_else(web):
    s = web.get("/api/sample").json()
    assert s["title"] == "Ram v. Sita" and len(s["sides"]) == 2 and len(s["sides"][0]["clues"]) == 6
    assert s["notice"] == "Fictional case for practice. Not legal advice."


def test_adults_only(web):
    assert web.post("/api/players", json={"adult": False}).status_code == 422


def test_a_restart_in_the_middle_of_a_duel_loses_nothing(web, player, clock):
    a, b, where = _start(web, player, clock)
    _known_truth(where, ["withdrawal", "inks", "drawer"], ["rest", "received", "application"])
    b.post(f"{where}/join")
    a.post(f"{where}/ready"), b.post(f"{where}/ready")
    clock.on(5.1)
    a.get(where)
    a.ask(where, A[0][1])
    before = a.get(where).json()
    duels._live.clear()  # what a restart does: only the saved row is left
    after = a.get(where).json()
    assert after["turns"] == before["turns"] and after["phase"] == "questioning"
    assert after["you"]["clockMs"] == before["you"]["clockMs"]
    assert a.ask(where, A[1][1])["turn"]["kind"] == "opened"


def test_a_new_duel_takes_the_case_not_met_for_longest(web, player, monkeypatch):
    from types import SimpleNamespace as Case

    monkeypatch.setattr(duels.library, "for_mode", lambda mode: [Case(id="open", open=True), Case(id="one", open=False), Case(id="two", open=False)])
    met = []
    monkeypatch.setattr(duels.db, "all", lambda sql, *args: [{"data": duels.db.dumps({"case": c}), "created_at": n} for n, c in enumerate(met, 1)])
    for want in ("one", "two", "open", "one", "two"):
        assert duels._next_case({"id": "p", "name": "Farhan"}) == want
        met.append(want)
    assert duels._next_case(None) == "one"
