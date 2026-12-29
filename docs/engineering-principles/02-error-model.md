[Index](INDEX.md)

# Error model: typed errors with stable codes

**Answer:** one error type with a stable **code**, **category**, fixed **message**,
**message key**, bounded **details** and **cause**. Codes live in one **catalogue**;
one edge handler writes one envelope (CP-04 to CP-06).

The analogy: codes are like part numbers in a warehouse. The label on the box can be
reworded (the message), the shelf can be reorganised (the class), but part number `4711`
always means the same thing, so every picker, the stock system and the customer's order form
agree. Nobody finds a part by reading its description.

## Contents

| Section | Answers |
|---|---|
| [Fields](#the-error-type) | What does an error carry, and what is each field for? |
| [Catalogue](#the-catalogue) | Where do codes live, and what must be true about each one? |
| [Categories](#categories-and-transport-mapping) | How does a code become an HTTP, gRPC or exit status? |
| [Envelope](#the-wire-envelope) | What does a client receive? |
| [Throw and translate](#where-errors-are-created-and-translated) | Who creates, wraps, translates and reports? |
| [Four languages](#the-same-design-in-four-languages) | What does it look like in Python, Go, Ruby and TypeScript? |
| [Rollout](#rollout-on-an-existing-codebase) | How do I adopt this without a rewrite? |
| [Anti-patterns](#anti-patterns) | What do I reject in review? |
| [Sources](#sources) | Where do the status mappings and the cause-chain rule come from? |

## The error type

| Field | Type | Rule |
|---|---|---|
| `code` | string, `DOMAIN_REASON` upper snake case | Stable forever. Unique. Never the class name, never reworded. Example: `ORDER_NOT_FOUND`. |
| `category` | one of a closed list (below) | Decides the transport status and the default retry advice. |
| `message` | string, English | Fixed text for developers and logs. Built from attributes, never from the cause's text. |
| `message_key` | string | A key into the copy catalogue (CP-02). The UI shows the translation. The server never sends a sentence meant for end users. |
| `details` | map of bounded, non-secret values | Identifiers and counts only: no names, emails, tokens, signed URLs or raw payloads. Size is capped. |
| `cause` | the underlying error | Kept for logs and the error tracker. Never serialised to the client. |
| `retryable` | boolean | Not set at the throw site. The edge handler derives it from the category, or from the catalogue entry when that overrides it, and sends it in the envelope. |

A code that a client needs to treat differently (show a specific screen, retry, ask for
re-login) gets its own entry. A code nobody branches on may share a general one
(`VALIDATION_FAILED` with `details.field`).

## The catalogue

One file or registry lists every code. It is the single source of truth (CP-01) for the
server, the generated client types, the support runbook and the tests.

| Column | Meaning |
|---|---|
| `code` | The stable identifier |
| `category` | From the closed list |
| `message` | The fixed developer text |
| `message_key` | The copy key (must exist in the copy catalogue) |
| `retryable` | Optional override of the category default, for example `false` for a non-idempotent write |
| `description` | When it is raised, who sees it, what the caller should do |
| `owner` | The module or team |
| `since` | The release that introduced it |
| `deprecated` | Set instead of deleting; a code is never reused for a different meaning |

Invariants, each enforced by a test that runs on every build:

1. Codes are unique and match the naming pattern.
2. Every entry has a category, a message key that exists, and a non-empty description.
3. Every code thrown anywhere in the source appears in the catalogue (a static scan or a
   registry that refuses unknown codes at construction).
4. Every catalogue entry is used, or marked deprecated.
5. The client type (enum or union) is generated from the catalogue and never hand-edited.
6. A rename is a failing test: the code's value is pinned.

## Categories and transport mapping

The closed list keeps the mapping in one table rather than at every throw site.

| Category | Meaning | HTTP | gRPC | Retry |
|---|---|---|---|---|
| `validation` | The input is wrong | 400 or 422 | `INVALID_ARGUMENT` | No |
| `unauthenticated` | Who are you? | 401, with `WWW-Authenticate` | `UNAUTHENTICATED` | After login |
| `forbidden` | Known, not allowed | 403 | `PERMISSION_DENIED` | No |
| `not_found` | Missing, or hidden from this tenant | 404 | `NOT_FOUND` | No |
| `conflict` | State clash, duplicate, stale version | 409 (412 when the client sent `If-Match`) | `ABORTED` (stale version) or `ALREADY_EXISTS` (duplicate) | After refresh |
| `rate_limited` | Too many requests | 429, with `Retry-After` | `RESOURCE_EXHAUSTED` | After the stated wait |
| `unavailable` | A dependency is down or timed out | 503 (502, 504 for an upstream) | `UNAVAILABLE`, or `DEADLINE_EXCEEDED` for a timeout | Yes, with backoff; for a non-idempotent call only with an idempotency key (CP-14) |
| `internal` | A bug or an unknown failure | 500 | `INTERNAL` | No |

A case outside the list (405, 410, 413, 415, 501, `FAILED_PRECONDITION`) takes the nearest
category and keeps its own `code`. Add a category only when its transport mapping differs
and a client must branch on it.

Cross-tenant access is `not_found`, not `forbidden`, so existence does not leak.
`app-security` rule 2 (the lookup is scoped in the query, so a guessed id returns 404).

## The wire envelope

One shape for the whole product, from the one edge handler. It is an RFC 9457 problem
document (`Content-Type: application/problem+json`): the standard members plus the
extension members `code`, `messageKey`, `details`, `requestId` and `retryable`.

```json
{
  "type": "https://errors.example.com/ORDER_NOT_FOUND",
  "title": "Order not found",
  "status": 404,
  "code": "ORDER_NOT_FOUND",
  "messageKey": "errors.order.notFound",
  "details": { "orderId": 42 },
  "requestId": "7f3a-...",
  "retryable": false
}
```

- `type` is a URL you own that documents the code (`about:blank` if there is none); it is
  not a registered URN.
- `title` carries the fixed developer `message`, never user copy; the person sees the
  translation of `messageKey`.
- For an `internal` error, `title` is generic and `details` is empty. The real text is in
  the log under the same `requestId`.
- Clients switch on `code`. They may show `messageKey`'s translation, and fall back to
  a generic message per category for a code they do not know yet (forward compatible).

## Where errors are created and translated

| Step | Who | Rule |
|---|---|---|
| Create | The code at the failure site | Build the typed error with the attributes it has. Do not guess the transport status. |
| Wrap | A layer that adds meaning | Keep the original as `cause`. Do not re-wrap the same error at every layer. |
| Translate | The edge handler, once | Map `category` to a status; write the envelope; mask `internal`. |
| Report | The edge handler, once | Send `internal` and `unavailable` to the error tracker with context. Do not report `validation`, `not_found` or other expected refusals. |
| Log | The same handler | Log the code, the `requestId` and the cause chain. |
| Show | The client | Branch on `code`; render `messageKey`. |

Third-party failures are caught at the one outbound gateway (CP-07), converted to a typed
error (`UPSTREAM_TIMEOUT`, `UPSTREAM_REJECTED`) with the upstream's own detail kept as the
cause.

## The same design in four languages

The shape is identical; only the idiom changes. These are sketches, not a library.

**Python**

```python
class AppError(Exception):
    def __init__(self, code, category, message, message_key, details=None, cause=None):
        super().__init__(message)
        self.code, self.category = code, category
        self.message_key, self.details = message_key, details or {}
        self.__cause__ = cause

class OrderNotFound(AppError):
    def __init__(self, order_id, cause=None):
        super().__init__("ORDER_NOT_FOUND", "not_found", "Order not found",
                         "errors.order.notFound", {"orderId": order_id}, cause)

# the edge handler, once: category -> status, then the envelope
STATUS = {"validation": 400, "unauthenticated": 401, "forbidden": 403, "not_found": 404,
          "conflict": 409, "rate_limited": 429, "unavailable": 503, "internal": 500}
RETRYABLE = {"rate_limited", "unavailable"}

def translate(err, request_id):
    if not isinstance(err, AppError):  # unknown failure: log the cause, mask the body
        err = AppError("INTERNAL", "internal", "Internal error", "errors.internal", cause=err)
    body = {"type": f"https://errors.example.com/{err.code}", "title": str(err),
            "status": STATUS[err.category], "code": err.code, "messageKey": err.message_key,
            "details": {} if err.category == "internal" else err.details,
            "requestId": request_id, "retryable": err.category in RETRYABLE}
    return STATUS[err.category], body
```

**Go**

```go
type AppError struct {
	Code, Category, Message, MessageKey string
	Details                             map[string]any
	Cause                               error
}

func (e *AppError) Error() string { return e.Code + ": " + e.Message }
func (e *AppError) Unwrap() error { return e.Cause }

// A constructor returns a fresh value: a shared package-level error would be mutated by
// whoever attaches a cause, and races under concurrency.
func NewOrderNotFound(orderID int, cause error) *AppError {
	return &AppError{Code: "ORDER_NOT_FOUND", Category: "not_found",
		Message: "Order not found", MessageKey: "errors.order.notFound",
		Details: map[string]any{"orderId": orderID}, Cause: cause}
}

// callers: errors.As(err, &appErr), then switch on appErr.Code. Do not use errors.Is
// against a value, and never switch on err.Error().
```

**Ruby**

```ruby
class AppError < StandardError
  attr_reader :code, :category, :message_key, :details
  def initialize(code:, category:, message:, message_key:, details: {})
    super(message)
    @code, @category, @message_key, @details = code, category, message_key, details
  end
end
# raise AppError.new(code: "ORDER_NOT_FOUND", category: :not_found, ...)  # cause is set by `raise ... rescue`
```

**TypeScript**

```ts
export type ErrorCode = "ORDER_NOT_FOUND" | "UPSTREAM_TIMEOUT"; // generated from the catalogue
export type Category = "validation" | "not_found" | "conflict" | "unavailable" | "internal";

export class AppError extends Error {
  readonly code: ErrorCode;
  readonly category: Category;
  readonly messageKey: string;
  readonly details: Record<string, string | number>;
  constructor(
    code: ErrorCode, category: Category, message: string, messageKey: string,
    details: Record<string, string | number> = {}, options?: { cause?: unknown },
  ) {
    super(message, options);
    this.code = code; this.category = category;
    this.messageKey = messageKey; this.details = details;
  }
}
```

Each language uses its own idiom for the single edge handler: a global exception filter or
middleware (Node), `rescue_from` (Rails), an exception handler or middleware (Python web
frameworks), a top-level error-mapping middleware (Go). Frameworks' own error classes are
converted in that handler, so unmodified framework errors never reach a client.

## Rollout on an existing codebase

| Step | Action | Done when |
|---|---|---|
| 1 | Write the catalogue from the failures clients already branch on (start with ten) | Each has code, category, key, description |
| 2 | Add the error type and the one edge handler; keep the old envelope readable for a release | Both shapes parse in the client |
| 3 | Generate the client union or enum from the catalogue | No hand-copied names remain |
| 4 | Convert throw sites module by module, starting with the ones a client switches on | The scan allowlist for bare errors shrinks |
| 5 | Turn on the scan: bare error construction in service and domain layers fails the build, with the allowlist as a ratchet | The allowlist is empty or dated |
| 6 | Pin each code's value in a test; retire the old shape | One envelope in production |

Step 5 follows CP-18: tighten only as far as the allowlist, never loosen it.

## Anti-patterns

| Anti-pattern | Why it hurts | Instead |
|---|---|---|
| `throw new Error("not found")` across a boundary | A caller can only string-match | A typed error with a code |
| Client switches on the class name | A rename breaks the API silently | Switch on the code from the catalogue |
| Several error shapes in one product | Every client needs several parsers | One envelope, one handler |
| Message includes the cause text | Leaks internals; unstable text | Fixed message; cause kept apart |
| Same failure reported at every layer | Noise; double alerts | Report once, at the edge |
| `catch { return null }` | The failure disappears | Handle, translate or re-raise |
| A code reused with a new meaning | Old clients misbehave | Deprecate; mint a new code |
| User-facing sentences sent from the server | Not translatable; couples copy to deploys | Send `messageKey`; the client translates |
| Alerting on every 4xx | Alert fatigue hides real faults | Report `internal` and `unavailable` only |

## Sources

- Closed category to status mapping: HTTP semantics (RFC 9110), `429` and `Retry-After`
  (RFC 6585, RFC 9110) and gRPC status codes (https://grpc.io/docs/guides/status-codes/).
- Stable machine-readable error identifiers in an API: `api-contract` rule 5 in this
  plugin; problem-details format (RFC 9457).
- Cause chain, "message never built from the cause", errors constructed at the failure site
  and translated at the transport: pingdotgg/t3code@8dac317c:docs/internals/02_effect-services.md:126-142.
  That repository identifies an error by its tag (the class name) and has no separate code
  catalogue; the catalogue here is the addition that makes the identifier rename-proof.
- What the same codebases show where errors are concerned: SOURCE: original (private-codebase
  review; not published), summarised in
  [04-evidence-and-adoption.md](04-evidence-and-adoption.md#what-our-platforms-showed).
