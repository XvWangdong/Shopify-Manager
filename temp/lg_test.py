from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

class S(TypedDict, total=False):
    x: int
    ok: bool

def gate(state):
    val = interrupt({"type":"confirm","x":state["x"]})
    return {"ok": bool(val)}

g = StateGraph(S)
g.add_node("gate", gate)
g.add_edge(START, "gate")
g.add_edge("gate", END)
app = g.compile(checkpointer=InMemorySaver())
cfg = {"configurable":{"thread_id":"t1"}}
r = app.invoke({"x":1}, config=cfg)
print("first", r, "keys", list(r.keys()))
r2 = app.invoke(Command(resume=True), config=cfg)
print("second", r2)
