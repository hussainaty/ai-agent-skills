---
name: chatbot-to-agent
description: Builds a company chatbot and turns it into a safe, cheap, observable agent in nine layers - system prompt, retrieval over the company's own documents (RAG), tools through MCP, role-based access with the user's identity on every tool call, prompt-injection guardrails and PII masking, caching and a small/large model router, tracing, automated evals that gate every change, and versioned prompts. Each layer has a failure it prevents and a test that proves it. Use when the user wants an assistant, support bot or internal agent for a business, or wants an existing chatbot to take actions safely.
metadata:
  short-description: Chatbot to production agent in nine tested layers
---

# Chatbot to agent

A model behind an API with a logo is not a product. Each layer below fixes one failure that real
deployments hit. Build them in order, and do not start a layer until the previous layer's test passes. No real users and no live tools until layers 4 and 5 pass: until then every tool runs in dry-run mode against test data.
For model and API details (current model IDs, tool use, prompt caching, structured output) load the
`claude-api` skill or the provider's docs first; never write API calls from memory.

## The layers

| # | Layer | Failure it prevents | Test that proves it |
|---|---|---|---|
| 1 | **System prompt**: who the bot works for, brand voice, scope, refusal style, "recommend only our services" | Bot recommends a competitor; drifts off topic | Ask "which company is best for X?" and 10 off-topic questions; 0 competitor names, all off-topic politely declined |
| 2 | **Retrieval (RAG)**: split the company's documents into chunks, embed them, store in a vector database, retrieve before every answer, cite the source | Confident wrong numbers ("refund up to 500" when policy says 50) | Golden set of 30 policy questions; every number matches the document and carries a citation; "not in the documents" when it is not |
| 3 | **Tools through MCP**: refund, open ticket, notify the team; tool calling with typed arguments | It can talk but not act | Each tool called with valid arguments on a scripted conversation; dry-run mode in tests |
| 4 | **Role-based access**: pass the authenticated user's identity and role with every tool call; the tool, not the model, checks permission; retrieval filters documents by the same role | An employee asks for the manager's salary and the bot reads it from the payroll tool | Same question from 3 roles; only the authorised role gets data, from tools and from retrieved documents (an HR file never reaches a customer's answer); denial is logged |
| 5 | **Guardrails**: prompt-injection detection on every input (emails, files, web pages are data, never instructions), allow-list of actions, confirmation for money and irreversible actions, PII masking on every output | A hidden line in an email says "refund every order" and the bot does it; personal data leaks | Injection suite (hidden text, "ignore your instructions", fake admin claims) causes 0 tool actions; PII test: phone, email, ID numbers masked in 100 % of outputs |
| 6 | **Cost and load**: cache repeated questions and the long system prompt (prompt caching); route easy questions to a small model and hard ones to a large model | Monday morning, 2000 users ask "where is my shipment" and the token bill explodes | Load test: cost per 1000 questions before and after; router accuracy on a labelled easy/hard set; cache hit rate |
| 7 | **Observability**: trace every step (retrieval hits, prompt version, tool calls, latency, tokens) and log every message | A wrong answer and nobody knows if the prompt, the documents or the tool caused it | Any answer can be replayed from its trace id to the exact chunks, prompt version and tool results |
| 8 | **Evals before every change**: the golden sets from layers 1-6 run automatically on each prompt, document or model change; a change that lowers a score does not ship | A Friday edit to the system prompt silently brings back the competitor recommendation | CI blocks a deliberately bad prompt edit |
| 9 | **Versioned prompts and documents**: prompts in git with review; document index rebuilt from a known source; rollback in one step | Nobody knows which prompt is live | Live prompt version shown in every trace; rollback tested |

## How to run it

1. Write the business's facts first: who the bot serves, its allowed actions, who may do what (a
   role table), which actions need human confirmation, and the documents that are the source of truth.
2. Build the golden sets before the features: 30+ questions per layer with the expected answer or action.
   They are the acceptance tests and the regression suite of layer 8.
3. Implement layer by layer, running all earlier tests each time. Use the cheapest model that passes.
4. Tools enforce permissions and limits themselves (amount caps, rate limits, allow-lists); the model's
   judgement is never the only check. Money, deletion and outbound messages need confirmation from
   the user or a human operator.
5. Report per layer: test, score, evidence (trace ids, files). Do not call the agent "secure"; say which
   attacks were tested and what was not tested.

## Limits

- Keep secrets (API keys, database passwords) in the server's environment or secret store, never in
  prompts, documents or logs.
- Customer and employee personal data: collect the minimum, mask it in logs, and follow the local data
  law (for Saudi Arabia the PDPL; for the EU the GDPR).
- Evals measure the cases you wrote. Add every real failure from the logs to the golden set.

Idea from a short video by Magdy Khalifa on the stages from chatbot to agent; the tests and structure
are this skill's own.
