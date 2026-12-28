import argparse
import json
import os
import uuid
from pathlib import Path
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from agents import build

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
TECH = {1:"Dev", 2:"Ira", 3:"Kabir"}
NAMES = dict(enumerate("Anu Bala Chetan Dia Esha Farah Gita Hari Isha Jai Kavya Lalit Mona Neel".split(),1))
SLOTS = ("09","11","13","15")
ORIGINAL = dict(zip((1,2,9,4,5,6,7,8,3,10), [(t,h) for h in SLOTS for t in TECH]))
WAIT = {11:"13",12:"15",13:"11",14:"13"}
CASES = [
    ("7",""), ("",""), ("1","Actually, I will not be home"),
    ("1","Come sometime after lunch, maybe"),
    ("3","AC leaking, near Metro gate, 9 am"),
    ("1","There is a burning smell from the appliance"),
    ("1","How much will the repair cost?"),
    ("1","Do not call me again"),
    ("1","फ्रिज ठंडा नहीं करता, मंदिर के पास, सुबह 9 बजे"), ("2","")
]


def simulate(cases=CASES, live=False, blocked=()):
    graph = build(live)
    # Start with every old reservation held. Offer only unoccupied capacity.
    occupied = {place:i for i,place in ORIGINAL.items()}
    released, calls, roster = [], [], []
    for i,(key,msg) in enumerate(cases,1):
        old = ORIGINAL[i]
        options = [old] + [(t,h) for h in SLOTS for t in TECH if (t,h) not in occupied]
        if i in blocked:
            r = dict(customer=i, human=True, suppress=True, action="review",
                     reason="Existing opt-out. No call placed.", transcript=[])
        else:
            r = graph.invoke(dict(customer=i,key=key,text=msg,original=old[1],
                                  available=sorted({h for _,h in options})),
                             config={"run_name":f"Repair visit {i:02}"})
            r["transcript"].append(r["reason"])
        calls.append(r)
        action = r["action"]
        new = old
        if action == "book":
            new = next(p for p in options if p[1] == r["details"]["slot"])
        if action in ("cancel","release") or new != old:
            del occupied[old]
            released.append(old)
        if action in ("book","review"):
            occupied[new] = i
            roster.append((*new,i,action,r["reason"]))
    for i,h in WAIT.items():
        place = next((p for p in released if p[1]==h and p not in occupied),None)
        if place and i not in blocked:
            occupied[place] = i
            roster.append((*place,i,"standby","First eligible waitlist match with prior consent."))
    return calls, sorted(roster)


def persist(day, run, live):
    import psycopg
    from psycopg.types.json import Jsonb
    from pymongo import MongoClient
    with MongoClient(os.environ["MONGO_URI"],serverSelectionTimeoutMS=4000) as mongo:
        mongo.admin.command("ping")
        with psycopg.connect(os.environ["POSTGRES_DSN"]) as conn:
            cur = conn.cursor()
            cur.execute((ROOT/"schema.sql").read_text())
            cur.execute("SELECT pg_advisory_xact_lock(456901)")
            cur.executemany("INSERT INTO customers(id,name) VALUES(%s,%s) ON CONFLICT DO NOTHING",NAMES.items())
            cur.executemany("INSERT INTO technicians VALUES(%s,%s) ON CONFLICT DO NOTHING",TECH.items())
            cur.executemany("INSERT INTO visits VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                            [(day,i,*p) for i,p in ORIGINAL.items()])
            cur.executemany("INSERT INTO waiting_list VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                            [(day,i,i-10,h) for i,h in WAIT.items()])
            blocked = {row[0] for row in cur.execute("SELECT id FROM customers WHERE do_not_call")}
            calls, roster = simulate(live=live,blocked=blocked)
            for r in calls:
                if "key" in r:
                    cur.execute("INSERT INTO call_responses(run,customer,pressed,reply,transcript) VALUES(%s,%s,%s,%s,%s)",
                                (run,r["customer"],r["key"] or "NO_ANSWER",r["text"],Jsonb(r["transcript"])))
                if r["suppress"]:
                    cur.execute("UPDATE customers SET do_not_call=true WHERE id=%s",(r["customer"],))
            cur.execute("DELETE FROM schedule WHERE day=%s",(day,))
            cur.executemany("INSERT INTO schedule VALUES(%s,%s,%s,%s,%s,%s)",[(day,*row) for row in roster])
            print("SQL",cur.execute((ROOT/"schedule.sql").read_text()).fetchall())
        collection = mongo.repairs.calls
        collection.insert_many([dict(r,run=run,day=day) for r in calls])
        print("MongoDB",collection.find_one({"run":run,"human":True},{"_id":0}))
        print("Human count",collection.count_documents({"run":run,"human":True}))
        return calls,roster


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("db","live","chat"):
        parser.add_argument("--"+flag,action="store_true")
    args = parser.parse_args()
    if args.chat:
        from agents import MENU, ASK
        graph = build(args.live)
        key = input(MENU+" ").strip()
        msg = input(ASK+" ") if key in ("1","3") else ""
        row = graph.invoke(dict(customer=1,key=key,text=msg,original="09",available=list(SLOTS)))
        print(json.dumps(row,ensure_ascii=False,indent=2))
        raise SystemExit
    day = (datetime.now(timezone(timedelta(hours=5,minutes=30))).date()+timedelta(days=1)).isoformat()
    run = str(uuid.uuid4())
    calls, roster = persist(day,run,args.live) if args.db else simulate(live=args.live)
    for r in calls:
        print(r["customer"],r["action"],r["reason"])
    print(day, "IST | REVIEW = HOLD ONLY")
    for t,h,i,status,why in roster:
        print(f"{TECH[t]:8} {h}:00  {NAMES[i]:8} {status:8} {why}")
    folder = ROOT/"runs"
    folder.mkdir(exist_ok=True)
    (folder/f"{run}.json").write_text(json.dumps(dict(day=day,calls=calls,roster=roster),
                                                ensure_ascii=False,indent=2),encoding="utf8")
