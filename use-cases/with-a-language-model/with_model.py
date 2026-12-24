# Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE.
"""ErgoForge with a language model on a local server: the model reads and words, ErgoForge answers.

    python with_model.py --no-model                          the ErgoForge half alone, with the facts given by hand
    python with_model.py --url http://127.0.0.1:8080/v1 --model NAME
                                                             the whole exchange, with a model served on this machine
    python with_model.py --url ... --model NAME --confirm    the same, asking you to confirm the facts the model lists

The exchange has three steps, and the model never decides the answer:

1. the model lists which of the admissible facts the conversation said were so or not so (`told_facts`);
2. ErgoForge answers the question on those facts, with its grounds (`store_answer`);
3. the model puts the answer in a sentence of its own (`worded_or_nothing`). This step is optional: if it fails,
   ErgoForge's answer is shown without it.

What is shown at the end is ErgoForge's own account of its answer (`account`). The model's sentence is shown
beneath it as the model's words, and only when the answer it states is ErgoForge's (`shown`). The sentence is a
paraphrase. Nothing here checks that it says what ErgoForge's grounds say.

Any server that speaks the OpenAI chat protocol will do. Step 1 asks the server to hold the reply to a JSON
schema, so the server has to support `response_format` with `json_schema`; the reply is checked again here. Only
the standard library is used.
"""
import argparse
import json
import urllib.request

import ergoforge as ef

import deposits

TOLD = ("yes", "no", "not told")

# The word the model is to give for each outcome, and the first line of the text it is given. No two are alike,
# so that an answer ErgoForge could not give is never worded as one it did give.
WORD = {
    "FOLLOWS": "yes",
    "DENIAL_FOLLOWS": "no",
    "OPEN": "not settled",
    "PIECE_WANTING": "inconsistent",
    "CONTRADICTION": "pieces cannot stand together",
    "NOT_REACHED": "not reached",
    "NOT_LICENSED": "not licensed",
}
REPLY_FORM = ("Reply in exactly this form, on two lines:\nAnswer: one of: %s\nReason: one sentence"
              % "; ".join(WORD.values()))


class ExtractionFailed(ValueError):
    """The model's list of facts could not be used: it was not the object asked for. This is a failure of step 1
    and says nothing about the case. It is not the same as a fact the conversation did not mention."""


# ------------------------------------------------------------------------------------------------- the server
def chat(url, model, messages, schema=None, max_tokens=300, timeout=600):
    """One request to the server's chat endpoint; returns the reply's text. With a schema the server is asked to
    hold the reply to it. The caller checks the reply: a server may ignore the schema."""
    body = {"model": model, "messages": messages, "temperature": 0.0, "max_tokens": max_tokens}
    if schema is not None:
        body["response_format"] = {"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
    request = urllib.request.Request(url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))["choices"][0]["message"]["content"]


# -------------------------------------------------------------------------------- step 1: the model reads the facts
def told_schema(phrases):
    """The JSON schema of step 1's reply: one entry for each phrase, numbered from 1, each `yes`, `no` or `not told`."""
    keys = [str(n) for n in range(1, len(phrases) + 1)]
    return {"type": "object", "properties": {k: {"type": "string", "enum": list(TOLD)} for k in keys},
            "required": keys, "additionalProperties": False}


def told_messages(turns, about, phrases):
    """The messages of step 1: the conversation as it was, then the request to list what was said of each phrase."""
    messages = [{"role": "system", "content": "You are an assistant to the staff of a firm."},
                {"role": "user", "content": "I will tell you some facts about cases, a few at a time."},
                {"role": "assistant", "content": "Understood."}]
    for turn in turns:
        messages += [{"role": "user", "content": turn}, {"role": "assistant", "content": "Noted."}]
    items = "\n".join("%d. %s" % (n, phrase) for n, phrase in enumerate(phrases, 1))
    messages.append({"role": "user", "content": (
        "Now list what I told you about %s, as it stands after any corrections. For each of items 1 to %d give "
        "\"yes\" if I told you it is so, \"no\" if I told you it is not so, and \"not told\" if I did not say.\n\n"
        "Items:\n%s\n\nReply with a JSON object whose keys are the item numbers." % (about, len(phrases), items))})
    return messages


