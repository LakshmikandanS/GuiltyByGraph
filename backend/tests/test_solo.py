from concurrent.futures import ThreadPoolExecutor

from chanakya import db
from chanakya.cases import library, vault
from chanakya.engine import gate
from chanakya.play import common, solo


def begin(p):
    return p.post("/solos", caseId="solo-ram-v-sita").json()


def put(p, run, witness, text, key=None):
    p.n += 1
    return p.post(f"/solos/{run['id']}/ask", key=key or f"solo-key-{p.n}", text=text, witness=witness).json()


def test_both_witnesses_never_contradict_each_other():
    same = [("0.daybook", "1.entry")]
    seen = set()
    for _ in range(40):
        ram, meena = common.draw_seats([("ram-v-sita", "a"), ("meena-books", "a")], same)
        assert ("daybook" in ram["state"]["damaging"]) == ("entry" in meena["state"]["damaging"])
        seen |= {*ram["state"]["damaging"], *meena["state"]["damaging"]}
    assert {"daybook", "inks", "entry", "cash", "page"} <= seen


def test_a_whole_case_left_and_taken_up_again(web, player):
    p = player()
    assert p.get("/home").json()["solos"][0]["run"] is None
    run = begin(p)
    assert [w["brief"]["witness"]["name"] for w in run["witnesses"]] == ["Ram", "Meena"] and run["questionsMax"] == 30
    truth = solo.get(run["id"], p.get("/me").json()["id"])["data"]["seats"]
    asked = 0
    for i, s in enumerate(truth):
        for clue in s["state"]["damaging"]:
            assert vault.side(s["case"], s["side"]).clue(clue).damaging.headline not in str(run)
            for q in vault.side(s["case"], s["side"]).clue(clue).questions:
                out, asked = put(p, run, i, q), asked + 1
    assert out["view"]["questionsUsed"] == asked and out["view"]["status"] == "open"
    assert begin(p)["id"] == run["id"]
    card = p.get("/home").json()["solos"][0]["run"]
    assert card["used"] == asked and card["daysLeft"] == 7
    put(p, run, 0, "Why did you lend it, how did you pay it and who was there?")
    assert p.get(f"/solos/{run['id']}/report").status_code == 409 and p.get(f"/log/{run['id']}.1").status_code == 409
    assert p.post(f"/solos/{run['id']}/end").json()["status"] == "done"
    r = p.get(f"/solos/{run['id']}/report").json()
    assert r["headline"] == ["Ram gave up three details.", "Meena gave up one detail."] and r["missed"] == [] and len(r["opened"]) == 4
    assert r["earned"]["xp"] == 90 + 10 + 15 + 20 + 15 and r["earned"]["badges"][0]["name"] == "First Admission"
    assert p.get(f"/log/{run['id']}.1/1").status_code == 200 and p.get(f"/log/{run['id']}.7").status_code == 404
    assert player("Other").get(f"/solos/{run['id']}").status_code == 404
    weak = r["weak"][0]
    assert weak["to"] == "Ram" and "how did you pay" in weak["question"]
    done = p.post("/rewrites", ref=weak["ref"], n=weak["n"], text="You paid the money in cash on 10 March 2023, correct?").json()
    assert "One fact at a time" in done["better"] and done["worse"] == [] and done["next"] is None
    assert p.post("/rewrites", ref=weak["ref"], n=weak["n"], text=weak["question"]).status_code == 422
    assert p.post("/rewrites", ref=weak["ref"], n=weak["n"], text="You are a liar, correct?").status_code == 422


def test_thirty_questions_end_it_and_the_same_key_is_used_once(web, player):
    p = player()
    run = begin(p)
    a, b = (put(p, run, 0, "Do you like your work?", key="same-key-9") for _ in range(2))
    assert a["turn"] == b["turn"]
    for n in range(29):
        out = put(p, run, n % 2, f"Do you like number {n} of your work?")
    assert out["view"]["status"] == "done"
    assert p.get(f"/solos/{run['id']}/report").json()["earned"]["xp"] == 0, "no question met a key"


def test_seven_days(web, player):
    p = player()
    run = begin(p)
    put(p, run, 0, "You say you withdrew the four lakhs from your savings account on 10 March 2023, correct?")
    db.run("UPDATE solos SET created_at = created_at - 8 * 86400")
    assert p.get(f"/solos/{run['id']}").json()["status"] == "done"
    assert not any(x["label"] == "Finished" for x in p.get(f"/solos/{run['id']}/report").json()["earned"]["lines"])
    assert begin(p)["id"] != run["id"]


def test_one_good_question_does_not_pay_for_a_whole_case(web, player):
    p = player()
    run = begin(p)
    out = put(p, run, 0, "You say you withdrew the four lakhs from your savings account on 10 March 2023, correct?")
    assert out["view"]["questionsUsed"] == 1
    p.post(f"/solos/{run['id']}/end")
    lines = {x["label"]: x["xp"] for x in p.get(f"/solos/{run['id']}/report").json()["earned"]["lines"]}
    assert lines.get("Finished") == 3


def test_two_taps_open_one_run(web, player):
    p = player()
    who = p.get("/me").json()["id"]
    with ThreadPoolExecutor(8) as pool:
        assert len({r["id"] for r in pool.map(lambda _: solo.start(who, "solo-ram-v-sita"), range(8))}) == 1


def test_a_wrong_link_closes_the_case():
    good = library.solo("solo-ram-v-sita")
    assert gate.solo_problems(good) == []
    assert "does not exist" in gate.solo_problems(good.model_copy(update={"same": [("0.typo", "1.entry")]}))[0]
