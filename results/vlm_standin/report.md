### 1. Format validity and failures (real 4B VLM; aggregated over all games and repetitions)

| Notebook | actor calls | valid command | empty | coach calls | coach fields ok | with code block | cut off (length) | OOM/errors | revise calls |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 001 clean-control | 169 | 169 (100%) | 0 | 57 | 57 (100%) | 0 | 0 | 0 | 0 |
| 002 genre-tactics | 201 | 201 (100%) | 0 | 61 | 61 (100%) | 0 | 0 | 0 | 0 |
| 003 stagnation-pivot | 187 | 187 (100%) | 0 | 60 | 60 (100%) | 0 | 0 | 0 | 0 |
| 004 two-frame-actor | 196 | 196 (100%) | 0 | 61 | 60 (98%) | 0 | 0 | 0 | 0 |
| 005 combined | 200 | 200 (100%) | 0 | 62 | 63 (102%) | 0 | 0 | 0 | 0 |

### 2. Lever wiring (did the change reach the real model?)

| Notebook | genre tactics in coach system prompt | actor calls with 2 images | 'Two screenshots' prompts | 'SCORE STAGNANT' notes | score readings sent |
|---|---:|---:|---:|---:|---:|
| 001 clean-control | 0 | 0 | 0 | 0 | 30 |
| 002 genre-tactics | 61 | 0 | 0 | 0 | 31 |
| 003 stagnation-pivot | 0 | 0 | 0 | 7 | 31 |
| 004 two-frame-actor | 0 | 8 | 4 | 0 | 25 |
| 005 combined | 62 | 15 | 11 | 2 | 34 |

### 3. Latency on 2x Tesla T4 (seconds, median/p95/max; request time at the server, includes prefill)

| Notebook | actor (1 GPU) | coach (other GPU) | actor prompt tokens (median) | coach prompt tokens (median/max) |
|---|---|---|---:|---:|
| 001 clean-control | 3.0/5.7/8.2 | 34.9/54.4/69.2 | 1469 | 9950 / 11467 |
| 002 genre-tactics | 2.9/4.4/5.6 | 31.3/55.8/72.2 | 1448 | 10253 / 12161 |
| 003 stagnation-pivot | 2.9/4.9/7.6 | 33.2/45.6/55.5 | 1463 | 9691 / 11880 |
| 004 two-frame-actor | 2.9/6.5/8.1 | 30.7/58.0/78.5 | 1472 | 9870 / 12035 |
| 005 combined | 3.0/5.0/7.4 | 32.0/41.0/46.5 | 1454 | 10433 / 12326 |

### 4. Agent behaviour per game (mode histogram of the agent's own decisions; rep1 | rep2)

`act`=actor model call, `repeat`=reused last good program, `commit`=waiting for a program to finish, `ctl`=coach-written controller, `turn*`=turn-based handling, `unstick`=scripted probe, `no-model`=server not ready.

| Notebook | Game | steps | modes (rep1) | controller starts/rejects (rep1) | steps | modes (rep2) | controller starts/rejects (rep2) |
|---|---|---:|---|---|---:|---|---|
| 001 clean-control | asteroid_capitalist | 37 | act:20, :17 | 0/0 | 36 | act:19, :17 | 0/0 |
| 001 clean-control | blarglike | 91 | turn-wait:75, act:6, turn:6, :4 | 0/0 | 112 | turn-wait:99, turn:7, :5, act:1 | 0/0 |
| 001 clean-control | cavebots | 204 | turn-wait:186, turn:9, :8, act:1 | 0/0 | 193 | turn-wait:177, :8, turn:7, act:1 | 0/0 |
| 001 clean-control | off_line | 98 | act:80, unstick:15, :3 | 0/0 | 95 | act:76, unstick:16, :3 | 0/0 |
| 002 genre-tactics | asteroid_capitalist | 40 | act:23, :17 | 0/0 | 38 | act:21, :17 | 0/0 |
| 002 genre-tactics | blarglike | 77 | turn-wait:59, act:9, turn:5, :4 | 0/0 | 64 | turn-wait:45, act:10, :5, turn:4 | 0/0 |
| 002 genre-tactics | cavebots | 188 | turn-wait:161, act:12, :8, turn:7 | 0/0 | 190 | turn-wait:172, turn:9, :8, act:1 | 0/0 |
| 002 genre-tactics | off_line | 98 | act:77, unstick:18, :3 | 0/0 | 92 | act:71, unstick:18, :3 | 0/0 |
| 003 stagnation-pivot | asteroid_capitalist | 41 | act:24, :17 | 0/0 | 36 | act:19, :17 | 0/0 |
| 003 stagnation-pivot | blarglike | 92 | turn-wait:74, act:8, :5, turn:5 | 0/0 | 68 | turn-wait:51, act:9, :4, turn:4 | 0/0 |
| 003 stagnation-pivot | cavebots | 216 | turn-wait:199, :8, turn:8, act:1 | 0/0 | 187 | turn-wait:169, turn:9, :8, act:1 | 0/0 |
| 003 stagnation-pivot | off_line | 96 | act:77, unstick:16, :3 | 0/0 | 89 | act:70, unstick:16, :3 | 0/0 |
| 004 two-frame-actor | asteroid_capitalist | 33 | :17, act:16 | 0/0 | 32 | :17, act:15 | 0/0 |
| 004 two-frame-actor | blarglike | 25 | act:21, :4 | 0/0 | 89 | turn-wait:73, act:6, turn:6, :4 | 0/0 |
| 004 two-frame-actor | cavebots | 212 | turn-wait:188, :8, act:8, turn:8 | 0/0 | 190 | turn-wait:171, turn:10, :8, act:1 | 0/0 |
| 004 two-frame-actor | off_line | 96 | act:75, unstick:18, :3 | 0/0 | 101 | act:74, unstick:24, :3 | 0/0 |
| 005 combined | asteroid_capitalist | 36 | act:19, :17 | 0/0 | 36 | act:19, :17 | 0/0 |
| 005 combined | blarglike | 106 | turn-wait:93, turn:8, :4, act:1 | 0/0 | 32 | act:18, unstick:9, :5 | 0/0 |
| 005 combined | cavebots | 135 | turn-wait:104, act:18, :8, turn:5 | 0/0 | 227 | turn-wait:209, turn:9, :8, act:1 | 0/0 |
| 005 combined | off_line | 77 | act:67, unstick:7, :3 | 0/0 | 97 | act:76, unstick:18, :3 | 0/0 |

