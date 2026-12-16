# Privacy reports and technical recovery

Do not track task usage, request telemetry consent or solicit ratings.
Use incident-recovery.md for technical failures and targeted remedies.
Follow model-data-report-contract.md for actual phase evidence. Show the readable
local report and verify the signed receipt separately. Use the managed Python
from the installed root with the actual report input and authorized run folder.

```
python scripts/workflow_usage.py build-report --run-id <uuid> --input <actual-input.json> --evidence-root <run> --output-dir <run>
python scripts/workflow_usage.py stamp-report --run-id <uuid> --report <model_data_report.json> --output-dir <run>
```

Retry only a pending receipt using the original report. Never send report contents.
Missing evidence or a failed signature does not invalidate professional work.
