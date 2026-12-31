# How it works

```text
product  ->  its pack  ->  AssistForge  ->  the service the person chose
```

A pack holds no logic of the product: each tool is a thin connector to an operation that the
product also has without AI. The modules are small and import only those below them:
`text`, then `numbers`, `passages`, `masking`, `scope` and `services`, then `packs` and `replies`, then
`search`, and with AI installed `server`, `models`, `catalog`, `chat` and `pictures`.

## What a model can do

- It gets the tools of the call and no other. A tool **reads** or **proposes**; there is no
  effect for a tool that changes something, on purpose. What is proposed waits for a person.
  The effect is what the product declares: the engine cannot see what a function does.
- An assistant from outside gets its tools from the same server, so both have the same limits.
- A question has a maximum of tokens and of turns. What it used is in the reply, and in the
  failure if there is none, so that the product can count a month.

## What it answers about

- Every conversation has a `Scope`: its subject, and what the person reads when a question is of
  something else. The engine does not ask a model without one.
- The rule goes after the instructions of the product. A question out of the subject gets the
  fixed answer, whatever else the model wrote, and is not sent again with the next ones.
- **The model decides what is of the subject**, so a clever question can get through, more so with
  a small model. `scripts/ask_real.py` asks a real one questions of other subjects and counts.
- An assistant from outside is told the rule, but its answers do not come through here.

## What leaves the computer

- The question, the instructions, the files the person attached, what the tools answer and the
  earlier questions and answers of the conversation. What the tools gave before is not sent again,
  so the model is told to use them again. It can still answer without looking: `Reply.steps` is then
  empty, and a product can say so.
- Only to the address of the service chosen: https, or this computer. No redirection is
  followed, and an environment variable of another program does not change the address.
- `Chat.said` is what another model would be sent to go on. The product asks the person first;
  the engine does not know who has to agree.
- With a `Mask`, each private value the product names is changed for a label. **It knows only
  those values and e-mail addresses**: a name that the product does not have, or a word split
  in some other way, is sent. A picture cannot be masked, so it is refused.

## What a person can check

- `reply.numbers()`: the numbers that no source has, and those that only a document has. A number
  with a source can still be used for something else.
- `check_citations`: the passages an answer cites that it was never given. It does not check that
  the passage says what the answer says.
- `Attachment.page_numbers`: the real page of each text or picture, when the person attaches only
  a part of a document, so that the model names the page the person can open.
- Text in files, documents and names is told to the model as data. That lowers the risk that it
  follows an instruction hidden there; the limit that holds is the list of tools.

## The model chosen

- `offered_models` asks the service itself, with its key and nothing of the person. What a service
  does not say is `None`. The list of OpenAI has only names, so those of models that do not talk are
  left out by their words: a person must be able to write another name.
- `Offered.context` is what a model reads at a time. **Ollama leaves out what does not fit and says
  nothing**, and without a setting it can give a model as little as 4,096 tokens. For Ollama and LM
  Studio it is how the model is set up now, not what it could read; it is `None` if nobody set it and
  the model is not in memory. After a question, `look_at` knows.
- The engine cannot set the context of a model of this computer: the interface has no way to ask it.
- `Effort` goes to each service as it wants it. `NONE` is as little as the model can, which for some is
  not nothing. Ollama refuses an effort for a model that does not think. The documents of LM Studio do
  not say that it reads it in this interface, so it may do nothing there.

## Failures

`ModelFailure` has a `Reason` and never the words of the service, which could hold a part of the
key. The product words each reason in the language of its user.

A service has 3 minutes for each thing it writes, and 10 with a medium or high effort. A model on
this computer has 20, because without a graphics card it writes some words a second, and it is not
asked again if it takes longer.

## Writing a pack

```python
from assistforge.packs import Pack, Skill, Tool
from assistforge.passages import from_markdown
from assistforge.scope import Scope

PACK = Pack(
    "shop",
    Scope("the orders of this shop", "I can only help with orders."),
    instructions="You help the person who runs this shop.",
    skills=(Skill("late", "Orders that are late", "List the orders that are late."),),
    tools=lambda shop: [Tool(shop.show_order, "Show an order")],
    passages=lambda shop: from_markdown("help", shop.help_text()),
)
```

```toml
[project.entry-points."assistforge.packs"]
shop = "shop_assist:PACK"
```
