| run | startup (s) | model ready | peak VRAM (MiB) | GPU util mean / p95 (%) | games ok | turns total | coach calls | notebook wall (min) |
| :-- | --: | :-: | --: | --: | --: | --: | --: | --: |
| sub_001 | 447.0 | True | 93303.0 | 63.4 / 97.0 | 4/4 | 9436 | 136 | 49.9 |
| sub_004 | 781.6 | True | 93383.0 | 54.0 / 97.0 | 4/4 | 8406 | 195 | 54.3 |
| sub_006 | 511.1 | True | 93443.0 | 65.7 / 99.0 | 4/4 | 7223 | 174 | 49.8 |
| sub_008 | 733.1 | True | 93323.0 | 58.7 / 97.0 | 4/4 | 8170 | 202 | 53.5 |
| sub_009 | 537.2 | True | 93343.0 | 62.2 / 99.0 | 4/4 | 7560 | 181 | 52.6 |
| sub_010 | 429.8 | True | 93325.0 | 63.1 / 98.0 | 4/4 | 7558 | 196 | 48.4 |

| run | game | turns | thought p50 / p95 / max (s) | wall_latency p50 / p95 (s) | refused | stuck | skip/wait | speed | modes |
| :-- | :-- | --: | :-- | :-- | --: | --: | --: | --: | :-- |
| sub_001 | asteroid_capitalist | 1887 | 0.05 / 0.45 / 6.25 | 0.06 / 0.46 | 0 | 0.0 | 0.426 | 1.0 | {'opening': 17, 'act': 437, 'commit': 427, 'ctl': 1006} |
| sub_001 | blarglike | 2248 | 0.07 / 0.51 / 4.99 | 0.07 / 0.51 | 0 | 0.347 | 0.378 | 0.888 | {'opening': 5, 'act': 256, 'repeat': 9, 'commit': 311, 'unstick': 33, 'turn': 4, 'turn-wait': 481, 'ctl': 1149} |
| sub_001 | cavebots | 2650 | 0.06 / 0.31 / 4.14 | 0.06 / 0.31 | 0 | 0.012 | 0.079 | 1.0 | {'opening': 14, 'act': 184, 'commit': 5, 'ctl': 2421, 'unstick': 26} |
| sub_001 | off_line | 2651 | 0.04 / 0.27 / 1.96 | 0.04 / 0.27 | 0 | 0.009 | 0.206 | 1.0 | {'opening': 28, 'act': 311, 'commit': 11, 'ctl': 2271, 'unstick': 30} |
| sub_004 | asteroid_capitalist | 2344 | 0.05 / 0.46 / 9.59 | 0.05 / 0.46 | 0 | 0.0 | 0.173 | 1.0 | {'opening': 17, 'no-model': 109, 'act': 227, 'commit': 76, 'ctl': 1913, 'repeat': 2} |
| sub_004 | blarglike | 2653 | 0.06 / 0.15 / 3.71 | 0.06 / 0.15 | 0 | 0.65 | 0.94 | 0.998 | {'opening': 5, 'act': 106, 'repeat': 5, 'unstick': 27, 'commit': 73, 'turn': 30, 'turn-wait': 2407} |
| sub_004 | cavebots | 1287 | 0.39 / 0.68 / 3.12 | 0.39 / 0.68 | 0 | 0.086 | 0.458 | 1.0 | {'opening': 14, 'act': 664, 'commit': 575, 'unstick': 30, 'repeat': 4} |
| sub_004 | off_line | 2122 | 0.03 / 0.40 / 4.00 | 0.03 / 0.40 | 0 | 0.022 | 0.158 | 1.0 | {'opening': 98, 'act': 509, 'repeat': 18, 'commit': 175, 'ctl': 1254, 'unstick': 68} |
| sub_006 | asteroid_capitalist | 2335 | 0.05 / 0.43 / 6.23 | 0.06 / 0.43 | 0 | 0.0 | 0.107 | 1.0 | {'opening': 17, 'act': 249, 'commit': 94, 'ctl': 1972, 'unstick': 3} |
| sub_006 | blarglike | 2026 | 0.06 / 0.50 / 4.81 | 0.06 / 0.50 | 0 | 0.498 | 0.794 | 0.997 | {'opening': 5, 'act': 359, 'commit': 397, 'repeat': 7, 'unstick': 60, 'turn': 15, 'turn-wait': 1183} |
| sub_006 | cavebots | 1164 | 0.37 / 0.59 / 4.57 | 0.37 / 0.59 | 0 | 0.047 | 0.265 | 1.0 | {'opening': 17, 'act': 800, 'unstick': 48, 'commit': 272, 'turn': 1, 'turn-wait': 25, 'repeat': 1} |
| sub_006 | off_line | 1698 | 0.22 / 0.37 / 4.10 | 0.22 / 0.36 | 0 | 0.105 | 0.259 | 1.0 | {'opening': 150, 'act': 925, 'repeat': 6, 'commit': 116, 'ctl': 435, 'unstick': 66} |
| sub_008 | asteroid_capitalist | 2085 | 0.05 / 0.45 / 6.26 | 0.05 / 0.45 | 0 | 0.0 | 0.194 | 1.0 | {'opening': 17, 'act': 397, 'commit': 182, 'ctl': 1489} |
| sub_008 | blarglike | 2360 | 0.06 / 0.41 / 2.11 | 0.06 / 0.41 | 0 | 0.574 | 0.858 | 0.997 | {'opening': 5, 'act': 272, 'commit': 109, 'repeat': 1, 'unstick': 44, 'turn': 38, 'turn-wait': 1890, 'turn-abort': 1} |
| sub_008 | cavebots | 1061 | 0.40 / 0.58 / 2.82 | 0.40 / 0.58 | 0 | 0.03 | 0.178 | 1.0 | {'opening': 8, 'act': 866, 'commit': 179, 'unstick': 8} |
| sub_008 | off_line | 2664 | 0.03 / 0.27 / 2.77 | 0.03 / 0.27 | 0 | 0.036 | 0.103 | 1.0 | {'opening': 19, 'act': 301, 'ctl': 2238, 'commit': 98, 'unstick': 7, 'repeat': 1} |
| sub_009 | asteroid_capitalist | 2494 | 0.05 / 0.35 / 6.16 | 0.05 / 0.35 | 0 | 0.0 | 0.208 | 1.0 | {'opening': 17, 'act': 200, 'ctl': 2242, 'commit': 35} |
| sub_009 | blarglike | 2033 | 0.07 / 0.49 / 3.97 | 0.07 / 0.49 | 0 | 0.461 | 0.306 | 0.801 | {'opening': 5, 'act': 370, 'commit': 161, 'repeat': 9, 'turn': 3, 'turn-wait': 429, 'ctl': 1056} |
| sub_009 | cavebots | 1054 | 0.38 / 0.58 / 4.78 | 0.38 / 0.58 | 0 | 0.104 | 0.122 | 1.0 | {'opening': 12, 'act': 882, 'unstick': 40, 'commit': 14, 'repeat': 2, 'turn': 3, 'turn-wait': 101} |
| sub_009 | off_line | 1979 | 0.04 / 0.33 / 4.02 | 0.04 / 0.33 | 0 | 0.033 | 0.454 | 1.0 | {'opening': 43, 'act': 810, 'commit': 94, 'repeat': 1, 'ctl': 995, 'unstick': 36} |
| sub_010 | asteroid_capitalist | 2205 | 0.05 / 0.43 / 6.07 | 0.05 / 0.43 | 0 | 0.0 | 0.159 | 1.0 | {'opening': 17, 'act': 310, 'commit': 112, 'ctl': 1766} |
| sub_010 | blarglike | 1856 | 0.06 / 0.50 / 4.39 | 0.06 / 0.50 | 0 | 0.503 | 0.732 | 0.997 | {'opening': 5, 'act': 439, 'repeat': 8, 'turn': 15, 'turn-wait': 1158, 'turn-abort': 1, 'commit': 154, 'unstick': 76} |
| sub_010 | cavebots | 1206 | 0.35 / 0.60 / 2.03 | 0.35 / 0.60 | 0 | 0.032 | 0.293 | 1.0 | {'opening': 11, 'act': 825, 'unstick': 28, 'commit': 342} |
| sub_010 | off_line | 2291 | 0.04 / 0.31 / 2.45 | 0.04 / 0.30 | 0 | 0.01 | 0.451 | 1.0 | {'opening': 48, 'act': 606, 'ctl': 1570, 'commit': 17, 'unstick': 50} |
