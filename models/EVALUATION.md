# Model Evaluation Report

Training rows: **1016**  |  Features: `age, income, engagement_score, last_interaction_days, purchase_count, location_tier_num`

## `best_product`
- Test-set accuracy (20% holdout, `random_state=42`): **99.0%**
- Classes: ['Credit Card', 'Insurance Plan', 'Investment Plan', 'Personal Loan']

**Feature importance:**

  - `income                  ` █████████████████ 42.5%
  - `age                     ` ███████████████ 39.0%
  - `last_interaction_days   ` ███ 9.0%
  - `purchase_count          ` █ 3.9%
  - `engagement_score        ` █ 3.0%
  - `location_tier_num       ` █ 2.7%

<details><summary>Per-class precision/recall</summary>

```
                 precision    recall  f1-score   support

    Credit Card       0.86      0.86      0.86         7
 Insurance Plan       1.00      1.00      1.00       146
Investment Plan       1.00      1.00      1.00        43
  Personal Loan       0.88      0.88      0.88         8

       accuracy                           0.99       204
      macro avg       0.93      0.93      0.93       204
   weighted avg       0.99      0.99      0.99       204

```
</details>

## `best_tone`
- Test-set accuracy (20% holdout, `random_state=42`): **99.5%**
- Classes: ['Friendly', 'Professional', 'Urgent']

**Feature importance:**

  - `last_interaction_days   ` ███████████████████████ 57.7%
  - `engagement_score        ` █████████████ 32.8%
  - `income                  ` █ 3.8%
  - `age                     ` █ 3.5%
  - `purchase_count          ` █ 1.5%
  - `location_tier_num       ` █ 0.7%

<details><summary>Per-class precision/recall</summary>

```
              precision    recall  f1-score   support

    Friendly       0.97      1.00      0.98        28
Professional       1.00      0.98      0.99        49
      Urgent       1.00      1.00      1.00       127

    accuracy                           1.00       204
   macro avg       0.99      0.99      0.99       204
weighted avg       1.00      1.00      1.00       204

```
</details>

## `best_time_to_send`
- Test-set accuracy (20% holdout, `random_state=42`): **100.0%**
- Classes: ['Afternoon', 'Evening', 'Morning']

**Feature importance:**

  - `age                     ` ██████████████████████████████████ 86.6%
  - `income                  ` ██ 5.3%
  - `last_interaction_days   ` █ 3.7%
  - `purchase_count          ` █ 2.0%
  - `location_tier_num       ` █ 1.1%
  - `engagement_score        ` █ 1.1%

<details><summary>Per-class precision/recall</summary>

```
              precision    recall  f1-score   support

   Afternoon       1.00      1.00      1.00        64
     Evening       1.00      1.00      1.00        37
     Morning       1.00      1.00      1.00       103

    accuracy                           1.00       204
   macro avg       1.00      1.00      1.00       204
weighted avg       1.00      1.00      1.00       204

```
</details>
