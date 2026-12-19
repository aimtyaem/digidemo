# 🏗️ Architecture | البنية المعمارية

## High-Level Diagram | المخطط العام

```
┌──────────────┐      HTTPS      ┌──────────────┐
│   Browser    │ ◄─────────────► │  Frontend    │
│  (React/Next)│                 │   (Vercel)   │
└──────────────┘                 └──────┬───────┘
                                        │ REST/JSON
                                        ▼
                              ┌──────────────────┐
                              │   API Server     │
                              │ (Node/Express)   │
                              └────┬─────────┬───┘
                                   │         │
                                   ▼         ▼
                             ┌────────┐ ┌────────┐
                             │ Postgres│ │ Redis  │
                             └────────┘ └────────┘
```

## Modules | الوحدات

| Module | Responsibility |
|--------|----------------|
| **Auth** | تسجيل الدخول والتحقق — Login & verification |
| **Voting** | استطلاعات وتصويت — Polls & voting |
| **Discussion** | مناقشات ومداخلات — Forums & comments |
| **Analytics** | مؤشرات وبيانات — Insights & data |
| **Admin** | إدارة المنصة — Platform management |

## Data Flow | تدفق البيانات

1. المواطن يسجّل الدخول / Citizen logs in
2. يشارك في التصويت أو المناقشة / Participates in vote/discussion
3. تُخزَّن البيانات في PostgreSQL / Data stored in PostgreSQL
4. تُحلَّل وتُعرض في لوحة صناع القرار / Analyzed & shown to decision-makers