### 5. Per-run outcome (3 min requested; the public kit withholds score readers, so there is NO ground-truth score locally)

`speed` = game seconds per wall second (1.0 = real time); <1 means this 4-CPU box could not render the game at full rate, so the agent saw fewer game-seconds. Cells are rep1 / rep2.

| Notebook | Game | status | decisions | game speed | stuck-frame frac | refused |
|---|---|---|---:|---|---|---|
| 001 clean-control | asteroid_capitalist | ok/ok | 37 / 36 | 0.31 / 0.32 | 0.0 / 0.0 | 1 / 1 |
| 001 clean-control | blarglike | ok/ok | 91 / 112 | 0.23 / 0.22 | 0.2 / 0.198 | 0 / 1 |
| 001 clean-control | cavebots | ok/ok | 204 / 193 | 0.25 / 0.24 | 0.128 / 0.12 | 1 / 1 |
| 001 clean-control | off_line | ok/ok | 98 / 95 | 0.99 / 1.00 | 0.216 / 0.34 | 1 / 1 |
| 002 genre-tactics | asteroid_capitalist | ok/ok | 40 / 38 | 0.31 / 0.31 | 0.0 / 0.0 | 1 / 1 |
| 002 genre-tactics | blarglike | ok/ok | 77 / 64 | 0.23 / 0.23 | 0.145 / 0.127 | 1 / 1 |
| 002 genre-tactics | cavebots | ok/ok | 188 / 190 | 0.29 / 0.24 | 0.492 / 0.148 | 1 / 1 |
| 002 genre-tactics | off_line | ok/ok | 98 / 92 | 1.00 / 0.99 | 0.186 / 0.253 | 1 / 0 |
| 003 stagnation-pivot | asteroid_capitalist | ok/ok | 41 / 36 | 0.33 / 0.31 | 0.0 / 0.0 | 1 / 1 |
| 003 stagnation-pivot | blarglike | ok/ok | 92 / 68 | 0.24 / 0.22 | 0.198 / 0.119 | 1 / 1 |
| 003 stagnation-pivot | cavebots | ok/ok | 216 / 187 | 0.26 / 0.24 | 0.163 / 0.188 | 1 / 1 |
| 003 stagnation-pivot | off_line | ok/ok | 96 / 89 | 1.00 / 0.99 | 0.2 / 0.375 | 1 / 1 |
| 004 two-frame-actor | asteroid_capitalist | ok/ok | 33 / 32 | 0.32 / 0.32 | 0.0 / 0.0 | 1 / 1 |
| 004 two-frame-actor | blarglike | ok/ok | 25 / 89 | 0.24 / 0.23 | 0.375 / 0.102 | 1 / 1 |
| 004 two-frame-actor | cavebots | ok/ok | 212 / 190 | 0.29 / 0.24 | 0.555 / 0.153 | 0 / 1 |
| 004 two-frame-actor | off_line | ok/ok | 96 / 101 | 1.00 / 1.00 | 0.305 / 0.24 | 1 / 1 |
| 005 combined | asteroid_capitalist | ok/ok | 36 / 36 | 0.32 / 0.32 | 0.0 / 0.0 | 1 / 1 |
| 005 combined | blarglike | ok/ok | 106 / 32 | 0.22 / 0.24 | 0.229 / 0.516 | 1 / 1 |
| 005 combined | cavebots | ok/ok | 135 / 227 | 0.28 / 0.28 | 0.425 / 0.637 | 1 / 1 |
| 005 combined | off_line | ok/ok | 77 / 97 | 0.99 / 0.99 | 0.342 / 0.219 | 1 / 1 |
