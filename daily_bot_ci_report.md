# Daily Paper Bot CI Report

- Generated: `2026-08-15T21:47:59+05:30`
- Overall status: `WARN`
- Exit code: `0`
- Trading mode: `paper`
- Live trading enabled: `false`
- Execution router: `disabled by CI wrapper monkey patch`

## Stages

| Stage | Status | Critical | Duration | Message |
| --- | --- | --- | ---: | --- |
| Environment and safety gates | `WARN` | False | 0.00s | safety env configured; optional secret(s) missing: GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID |
| Sentiment engine | `PASS` | False | 79.25s | sentiment engine completed |
| State validation | `PASS` | True | 0.01s | state validation passed |
| Pool B scanner | `PASS` | True | 65.28s | Pool B scanner completed |
| Pool A daily scanner | `PASS` | True | 7.32s | Pool A scanner completed |
| Pre-execution stale-signal validator | `WARN` | True | 3.28s | pre-execution validator blocked one or more scanner candidates |

## Tracebacks

No Python tracebacks captured.
