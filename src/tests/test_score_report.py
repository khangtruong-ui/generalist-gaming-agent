import json
from pathlib import Path

import score_report as sr


def mk(tmp_path, name, scores, scored=True):
    d = tmp_path / name / "eval"
    d.mkdir(parents=True)
    games = [{"game": g, "score": s, "raw_best": 1.0, "scored": scored} for g, s in scores.items()]
    (d / "summary.json").write_text(json.dumps({"games": games}))
    return tmp_path / name


def test_unscored_games_are_left_out_and_compare_pairs_by_game(tmp_path):
    a = mk(tmp_path, "a", {"g1": 0.5, "g2": 0.3, "g3": 0.4, "g4": 0.2})
    b = mk(tmp_path, "b", {"g1": 0.4, "g2": 0.3, "g3": 0.1, "g4": 0.2, "g5": 0.9})
    u = tmp_path / "u" / "eval"; u.mkdir(parents=True)
    (u / "summary.json").write_text(json.dumps({"games": [{"game": "asteroid_capitalist", "score": None}]}))
    assert sr.run_scores(u.parent) == {}
    r = sr.compare([a], [b])
    assert r["games"] == ["g1", "g2", "g3", "g4"] and abs(r["diff"] - 0.1) < 1e-9 and r["better"] == 2 and r["worse"] == 0


def test_verdict_says_noise_when_the_diff_is_below_the_run_spread(tmp_path):
    a1 = mk(tmp_path, "a1", {"g1": 0.5, "g2": 0.3, "g3": 0.4, "g4": 0.2})
    a2 = mk(tmp_path, "a2", {"g1": 0.2, "g2": 0.1, "g3": 0.2, "g4": 0.1})
    b = mk(tmp_path, "b", {"g1": 0.3, "g2": 0.2, "g3": 0.2, "g4": 0.2})
    r = sr.compare([a1, a2], [b])
    assert "not separable from noise" in r["verdict"] and r["run_spread_a"] > 0.15


def test_show_prints_mean(tmp_path):
    a = mk(tmp_path, "a", {"g1": 0.5, "g2": 0.3})
    assert "0.400" in sr.show([a])


def test_scores_are_recomputed_from_raw_with_current_references(tmp_path):
    import json
    import score_report as sr
    d = tmp_path / "r" / "eval"; d.mkdir(parents=True)
    # stored score 1.0 came from an old reference of 300; the manifest now says 500 -> 450 / 500
    (d / "summary.json").write_text(json.dumps({"games": [{"game": "paddle_breaker", "score": 1.0, "raw_best": 450, "scored": True},
                                                          {"game": "pair_match", "score": 0.0, "raw_best": None, "scored": True},
                                                          {"game": "off_line", "score": None, "scored": False}]}))
    got = sr.run_scores(tmp_path / "r")
    assert abs(got["paddle_breaker"] - 0.9) < 1e-9 and got["pair_match"] == 0.0 and "off_line" not in got
