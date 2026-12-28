CREATE TABLE IF NOT EXISTS customers (
 id integer PRIMARY KEY, name text NOT NULL, do_not_call boolean DEFAULT false
);
CREATE TABLE IF NOT EXISTS technicians (id integer PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS visits (
 day date, customer integer REFERENCES customers, tech int REFERENCES technicians,
 slot text, PRIMARY KEY(day, customer), UNIQUE(day,tech,slot)
);
CREATE TABLE IF NOT EXISTS waiting_list (
 day date, customer integer REFERENCES customers, priority integer, accepted_slot text,
 PRIMARY KEY(day,customer)
);
CREATE TABLE IF NOT EXISTS call_responses (
 run uuid, customer integer REFERENCES customers, pressed text, reply text,
 transcript jsonb, created_at timestamptz DEFAULT now(), PRIMARY KEY(run,customer)
);
CREATE TABLE IF NOT EXISTS schedule (
 day date, tech integer REFERENCES technicians, slot text CHECK(slot IN ('09','11','13','15')),
 customer integer REFERENCES customers, status text CHECK(status IN ('book','review','standby')),
 reason text NOT NULL, PRIMARY KEY(day,tech,slot), UNIQUE(day,customer)
);
