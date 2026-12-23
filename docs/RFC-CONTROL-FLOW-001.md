# NOVA RFC: Core v1 control flow (proposal 001)

**Status: draft; not implemented or accepted.** This is a design proposal, not a change to v0.1 semantics. See [Core v1 blueprint](CORE-V1-SEMANTIC-DESIGN.md) and [decision register](DECISION_REGISTER.md).

## Problem

The current scalar fold has a named body graph and an explicit iteration bound. It is not a general branch or function system. A v1 design needs to express conditional execution and state merges without making evaluation order implicit.

## Candidate model

- A region has typed parameters, an ordered entry, and typed yields.
- A conditional takes a boolean and two regions with identical yield signatures. Only the selected region executes.
- A merge binds each yielded value to a fresh result; values from the unselected region are unavailable.
- A bounded loop has explicit initial state, a condition region, a body region and a maximum number of advances. A false condition returns the current state. If the condition is true after the allowed advances, execution reports a limit error rather than silently truncating.
- Region-local values do not escape except through declared yields. Effects must be explicitly ordered across region boundaries; the precise effect-token representation is deferred.

## Alternatives

A flat control-flow graph with block arguments offers a conventional compiler representation but requires more complex validation. Structured regions make initial validation and source mapping simpler, but may need lowering to a graph for optimization. This proposal favors regions for the initial experiment, not as a final decision.

## Open questions

- Whether conditions may have effects; whether loop bounds are static or dynamic.
- How errors and cancellation propagate across region boundaries.
- Whether function calls share region machinery and how recursion is bounded.
- How v0.1 fold's body evaluation and iteration accounting map to the new model without changing observable behavior.

## Acceptance gates

1. Specify types, scope, evaluation order, errors and budget accounting normatively.
2. Provide positive, negative and boundary fixtures: both branch choices, mismatched yields, out-of-scope references, zero advances and exhausted bounds.
3. Demonstrate equivalent outcomes in two independent implementations on the same fixtures.
4. Document migration from v0.1, update the support matrix and obtain review before freezing semantics.

## ملخص عربي

هذه مسودة تصميم وليست ميزة منفذة. تقترح مناطق ذات مدخلات ومخرجات محددة الأنواع، وفرعًا ينفذ مسارًا واحدًا فقط، وحلقة محدودة لا تتجاهل تجاوز الحد. تبقى دلالات التأثيرات والأخطاء والتوافق مع v0.1 بحاجة إلى مواصفة واختبارات ومراجعة مستقلة قبل الاعتماد.
