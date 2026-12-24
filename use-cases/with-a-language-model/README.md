<!-- Copyright (c) 2026 Edward Chalk <edward.chalk@sapientronic.ai>. MIT licence with attribution; see LICENSE. -->
# ErgoForge with a language model

A language model reads a conversation well and applies a set of rules unreliably. ErgoForge applies rules exactly and reads no conversation. This use case joins the two so that each does what it is good at:

1. **The model lists the facts.** It is given the facts that a conversation could supply and says which of them the conversation stated to be so or not so.
2. **ErgoForge answers.** It works the answer out from your rules and those facts, and gives the statements and facts the answer rests on.
3. **The model puts the answer in a sentence of its own.**

The model never decides the answer. What the user is shown is ErgoForge's own account of the answer and its grounds. The model's sentence is shown beneath it as a paraphrase, and nothing checks that the paraphrase says what the grounds say. A small model on an ordinary machine is enough for steps 1 and 3, and nothing leaves the machine.

## Requirements

- Python 3.10 or later, with ErgoForge installed.
- A server on your machine that serves a language model over the OpenAI chat protocol and can hold a reply to a JSON schema. We used the server of [llama.cpp](https://github.com/ggml-org/llama.cpp), `llama-server`.
- A model file in GGUF form. [Experimental results](#experimental-results) says which sizes served in our test.

The code of this use case uses only Python's standard library and ErgoForge.

## Setting up

### ErgoForge

```
pip install ergoforge
```

The programs of the use case are in this repository. From a copy of it, check the ErgoForge half, which needs no model:

```
cd use-cases/with-a-language-model
python with_model.py --no-model
```

It prints the conversation, the facts given by hand, and ErgoForge's own account of the answer and its grounds.

### The model server

1. Install llama.cpp. Its releases page has built programs for Windows, macOS and Linux, and its README says how to build it for a graphics card.
2. Download a model in GGUF form. A model of 4 to 5 billion parameters at 8-bit quantisation is a file of about 5 GB.
3. Start the server:

   ```
   llama-server -m path/to/model.gguf --jinja --host 127.0.0.1 --port 8080
   ```

   Add `-ngl 999` to place the model on a graphics card. `--host 127.0.0.1` keeps the server reachable from this machine only.
4. Check that it is ready:

   ```
   curl http://127.0.0.1:8080/health
   ```

### The whole exchange

```
python with_model.py --url http://127.0.0.1:8080/v1 --model local
```

`--model` is the name the server knows the model by. `llama-server` serves one model and accepts any name. Add `--confirm` to be shown the facts the model listed and asked whether to go on with them.

### Another server

Any server that speaks the same protocol can take the place of `llama-server`, provided it accepts `response_format` with a `json_schema`. With Ollama, for example, the address is `http://127.0.0.1:11434/v1` and `--model` is the name of a model you have pulled. The test reported under [Experimental results](#experimental-results) was run on `llama-server`. The example in this folder has not yet been run with a model on any server.

## The exchange

The example's rules are three statements about deposits, in `deposits.py`. The conversation is three turns about one flat.

**Question:** Can a deduction from the deposit be supported?

**Answer:** No, in the normal course. The steps below show how the answer is reached.

### Step 1: the model lists the facts

The model is sent the conversation as it happened, and then this request. The numbered items are the facts a conversation could supply, `deposits.FROM_CONVERSATION`. The thing asked about is never among them, and neither is anything else the rules conclude: a model that could report a conclusion as a fact would be deciding the answer.

```text
Now list what I told you about flat 3, as it stands after any corrections. For each of items 1 to 3 give "yes"
if I told you it is so, "no" if I told you it is not so, and "not told" if I did not say.

Items:
1. the carpet is worn after a long tenancy
2. the carpet was near the end of its life
3. the tenant left a stain that cleaning did not remove

Reply with a JSON object whose keys are the item numbers.
```

The request carries a JSON schema that allows only `yes`, `no` and `not told` for each item. A model that follows the conversation replies:

```json
{"1": "yes", "2": "not told", "3": "no"}
```

The reply is checked again in the program, since a server may ignore the schema. It must have exactly one entry for each item, each one of the three values. A reply that gives an item twice is refused, since a JSON reader would otherwise keep the second and say nothing. Anything else raises `ExtractionFailed` and ErgoForge is not asked. A failed extraction is a different thing from a fact the conversation did not mention: an item marked `not told` is left out of the case, and ErgoForge then treats it as unknown and does not assume it either way.

With `--confirm` the program shows the listed facts and asks before going on. A fact that the model lists wrongly leads to a sound answer to the wrong case, and nothing else marks it as wrong.

### Step 2: ErgoForge answers

`store_answer` makes a case from the listed facts and asks the question. `account` gives ErgoForge's own account of the answer, which is what the user is shown:

```text
ASKED, standing in "deposits" (a property manager):   Is it so that a deduction can be supported?
This case:   flat 3: the carpet is worn after a long tenancy; it is not so that the tenant left a stain that cleaning did not remove.

As this piece holds:   NO, in the normal course.

Why:
  The carpet is worn after a long tenancy.   (this case; the conversation; sure)
  Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.   (statement 1; the firm's inventory guide; sure)
  If the wear is fair wear and tear, then it is not so that a deduction can be supported.   (statement 2; the firm's inventory guide; sure)
```

The account goes on to say what would overturn the answer, what was taken as not so, how firmly it holds and what was examined.

`store_text` gives the same answer in a short form for the model to read:

```text
The store's answer: no. It holds in the normal course.
What the answer rests on:
- The carpet is worn after a long tenancy.
- Normally, if the carpet is worn after a long tenancy, then the wear is fair wear and tear, unless the carpet was near the end of its life.
- If the wear is fair wear and tear, then it is not so that a deduction can be supported.
It took for granted that this is not so: the carpet was near the end of its life.
```

The short form keeps apart the seven outcomes this example handles. The library has an eighth, `ACCOUNTS`, which belongs to the question of what could account for an observation, and this example does not ask it. An outcome the program does not know raises an error.

| Outcome | What the short form says | The word the model is to give |
|---|---|---|
| `FOLLOWS` | The answer is yes, and what it rests on | `yes` |
| `DENIAL_FOLLOWS` | The answer is no, and what it rests on | `no` |
| `OPEN` | The rules and the facts do not settle the question, and which facts would | `not settled` |
| `PIECE_WANTING` | No answer: the rules and the facts of the case cannot all stand together, and which of them clash | `inconsistent` |
| `CONTRADICTION` | No answer: the pieces consulted and the joints between them cannot all stand, and which clash | `pieces cannot stand together` |
| `NOT_REACHED` | No answer: the search stopped before finding out, which is not a no, and why | `not reached` |
| `NOT_LICENSED` | No answer: the rules have no statement of the kind the question needs | `not licensed` |

**Question:** The conversation says that the wear is fair wear and tear and also that the tenant left a stain that cleaning did not remove. Can a deduction be supported?

**Answer:** ErgoForge gives no answer, because one rule then says a deduction cannot be supported and another says it can. The short form says "inconsistent" and lists the two facts and the two rules. It does not say "not settled", which would mean that a further fact could decide it.

(In the example as it stands, "the wear is fair wear and tear" is something the rules conclude and is not offered to the model. The case arises where it is given directly.)

### Step 3: the model puts the answer in a sentence

The model is sent the conversation, the question and the short form of step 2, and is asked to reply on two lines:

```text
Answer: no
Reason: The carpet's wear after a long tenancy is fair wear and tear, so a deduction cannot be supported.
```

`states_the_answer(reply, answer)` reads the reply for exactly one line beginning "Answer:", whose value must be exactly one of the seven words, and compares it with ErgoForge's. "Answer: not no", two answer lines, or an answer with anything after the word all count as no answer.

The step is optional. `worded_or_nothing` gives the reply, or nothing and a reason where the server cannot be reached or its reply cannot be read, and ErgoForge's account is shown either way.

That check is of the one line. It does not check the reason, and a model can state the right answer and then give a reason that contradicts it. So the reason is never presented as ErgoForge's reasoning. `shown(answer, reply)` gives ErgoForge's own account first. The model's sentence follows, under the words "In the model's words (a paraphrase, not checked against the above)", and only where its answer line is ErgoForge's. Where it is not, the account is shown alone.

## Your own rules

Replace `deposits.build` with your own pieces. The [quickstart](../../docs/quickstart.md) shows how a piece is written, read back and confirmed, and the [guide](../../docs/guide.md) describes every call.

- **Phrases.** The model sees only the phrases you offer it, so each should be a plain sentence that a reader would understand with no other context. In our test each request listed 31 items.
- **What may come from a conversation.** List the facts a person could have seen or been told, as `deposits.FROM_CONVERSATION` does, and leave out what your rules conclude. `[thing.phrase for thing in piece.things]` gives every phrase of a piece to choose from.
- **The thing asked about.** The example asks about one thing, `deposits.ASKED_ABOUT`. Where users may ask about several, let your application choose the thing, for example from a menu. A model could instead choose it from the list of phrases under a schema. We have not measured that.
- **Amounts and dates.** For a thing that is an amount, add a string entry to the schema, ask for the figure or `not told`, and give it to the case with `Case.amount`. The guide describes amounts, dates and limits.
- **Several pieces.** Where the rules belong to several people or departments, keep one piece for each, join them with `Joint.correspond` and ask with `across=True`.
- **Thinking.** Turn the model's thinking mode off for both steps. In our test it gave the small models nothing on these tasks and used up their output.
- **Confirming the facts.** `confirmed(facts)` shows the listed facts and asks the user whether to go on. Use it, or your own form of it, wherever a wrong fact would matter.
- **The answer shown.** Show `account(answer)`, or your own rendering of `answer.record()`, as the answer. Treat the model's sentence as a convenience for the reader.

## Experimental results

We tested the two steps that belong to the model on 1,200 questions about the policies of three invented firms. Each firm had three departments, with rules that have exceptions, amounts and dates. The facts of each case were told over several turns of conversation. The models were Qwen models served by `llama-server`, the four small ones at 8-bit quantisation, with thinking off. The table gives the percentage right on the 720 questions that need several rules applied in turn. In each cell the first figure is for a plain conversation and the second for one with corrections and remarks beside the point.

| Model size (billion parameters) | The model alone, given the policy documents | Step 3: ErgoForge's answer given to the model | Steps 1 and 2: the model lists the facts and ErgoForge answers |
|:--:|:--:|:--:|:--:|
| 0.87 | 6, 12 | 12, 20 | 44, 30 |
| 2.3 | 52, 56 | 85, 87 | 71, 59 |
| 4.7 | 52, 46 | 100, 100 | 94, 90 |
| 9.7 | 73, 67 | 100, 100 | 96, 92 |
| 35 (3 active) | 74, 70 | 99.9, 100 | 96, 96 |

- **From 4.7 billion parameters the model returned ErgoForge's answer.** It did so on all 720 questions at 4.7 and 9.7 billion and on all but one at 35. On the 240 questions the policies leave open, every model from 2.3 billion up said "not determined" each time. Alone, the models of 2.3 and 9.7 billion gave a yes or a no on about nine in ten of those questions, and the largest on 67 of them.
- **Listing the facts is the weaker step.** At 4.7 billion parameters it was right on 94% of plain conversations and 90% of the others.
- **Below 4.7 billion parameters the models did not keep to the reply form** often enough to be used for step 3.
- **The model reads and writes little.** In step 3 it read about 470 tokens and wrote about 35 for a question. Alone, it read about 2,430, because the documents were sent each time.
- **For comparison,** the largest model alone with its thinking mode on was right on 99% of plain conversations and 98% of the others, and wrote about 270 tokens for a question.

These are measurements from one test and not a promise of what another model or another set of rules will do. Its limits:

- **One family of models, invented firms, questions made by a program, and one run.**
- **Steps 1 and 3 were measured separately.** In the test of step 3 the facts were given to ErgoForge directly. The whole exchange was not measured end to end.
- **Only the answer was scored.** A reply counted as right when its answer line gave the right answer. The sentence of reason was not assessed, so the figures say nothing about whether a model's explanation is faithful.
- **The reply form of the test had three values** (yes, no, not determined). The example here has seven, one for each outcome, and has not been run with a model.
- **The thing asked about was fixed** for each kind of question and was not left to the model.

## Files

| File | Contents |
|---|---|
| `deposits.py` | The example's piece of knowledge |
| `with_model.py` | The three steps, the requests sent to the server, the check of the model's list of facts, the short form of each outcome, the check of the reply's answer line, what is shown, and what happens when the server fails |

The test `ergoforge/tests/test_use_cases.py` runs the three steps against a small scripted server that stands in for the model, and covers the refusals: a malformed list of facts, a reply that does not state the answer, and a conclusion offered as a fact.
