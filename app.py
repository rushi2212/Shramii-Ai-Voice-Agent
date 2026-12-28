"""Local operations console for the synthetic repair campaign."""
import json
import math
import os
import unittest
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import streamlit as st
from agents import MENU, ASK, REPLIES, FAQ
from demo import CASES, NAMES, TECH, WAIT, ORIGINAL, SLOTS, simulate

st.set_page_config(page_title="Shramii · Repair operations", page_icon="📞", layout="wide")
ROOT = Path(__file__).parent
st.html("<style>" + (ROOT / "dashboard.css").read_text(encoding="utf8") + "</style>")
s = st.session_state
day = datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(days=1)
pages = {"Overview":"dashboard", "Call simulator":"call", "Schedule":"calendar_month",
         "Waiting list":"groups", "Human review":"support_agent", "Test cases":"fact_check",
         "Database":"database", "Knowledge base":"menu_book"}
labels = {"review":"On hold", "book":"Confirmed", "release":"Released",
          "cancel":"Cancelled", "standby":"Replacement"}
colors = {"review":"amber", "book":"green", "release":"blue", "cancel":"red", "standby":"purple"}
icons = [
    "M5 5h14v16H5z M8 3v4 M16 3v4 M5 10h14 M9 14h2 M14 14h1 M9 17h2",
    "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8 12l3 3 5-6",
    "M4 14v-3a8 8 0 0 1 16 0v5q0 4-6 4 M4 11h3v6H4z M20 11h-3v6h3 M12 20h2",
    "M4 8h15l-4-4 M20 16H5l4 4"
]


def refresh(cases, live=False):
    calls, roster = simulate(cases, live=live)
    s.calls, s.roster, s.cases = calls, roster, list(cases)
    s.mode = "Groq" if live else "Offline"


if "cases" not in s:
    refresh(CASES)
    s.page = "Overview"
    s.selected = 1


def navigate(page):
    s.page = page
    st.rerun()


def badge(text, color):
    return f'<span class="badge {color}">{escape(text)}</span>'


def status(r):
    if r.get("reason","").startswith("Urgent"):
        return badge("Urgent", "red")
    if r.get("suppress"):
        return badge("Opted out", "purple")
    return badge(labels[r["action"]], colors[r["action"]])


def person(i):
    tone = ["purple","blue","green","amber","red"][(i-1)%5]
    return f'<div class="person"><span class="avatar {tone}">{NAMES[i][0]}</span>{NAMES[i]}</div>'