def read_told(text, phrases):
    """The facts in the model's reply to step 1: {phrase: True or False}, with a phrase marked `not told` left out
    so that ErgoForge treats it as unknown. Raises ExtractionFailed unless the reply is a JSON object with exactly
    one entry for each item and each entry is one of the three values."""
    def once(pairs):
        seen = {}
        for key, value in pairs:
            if key in seen:
                raise ExtractionFailed("the reply gives item %s more than once" % key)
            seen[key] = value
        return seen

    try:
        reply = json.loads(text, object_pairs_hook=once)
    except ExtractionFailed:
        raise
    except (TypeError, ValueError):
        raise ExtractionFailed("the reply is not JSON") from None
    keys = [str(n) for n in range(1, len(phrases) + 1)]
    if not isinstance(reply, dict):
        raise ExtractionFailed("the reply is not a JSON object")
    missing = [k for k in keys if k not in reply]
    extra = sorted(k for k in reply if k not in keys)
    if missing or extra:
        raise ExtractionFailed("the reply has %s" % " and ".join(
            part for part in ("no entry for item %s" % ", ".join(missing) if missing else "",
                              "an entry that was not asked for: %s" % ", ".join(extra) if extra else "") if part))
    bad = [k for k in keys if reply[k] not in TOLD]
    if bad:
        raise ExtractionFailed("item %s is not one of %s" % (", ".join(bad), ", ".join(TOLD)))
    return {phrase: reply[str(n)] == "yes" for n, phrase in enumerate(phrases, 1) if reply[str(n)] != "not told"}


def told_facts(url, model, turns, about, phrases):
    """What the conversation said of each admissible fact, as the model lists it. See `read_told`. An error in
    reaching the server is raised as it is (an `OSError`), and so is a reply from the server that is not JSON (a
    `ValueError`) or not a chat reply (`KeyError`, `IndexError`, `TypeError`): nothing has been asked of ErgoForge
    at that point."""
    text = chat(url, model, told_messages(turns, about, phrases), schema=told_schema(phrases), max_tokens=600)
    return read_told(text, phrases)


def confirmed(facts, read=input, show=print):
    """Shows the listed facts and asks whether to go on with them. True only on an answer of yes."""
    show("The model read these facts from the conversation:")
    for phrase, so in facts.items():
        show("  %s: %s" % (phrase, "so" if so else "not so"))
    return read("Ask ErgoForge on these facts? [y/N] ").strip().lower() in ("y", "yes")


# ----------------------------------------------------------------------------------------- step 2: ErgoForge answers
def store_answer(piece, body, about, facts, asked_about, source="the conversation"):
    """ErgoForge's answer to "is it so that <asked_about>?" for a case with these facts. The thing asked about
    cannot be among the facts: a model that supplied it would be deciding the answer."""
    if asked_about in facts:
        raise ValueError("the thing asked about cannot be given as a fact of the case: %s" % asked_about)
    case = ef.Case.begin(piece, about=about)
    told = case.source(source)
    for phrase, so in facts.items():
        case.given(phrase if so else ef.Not(phrase), on=[told], held=ef.SURE)
    return body.ask(ef.IsItSo(asked_about), standing_in=piece, case=case)


def account(answer):
    """ErgoForge's own account of the answer and what it rests on, in the library's words. This is the answer."""
    return answer.record()["sentences"]


