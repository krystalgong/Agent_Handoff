# Customer-item manual annotation worksheets

`customer_items.jsonl` contains 20 conversation records and all 96 customer messages.
Each message has an empty `items` list for manual itemization. No binary labels
have been assigned. Agent messages are not annotation targets.

`example_items_unlabeled.json` demonstrates four atomic items from one actual
pilot customer message. All four recoverability values are null. This is an
illustration, not a completed annotation or a research result.

Read ../../docs/pipeline_guide.md for definitions, exact text spans, contextual
agent-message references, recovery evidence, and validation commands.
The source batch is SCRIPTED PILOT DATA. Generate live model conversations on
upstream tasks before freezing a research dataset.
