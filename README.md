# drashta

## 1. Why are we doing this?

So when an agent runs in a sensitive context, you can **prove what it did**—for compliance, legal questions, and customer trust—not a black box.

## 2. How are we doing this?

**`Drashta.observe`** plus **`intercept(tool, run)`**: each tool call becomes a hashed step on a **`Run`**. **`seal()`** builds a tamper-evident **receipt** and schedules **`Emitter.flush`** in the background so the agent does not wait on the network.

## 3. What is this?

**`drashta/`** — the Python SDK. **`tests/`** — pytest suite. **`docs/MVP.MD`** — scope and roadmap.
