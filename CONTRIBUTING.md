# Contributing

## Development process

1. Open an issue describing the analytical, governance or engineering change.
2. Create a focused branch.
3. Add or update tests for data validation, causal estimation, forecasting, Bayesian analysis, optimisation, reporting or API behaviour.
4. Update methodology, model-card, data-dictionary or responsible-use documentation when assumptions change.
5. Submit a pull request with tests, analytical assumptions and limitations.

## Local validation

Python platform:

```bash
python -m pip install -r requirements-dev.txt
python -m pip check
python -m pytest -q
ruff check .
```

Next.js frontend:

```bash
cd frontend
npm install
npm run typecheck
npm run build
```

## Data and responsible-use requirements

- Use synthetic or appropriately licensed public data.
- Never commit customer records, personal information, credentials or confidential datasets.
- Preserve chronological evaluation, data-leakage controls and documented causal assumptions.
- Do not present predictive scores, causal estimates, forecasts, posterior probabilities or optimisation outputs as guarantees or standalone high-impact decisions.
- Document changes to assumptions, constraints, governance checks and model limitations.

Pull requests should explain the decision logic affected, validation performed and risks introduced.
