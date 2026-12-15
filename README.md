# Payments and collections call centre on EDB Postgres Distributed

A demo for a bank that manages transfers, supplier payments, payroll, collections and direct debits, and answers customer
issues about them over the phone and by chat. The country is chosen when the app opens, so the same demo is tailored to a client in
Spain, Portugal, France, Italy, Germany, Switzerland, the United Kingdom, Morocco, the Netherlands, Mexico, Brazil, Israel, the United Arab
Emirates, Saudi Arabia, Egypt, India, Malaysia or Australia, to the European Union as a whole, or to a multi-country network (3 to 5
countries, one site in each). Three PGD nodes, one per bank site of that country, replicate each other in both directions and every
node is encrypted with Transparent Data Encryption (TDE) on EDB Postgres Extended. A small payments app reads and updates the data
through whichever site is alive. An AI step built on the EDB AIDB extension and pgvector suggests how to resolve each customer issue
from the **issue resolution table**; **the AI only proposes, nothing is sent or changed until a human agent approves it**.
Everything runs against the real cluster in Docker Compose; the only simulated parts are the fictional customers and the outage,
which is a real `docker kill`.

It uses: Compose, one PGD node image, a stdlib Python backend that drives the node containers through the Docker socket, and a
single-page UI.

![Cluster tab: Spain with three bank sites on the map, availability and the site cards, in Spanish](docs/screenshot-cluster.png)

![Call centre tab: customer issues in Spanish, ready for an AI suggestion that an agent approves](docs/screenshot-call-centre.png)

*The Spain cluster with the data and menus in Spanish. The map, the sites and the issues come from the running app.*

## Run it

```bash
chmod +x 00-provision.sh 99-deprovision.sh prerequisites.sh
./00-provision.sh          # checks the token, picks a free port from 8080, builds, starts, waits for the app
./99-deprovision.sh -y     # removes containers, node volumes and .env/.state (--purge also removes the images)
```

Without `countries.json` the app still offers all the same countries (the sites, name pools, phone prefixes and ID labels are
built into `server.py`), only the map outlines are missing and the sites are drawn on a plain grid. The copied file keeps the
health demo's hospital names in the sites; the app ignores them and calls each site "<city> branch".

Open the URL it prints and **pick a country**. The app creates the cluster for it in about a minute and loads the demo data
(`COUNTRY=fr ./00-provision.sh` preselects one and skips the picker). **Change country** in the header removes the cluster and
starts again with another. `00-provision.sh` reads the EDB token from `$HOME/.tokens/edb_subscription_token` (override with
`EDB_TOKEN_FILE`) and checks the `enterprise` and `postgres_distributed` repositories accept it. The UI binds to `127.0.0.1` only
because it has no login and controls the Docker daemon.

### Command line access

The app container is `bk-app`; the database nodes are `bk-host-1` to `bk-host-5`. Run these on the host.

```bash
docker exec -it bk-app bash        # shell inside the app container
docker logs -f bk-app              # app log (AIDB setup, errors)

# psql on a node (bk-host-2, bk-host-3 for the other sites); password: secret, or PG_PASSWORD
docker exec -it -u postgres -e PGPASSWORD=secret bk-host-1 psql -U postgres -d pgddb
docker exec -u postgres -e PGPASSWORD=secret bk-host-1 psql -U postgres -d pgddb -c "select * from aidb.pipeline_registry"

docker exec -it -u postgres bk-host-1 pgd nodes list     # PGD CLI

docker compose ps                          # from the repo directory
docker compose up -d --build app           # rebuild and restart the app
docker compose restart app

curl localhost:8080/api/payments           # the API, on WEB_PORT (default 8080)
```

## What the demo shows

