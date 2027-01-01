# Parallel task prerequisites — evidence-based dependency cleanup

**Date:** 2026-12-29  
**Purpose:** remove task-graph ordering edges that no longer represent real semantic prerequisites. This changes scheduling only; it does not mark roadmap work complete.

## Dependencies removed

- **U0-2 to U0-1:** U0-1 is complete and merged in PR #400 (merge commit f5ae29ac). The refreshed U0-2 reconciliation in PR #424 cites that artifact, so it no longer needs to schedule U0-1 as a prerequisite.
- **U2-5 to U2-2 and U2-4:** the current formatter/linter/LSP slice uses the already implemented NOVA Text parser (U2-1) and current Core validator. It does not require future function/module/generic syntax or a complete future diagnostics/cast workstream.
- **U2-6 to U2-2, U2-3, U2-4:** the single-Core lowering invariant can be verified for the existing NOVA Text v0.1 syntax independently of planned general language constructs. The broader language front end will still need corresponding Core-lowering tests as new features land.

## Dependencies corrected in the orchestration registry

- **S1-4:** removed S1-3 as a prerequisite. Current matrix operations consume existing f64[] values and explicit i32 dimensions. The remaining S1-3 units/uncertainty library work is not used by matrix transpose/matmul. WASM array/matrix ABI, memory bounds and exact accumulation remain S1-4 work.
- **S3-2:** retained S1-2 (the File.Read path input is str) but removed S1-4. The implemented File.Read slice uses existing str, bytes, scoped File.Read capability and a bounded host adapter; it does not require matrix operations. Audio.Read and broader C8 scope/expiry/handle lifecycle decisions remain blocked and are recorded separately.

## Safety / status

No implementation status is promoted by this scheduling change. S1-4 remains in progress; S3-2 remains partial; U2-5/U2-6 remain limited to the current v0.1 surface. Unsupported WASM operations continue to fail closed. The dependency graph remains acyclic and all referenced task IDs remain valid.

## العربية

أزيلت فقط روابط ترتيب لا تمثل متطلبات فنية فعلية: U0-1 مدمج، وأدوات U2-5 وخفض U2-6 يعملان على محلل/Core الحاليين دون انتظار ميزات اللغة العامة المستقبلية. كما لا تحتاج مصفوفات S1-4 إلى بقية وحدات القياس في S1-3، ولا يحتاج File.Read في S3-2 إلى عمليات المصفوفات في S1-4. بقيت الأعمال غير المكتملة جزئية وبقيت شروط الأمان والرفض الصريح كما هي.

Note: verified scheduling change (implementation tasks retain their existing statuses)

STATUS: complete
