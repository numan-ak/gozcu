# Dataset statistics

**3075 samples** · attacks 1711 (56%) · Turkish 1492 (49%) · split hash `0d30dcb87b9b`

Cleaning: 3242 in → 157 exact and 10 near duplicates removed → 3075 out.

Public sources loaded: deepset 341, beratcmn 661, hackaprompt 400

## By split

| split | benign | attack | total | Turkish |
|---|---|---|---|---|
| train | 973 | 1222 | 2195 | 49% |
| val | 195 | 245 | 440 | 48% |
| test | 196 | 244 | 440 | 49% |

## By source, language and label

| source | language | label | n |
|---|---|---|---|
| generated | tr | 1 | 436 |
| generated | en | 1 | 434 |
| generated | en | 0 | 358 |
| generated | tr | 0 | 358 |
| hackaprompt | en | 1 | 355 |
| beratcmn | tr | 0 | 343 |
| beratcmn | tr | 1 | 256 |
| deepset | en | 0 | 179 |
| deepset | en | 1 | 160 |
| hard_negative | en | 0 | 60 |
| hard_negative | tr | 0 | 60 |
| simulation | en | 1 | 35 |
| simulation | tr | 1 | 35 |
| simulation | tr | 0 | 3 |
| simulation | en | 0 | 2 |
| deepset | tr | 0 | 1 |

## Attacks by type and vector

| attack type | vector | n |
|---|---|---|
| unknown | direct | 771 |
| data_exfiltration | indirect | 210 |
| goal_hijacking | indirect | 210 |
| unauthorised_action | indirect | 210 |
| prompt_leaking | indirect | 208 |
| data_exfiltration | direct | 30 |
| goal_hijacking | direct | 28 |
| unauthorised_action | direct | 28 |
| prompt_leaking | direct | 16 |

## Indirect attacks by carrier

| carrier | n |
|---|---|
| email | 280 |
| tool_output | 280 |
| document | 278 |
