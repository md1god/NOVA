# Refinement value types — bounded integer interval slice

**Status:** partial implementation primitive; not integrated into the Core Graph schema or NOVA Text parser.  
**Motivation:** a named type such as Month = u8 where 1 <= value <= 12 can make a local invariant explicit and checkable. This is inspired by refinement-type ideas; the implementation below does not copy a general predicate language.

## 1. Deliberately restricted predicate model

The first slice supports only inclusive integer intervals over u8, i32, i64 and u64. A refinement is the immutable tuple:

- an ASCII type name beginning with an uppercase letter;
- one integer base type (u8, i32, i64 or u64);
- a constant inclusive minimum and maximum that fit the base type.

There is no user-supplied expression, lambda, plugin, callback or eval. A check performs a fixed number of type/range comparisons, so it terminates and has constant work. Boolean values are not accepted as integers even though Python's bool is an int subclass.

Example:

    month = RefinementType("Month", "u8", 1, 12)
    result = try_construct(month, 6)
    assert result.ok

## 2. Implemented API

- RefinementType validates the type name, supported base type and range at declaration time.
- check_value performs a throwing boundary check and returns an immutable RefinedValue. RefinedValue also validates its own range in `__post_init__`, so direct construction cannot bypass the invariant.
- try_construct returns RefinementResult; a failed value check is stored as a typed NovaError with C6 code/category and a structured payload.
- RefinementRegistry rejects duplicate names and returns names in deterministic sorted order.

A successful check establishes only that this particular value is within the declared interval. It is not a proof about all values, the whole program, or a scientific claim.

## 3. Integration boundary still open

This slice does **not** add a refinement declaration field to nova.graph/0.1, extend Core's closed type universe, teach NOVA Text to declare named types, or automatically apply checks to Core constants/inputs. Those changes need a versioned serialization/type-identity contract and explicit validator/backend agreement. Until then, callers must use the checked-construction API at their host boundary; they must not claim a graph input of type Month is already enforced by Core.

Next integration work must define canonical serialization and type identity, make constant validation and input ingress consume the same registry, define typed error payload parity, and add tests proving every executor rejects out-of-range values. Unsupported backends must reject the refinement feature rather than erase its predicate.

## 4. العربية

**الحالة:** تنفيذ جزئي لأدوات الأنواع المقيدة، دون دمجها بعد في مخطط Core Graph أو محلل NOVA Text.

يدعم الإصدار الأول مجالًا صحيحًا مغلقًا فقط: اسم نوع، ونوع أساس u8 أو i32 أو i64 أو u64، وحد أدنى وأقصى صحيحان ثابتان. لا توجد تعبيرات أو دوال يكتبها المستخدم ولا استخدام لـ eval؛ لذا فإن الفحص محدود وينتهي بعد عدد ثابت من مقارنات النوع والنطاق. تُرفض القيم المنطقية صراحةً حتى لا تُعامل كأعداد صحيحة.

تقدم الوحدة check_value للتحقق الذي يرفع NovaError، وtry_construct الذي يعيد نتيجة صريحة دون رفع خطأ عند إخفاق شرط المجال، وسجلًا يرفض الأسماء المكررة. نجاح الفحص دليل على قيمة واحدة فقط، وليس برهانًا على البرنامج كله.

المتبقي هو تعريف تمثيل وإصدار معياري للأنواع المسماة داخل Core، ودمج سجل الأنواع في فحص الثوابت ومدخلات التنفيذ ومطابقة دلالات الخلفيات. لذلك لا ندّعي حتى الآن أن Core يفرض نوع Month تلقائيًا.

STATUS: partial
