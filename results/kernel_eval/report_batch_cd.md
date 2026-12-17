| run | startup (s) | model ready | peak VRAM (MiB) | GPU util mean / p95 (%) | games ok | turns total | coach calls | notebook wall (min) |
| :-- | --: | :-: | --: | --: | --: | --: | --: | --: |
| sub_001_rerun1 | 432.2 | True | 93283.0 | 59.9 / 98.0 | 4/4 | 9118 | 217 | 48.4 |
| sub_011 | 780.6 | True | 93307.0 | 37.2 / 96.0 | 4/4 | 8150 | 162 | 83.9 |
| sub_012 | 781.0 | True | 71603.0 | 0.1 / 0.0 | 4/4 | 11995 | 0 | 54.4 |
| sub_014 | 424.3 | True | 93343.0 | 64.6 / 97.0 | 4/4 | 6935 | 249 | 48.3 |
| sub_015 | 551.4 | True | 93347.0 | 57.1 / 98.0 | 4/4 | 8266 | 257 | 50.4 |

| run | game | turns | thought p50 / p95 / max (s) | wall_latency p50 / p95 (s) | refused | stuck | skip/wait | speed | modes |
| :-- | :-- | --: | :-- | :-- | --: | --: | --: | --: | :-- |
| sub_001_rerun1 | asteroid_capitalist | 2487 | 0.05 / 0.38 / 5.96 | 0.05 / 0.38 | 0 | 0.0 | 0.1 | 1.0 | {'opening': 17, 'act': 204, 'commit': 8, 'ctl': 2258} |
| sub_001_rerun1 | blarglike | 2682 | 0.06 / 0.16 / 3.22 | 0.06 / 0.16 | 0 | 0.652 | 0.822 | 0.998 | {'opening': 5, 'act': 131, 'unstick': 42, 'commit': 106, 'turn': 16, 'turn-wait': 2092, 'ctl': 290} |
| sub_001_rerun1 | cavebots | 1327 | 0.33 / 0.59 / 2.42 | 0.33 / 0.59 | 0 | 0.041 | 0.381 | 1.0 | {'opening': 18, 'act': 798, 'commit': 492, 'repeat': 1, 'unstick': 18} |
| sub_001_rerun1 | off_line | 2622 | 0.04 / 0.26 / 3.02 | 0.04 / 0.26 | 0 | 0.013 | 0.678 | 1.0 | {'opening': 28, 'act': 306, 'commit': 44, 'repeat': 4, 'ctl': 2234, 'unstick': 6} |
| sub_011 | asteroid_capitalist | 2036 | 0.05 / 0.40 / 6.07 | 0.05 / 0.40 | 0 | 0.0 | 0.123 | 1.0 | {'opening': 17, 'act': 392, 'ctl': 1623, 'commit': 4} |
| sub_011 | blarglike | 2597 | 0.06 / 0.36 / 2.26 | 0.06 / 0.36 | 0 | 0.654 | 0.92 | 0.999 | {'opening': 5, 'act': 150, 'commit': 96, 'repeat': 6, 'unstick': 35, 'turn': 31, 'turn-wait': 2274} |
| sub_011 | cavebots | 1156 | 0.38 / 0.63 / 2.22 | 0.38 / 0.63 | 0 | 0.027 | 0.281 | 1.0 | {'opening': 18, 'act': 799, 'repeat': 1, 'commit': 312, 'unstick': 26} |
| sub_011 | off_line | 2361 | 0.03 / 0.29 / 4.09 | 0.03 / 0.29 | 0 | 0.014 | 0.549 | 1.0 | {'opening': 57, 'act': 536, 'commit': 15, 'ctl': 1718, 'unstick': 35} |
| sub_012 | asteroid_capitalist | 2999 | 0.05 / 0.05 / 0.10 | 0.05 / 0.05 | 0 | 0.0 | 0.003 | 1.0 | {'opening': 17, 'no-model': 2982} |
| sub_012 | blarglike | 2998 | 0.07 / 0.07 / 0.13 | 0.07 / 0.07 | 0 | 0.718 | 0.001 | 1.0 | {'opening': 5, 'no-model': 2993} |
| sub_012 | cavebots | 2999 | 0.05 / 0.06 / 0.11 | 0.05 / 0.06 | 0 | 0.014 | 0.001 | 1.0 | {'opening': 8, 'no-model': 2991} |
| sub_012 | off_line | 2999 | 0.03 / 0.04 / 0.07 | 0.03 / 0.04 | 0 | 0.147 | 0.003 | 1.0 | {'opening': 13, 'no-model': 2986} |
| sub_014 | asteroid_capitalist | 2350 | 0.05 / 0.40 / 6.41 | 0.05 / 0.40 | 0 | 0.0 | 0.04 | 1.0 | {'opening': 17, 'act': 260, 'commit': 55, 'ctl': 2017, 'repeat': 1} |
| sub_014 | blarglike | 1441 | 0.07 / 0.67 / 4.37 | 0.07 / 0.67 | 0 | 0.297 | 0.595 | 0.996 | {'opening': 5, 'act': 559, 'unstick': 72, 'commit': 795, 'repeat': 10} |
| sub_014 | cavebots | 1172 | 0.35 / 0.68 / 4.04 | 0.35 / 0.68 | 0 | 0.044 | 0.257 | 1.0 | {'opening': 20, 'act': 847, 'unstick': 27, 'commit': 277, 'repeat': 1} |
| sub_014 | off_line | 1972 | 0.04 / 0.32 / 4.27 | 0.04 / 0.32 | 0 | 0.083 | 0.341 | 1.0 | {'opening': 65, 'act': 870, 'commit': 92, 'ctl': 870, 'unstick': 75} |
| sub_015 | asteroid_capitalist | 2578 | 0.05 / 0.35 / 6.23 | 0.05 / 0.35 | 0 | 0.0 | 0.061 | 1.0 | {'opening': 17, 'act': 167, 'commit': 28, 'ctl': 2366} |
| sub_015 | blarglike | 1995 | 0.06 / 0.53 / 4.18 | 0.06 / 0.53 | 0 | 0.493 | 0.799 | 1.0 | {'opening': 5, 'act': 387, 'unstick': 36, 'commit': 333, 'turn': 17, 'turn-wait': 1215, 'repeat': 2} |
| sub_015 | cavebots | 1169 | 0.37 / 0.65 / 3.53 | 0.37 / 0.65 | 0 | 0.081 | 0.271 | 1.0 | {'opening': 34, 'act': 814, 'commit': 298, 'unstick': 23} |
| sub_015 | off_line | 2524 | 0.04 / 0.30 / 4.03 | 0.04 / 0.30 | 0 | 0.033 | 0.474 | 1.0 | {'opening': 46, 'act': 341, 'repeat': 5, 'commit': 20, 'ctl': 2094, 'unstick': 18} |
