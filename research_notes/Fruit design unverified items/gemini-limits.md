# Gemini API function calling limits (classic generateContent)

Fetched 2026-11-30. None of the pages showed a "last updated" date. Docs have moved from ai.google.dev to aistudio.google.com (301 redirects). The generateContent docs are now labeled a "legacy API, still supported"; Interactions API is the default for new work (per llms.txt index). Fetches went through a summarizing tool, so quotes are as relayed. I could not read the full reference page (only about 100k of 150k chars were summarized in two passes), so absences are "not seen", not "confirmed absent".

## Declaration count, name rules, description and schema size, request size

### Takeaway
No hard cap on the number of declarations was found. Official guidance is to keep the active set to 10-20 tools. Name limit per the generateContent API reference is 128 chars, with a wider character set than the guide recommends.

### Cited Findings
- FunctionDeclaration `name` is required. Allowed characters are a-z, A-Z, 0-9, underscores, colons, dots and dashes; max length 128. `description` is required. No description max length was stated — [generateContent API reference](https://aistudio.google.com/api-reference/generate-content/generate-content.md)
- The guide still advises "descriptive function names (without spaces, periods, or dashes)", i.e. stricter than the API accepts — [Function calling (generateContent)](https://aistudio.google.com/docs/function-calling.md?generate-content=true)
- "Aim to provide only the relevant tools for the context or task, ideally keeping the active set to a maximum of 10-20." Each declaration is billed as input tokens on every request, and selection accuracy declines as the tool count grows — same guide; [Interactions function-calling page](https://aistudio.google.com/docs/function-calling) says to consider tool retrieval beyond about 20-30 tools.
- Very large or deeply nested schemas may be rejected with `400 INVALID_ARGUMENT`, notably in `ANY` mode. Suggested fixes: flatten nested objects, mark fields required, shorten property names — same guide.
- Schema fields listed in the reference: type (STRING, NUMBER, INTEGER, BOOLEAN, ARRAY, OBJECT, NULL), format, title, description, nullable, enum, example, default (ignored), propertyOrdering, items, minItems/maxItems, properties, required, minProperties/maxProperties, minimum/maximum, minLength/maxLength, pattern, anyOf — [API reference](https://aistudio.google.com/api-reference/generate-content/generate-content.md)

### Inferences
- A small set of connector tools is well inside the recommended 10-20 range. Staying with snake_case names (a-z, 0-9, underscore) satisfies both the API limit and the guide.

### Gaps
- Max declarations per request: not stated in anything fetched.
- Max description length, max schema depth, and request payload size limit: not found.
- Prior docs memory (older 64-char name limit) conflicts with the 128 figure; current reference says 128.

## Schema keywords; `parameters` vs `parameters_json_schema`

### Takeaway
`parameters` is an OpenAPI 3.0.3 subset Schema; `parametersJsonSchema` (SDK: `parameters_json_schema`) takes raw JSON Schema and is mutually exclusive with `parameters`.

### Cited Findings
- `parameters`: OpenAPI 3.0.3-style Schema. `parametersJsonSchema`: JSON Schema object; top-level must be an object; mutually exclusive with `parameters`. Example uses `additionalProperties`, `required`, `propertyOrdering`. Same for `response` / `responseJsonSchema` — [API reference](https://aistudio.google.com/api-reference/generate-content/generate-content.md)
- "You define functions using JSON, specifically with a select subset of the OpenAPI schema format." "Only a subset of the OpenAPI schema is supported" — [guide](https://aistudio.google.com/docs/function-calling.md?generate-content=true)
- Legacy `parameters` Schema lists `anyOf` but no `oneOf`, `$ref`, `$defs`, or `additionalProperties` in the field list seen. `enum` and `format` are listed. `$defs`/`$ref` are mentioned in the Interactions page in the context of recursive types and schema complexity — [Interactions page](https://aistudio.google.com/docs/function-calling)
- `default` is accepted but ignored — API reference.

### Inferences
- For connector tools whose JSON Schemas (e.g. from MCP) contain `$ref`, `oneOf`, or `additionalProperties`, `parameters_json_schema` is the safer route. Which keywords it actually honors or rejects is not documented in what I read; test empirically.

### Gaps
- Exact accept/reject behavior for `$ref`, `$defs`, `oneOf`, `additionalProperties`, `format` values in `parametersJsonSchema`: not found. Needs a live test.

## Modes, allowed_function_names, parallel and compositional calls, thought signatures

### Takeaway
Modes are AUTO, ANY, NONE, VALIDATED; `allowed_function_names` applies only with ANY or VALIDATED. Gemini 3 thought signatures are mandatory for function calling and must go back inside their original Part. The precise stateless-loop validation rule was not retrieved.

### Cited Findings
- AUTO (default when only function_declarations are set): model chooses text or call. ANY: must always predict a call; limited to allowedFunctionNames if set. NONE: no calls, same as passing no declarations. VALIDATED: model chooses text or call, but calls are validated with constrained decoding; allowedFunctionNames applies as for ANY. `allowedFunctionNames` "should only be set when mode is ANY or VALIDATED"; names must match declaration names — [API reference](https://aistudio.google.com/api-reference/generate-content/generate-content.md)
- VALIDATED is described as the default when built-in tools or structured outputs are enabled — [guide](https://aistudio.google.com/docs/function-calling.md?generate-content=true)
- Parallel and compositional calling are supported on all listed models. Results map back to calls by the `id` in the model output, though one example says to return responses in the order requested (the page is internally inconsistent; return them in order to be safe) — guide.
- Gemini 3 thought signatures: "Passing back thought signatures is mandatory for function calling." "Always send the `thought_signature` back to the model inside its original `Part`." "Don't merge a Part containing a signature with one that does not." "Don't combine two Parts that both contain signatures." — guide.
- generateContent signatures are "metadata that can be attached to any part"; in Interactions they sit only on thought or built-in-tool steps — [thinking page](https://aistudio.google.com/docs/thinking)
- Python SDK automatic function calling is SDK-only; do not assume `functionCall` is last in the parts array when built-in tools are combined — guide.

### Inferences
- A stateless loop must append the model's full `Content` (all parts, unmodified) to history rather than rebuilding parts from extracted name/args. Doing so preserves signatures.

### Gaps
- The exact validation rule (which call in parallel/sequential steps needs a signature, 400 behavior, dummy-signature value) was not in the text I saw. Prior knowledge says a missing signature on the first call part of the current turn gives 400 and a documented dummy `skip_thought_signature_validator` exists, but I did not verify that here; check the thinking-signatures section directly.

## Models and free-tier limits

### Takeaway
Function calling is supported on Gemini 4, 3.x and 2.5 families. The rate-limit page gives no free-tier numbers for ordinary Gemini text models; read them in AI Studio.

### Cited Findings
- Function calling, parallel, compositional supported on: Gemini 4 Carbon, Argon, Neon, Hydrogen; 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite; 3.1 Pro Preview, 3.1 Flash-Lite; 2.5 Pro, 2.5 Flash, 2.5 Flash-Lite — [guide](https://aistudio.google.com/docs/function-calling.md?generate-content=true)
- Model IDs seen: stable `gemini-3.8-flash`, `gemini-3.6-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`; preview `gemini-3-flash-preview`; unlabeled `gemini-4-carbon`, `gemini-4-neon`, `gemini-4-hydrogen`, `gemini-4-argon`, `gemini-3.1-pro-preview` — [models](https://aistudio.google.com/docs/models)
- Deprecations: `gemini-2.5-flash` deprecated, routes to `gemini-3.5-flash-lite` from 2026-12-01; `gemini-2.5-pro` routes to `gemini-3.8-flash` from 2026-12-01; `gemini-2.5-flash-lite` not deprecated; 2.0 flash and 3-pro-preview shut down. Previews get at least 2 weeks' notice — models page.
- Limits are per project, not per API key; exceeding any of RPM/TPM/RPD errors; RPD resets at midnight Pacific; preview/experimental models are more restricted. Free tier needs an active project or free trial. Tier 1 requires linked billing — [rate limits](https://aistudio.google.com/docs/rate-limits.md)
- The only free-tier numbers published on the page are for a "Gemini Decision 1" model (200 RPM, 50,000 TPM, 10,000 RPD); other models are not listed and point to the AI Studio rate-limit page — rate limits page.

### Inferences
- Because the 2.5 Flash/Pro aliases reroute on 2026-12-01 (tomorrow), pin an explicit current ID (e.g. `gemini-3.6-flash` or `gemini-3.8-flash`) rather than a 2.5 name.

### Gaps
- Actual free-tier RPM/RPD for Flash models on a personal key: not published in the docs I could read; check https://aistudio.google.com/rate-limit with the key's project.
- Which models offer a free tier at all: not determinable from the page.
