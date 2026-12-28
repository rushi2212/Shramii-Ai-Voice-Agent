"""Publish two synthetic LangSmith traces after checking workspace access."""
import asyncio
import os
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
PROJECT = os.getenv("LANGSMITH_PROJECT", "shramii-repairs")
ENDPOINT = os.getenv("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com").rstrip("/")


def check_access():
    key = os.getenv("LANGSMITH_API_KEY", "").strip()
    if not key:
        raise SystemExit("Set LANGSMITH_API_KEY in the project .env file.")
    headers = {"x-api-key": key}
    if os.getenv("LANGSMITH_WORKSPACE_ID"):
        headers["X-Tenant-Id"] = os.environ["LANGSMITH_WORKSPACE_ID"]
    try:
        response = requests.get(ENDPOINT + "/sessions", headers=headers,
                                params={"limit": 1}, timeout=10, allow_redirects=False)
    except requests.RequestException:
        raise SystemExit("Could not reach LangSmith. Check LANGSMITH_ENDPOINT and your connection.") from None
    if response.status_code in (401, 403):
        raise SystemExit(
            f"LangSmith denied project access (HTTP {response.status_code}) at {ENDPOINT}.\n"
            "Check the signed-in workspace region and LANGSMITH_ENDPOINT. "
            "Use a valid key from that workspace with project read and trace write access.\n"
            "No traces were uploaded."
        )
    if response.status_code != 200:
        raise SystemExit(f"Project check failed (HTTP {response.status_code}). Verify LANGSMITH_ENDPOINT.")


async def wait_for_run(client, rid):
    from langsmith.utils import LangSmithNotFoundError

    project = None
    for _ in range(20):
        await asyncio.sleep(1)
        try:
            if project is None:
                project = await client.aread_project(project_name=PROJECT)
            run = await client.runs.retrieve(
                str(rid), project_id=str(project.id), selects=["ID", "END_TIME", "ERROR"]
            )
            if run.end_time:
                return run
        except Exception as exc:
            if not isinstance(exc, LangSmithNotFoundError) and getattr(exc, "status_code", None) != 404:
                raise
    raise SystemExit(f"Run {rid} did not appear in {PROJECT}. Check trace write permissions.")


async def publish():
    from langsmith import Client, tracing_context
    from agents import build

    client = Client(api_url=ENDPOINT)
    graph = build()
    links = []
    with tracing_context(enabled=True, client=client, project_name=PROJECT):
        for label, reply in [("success", "Washer leaks, City Gate, 9 am"), ("failure", None)]:
            rid = uuid.uuid4()
            try:
                result = graph.invoke(
                    dict(customer=9, key="1", text=reply, original="09", available=["09"]),
                    config={"run_name": "Mock repair " + label, "run_id": rid},
                )
                if label != "success" or result["action"] != "book":
                    raise SystemExit("Unexpected graph result. No link created for this run.")
            except (TypeError, AttributeError):
                if label != "failure":
                    raise
            client.flush()
            run = await wait_for_run(client, rid)
            if bool(run.error) != (label == "failure"):
                raise SystemExit("Unexpected trace status. Check the run in LangSmith.")
            url = client.share_run(rid)
            links.append(f"- [{label.title()}]({url})")
            print(label, url)
    (ROOT / "TRACES.md").write_text("# LangSmith mock runs\n\n" + "\n".join(links) + "\n", encoding="utf8")


if __name__ == "__main__":
    check_access()
    asyncio.run(publish())