| Feature | Where | How |
| --- | --- | --- |
| Country and sites on a map | Cluster | The outline of the chosen country, its three PGD nodes (one per bank site), animated bidirectional links, the application connection. Spare sites show as dashed pins. Maximize for a full-screen map |
| Stop and start nodes | Cluster | **Stop node** is a `docker kill` (a real outage). The map turns the node red, the app moves to the nearest live node and availability stays at 100%. **Start node** brings it back and it catches up |
| Payments and collections | Payments & collections | Transfers, supplier payments, payroll, collections and direct debits per site. A debit above the balance fails (`AM04`); a direct debit without an active mandate is rejected (`MD01`). Every write shows the node that committed it and how long each other node took to replicate it |
| Phone and chat issues | Call centre | Log a call (notes) or a chat, link it to a payment, add messages, close manually or ask the AI |
| AI suggestion (RAG) | Call centre | The case is embedded and `aidb.retrieve_text` returns the closest rows of the resolution table (pgvector); `aidb.generate_text` drafts the reply from them. The proposed action comes from the matched table row, never from the model |
| Manual authorization | Call centre | The suggestion is stored as `proposed`. The agent (name required) edits the reply, then **Approve** sends it and runs the table's action in one transaction (re-submit payment, refund, revoke mandate, recall, escalate), or **Reject**. The decision, the agent and the final text are kept in `ai_suggestions` |
| Resolution table | Resolution table | The governed knowledge: category, symptom, resolution, action. Adding a row creates a `kb_articles` row and the AIDB knowledge base (`auto_processing => 'Live'`) embeds it by itself. A search box tests the retrieval |
| Data security with TDE | Security (TDE) | Every node reports `data_encryption_version` and AES-256 from `pg_control_init()`. **Inspect the disk** reads a customer through SQL, then searches the node's data and WAL files for the same name (0 matches, ciphertext bytes) and compares with a throw-away Postgres without TDE |
| Monitoring | Monitoring | `pg_stat_statements` on the node you pick: top 5 by mean time, total time and calls. **Run a sample workload** fills them with cheap lookups, heavy reports and writes |
| Node management | Cluster, SQL & PGD commands | Add and remove nodes (`pgd node setup` physical join, `pgd node part`), switch the write leader, and a catalog of `pgd` CLI and SQL commands (cluster, nodes, group, raft, replication, events, commit scopes, verify, payments, issues, AIDB) |
| Minor patch | Patching | Lists the Postgres Extended releases in the EDB repository and which one each node runs. **Apply minor patch** is rolling: followers first, the write leader last after a planned `set-leader` |
| Chatbot | Chatbot, AIDB commands | Ask about payments in plain language (*How many direct debits per branch?*). An AIDB agent (`aidb.create_agent`) writes and runs read-only SQL (`run_sql_query`) on the cluster and explains the result. The **AIDB commands** tab lists every command that builds the models, the knowledge base and the agent, with a Copy button |
| Major upgrade | Patching | **Upgrade to Postgres 18** runs `pgd node upgrade` (a `pg_upgrade` wrapper) on one node at a time, 17 → 18, carrying the TDE key to the new cluster |

The availability strip is a workload that writes one row per second through the same failover path as the payments app; each
square is a request, green served, red failed.

## AI models (AIDB)

Out of the box it uses LM Studio on the Mac (server on port 1234): a chat model (default `google/gemma-4-12b-qat`) and an
embedding model (default `text-embedding-nomic-embed-text-v1.5`). The **Settings** button on the Chatbot tab connects the chat
model to any other model server: presets for LM Studio, Ollama, OpenAI, Anthropic, Gemini and OpenRouter, or any OpenAI-compatible
URL, with an optional API key (kept in the `appstate` volume, mode 600, sent only over HTTPS). The embedding model is set with
`EMBED_MODEL` and `EMBED_URL`. The node image installs `edb-postgresextended-17-aidb` and preloads `aidb`; when the cluster is
ready the app does all of this by itself, in order, and repeats it (up to 6 times, 20 s apart) until it is complete:

1. installs and preloads AIDB on nodes created before it was in the image (one restart per node),
2. `CREATE EXTENSION vector` and `aidb`, then `aidb.bdr_setup()` so PGD replicates AIDB's catalog,
3. `embed_model` (embeddings) and `chat_model` with `aidb.create_model(..., validate => false)`, so start-up does not depend on the
   model server having the model loaded,
4. two knowledge bases, built with `aidb.create_pipeline` (AIDB 7 removed `create_table_knowledge_base`) in `Live` mode and filled
   with `aidb.run_pipeline`: `payments_kb` over `kb_articles` (the resolution table) and `payment_kb` over `payment_docs`, one text
   per payment kept in step by a trigger on `payments`, so every existing and every new payment is searchable (a new one after
   about 30 s). Search them with `aidb.retrieve_text('public.pipeline_payment_kb', 'returned direct debit', 5)`,
5. the `payments_chatbot` agent.

