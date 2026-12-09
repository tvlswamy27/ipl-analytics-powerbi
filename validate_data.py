"""Data checks for the IPL dataset and reference values for the Power BI measures.

Run:  python validate_data.py
Every check prints PASS/FAIL; the reference values at the end are what the
dashboard should show with no filters (super overs excluded, as in the model).
"""
import pandas as pd

D = "data/"
balls = pd.read_csv(D + "ball_by_ball_data.csv", low_memory=False)
matches = pd.read_csv(D + "ipl_matches_data.csv")
players = pd.read_csv(D + "players-data-updated.csv")
teams = pd.read_csv(D + "teams_data.csv")
for c in ["is_wicket", "is_wide_ball", "is_no_ball", "is_super_over"]:
    balls[c] = balls[c].astype(str) == "True"

checks = []
def check(name, ok):
    checks.append(ok)
    print(("PASS " if ok else "FAIL ") + name)

check("match_id is unique", matches.match_id.is_unique)
check("every delivery belongs to a known match", balls.match_id.isin(matches.match_id).all())
check("every match has deliveries", matches.match_id.isin(balls.match_id).all())
names = set(players.player_name)
for col in ["batter", "bowler", "non_striker"]:
    check(f"every {col} exists in players", balls[col].isin(names).all())
check("every dismissed player exists in players", balls.player_out.dropna().isin(names).all())
team_ids = set(teams.team_id)
for col in ["team1", "team2", "toss_winner"]:
    check(f"{col} is a known team", matches[col].isin(team_ids).all())
wins = matches[matches.result == "win"]
check("winner of a decided match played in it",
      ((wins.match_winner == wins.team1) | (wins.match_winner == wins.team2)).all())
check("over_number within 0-19", balls.over_number.between(0, 19).all())
check("total_runs = batter_runs + extras", (balls.total_runs == balls.batter_runs + balls.extras).all())
nr = matches[matches.result == "no result"]
print(f"NOTE {len(nr)} no-result matches carry a match_winner in the CSV; the model blanks it.")
print(f"NOTE {matches.venue.nunique()} raw venue names; the model merges them into one name per ground.")

# --- reference values (no filters) ---------------------------------------------
b = balls[~balls.is_super_over]
m = matches.copy()
m.loc[m.result == "no result", "match_winner"] = None
not_bowler = ["run out", "retired hurt", "retired out", "obstructing the field"]
print("\nReference values")
print("  matches:", len(m), "| runs:", b.total_runs.sum(),
      "| wickets fallen:", (b.is_wicket & (b.wicket_kind != "retired hurt")).sum())
bw = b[b.is_wicket & ~b.wicket_kind.isin(not_bowler)].groupby("bowler").size().nlargest(3)
print("  top bowler wickets:", bw.to_dict())
k = b[b.batter == "V Kohli"]
outs = b[(b.player_out == "V Kohli") & b.is_wicket & (b.wicket_kind != "retired hurt")]
print(f"  V Kohli: {k.batter_runs.sum()} runs, average {k.batter_runs.sum() / len(outs):.2f}, "
      f"strike rate {k.batter_runs.sum() / (~k.is_wide_ball).sum() * 100:.2f}")
# --- what each page should show with no slicers selected ------------------------
VENUE_MAP = {"Feroz Shah Kotla": "Arun Jaitley Stadium", "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium",
             "Sardar Patel Stadium": "Narendra Modi Stadium",
             "Punjab Cricket Association Stadium": "Punjab Cricket Association IS Bindra Stadium",
             "Zayed Cricket Stadium": "Sheikh Zayed Stadium",
             "Subrata Roy Sahara Stadium": "Maharashtra Cricket Association Stadium"}
m["venue_clean"] = m.venue.map(lambda v: VENUE_MAP.get(v.split(",")[0].strip(), v.split(",")[0].strip()))
done = m[m.result != "no result"]
legal = (~b.is_wide_ball & ~b.is_no_ball).sum()
fallen = (b.is_wicket & (b.wicket_kind != "retired hurt")).sum()
inn = b[b.match_id.isin(done.match_id)].groupby(["innings", "match_id"]).total_runs.sum()
bf = done.apply(lambda r: r.toss_winner if r.toss_decision == "bat" else (r.team2 if r.team1 == r.toss_winner else r.team1), axis=1)
print("\nExpected KPI values (no slicers)")
print(f"  Season Story : matches {len(m)}, runs {b.total_runs.sum():,}, wickets {fallen:,}, "
      f"run rate {b.total_runs.sum() / legal * 6:.2f}, avg 1st inns {inn[1].mean():.1f}, avg 2nd inns {inn[2].mean():.1f}")
print(f"  Venues       : {m.venue_clean.nunique()} grounds, toss winner won {(done.match_winner == done.toss_winner).mean():.1%}, "
      f"batting first won {(done.match_winner == bf).mean():.1%}")
print(f"  Ball-by-Ball : legal balls {legal:,}, a wicket every {legal / fallen:.1f} balls, "
      f"wides {b.is_wide_ball.sum():,}, no-balls {b.is_no_ball.sum():,}")
for name, tid in [("Mumbai Indians", 3), ("Chennai Super Kings", 129)]:
    t = done[(done.team1 == tid) | (done.team2 == tid)]
    won = (t.match_winner == tid).sum()
    tbf = t[t.apply(lambda r: (r.toss_winner == tid) == (r.toss_decision == "bat"), axis=1)]
    print(f"  Team Room ({name}): won {won} of {len(t)} ({won / len(t):.1%}), "
          f"batting first {(tbf.match_winner == tid).mean():.1%}")
print(f"\n{sum(checks)}/{len(checks)} checks passed")
