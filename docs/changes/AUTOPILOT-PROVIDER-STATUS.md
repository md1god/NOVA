# Autopilot provider availability — 2026-12-29

## State
The GitHub Actions workflow `.github/workflows/autopilot.yml` is active and configured for hourly scheduled runs plus manual dispatch. It was not disabled.

## Latest scheduled run
- Run: [52528623715](https://github.com/md1god/NOVA/actions/runs/52528623715)
- Result: failed during provider preflight before starting any roadmap task.
- Candidate models: 17.
- Usable models: 1 (`groq/openai/gpt-oss-120b`).
- Required quorum: 3 (one author and two independent reviewers).
- `CODEX_AUTH_JSON` was absent, so Codex subscription models were not available.

## Observed provider failures
- Gemini: quota exceeded.
- Groq Qwen: daily token quota exhausted.
- OpenRouter and Mistral: upstream/server errors.
- OpenCode: free-tier usage limits, unavailable models, or upstream/server errors.

Provider API-key presence checks returned HTTP 200 for OpenRouter, Groq, Mistral, OpenCode and Gemini; that confirms key acceptance, not model quota or model availability.

## Outcome and guardrails
No task was started or merged by this run. The two-independent-reviewer quorum was preserved. This is an external provider-capacity/configuration blocker, not a NOVA test or conformance failure. Retry after quotas recover or additional usable provider/model capacity is configured; do not weaken review gates or disable the workflow.

## العربية
ما زال سير عمل الطيار الآلي مفعّلًا ومجدولًا كل ساعة. فشل آخر تشغيل مجدول في الفحص المسبق للمزوّدات قبل بدء أي مهمة: لم يتوفر سوى نموذج واحد من أصل 17، بينما يتطلب النظام ثلاثة نماذج (كاتب ومراجعان مستقلان). ظهرت مشكلات حصص وحدود استخدام وأخطاء خوادم لدى عدة مزوّدين، ولم يكن `CODEX_AUTH_JSON` مضبوطًا. لم يبدأ التشغيل أي مهمة ولم يدمج أي تغيير؛ ولم تُخفّض بوابة المراجعة المستقلة ولم يُعطّل سير العمل.

Note: external-provider blocker

STATUS: partial
