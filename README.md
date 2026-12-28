# Shramii | Repair confirmation agent

## Open the web dashboard

Install the dependencies using the setup below. On Windows, double-click **Launch Dashboard.cmd** in this folder. Alternatively, from the project directory run:

~~~powershell
.\.venv\Scripts\python -m streamlit run app.py --server.address 127.0.0.1
~~~

Open [localhost:8501](http://localhost:8501). Choose Anu in **Overview**, open the simulator, select **Confirm**, and try the English example. Click **Run simulation** to replay the mock campaign with your edit. Inspect the updated technician schedule, waiting list, human queue and JSON. Reset restores the ten original replies. Export before closing the tab to retain your session changes.

The dashboard uses offline extraction by default. Optionally enable Groq in the simulator to send the eligible synthetic replies for the whole batch to the configured model. The database viewer is read-only and shows records saved separately by **python demo.py --db**. The test page checks the original fixtures. The bundled narrated video covers the original agent workflow.

A text simulation of tomorrow’s appliance visits in India. All names, bookings, fees and call responses are fictional. Nothing dials a phone.

**Start here** • [Three-minute walkthrough](demo.mp4) · [Run evidence](example-run.json) · [Integration page](integration.html) · [Database output](database-demo.txt)

## Run on Windows

Use Python 3.13 and PowerShell from the repository root. The offline demo needs no model credentials or running databases.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python demo.py
.\.venv\Scripts\python -m unittest -v
.\.venv\Scripts\python demo.py --chat
~~~

In chat press Enter for no answer. Try 1 and then **Washer leaks, City Gate, 9 am** or **फ्रिज ठंडा नहीं करता, मंदिर के पास, सुबह 9 बजे**. Chat is an isolated one-turn sandbox with all times available. It prints the transcript and JSON without changing the batch. Each batch writes a new runs/<uuid>.json. Dates use IST and fixed two-hour appointments.

## Flow diagram

~~~mermaid
flowchart TD
    A[Ten mock visits] --> B{Suppressed?}
    B -->|Yes| H[Human queue]
    B -->|No| C[Calling agent records response]
    C -->|1 or 3| D[Detail agent]
    D -->|Question| F[Retrieve FAQ and price list]
    F -->|Cited fact or unknown| E[Decision agent]
    D -->|Reply| G[LangChain prompt and Details parser]
    G --> E
    C -->|2 or silence or invalid| E
    E -->|Unclear or urgent| H
    E -->|Unavailable| H
    E -->|Cancel or unavailable or moved| W[Match released time to waiting list]
    E -->|Complete and available| S[Technician roster]
    W --> S
    H -->|Unresolved reservations only| T[Hold without dispatch]
    S --> P[(PostgreSQL)]
    T --> P
    E --> M[(MongoDB audit)]
~~~

LangGraph carries the key, reply, transcript, original time, availability, extraction, source and decision. The human_queue node marks cases for staff. The demo stops there without a staffed dashboard. Review is a hold, book and standby are dispatchable. An explicit absence releases capacity and still needs a coordinator. The first eligible waiting customer with prior consent for that exact time wins. Unused capacity that was never booked is available for changes, but only released reservations trigger waitlist offers.

## Model and retrieval

For free-form Hindi or English, set GROQ_API_KEY in the environment or .env and add **--live** to demo.py or demo.py --chat. Only use synthetic messages. The live route sends text to Groq through ChatGroq. LangChain renders a schema prompt and validates JSON with PydanticOutputParser. Invalid output or provider failure routes to review. Safety and suppression checks also run on raw text.

Offline mode substitutes a deterministic LangChain runnable for the chat model. It recognizes comma-separated problem, landmark and time plus a limited set of flags. It is intended for fixtures, not arbitrary language. See [10 paired examples](samples.jsonl).

Retrieval uses approved bilingual phrase matches over [four FAQ records](faq.json). Try **What is the inspection fee?** for INR 299. In live mode the model sees the retrieved sentence and the question. Only an exact copy of that fact may be returned, with its record ID. Offline mode quotes it directly. Total repair cost is unknown. Unmatched questions are escalated. A known question without repair details is answered and still needs follow-up because the simulator takes one detail reply.

## Database demo

Use dedicated disposable databases only. A batch replaces the mock schedule for tomorrow, retaining historical responses and suppression. The sample Compose ports bind to localhost. Change the .env URLs for existing dedicated databases.

~~~powershell
docker compose up -d
docker compose ps
.\.venv\Scripts\python demo.py --db
Get-Content schedule.sql | docker compose exec -T postgres psql -U demo -d repairs
docker compose exec mongo mongosh repairs --eval "db.calls.find({human:true})"
docker compose down
~~~

Wait until both services accept connections before running the batch. For video review see [schema](schema.sql), [schedule query](schedule.sql), [human query](humans.js) and [actual SQL rows and one saved MongoDB document](database-demo.txt).

* PostgreSQL stores customers, consent, visits, technicians, waiting list, responses and the final roster. Foreign keys keep IDs consistent. A transaction and advisory lock serialize roster rebuilds. The primary key on day, technician and slot rejects duplicate assignments. A second unique constraint prevents two appointments for one customer on a day. The duplicate insert check failed as expected on Dev at 09:00.
* MongoDB keeps each variable-length transcript, optional extracted JSON, FAQ source, human flag and decision reason together. The run ID and customer ID link it to the relational record. A second batch skips the opted-out customer. The database fixtures come from demo.py. This simulator is not a reader for live booking records.
* SQL commits before MongoDB writes. An outage between them can leave a missing audit document. The proposed [one-page design](integration.html) covers outbox recovery, API contracts and handling retries. Open it in a browser and print at A4.

## Eight cases from the first run

| Input | Recorded outcome | Why |
|---|---|---|
| 7 | Hold | Invalid choice preserved |
| Silence | Hold | No confirmation |
| 1 then not home | Release and handoff | Later statement overrides confirmation |
| After lunch, maybe | Hold | No exact time |
| Change to 09:00 | Hold original 11:00 | Three reservations occupy 09:00 |
| Burning smell | Urgent review | Hazard takes priority |
| Total repair cost | Human review | Inspection fee cannot determine the total |
| Do not call | Suppress and hold | No further calls, booking unresolved |

Isha confirms in Hindi. Jai cancels. Kavya takes Chetan’s 13:00 opening and Lalit takes Jai’s 15:00 opening. Mona and Neel remain waiting. The eight human cases include one release and seven holds. [Test log](tests.txt) covers these cases plus successful rescheduling, FAQ, training data and roster checks.

## LangSmith

Keep .env private. Set LANGSMITH_API_KEY and run the command below only if you intend to share two synthetic traces by public link. The script explicitly enables tracing just for those calls, checks the recorded success and error, and writes TRACES.md. For ordinary private batch tracing set LANGSMITH_TRACING=true.

~~~powershell
.\.venv\Scripts\python traces.py
~~~

The success fixture supplies a valid washer problem. The deliberately failed run passes null instead of text to expose an input-contract error at retrieval. A human escalation is a successful policy decision and does not count as a failed trace. Production webhooks should reject malformed payloads before graph entry.

### Offline trace evidence

Run **python local_traces.py** to record [successful](local-success.json) and [intentionally failed](local-failure.json) callback trees with timings. These files are local evidence only. LangSmith share links are generated separately by traces.py.
See [the two published LangSmith traces](TRACES.md). This project uses the AWS US workspace. Set LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com for that region.
