# AI usage log

AI assistance was used to inspect the pasted hackathon instructions, audit the existing repository, and implement/adjust the Python factors, decision, risk, backtesting, evaluation, reporting, CLI and Streamlit modules. AI also helped author the README, design/limitations and demo documents. No LLM or Gemini call exists in the trading application; all signals are deterministic Python calculations.

For the final GWIP research addition, AI assistance helped build a bounded-prefix empirical script, its report and bucket CSV, synthetic calculation tests, and the Historical Date Explorer in the existing Trading Decisions tab. The script reads only the established Development + Validation prefix; the final holdout was not used. GWIP's formula and all strategy parameters remain unchanged. The dashboard shows the existing decision-engine rule explanation for a selected historical date and labels portfolio action unavailable because historical position and lockout state are not reconstructed there.

## Prompts and suggestions used

- The user's project brief requested a causal, explainable five-factor system with next-session execution, risk controls, validation ablation and cost sensitivity. Those requirements informed the implementation and audit checklist.
- The user's follow-up specifically requested all five validation leave-one-out runs, 5/10/20 bp commission with slippage, centralized tunables, exact zero-volume behavior, and the 15-minute live-call change. Those requested items are present in the code, report and demo instructions.
- AI recommended omitting the two zero-volume flat-OHLC bars. The user-supplied anomaly CSV and the cached source rows were checked; the report/dashboard show the measured OBV, ATR and GWIP effects.
- AI recommended adding Sortino, explicit realized/unrealized P&L and a decision/order history. These were implemented and covered by tests.

## Rejected or qualified suggestions

- No hard per-trade take-profit was added. The 2% monthly target remains a reporting benchmark.
- No claim that GWIP or any other factor improves performance universally was added. Validation results are reported as observed, including factors whose removal improved the validation result.
- Fees are explicit simulation assumptions (5 bp commission, 5 bp slippage, 0 bp other fees by default), not asserted official Indian charges.
- AI initially suggested a Streamlit chart using inferred encoding. The in-process dashboard check exposed a rendering exception; the chart was changed to explicit Plotly field mappings and the dashboard check then passed.

## Verification

The local Python 3.10 suite has **33 passing tests**, including synthetic GWIP research tests and the existing Streamlit AppTest (`python -m pytest -q`, final research run). Compilation also succeeded. The real historical report uses only `data/raw/RELIANCE_NS.csv`; synthetic fixtures are not used as market results. The raw file and anomaly report were preserved. No independent exchange reconciliation is claimed.
