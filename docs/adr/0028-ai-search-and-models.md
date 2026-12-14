# 0028 — AI: model ports, local Ollama by default, vector search, streamed explanations

**Context.** People describe a goal in their own words, often in Ukrainian or Polish, while
profiles and help articles are in English. We want mentors who fit, with a reason, and later
an assistant that answers from the help articles. The project must run for a committee with
no paid key, and prompts contain what people wrote.

**Decision.**
1. **Two ports**, `LLMClient` (`stream`, `generate` with a Pydantic schema) and
   `EmbeddingClient`. Adapters: Ollama (local) and Claude (official SDK), chosen by
   `LLM_PROVIDER`. Off by default; `make ai-up` starts Ollama and turns it on. Embeddings are
   always local: Anthropic has no embeddings API, and all vectors must come from one model.
2. **`qwen3.5:4b` for text, `embeddinggemma` (768) for vectors.** Both small models
   answered the same three prompts in plain text: `gemma3:4b` obeyed an instruction hidden in a
   mentor's bio, `qwen3.5:4b` ignored it and said honestly what a mentor lacks. A spot check,
   not a benchmark.
3. **Nearest vectors only, no full text.** The plan was a hybrid. `make ai-eval`, 40 questions
   over 36 chunks and 15 goals over 30 mentors:

   | | recall@1 | recall@3 | MRR | goals p@4 | one word p@4 |
   |---|---|---|---|---|---|
   | vectors | **0.88** | **1.00** | **0.93** | **0.82** | 1.00 |
   | full text, any word | 0.17 | 0.23 | 0.21 | 0.29 | 1.00 |
   | hybrid (RRF), any word | 0.62 | 0.80 | 0.74 | 0.63 | 1.00 |
   | hybrid (RRF), all words | 0.88 | 0.97 | 0.92 | 0.82 | 1.00 |

   Common words give full text wrong candidates and rank fusion trusts them as much as the
   vectors. Requiring all words only makes the full-text half almost always empty.
4. **The index follows the data.** Saving a profile stages `mentor_saved` in the outbox; a
   task on the `ai` queue embeds the profile. An hourly task catches what that misses, such as
   a renamed skill. `fingerprint = sha256(model + text)`: unchanged text is not embedded again,
   another model re-embeds everything. Names are not part of the text.
5. **Search decides, the model only explains.** Who is shown and in which order never depends
   on the model, so a hostile bio can't move itself up, and the list survives a model outage.
   One call per mentor: with four profiles in one prompt the model gave one mentor another's
   Kubernetes.
6. **Server-sent events over POST.** Cards arrive at once, reasons one by one. Search runs in
   a dependency, before the first byte, so errors keep their status codes and the DB session
   is closed before the model starts. `commit()` before each model call returns the
   connection to the pool. The browser reads the stream with axios' `fetch` adapter, so the
   login refresh works; `EventSource` can't send a body or a token header.
7. **Limits.** `AI_DAILY_LIMIT` requests per user per day. Logs hold the feature, model, tokens
   and seconds, never the text.

**Against prompt injection.** Text from users goes inside tags it can't close (angle brackets
are replaced), and the system prompt calls it data. That lowers the risk, it does not remove
it. What limits the damage is the design: the model has no tools, sees one public profile and
the goal, and its answer is shown as plain text.

**Alternatives.**
- *OpenAI adapter* (in the first plan): a third adapter would show nothing the two don't.
- *LangChain / LlamaIndex*: ready-made RAG, but retrieval here is one SQL query, and every step
  has to be explained at the defence.
- *A reranker model*: could help the order of mentors; one more model in 8 GB of memory.
- *JSON answers for the reasons*: the small model answered in English or wrote about its task
  inside the JSON. Plain text was better; schemas are kept for real structures.

**Consequences.** The evaluation set is small and written by us, and its questions avoid the
wording of the articles, which is hard on full text; the one-word searches are there to
balance that. Differences of a few hundredths mean nothing at this size. Goals in other
languages find mentors less precisely than English ones. Local answers take seconds on a
CPU; explanations can still be wrong, and the page says so. An HNSW index exists, but with
this little data PostgreSQL may prefer to read the whole table.
