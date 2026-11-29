# Stage 2a: Canonical data model, connectors and mapping
# المرحلة 2أ: نموذج البيانات الموحد والموصلات وخرائط الربط

## The idea / الفكرة
Every bank exports data differently. We translate every source into **one standard
shape**, so rules, RAG and agents only ever learn one vocabulary. The translation is a
versioned, human-approved **config**, not code.

كل بنك يصدّر بياناته بشكل مختلف. نترجم كل المصادر إلى شكل موحد، والترجمة ملف إعدادات
بإصدار وموافقة بشرية، وليست كوداً.

```
Bank file ─ Connector (how to read) ─> raw rows
                                        | MappingConfig vN (YAML, approved_by)
                                        |  column -> field, bank code -> standard code
                                        v
                          Transaction (canonical) + wire/card subtype + attributes{}
                          bad rows -> rejected list with reasons (never silently dropped)
```

## Key concepts / المفاهيم
| Concept | English | العربية |
|---|---|---|
| Canonical model | One standard schema for all sources | نموذج موحد لكل المصادر |
| Subtypes | Channel-specific details (wire, card) | تفاصيل خاصة بكل قناة |
| Reference data | ISO country/currency codes, standard channels | بيانات مرجعية |
| attributes | Keep unmapped columns, lose nothing | حفظ الأعمدة غير المربوطة |
| Config as data | New bank = new YAML file | إعدادات كبيانات |
| Lineage | Each row stores its mapping version | تتبع مصدر البيانات |

## Where it is
`domain/models.py`, `domain/reference.py`, `connectors/`, `mapping/config.py`,
`mapping/mapper.py`, `configs/tenants/demo-bank/transactions.v1.yaml`.

## Practice / تمارين
1. Add a `crypto` channel end to end and make row DB00032 pass.
2. Add a `CustomerType` mapping for a customers file.
