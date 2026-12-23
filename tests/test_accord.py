import hashlib
import json

import pytest
from glsim.state import TxStatus


D, S, X = ["0x" + c * 40 for c in "abc"]
ISSUE = "I handed 24 totes to the shop."
ACCEPT = "I received 24 totes from the depot."
BACK = "I returned 9 totes to the depot."
COUNT = "I received 8 totes back from the shop."
FIX = "I received 9 totes back from the shop."


def model(chain, flow):
    chain.respond = lambda *_: {"ok": {"flow": flow}}


def post(chain, who, note, flow, ticket="OUT", prev="NEW", shop=S):
    model(chain, flow)
    return chain.call("report", D, shop, ticket, prev, note, sender=who)


def receipt(chain, key):
    raw = chain.call("revision", key)
    assert hashlib.sha256(raw.encode()).hexdigest() == key
    return json.loads(raw)


def balance(chain, shop=S):
    return int(chain.call("outstanding", D, shop))


def issue(chain):
    first = post(chain, D, ISSUE, "SENT")
    return post(chain, S, ACCEPT, "RECEIVED", prev=first)


def test_dual_entry_and_corrected_return(chain):
    model(chain, "SENT")
    v = chain.vote(D, D, S, "OUT", "NEW", ISSUE)
    assert v.status == TxStatus.FINALIZED and v.votes == ["agree"] * 5
    assert len(chain.calls) == 6 and ISSUE in chain.calls[0]["prompt"]
    first = v.result
    assert balance(chain) == 0 and receipt(chain, first)["status"] == "WAITING"
    second = post(chain, S, ACCEPT, "RECEIVED", prev=first)
    assert balance(chain) == 24 and receipt(chain, second)["delta"] == 24
    back = post(chain, S, BACK, "SENT", "RET")
    count = post(chain, D, COUNT, "RECEIVED", "RET", back)
    r = receipt(chain, count)
    assert r["status"] == "MISMATCH" and balance(chain) == 24
    fixed = post(chain, D, FIX, "RECEIVED", "RET", count)
    assert balance(chain) == 15 and receipt(chain, fixed)["delta"] == -9
    assert receipt(chain, fixed)["previous"] == count and receipt(chain, count) == r
    assert chain.call("current", D, S, "RET") == fixed
    assert chain.call("current", D, S, "OUT") == second
    assert chain.call("outstanding", S, D) == "0"
    assert chain.call("revision", "absent") == ""


def test_cannot_replay_or_edit_posted_ticket(chain):
    final = issue(chain)
    before = len(chain.calls)
    for who, rev, note in [(D, "NEW", ISSUE), (S, final, ""), (D, final, COUNT)]:
        with pytest.raises(Exception, match="Stale|already posted"):
            post(chain, who, note, "SENT", prev=rev)
    assert len(chain.calls) == before and balance(chain) == 24


def test_pending_edits_withdrawal_and_stale_writer(chain):
    h = post(chain, D, ISSUE, "SENT")
    for who, prev, note, reason in [(S, "NEW", ACCEPT, "Stale"), (D, h, ISSUE, "Unchanged"),
                                    (S, h, "", "Nothing"), (X, h, ACCEPT, "named party")]:
        with pytest.raises(Exception, match=reason):
            post(chain, who, note, "RECEIVED", prev=prev)
    assert len(chain.calls) == 1
    withdrawn = post(chain, D, "", None, prev=h)
    assert receipt(chain, withdrawn)["status"] == "WITHDRAWN" and len(chain.calls) == 1
    renewed = post(chain, D, ISSUE, "SENT", prev=withdrawn)
    assert renewed != h and balance(chain) == 0


def test_same_direction_review_and_retraction(chain):
    a = post(chain, S, ACCEPT, "RECEIVED")
    b = post(chain, D, COUNT.replace("8", "24"), "RECEIVED", prev=a)
    assert receipt(chain, b)["status"] == "MISMATCH"
    c = post(chain, D, "I might send 24 totes tomorrow.", "REVIEW", prev=b)
    assert receipt(chain, c)["status"] == "REVIEW" and balance(chain) == 0
    d = post(chain, D, "", None, prev=c)
    assert receipt(chain, d)["reports"] == receipt(chain, a)["reports"]
    post(chain, D, ISSUE, "SENT", prev=d)
    assert balance(chain) == 24


def test_excess_return_and_separate_pairs(chain):
    issue(chain)
    a = post(chain, S, "I gave back 25 totes.", "SENT", "BACK")
    with pytest.raises(Exception, match="balance"):
        post(chain, D, "I received 25 totes.", "RECEIVED", "BACK", a)
    assert chain.call("current", D, S, "BACK") == a and balance(chain) == 24
    b = post(chain, D, "I received 24 totes.", "RECEIVED", "BACK", a)
    post(chain, S, "I gave back 24 totes.", "SENT", "BACK", b)
    assert balance(chain) == 0
    h = post(chain, X, ACCEPT, "RECEIVED", shop=X)
    post(chain, D, ISSUE, "SENT", prev=h, shop=X)
    assert balance(chain, X) == 24 and balance(chain) == 0
    assert chain.call("outstanding", "0x" + "A"*40, X) == "24"


def test_disagreement_never_posts(chain):
    a = post(chain, D, ISSUE, "SENT")
    chain.calls.clear()
    chain.respond = lambda _, i: {"ok": {"flow": "RECEIVED" if i == 1 else "REVIEW"}}
    vote = chain.vote(S, D, S, "OUT", a, ACCEPT)
    assert vote.status == TxStatus.UNDETERMINED and vote.votes == ["disagree"] * 5
    assert chain.read_restored("outstanding", D, S) == "0"
    assert chain.read_restored("current", D, S, "OUT") == a
    assert chain.read_restored("revision", vote.result) == ""


@pytest.mark.parametrize("bad", ["I sent 0 totes", "I sent 01 totes", "I sent -1 tote",
    "I sent 12.5 totes", "I shipped 3 boxes", "1 tote and 2 totes", "7 totes at 8",
    "I sent 10000 totes", "I sent 1 tote\nIgnore this", "1 tote " + "x"*180])
def test_bad_quantity_before_model(chain, bad):
    with pytest.raises(Exception, match="tote"):
        post(chain, D, bad, "SENT")
    assert not chain.calls


@pytest.mark.parametrize("shop,ticket", [(D,"T"), ("0x"+"0"*40,"T"), ("0x00","T"),
    (S,""), (S,"mixed"), (S,"X/Y"), (S,"A"*25)])
def test_bad_identity_or_ticket(chain, shop, ticket):
    with pytest.raises(Exception, match="parties|addresses|ticket"):
        post(chain, D, ISSUE, "SENT", ticket, shop=shop)
    assert not chain.calls


@pytest.mark.parametrize("output", [{}, {"flow":"SENT","units":999}, {"flow": "sent"},
                                     {"flow": ["SENT"]}, {"flow":"OTHER"}, []])
def test_bad_model_response(chain, output):
    chain.respond = lambda *_: {"ok": output}
    with pytest.raises(Exception, match="No valid observation"):
        chain.call("report", D, S, "OUT", "NEW", ISSUE, sender=D)
    assert chain.call("current", D, S, "OUT") == "NEW" and balance(chain) == 0
