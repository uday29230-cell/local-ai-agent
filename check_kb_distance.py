import rag_pipeline
from eval_goals import GOALS
from eval_goals_heldout import GOALS as HELD

rows = []
for g in list(GOALS) + list(HELD):
    dist, doc = rag_pipeline.retrieve_top_chunk(g["goal"])
    rows.append((dist, g["id"], g["goal"]))

rows.sort()
for dist, gid, goal in rows:
    print(f"{dist:.3f}  {gid:>3}  {goal[:70]}")