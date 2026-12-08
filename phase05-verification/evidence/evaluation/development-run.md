# Indexed development benchmark

The command, exit code and case-level outcomes for each indexed variant are linked below.
Each run used the same frozen development fixture with ten answerable cases and one unsupported case.
The [automated faithfulness method and limits](faithfulness-and-classification.md) were recorded before execution.

| Variant | Exit | Coverage | Correctness | Citation ID validity | Citation completeness | Evidence accuracy | Faithfulness | Abstention recall | Abstention precision | Numeric/unit accuracy | Operational failures | Median ms | P95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| [GB05-01](development-GB05-01.json) | [0](development-GB05-01.log) | 7/10 | 4/7 | 7/7 | 7/7 | 5/7 | 7/7 | 1/1 | 1/1 | 2/3 | 3/11 | 25766.3 (11/11) | 43362.9 (11/11) |
| [GB05-02](development-GB05-02.json) | [0](development-GB05-02.log) | 6/10 | 3/6 | 6/6 | 6/6 | 5/6 | 6/6 | 1/1 | 1/2 | 2/3 | 3/11 | 22395.6 (11/11) | 42755.3 (11/11) |
| [GB05-03](development-GB05-03.json) | [0](development-GB05-03.log) | 7/10 | 4/7 | 7/7 | 7/7 | 5/7 | 7/7 | 1/1 | 1/2 | 2/3 | 2/11 | 10055.4 (11/11) | 41196.1 (11/11) |
| [GB05-04](development-GB05-04.json) | [0](development-GB05-04.log) | 6/10 | 3/6 | 6/6 | 6/6 | 5/6 | 6/6 | 1/1 | 1/1 | 2/3 | 4/11 | 7643.2 (11/11) | 28455.8 (11/11) |

A 0/0 denominator means there were no observations for that metric.
The report files include the variant weights, effective parent budget, per-case outcomes and fixture hash.
Correctness uses normalized fixture string matching. Development results with one unsupported case cannot establish the proposed held-out recall threshold.

Evidence validation command used the repository virtual environment with a Python script supplied on stdin to read each CLI log and its JSON report. Exit 0 confirms all four variant reports contain eleven outcomes on the frozen development split.
