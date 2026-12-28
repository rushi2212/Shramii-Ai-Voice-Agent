"""Record local LangChain callback events without contacting LangSmith."""
import json
import os
from pathlib import Path
os.environ["LANGSMITH_TRACING"] = "false"
from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
from agents import build


def summarize(run):
    return dict(name=run.name, id=str(run.id), start=run.start_time.isoformat(),
                end=run.end_time.isoformat() if run.end_time else None,
                error=run.error.splitlines()[0] if run.error else None,
                children=[summarize(child) for child in run.child_runs])


graph = build()
for label,text in [("success","Washer leaks, City Gate, 9 am"),("failure",None)]:
    cb = RunCollectorCallbackHandler()
    result = None
    try:
        result = graph.invoke(dict(customer=9,key="1",text=text,original="09",available=["09"]),
                              config={"callbacks":[cb],"run_name":"Mock repair "+label})
    except (AttributeError,TypeError):
        if label != "failure":
            raise
    trace = summarize(cb.traced_runs[0])
    assert bool(trace["error"]) == (label=="failure")
    Path(__file__).with_name(f"local-{label}.json").write_text(
        json.dumps(dict(input=text,result=result,trace=trace),indent=2,ensure_ascii=False),encoding="utf8")
    print(label,trace["error"] or result["action"])