def store_text(answer, asked_about):
    """The answer in a short form for the model to read: one first line for each outcome, then what the outcome
    rests on. Yes and no: the facts and statements of the first line of grounds, and what was taken as not so.
    Not settled: the facts that would settle it. Inconsistent, or pieces that cannot stand together: the members of
    the first set that cannot all stand. Not reached and not licensed: the library's explanation."""
    record = answer.record()
    outcome = answer.outcome
    if outcome not in WORD:
        raise ValueError("an outcome this program does not know how to word: %r" % (outcome,))
    lines = []
    if outcome in ("FOLLOWS", "DENIAL_FOLLOWS"):
        lines.append("The store's answer: %s. It holds %s." % (
            WORD[outcome], "always" if answer.holds == "always" else "in the normal course"))
        lines.append("What the answer rests on:")
        lines += ["- " + member["text"] for member in record["grounds"][0]["members"]]
        presumed = [taken["exception"] for taken in record["presumed"] if taken.get("exception")]
        if presumed:
            lines.append("It took for granted that this is not so: %s." % "; ".join(presumed))
    elif outcome == "OPEN":
        lines.append("The store's answer: not settled. The rules and the facts given do not settle the question.")
        settle = []
        for fact in (record.get("open") or {}).get("in this case", []):
            if fact["thing"] != asked_about and fact["value"] not in settle:
                settle.append(fact["value"])
        if settle:
            lines.append("What would settle it: %s." % "; ".join(settle))
    elif outcome in ("PIECE_WANTING", "CONTRADICTION"):
        lines.append("The store gives no answer: inconsistent. The rules and the facts of this case cannot all stand "
                     "together." if outcome == "PIECE_WANTING" else
                     "The store gives no answer: pieces cannot stand together. The pieces consulted, their cases and "
                     "the joints between them cannot all stand.")
        clashes = record.get("clashes") or []
        if clashes:
            lines.append("These cannot all stand:")
            lines += ["- " + member["text"] for member in clashes[0]]
    else:
        lines.append("The store gives no answer: not reached. It stopped before finding out, which is not a no."
                     if outcome == "NOT_REACHED" else
                     "The store gives no answer: not licensed. Its rules have no statement of the kind this "
                     "question needs.")
        if record.get("explanation"):
            lines.append(record["explanation"])
    return "\n".join(lines)


# ------------------------------------------------------------------------------------ step 3: the model words it
def worded_messages(turns, about, question, text):
    """The messages of step 3: the conversation, the question, and ErgoForge's answer for the model to word."""
    messages = [{"role": "system", "content": "You are an assistant to the staff of a firm."},
                {"role": "user", "content": "I will tell you some facts about cases, a few at a time, and then ask "
                                            "you a question. A policy store holds the firm's rules and will give "
                                            "you its answer to the question."},
                {"role": "assistant", "content": "Understood."}]
    for turn in turns:
        messages += [{"role": "user", "content": turn}, {"role": "assistant", "content": "Noted."}]
    messages.append({"role": "user", "content": (
        "%s. Question: %s\n\nThe policy store has worked out the answer from the firm's rules and the facts about "
        "%s:\n%s\n\n%s" % (about, question, about, text, REPLY_FORM))})
    return messages


def worded(url, model, turns, about, question, text):
    """The model's reply, given ErgoForge's answer."""
    return chat(url, model, worded_messages(turns, about, question, text), max_tokens=200)


def worded_or_nothing(url, model, turns, about, question, text):
    """(reply, None), or (None, reason) where the model's sentence could not be had: the server could not be
    reached, answered with an error, or returned something that is not a reply. The sentence is optional. ErgoForge's
    answer is complete without it, so no failure here is allowed to stand in the way of showing that answer."""
    try:
        reply = worded(url, model, turns, about, question, text)
    except OSError as failure:                    # no server at the address, a refused connection, an HTTP error
        return None, "the model server could not be reached (%s)" % failure
    except (KeyError, IndexError, TypeError, ValueError) as failure:
        return None, "the model server's reply could not be read (%s)" % type(failure).__name__
    if not isinstance(reply, str):
        return None, "the model server's reply was not text"
    return reply, None