def table(headers, rows):
    head = "".join(f"<th>{h}</th>" for h in headers)
    body = "".join("<tr>"+"".join(f"<td>{v}</td>" for v in row)+"</tr>" for row in rows)
    st.html(f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>')


def section(title, extra=""):
    st.html(f'<div class="row"><div class="section">{title}</div>{extra}</div>')


def metrics():
    stats = [("Booked visits", len(s.calls), "purple"),
             ("Ready to dispatch", sum(r[3]!="review" for r in s.roster), "green"),
             ("Human review", sum(r["human"] for r in s.calls), "amber"),
             ("Replacements", sum(r[3]=="standby" for r in s.roster), "blue")]
    cards = ""
    for path,(title,value,color) in zip(icons,stats):
        svg = f'<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>'
        cards += f'<div class="stat"><span class="symbol {color}">{svg}</span><div><small>{title}</small><strong>{value}</strong></div></div>'
    st.markdown(f'<div class="stats">{cards}</div>', unsafe_allow_html=True)


def inspect_call(r):
    st.html(f'<div class="row">{person(r["customer"])}{status(r)}</div>')
    st.write(r["reason"])
    for n,line in enumerate(r["transcript"][:-1]):
        if n in (1,4):
            st.text("Customer  ·  "+line)
        else:
            st.text("Agent  ·  "+line)
    with st.expander("Structured JSON"):
        st.json(r)


def choose(label, options, key):
    return st.selectbox(label,options,format_func=lambda i:f"{NAMES[i]}  ·  {ORIGINAL[i][1]}:00  ·  {TECH[ORIGINAL[i][0]]}",key=key)


def apply_reply(i, key, msg, live):
    updated = s.cases.copy()
    updated[i-1] = (key,msg.strip())
    try:
        with st.spinner("Running the agents and rebuilding the roster…"):
            refresh(updated,live)
    except Exception:
        st.error("The run failed. Check your model configuration or switch to offline mode.")
        return
    s.history = s.get("history",[]) + [s.calls[i-1]]
    st.rerun()


def simulator():
    left,right = st.columns([1,1],gap="medium")
    with left, st.container(key="panelSimulation"):
        section("Simulate a response")
        i = choose("Original booking", list(range(1,11)), "selected")
        st.caption("Edit this fictional booking and replay the ten calls. No phone numbers are dialled.")
        st.write(MENU)
        key = st.radio("Customer choice",["1","2","3","7",""],
                       format_func=lambda x:{"1":"1 · Confirm","2":"2 · Cancel","3":"3 · Reschedule",
                                             "7":"7 · Wrong key","":"No answer"}[x],
                       horizontal=True,key=f"choice{i}")
        msg = ""
        if key in ("1","3"):
            st.info(REPLIES[key]+" "+ASK)
            examples = ["Custom reply","English","Hindi","Vague time","Urgent","Not home",
                        "Inspection fee","Repair cost","Opt out"]
            samples = ["",f"Washer leaks, City Gate, {'3 pm' if key=='3' else '9 am'}",
                       CASES[8][1],CASES[3][1],CASES[5][1],CASES[2][1],
                       "What is the inspection fee?",CASES[6][1],CASES[7][1]]
            example = st.selectbox("Try an example", examples,key=f"sample{i}{key}")
            msg = st.text_area("Customer reply",samples[examples.index(example)],
                               placeholder="AC leaking, near Metro gate, 3 pm",key=f"msg{i}{key}{example}")
            st.caption("Offline format — problem, landmark, time. Use 9 am, 11 am, 1 pm or 3 pm.")
        live = st.toggle("Use Groq for this batch",disabled=not bool(os.getenv("GROQ_API_KEY")))
        if live:
            st.caption("All eligible mock replies will be sent to Groq. Use fictional data only.")
        if st.button("Run simulation",type="primary",icon=":material/play_arrow:",use_container_width=True):
            apply_reply(i,key,msg,live)
    with right, st.container(key="panelOutcome"):
        section("Latest saved response",badge(s.mode,"purple"))
        inspect_call(s.calls[i-1])
        if s.get("history"):
            with st.expander("Session history"):
                st.json(s.history)


def overview():
    metrics()
    left,right = st.columns([1.85,1],gap="medium")
    with left, st.container(key="panelCalls"):
        section("Call activity",badge(f"{len(s.calls)} calls","purple"))
        filt = st.radio("Filter calls",["All calls","Ready","Human review","Cancelled"],horizontal=True,
                        label_visibility="collapsed")
        rows = []
        for r in s.calls:
            i = r["customer"]
            if not {"All calls":True,"Ready":r["action"]=="book","Human review":r["human"],
                    "Cancelled":r["action"]=="cancel"}[filt]:
                continue
            choice = {"1":"Confirm","2":"Cancel","3":"Reschedule","":"No answer","7":"Wrong key"}[r["key"]]
            rows.append((person(i),ORIGINAL[i][1]+":00",choice,status(r)))
        if rows:
            table(["Customer","Original slot","Response","Decision"],rows)
        else:
            st.caption("No matching calls.")
    with right:
        with st.container(key="panelStart"):
            wave = "".join(f'<i style="height:{int(4+38*abs(math.sin(n*.34)*math.sin(n*1.4)))}px"></i>' for n in range(52))
            st.html(f'<div class="banner"><div class="section">Call simulator</div><div class="muted">Hindi & English · Text mode</div><div class="wave">{wave}</div></div>')
            i = choose("Select customer",list(range(1,11)),"quick")
            if st.button("Open simulator",icon=":material/call:",type="primary",use_container_width=True):
                s.selected = i
                navigate("Call simulator")
        with st.container(key="panelTech"):
            section("Technicians")
            for t,name in TECH.items():
                jobs = [row for row in s.roster if row[0]==t]
                ready = sum(j[3]!="review" for j in jobs)
                bars = "".join(f'<i style="background:{color};height:6px;border-radius:6px;flex:1"></i>' for color in
                               ["#24b292"]*ready+["#f0b65b"]*(len(jobs)-ready)+["#e9ebf3"]*(4-len(jobs)))
                st.html(f'<div class="row"><b>{name}</b><span class="muted">{ready} ready · {len(jobs)-ready} held</span></div><div style="display:flex;gap:4px;margin-top:7px">{bars}</div>')
            if st.button("View schedule",icon=":material/calendar_month:",use_container_width=True):
                navigate("Schedule")


def schedule():
    with st.container(key="panelRoster"):
        section("Technician assignments")
        st.caption("Green and purple visits can be dispatched. Held slots remain reserved.")
        places = {(t,h):(i,a) for t,h,i,a,_ in s.roster}
        rows = []
        for h in SLOTS:
            row = [h+":00"]
            for t in TECH:
                if (t,h) in places:
                    i,a = places[t,h]
                    row.append(f"{NAMES[i]} &nbsp;"+badge(labels[a],colors[a]))
                else:
                    row.append("Available")
            rows.append(row)
        table(["Time (IST)",*TECH.values()],rows)
        for t,h,i,a,reason in s.roster:
            st.text(f"{h}:00  ·  {TECH[t]} / {NAMES[i]}  —  {reason}")


def database():
    st.caption("Read-only view. The session simulation stays separate from saved database runs.")
    pg,mg = st.tabs(["PostgreSQL","MongoDB"])
    with pg:
        st.code((ROOT/"schedule.sql").read_text(),language="sql")
        if st.button("Load tomorrow’s schedule"):
            import psycopg
            try:
                with psycopg.connect(os.environ["POSTGRES_DSN"],connect_timeout=4) as db:
                    cur = db.execute((ROOT/"schedule.sql").read_text())
                    st.dataframe([dict(zip([d.name for d in cur.description],row)) for row in cur.fetchall()])
            except Exception:
                st.warning("Schedule unavailable. Check POSTGRES_DSN and run python demo.py --db first.")
    with mg:
        st.code((ROOT/"humans.js").read_text(),language="javascript")
        if st.button("Load latest human cases"):
            from pymongo import MongoClient
            try:
                with MongoClient(os.environ["MONGO_URI"],serverSelectionTimeoutMS=3500) as db:
                    collection = db.repairs.calls
                    last = collection.find_one(sort=[("_id",-1)])
                    st.json(list(collection.find({"run":last["run"],"human":True},{"_id":0}))) if last else st.info("No saved calls.")
            except Exception:
                st.warning("Cases unavailable. Check MONGO_URI and run python demo.py --db first.")
    with st.expander("Recorded database demo"):
        st.text((ROOT/"database-demo.txt").read_text(encoding="utf8"))


with st.sidebar:
    bars = "".join(f'<i style="height:{h}px"></i>' for h in (8,17,26,15,8))
    st.html(f'<div class="brand"><div class="logo">{bars}</div>Shramii</div>')
    for page,icon in pages.items():
        if page in ("Overview","Test cases"):
            st.html('<div class="eyebrow">'+("WORKSPACE" if page=="Overview" else "TOOLS")+'</div>')
        if st.button(page,icon=f":material/{icon}:",key="nav"+icon,use_container_width=True,
                     type="primary" if s.page==page else "secondary"):
            navigate(page)
    st.divider()
    st.caption("Mock data · "+s.mode+" mode")
    st.download_button("Export JSON",json.dumps(dict(day=str(day),calls=s.calls,roster=s.roster,
                       history=s.get("history",[])),ensure_ascii=False,indent=2),
                       "repair-run.json","application/json",icon=":material/download:",use_container_width=True)
    if st.button("Reset demo",icon=":material/restart_alt:",use_container_width=True):
        s.clear()
        st.rerun()

subtitles = ["Tomorrow’s repair visits and call outcomes","Test a customer reply and inspect the agent decision",
             "Tomorrow’s visits by technician","Match released slots to customers in priority order",
             "Urgent cases and unresolved bookings","Check the eight scenarios and supporting logic",
             "Inspect saved records and queries","Approved answers for customer questions"]
st.html(f'<div class="title"><div><div class="head">{s.page}</div><div class="muted">{subtitles[list(pages).index(s.page)]}</div></div><div class="date">Tomorrow &nbsp; · &nbsp; {day:%d %b %Y}</div></div>')

if s.page == "Overview":
    overview()
elif s.page == "Call simulator":
    simulator()
elif s.page == "Schedule":
    schedule()
elif s.page == "Waiting list":
    with st.container(key="panelWait"):
        assigned = {i:TECH[t] for t,h,i,a,_ in s.roster if a=="standby"}
        table(["Priority","Customer","Accepted time","Technician","Status"],
              [(n,person(i),h+":00",assigned.get(i,"—"),badge("Assigned","green") if i in assigned else
                badge("Waiting","amber")) for n,(i,h) in enumerate(WAIT.items(),1)])
elif s.page == "Human review":
    pending = sorted([r for r in s.calls if r["human"]],key=lambda r:not r["reason"].startswith("Urgent"))
    if not pending:
        st.success("No pending cases.")
    for r in pending:
        with st.expander(NAMES[r["customer"]]+"  ·  "+r["reason"]):
            inspect_call(r)
elif s.page == "Test cases":
    import test_demo
    with st.container(key="panelTests"):
        section("Original mock scenarios")
        st.caption("Tests use the original fixtures, independent of your session changes.")
        if st.button("Run all tests",icon=":material/play_arrow:",type="primary"):
            result = unittest.TestResult()
            unittest.defaultTestLoader.loadTestsFromModule(test_demo).run(result)
            if result.wasSuccessful():
                st.success(f"All {result.testsRun} tests passed.")
            else:
                st.error(f"{len(result.failures)+len(result.errors)} failed")
                for case,detail in result.errors+result.failures:
                    st.code(detail)
        for i,r in enumerate(simulate()[0][:8],1):
            st.text(f"{i}. {r['text'] or r['key'] or 'No answer'}\n    {r['reason']}")
elif s.page == "Database":
    database()
else:
    for ref,terms,answer in FAQ:
        with st.container(key="panel"+ref):
            section(terms.split("|")[0].capitalize(),badge(ref,"purple"))
            st.write(answer)
            st.caption(terms.replace("|","  ·  "))
    st.info("Unknown prices and unsupported questions go to human review.")
