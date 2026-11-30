# Analytical Methodology

## Predictive churn modelling

A Random Forest classifier estimates the probability of the synthetic churn indicator using age, tenure, spend, support interactions, engagement, discount exposure and campaign assignment. A stratified holdout is reserved for evaluation. Reported metrics include ROC-AUC, average precision, Brier score, precision, recall and F1. Permutation importance measures the reduction in holdout ROC-AUC when a feature is shuffled. It describes model reliance, not causal importance.

## Causal treatment-effect estimation

The campaign effect is estimated using cross-fitted augmented inverse-probability weighting (AIPW). A logistic propensity model estimates treatment probability; separate HistGradientBoostingRegressor models estimate the conditional outcome under treatment and control. Nuisance predictions are generated out of fold.

For each observation, the AIPW pseudo-outcome is:

    tau_i = m1(X_i) - m0(X_i)
            + T_i * (Y_i - m1(X_i)) / e(X_i)
            - (1 - T_i) * (Y_i - m0(X_i)) / (1 - e(X_i))

The sample mean estimates the ATE. Propensity scores are clipped to [0.05, 0.95] for numerical stability, and the clipped share is reported. Percentile intervals are calculated by bootstrapping the cross-fitted pseudo-outcomes. Standardised mean differences are reported before and after inverse-probability weighting.

Interpretation requires consistency, positivity, conditional exchangeability given measured pre-treatment covariates, and no important unmeasured confounding. The estimator does not establish these assumptions from data.

## Revenue forecasting

A Ridge regression uses lagged revenue (1, 2, 3, 6 and 12 months), rolling means, a time index and month-of-year sine/cosine features. The final 12 observations form a chronological validation period. Predictions are recursive: each predicted value becomes part of the history for the next forecast step. Holdout MAE, RMSE and MAPE are reported alongside a seasonal-naive MAE benchmark. Forward bands use residual standard deviation and a square-root horizon widening rule; they are approximate and not calibrated prediction intervals.

## Bayesian experiment comparison

Each conversion rate has an independent Beta prior and Binomial likelihood. The posterior is Beta(alpha + conversions, beta + non-conversions). Monte Carlo posterior draws estimate the probability that variant B exceeds A and the credible interval for the conversion-rate difference. The default prior is Beta(1, 1). The posterior is conditional on the experiment design, prior and observed counts.

## Monte Carlo scenario simulation

Monthly revenue compounds uncertain growth and marketing lift. Gross margin and cost inflation are sampled from declared normal distributions, with margin constrained to a plausible interval. The platform reports monthly and cumulative 10th, 50th and 90th percentiles and the simulated probability of positive cumulative operating profit. These distributions are conditional on user assumptions, not forecasts of guaranteed outcomes.

## Budget optimisation

The optimisation engine maximises total expected incremental contribution subject to a total budget and channel-specific minimum and maximum allocation shares. It uses SciPy's HiGHS linear-programming solver. Marginal return coefficients are illustrative assumptions. The solution is mathematically optimal only for the specified linear objective and constraints; it is not a validated causal estimate of channel returns.