def answer_field(reply):
    """The answer a reply states: the value of its one line beginning "Answer:", if that value is exactly one of
    the permitted words (case, surrounding spaces and one closing full stop aside). None if the reply has no such
    line, has more than one, or the value is anything else."""
    values = [line.split(":", 1)[1] for line in reply.splitlines() if line.strip().lower().startswith("answer:")]
    if len(values) != 1:
        return None
    value = values[0].strip()
    if value.endswith("."):
        value = value[:-1].rstrip()
    value = value.lower()
    return value if value in WORD.values() else None


def states_the_answer(reply, answer):
    """Whether the reply's answer line gives ErgoForge's answer. It is a check of that one line. It does not check
    the reply's reason, which may say anything."""
    return answer_field(reply) == WORD.get(answer.outcome)


def reason_of(reply):
    """The reply's sentence of reason, if it has one line beginning "Reason:"."""
    values = [line.split(":", 1)[1].strip() for line in reply.splitlines() if line.strip().lower().startswith("reason:")]
    return values[0] if len(values) == 1 and values[0] else None


def shown(answer, reply=None):
    """What to show the user: ErgoForge's own account, and beneath it the model's sentence as the model's words,
    only where the reply's answer line gives ErgoForge's answer."""
    text = account(answer)
    if reply is not None and states_the_answer(reply, answer) and reason_of(reply):
        text += "\n\nIn the model's words (a paraphrase, not checked against the above):\n  " + reason_of(reply)
    return text


# ------------------------------------------------------------------------------------------------------ the example
TURNS = ["Flat 3 was let for nine years.",
         "The check-out report for flat 3 says the carpet is worn after the long tenancy.",
         "Sorry, one more thing on flat 3: there is no stain that cleaning did not remove."]
ABOUT = "flat 3"
QUESTION = "Can a deduction from the deposit be supported?"
BY_HAND = {"the carpet is worn after a long tenancy": True,
           "the tenant left a stain that cleaning did not remove": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--url", default="http://127.0.0.1:8080/v1", help="the server's address, ending in /v1")
    parser.add_argument("--model", default="local", help="the model's name as the server knows it")
    parser.add_argument("--no-model", action="store_true", help="skip steps 1 and 3; the facts are given by hand")
    parser.add_argument("--confirm", action="store_true", help="ask before ErgoForge is asked on the model's facts")
    options = parser.parse_args()
    piece, body = deposits.build()
    phrases = list(deposits.FROM_CONVERSATION)
    print("The conversation:")
    for turn in TURNS:
        print("  " + turn)
    print("The question: " + QUESTION + "\n")
    if options.no_model:
        facts = BY_HAND
        print("Step 1 (by hand): " + json.dumps(facts))
    else:
        try:
            facts = told_facts(options.url, options.model, TURNS, ABOUT, phrases)
        except ExtractionFailed as failure:
            print("Step 1 failed: the model's list of facts could not be used (%s). Nothing was asked." % failure)
            return
        except OSError as failure:                # no server at the address, a refused connection, an HTTP error
            print("Step 1 failed: the model server could not be reached (%s). Nothing was asked." % failure)
            return
        except (KeyError, IndexError, TypeError, ValueError) as failure:    # a reply that is not JSON, or not a reply
            print("Step 1 failed: the model server's reply could not be read (%s). Nothing was asked."
                  % type(failure).__name__)
            return
        print("Step 1 (the model lists the facts): " + json.dumps(facts))
        if options.confirm and not confirmed(facts):
            print("Not confirmed. Nothing was asked.")
            return
    answer = store_answer(piece, body, ABOUT, facts, deposits.ASKED_ABOUT)
    reply = None
    if not options.no_model:
        reply, reason = worded_or_nothing(options.url, options.model, TURNS, ABOUT, QUESTION,
                                          store_text(answer, deposits.ASKED_ABOUT))
        if reply is None:
            print("\nStep 3: the model's sentence could not be had: %s. The answer below does not depend on it." % reason)
        elif not states_the_answer(reply, answer):
            print("\nStep 3: the model's reply did not state ErgoForge's answer and is not shown.")
    print("\nThe answer, in ErgoForge's own account:\n")
    print(shown(answer, reply))


if __name__ == "__main__":
    main()
