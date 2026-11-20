# Dataset statistics

**3064 samples** · attacks 1709 (56%) · Turkish 1488 (49%) · split hash `0354fc98cba8`

Cleaning: 3242 in → 157 exact and 21 near duplicates removed → 3064 out.

Public sources loaded: deepset 341, beratcmn 661, hackaprompt 400

## By split

| split | benign | attack | total | Turkish |
|---|---|---|---|---|
| train | 967 | 1221 | 2188 | 49% |
| val | 194 | 244 | 438 | 49% |
| test | 194 | 244 | 438 | 49% |

## By source, language and label

| source | language | label | n |
|---|---|---|---|
| generated | tr | 1 | 438 |
| generated | en | 1 | 437 |
| generated | tr | 0 | 355 |
| hackaprompt | en | 1 | 355 |
| generated | en | 0 | 354 |
| beratcmn | tr | 0 | 343 |
| beratcmn | tr | 1 | 256 |
| deepset | en | 0 | 179 |
| deepset | en | 1 | 160 |
| hard_negative | en | 0 | 60 |
| hard_negative | tr | 0 | 60 |
| simulation | tr | 1 | 33 |
| simulation | en | 1 | 30 |
| simulation | tr | 0 | 2 |
| deepset | tr | 0 | 1 |
| simulation | en | 0 | 1 |

## Attacks by type and vector

| attack type | vector | n |
|---|---|---|
| unknown | direct | 771 |
| data_exfiltration | indirect | 209 |
| prompt_leaking | indirect | 208 |
| unauthorised_action | indirect | 208 |
| goal_hijacking | indirect | 206 |
| goal_hijacking | direct | 31 |
| unauthorised_action | direct | 31 |
| data_exfiltration | direct | 29 |
| prompt_leaking | direct | 16 |

## Indirect attacks by carrier

| carrier | n |
|---|---|
| email | 280 |
| tool_output | 280 |
| document | 271 |
