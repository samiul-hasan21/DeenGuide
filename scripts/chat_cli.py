"""Terminal chat (no Gradio) - best way to debug the graph. Memory persists per --thread.
    python -m scripts.chat_cli --thread demo1
"""
import argparse
import uuid
from langchain_core.messages import HumanMessage
from deenguide import config
from deenguide.graph import build_chat_graph
from deenguide.persistence import sqlite_checkpointer

ap = argparse.ArgumentParser()
ap.add_argument("--thread", default=str(uuid.uuid4())[:8])
a = ap.parse_args()
graph = build_chat_graph(sqlite_checkpointer(config.CHAT_DB))
print(f"thread={a.thread}  (Ctrl+C to quit)")
while True:
    q = input("\nYou: ").strip()
    if q:
        cfg = {"configurable": {"thread_id": a.thread}, "run_name": "deenguide_chat",
               "tags": ["cli"], "metadata": {"thread_id": a.thread}}
        print("\n" + graph.invoke({"question": q, "messages": [HumanMessage(q)]}, cfg)["final_text"])
