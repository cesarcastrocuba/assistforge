# AssistForge

The common AI engine of the forges. A product brings its own tools, texts and rules in a **pack**;
AssistForge brings what is the same for all of them:

| Part | What it does | Needs AI installed |
| --- | --- | --- |
| `chat` | A conversation with a model of Anthropic, Google, OpenAI, LM Studio, Ollama or any service with the interface of OpenAI, with a limit for each question | Yes |
| `catalog` | The models that a service offers now, and what it says of each one | Yes |
| `server` | The same closed list of tools for an assistant from outside, by MCP | Yes |
| `pictures` | The table of a picture, read by a model that has no tools | Yes |
| `scope` | Answers only about the subject of the product, and a fixed answer for the rest | No |
| `search` | Search in help, books or documents with whole questions, and each result with its place | No |
| `masking` | Private data changed for labels before it is sent, and back when it is shown | No |
| `numbers` | The numbers of an answer that no source has, or only a document | No |
| `packs` | What a product adds, found by the entry point `assistforge.packs` | No |

What does not need AI needs nothing but Python, so a product can use it with AI off.

## Install

```bash
pip install "assistforge[anthropic] @ git+https://github.com/cesarcastrocuba/assistforge@v0.2.0"
```

The extras are `anthropic`, `google`, `openai` (also LM Studio, Ollama and other services) and
`all`. Without one, only the parts that need no AI are used.

## Search, without AI

```python
from assistforge.passages import from_markdown
from assistforge.search import Index

index = Index(from_markdown("import", "# Import a workbook\n\nChoose the Excel file."))
for hit in index.search("How do I import my Excel?"):
    print(hit.passage.id, hit.passage.place)  # import#1 import: Import a workbook
```

## Ask a model, with the tools of a product

```python
from assistforge.chat import Limits, start
from assistforge.masking import Mask, Private
from assistforge.packs import Tool
from assistforge.scope import Scope
from assistforge.services import Choice, ServiceName


def show_order(number: str) -> str:
    """Show an order of the shop."""
    return "Order 77 of Ana Ruiz: 1,250 bolts"


chat = start(
    Choice(ServiceName.OLLAMA, "the-name-of-a-model"),
    mask=Mask([Private("CLIENT", "Ana Ruiz")]),
)
reply = chat.ask(
    "What did Ana Ruiz order?",
    scope=Scope("the orders of this shop", "I can only help with orders."),
    tools=[Tool(show_order, "Show an order")],
    limits=Limits(tokens=50_000),
)
print(reply.text)  # with the name; the model saw [CLIENT_1]
print(reply.numbers().unknown)  # numbers that no tool, file or question gave
```

## Choose a model

```python
from assistforge.catalog import offered_models
from assistforge.services import Choice, Effort, ServiceName

for model in offered_models(ServiceName.OLLAMA):  # those installed on this computer
    print(model.name, model.context, model.tools, model.thinks)
choice = Choice(ServiceName.OLLAMA, "the-name-of-a-model", effort=Effort.LOW)
```

More in [How it works](docs/architecture.md). The rules it keeps, and why, are in
[Decisions](docs/decisions.md); what is done, in [Status](STATUS.md).

## Licence

MIT. The libraries it uses keep their own ([Notices](NOTICE.md)).