Everything is replicated by PGD to every site. Nothing has to be run by hand, not even on a cluster created before AIDB. AIDB sends plain HTTP only to IP
addresses and with `aidb.allow_insecure_egress = on`, so the app resolves `localhost` and `host.docker.internal` to the Mac's IP.

If the embedding or chat model is unreachable the app keeps working: retrieval falls back to keyword search and the draft to a
templated reply, and the UI says which was used.

## Languages

When you pick a country the dialog also asks for the **language of the data and the AI**; the header shows it. It decides what is
inserted: the resolution table (and the AIDB knowledge-base texts), the sample issues, business, supplier, creditor and debtor
names, month names, approval notes and the language the AI writes the reply in.

| Country | Languages (first is the default) |
| --- | --- |
| Morocco | Darija, Modern Standard Arabic, French, English |
| Spain | Spanish, English |
| France | French, English |
| Italy | Italian, English |
| any other country, multi-country network | English |

Morocco, or any non-English language, creates the embedding model with `EMBED_MODEL_MULTI` (default `text-embedding-baai-bge-m3-568m`, load
it in LM Studio) instead of `EMBED_MODEL`, so Darija, Arabic and French share one vector space. Each non-English resolution also
stores its English symptom for retrieval. The keyword fallback uses the Postgres text search configuration of the language
(`simple` for Arabic and Darija). The language is fixed when the cluster is created: **Change country** to pick another.
`COUNTRY=ma LANGUAGE=dr ./00-provision.sh` preselects both.
Translations live in `app/i18n.py`.

## How it works

```
00-provision.sh / 99-deprovision.sh / prerequisites.sh
docker-compose.yml     5 identical node containers (3 become the cluster, 2 are spares) and the app
node/                  PGD image (Postgres Extended 17 and 18 side by side) and the init/join/part/reset/upgrade/minor scripts
app/server.py          Python backend (stdlib HTTP + psycopg): country setup, failover, Docker control, payments, issues, RAG, approvals
app/static/            index.html (SVG map, tabs) and countries.json, world.json (copied, see above)
tools/build_countries.py   regenerates countries.json and world.json from Natural Earth (copied, see above)
```

- Nodes boot idle. Choosing a country makes the app run `pgd node setup` on `host-1` (creates the group) and then on `host-2` and
  `host-3` (physical join), naming them after the country's cities (`node-madrid`, `node-barcelona`, ...). Every node is created
  with `--data-encryption` (AES-256).
- TDE keys are wrapped with `PGDATAKEYWRAPCMD` (openssl and a random passphrase generated into `.env`). In production the command
  would call a KMS, HSM or Vault. Each node has its own data key.
- The Postgres 17 image starts one minor release behind the repository's newest (`PGE17_VERSION`, default `17.11-2`), so the minor
  patch has something real to install.
- Tables: `customers`, `accounts`, `payments`, `mandates`, `resolutions`, `kb_articles`, `issues`, `issue_messages`,
  `ai_suggestions`, `app_heartbeat`. The customers are fictional (generated, `@customer.example` emails), 24 of them with 160
  payments and 8 open issues, the same on every run for a given country. Money is in the country's currency (the first country's in
  a multi-country network).

## Limits

- The AIDB calls were checked against AIDB 7.9 (`create_pipeline`, `knowledge_base_config`, `run_pipeline`, `retrieve_text`). On
  another AIDB version compare with `\df aidb.*`; `build_steps()` and `kb_search()` in `server.py` are the only places to adjust.
- The embedding and chat models must be loaded in the model server (LM Studio) for embeddings and replies to be produced.
- Resolution texts mention a few European conventions (13-month refund window, 14:00 cut-off); edit them in the Resolution table
  tab for another market. Only Morocco, Spain, France and Italy have translated data (see Languages); the other countries are English.
- The interface labels (tabs, buttons) are English in every language; only the data, the AI replies and the chatbot suggestions change.
- The Darija and Arabic texts have not been reviewed by a native speaker. Darija is written in Arabic script; Latin-letter (Arabizi)
  questions work through the multilingual embeddings and the English gloss stored with each resolution, but less reliably.
- Balances are updated in the approving transaction; PGD resolves concurrent updates of the same row on different nodes by
  last-update-wins, fine for a demo but a ledger table or CRDT counters in production.
- Needs the EDB subscription token for Postgres Extended and PGD packages; the first build takes a few minutes. One country at a
  time. No authentication.
