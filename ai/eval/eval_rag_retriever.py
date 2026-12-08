import json
import os
import re
import sys
import time
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import main as ai_main  # noqa: E402


# Mirror the exact 8 alumni/knowledge-bank records from backend/scripts/seed_alumni_reviews.js
KNOWLEDGE_BANK = [
    {
        "id": "KB1",
        "company": "Google",
        "role": "Software Engineer (SWE-1)",
        "advice": "For Google, speed and edge-case handling are everything. State time and space complexities first. Master Graphs (BFS/DFS, Dijkstra), Dynamic Programming on trees, and Trie data structures.",
        "questions": [
            "Find the median of a stream of integers using two heaps.",
            "Design an LRU Cache with O(1) get and put operations.",
            "Word Search II using Trie on a 2D grid of characters.",
            "Explain trade-offs between TCP and UDP in real-time gaming services.",
            "Optimize database read latencies in a globally distributed service.",
            "Serialize and deserialize a Binary Tree; find articulation points and bridges."
        ],
    },
    {
        "id": "KB2",
        "company": "Google",
        "role": "Software Engineer",
        "advice": "Write modular, clean code and think out loud. Explain brute-force logic before optimizing recursion trees, backtracking, and caching layers.",
        "questions": [
            "Longest consecutive sequence in an unsorted array in O(n) time.",
            "Implement a thread-safe Singleton pattern in Java or C++.",
            "Word Break II with word reconstruction; clone an undirected graph.",
            "Explain how Redis avoids cache stampede."
        ],
    },
    {
        "id": "KB3",
        "company": "FitTech",
        "role": "Associate Software Engineer",
        "advice": "Fast-growing health-tech startup testing hands-on web stack skills, React state hooks, asynchronous JavaScript, Node.js REST APIs, and database indexing.",
        "questions": [
            "Explain the Event Loop in Node.js (Microtask vs Macrotask queue).",
            "How does React reconciliation virtual DOM diffing algorithm work?",
            "Design a REST API schema for daily step counts with fast date-range queries.",
            "What are composite indexes in MongoDB and PostgreSQL?",
            "Implement debounce and throttle utility functions in vanilla JavaScript.",
            "Handle optimistic UI updates when mobile connectivity is flaky."
        ],
    },
    {
        "id": "KB4",
        "company": "FitTech",
        "role": "Frontend / Full Stack Engineer",
        "advice": "Brush up on Next.js SSR vs SSG, Zustand or Redux state management, CORS issues, clean folder structure, and SQL aggregations.",
        "questions": [
            "Difference between useMemo, useCallback, and React.memo.",
            "How do JWT tokens work and where should you securely store them on client side?",
            "Write a SQL query to find top 3 active fitness users per city.",
            "Rate limiting algorithms (Token bucket vs Leaky bucket) for notification cron service."
        ],
    },
    {
        "id": "KB5",
        "company": "BMW",
        "role": "Technology Specialist / Analyst",
        "advice": "Strong foundation in Core CS: Operating Systems (Threads, Semaphores, Deadlocks), Computer Networks, C++/Python, IoT, telematics, and cloud-connected systems.",
        "questions": [
            "Explain process synchronization using Mutex vs Counting Semaphore.",
            "What is CAN bus protocol and how is it used in connected automotive ECU units?",
            "Design an in-memory Pub/Sub message broker in Python/C++.",
            "Explain ACID properties with banking and telemetry examples.",
            "How does MQTT differ from HTTP when streaming car sensor telemetry to AWS/Azure IoT Hub?",
            "Detect cycle in directed graph; virtual memory paging and LRU replacement."
        ],
    },
    {
        "id": "KB6",
        "company": "BMW",
        "role": "Data & Systems Analyst",
        "advice": "Structured interview probing every resume project. Review TCP handshake, Python log parsing, SQL window functions, and automotive smart mobility.",
        "questions": [
            "Difference between TCP 3-way handshake and 4-way termination.",
            "Write a Python script to parse vehicle error log files by timestamp window.",
            "Difference between clustered and non-clustered indexing.",
            "SQL Window functions RANK vs DENSE_RANK; binary search on rotated sorted array."
        ],
    },
    {
        "id": "KB7",
        "company": "Fidelity Investments",
        "role": "Associate Software Engineer",
        "advice": "High importance on OOPs, Java 8 Streams and Lambdas, SQL, clean code, Docker, AWS, and STAR behavioral answers.",
        "questions": [
            "Explain Java 8 Stream API difference between map, flatMap, and filter.",
            "How does HashMap work internally in Java during hash collisions?",
            "Explain ACID properties and transaction isolation levels in relational databases.",
            "Explain the Saga pattern vs 2-phase commit in microservices.",
            "Prevent SQL Injection and Cross-Site Scripting (XSS) in enterprise web apps.",
            "Difference between Synchronous REST API and Asynchronous Kafka event-driven architectures."
        ],
    },
    {
        "id": "KB8",
        "company": "Cisco",
        "role": "Software Engineer",
        "advice": "Focus heavily on Computer Networks (TCP/IP stack, Subnetting, BGP/OSPF routing), C/C++, socket programming, and DSA.",
        "questions": [
            "Complete packet traversal path from browser to server (DNS lookup, ARP, Gateway, SYN/ACK).",
            "What is CIDR and calculate subnet masks for 200 hosts.",
            "Detect and remove loop in a Linked List using Floyd cycle-finding algorithm.",
            "Differences between IPv4 and IPv6 header sizes; implement a thread pool."
        ],
    },
    {
        "id": "KB9",
        "company": "Akamai",
        "role": "Associate Solutions Engineer",
        "advice": "Expect questions on CDN architecture, HTTP/2, HTTP/3, Edge caching, DNS resolution, Linux shell commands, and Python/Go automation.",
        "questions": [
            "How do CDNs reduce latency and handle DDoS attacks?",
            "Explain the difference between Forward Proxy and Reverse Proxy.",
            "Write a regex script to parse Apache/Nginx web server access logs.",
            "Explain Cache-Control headers (no-cache vs max-age) and TLS 1.3 handshake."
        ],
    },
    {
        "id": "KB10",
        "company": "Schneider Electric",
        "role": "Graduate Engineer Trainee (R&D)",
        "advice": "Great for ECE/ISE graduates. Focus on Embedded systems, C/C++, IoT protocols (Modbus, MQTT), and energy management firmware.",
        "questions": [
            "Explain volatile keyword in C and where it is mandatory in embedded systems.",
            "What is priority inversion in RTOS and how does priority inheritance fix it?",
            "Design an IoT sensor node sending energy consumption data over MQTT.",
            "Bitwise register manipulation and Interrupt Service Routine (ISR) guidelines."
        ],
    },
]

COMPANIES = sorted(list({d["company"] for d in KNOWLEDGE_BANK}))

# 30 realistic queries: 15 Company-Explicit, 15 Implicit/Semantic
QUERIES = [
    # --- Explicit (15) ---
    ("Q01", "explicit", "What DSA topics and coding questions did Google ask seniors?", ["Google"]),
    ("Q02", "explicit", "How should I prepare for Google system design and cache questions?", ["Google"]),
    ("Q03", "explicit", "Tell me about FitTech frontend React interview questions", ["FitTech"]),
    ("Q04", "explicit", "What SQL and API design rounds does FitTech conduct?", ["FitTech"]),
    ("Q05", "explicit", "What OS and telemetry questions are asked by BMW?", ["BMW"]),
    ("Q06", "explicit", "How does BMW test indexing and TCP handshakes?", ["BMW"]),
    ("Q07", "explicit", "Share Fidelity Investments Java 8 and microservices questions", ["Fidelity Investments"]),
    ("Q08", "explicit", "What security and SQL isolation topics does Fidelity ask?", ["Fidelity Investments"]),
    ("Q09", "explicit", "What networking and routing fundamentals does Cisco test?", ["Cisco"]),
    ("Q10", "explicit", "What did seniors get asked in Cisco C++ and subnetting rounds?", ["Cisco"]),
    ("Q11", "explicit", "How to prepare for Akamai edge caching and proxy questions?", ["Akamai"]),
    ("Q12", "explicit", "What Linux and HTTP questions appear in Akamai interviews?", ["Akamai"]),
    ("Q13", "explicit", "What embedded C and RTOS topics does Schneider Electric ask?", ["Schneider Electric"]),
    ("Q14", "explicit", "Share Schneider Electric IoT protocol interview feedback", ["Schneider Electric"]),
    ("Q15", "explicit", "What behavioral or coding tips do seniors give for Fidelity?", ["Fidelity Investments"]),
    # --- Implicit / Company-Agnostic Semantic (15, phrased naturally without naming company or copying exact tokens) ---
    ("Q16", "implicit", "How do fast-growing consumer startups test browser UI responsiveness and server rendering?", ["FitTech"]),
    ("Q17", "implicit", "Which recruiters grill candidates on asynchronous JavaScript execution and client token security?", ["FitTech"]),
    ("Q18", "implicit", "Where are enterprise JVM concurrency, distributed saga rollback, and stream pipelines emphasized?", ["Fidelity Investments"]),
    ("Q19", "implicit", "Which financial technology firms test web security hardening against injection attacks?", ["Fidelity Investments"]),
    ("Q20", "implicit", "I need practice topics for hardware microcontroller firmware, starvation bugs, and bare-metal C.", ["Schneider Electric"]),
    ("Q21", "implicit", "Which R&D drives ask about interrupt latency and hardware register flags in real-time operating systems?", ["Schneider Electric"]),
    ("Q22", "implicit", "What interview rounds evaluate edge traffic distribution, denial-of-service resilience, and encryption handshakes?", ["Akamai"]),
    ("Q23", "implicit", "Which companies ask about content delivery infrastructure and parsing web proxy logs?", ["Akamai"]),
    ("Q24", "implicit", "Where do interviewers probe IP addressing, address resolution, and packet routing fundamentals?", ["Cisco"]),
    ("Q25", "implicit", "Who tests network socket programming and pointer cycle detection in C++?", ["Cisco"]),
    ("Q26", "implicit", "Which automotive engineering team asks about vehicle bus protocols and car sensor telemetry?", ["BMW"]),
    ("Q27", "implicit", "Looking for interview advice on OS deadlocks, virtual paging, and automotive cloud data?", ["BMW"]),
    ("Q28", "implicit", "Which top tech drives ask algorithmic optimization on trees, prefix dictionaries, and streaming medians?", ["Google"]),
    ("Q29", "implicit", "Where are O(1) eviction caches and distributed latency tuning heavily tested?", ["Google"]),
    ("Q30", "implicit", "Which hardware or mobility companies test lightweight pub-sub IoT sensor messaging?", ["BMW", "Schneider Electric"]),
]


def doc_text(doc):
    return (
        f"Company: {doc['company']}. Role: {doc['role']}. "
        f"Advice: {doc['advice']} "
        f"Questions: {' '.join(doc['questions'])}"
    )


def retrieve_mongodb_legacy(query_text):
    """Exact mirror of copilotRoutes.js entity + insertion-order 4-char token $in regex (.limit(2))."""
    q_lower = query_text.lower()
    matched_comp = None
    for comp in COMPANIES:
        if comp.lower() in q_lower:
            matched_comp = comp
            break
    if not matched_comp:
        for comp in COMPANIES:
            first_word = comp.split()[0].lower()
            if len(first_word) >= 5 and first_word in q_lower:
                matched_comp = comp
                break

    if matched_comp:
        hits = [d for d in KNOWLEDGE_BANK if d["company"] == matched_comp]
        return [d["id"] for d in hits[:3]]

    tokens = [w for w in re.split(r"\s+", re.sub(r"[^\w\s]", " ", query_text)) if len(w) >= 4]
    if not tokens:
        return []
    # MongoDB $in regex on company and questions fields, returning insertion-order .limit(2)
    matched = []
    for d in KNOWLEDGE_BANK:
        haystack = (d["company"] + " " + " ".join(d["questions"])).lower()
        if any(re.search(re.escape(t.lower()), haystack) for t in tokens):
            matched.append(d["id"])
            if len(matched) == 2:
                break
    return matched


def eval_rank_metrics(ranked_ids_per_query, queries_subset):
    hit1, hit3, mrr = [], [], []
    id_to_comp = {d["id"]: d["company"] for d in KNOWLEDGE_BANK}
    for ranked_ids, (_, _, _, gold_comps) in zip(ranked_ids_per_query, queries_subset):
        top_comps = [id_to_comp[i] for i in ranked_ids if i in id_to_comp]
        hit1.append(1.0 if (len(top_comps) >= 1 and top_comps[0] in gold_comps) else 0.0)
        hit3.append(1.0 if any(c in gold_comps for c in top_comps[:3]) else 0.0)
        rr = 0.0
        for rank, c in enumerate(top_comps[:3], start=1):
            if c in gold_comps:
                rr = 1.0 / rank
                break
        mrr.append(rr)
    return {
        "hit1_pct": round(float(np.mean(hit1) * 100.0), 1),
        "hit3_pct": round(float(np.mean(hit3) * 100.0), 1),
        "mrr": round(float(np.mean(mrr)), 4),
    }


def main():
    ai_main.load_model()
    assert ai_main.session is not None

    docs_text = [doc_text(d) for d in KNOWLEDGE_BANK]
    tfidf = TfidfVectorizer(sublinear_tf=True, stop_words="english", ngram_range=(1, 2))
    doc_tfidf = tfidf.fit_transform(docs_text)
    doc_embs = np.vstack([ai_main.get_embedding(t) for t in docs_text])

    methods = ["entity_regex_mongo", "tfidf_cosine", "minilm_dense", "hybrid_entity_minilm"]
    outputs = {m: [] for m in methods}
    latencies = {m: [] for m in methods}

    for _, qtype, qtext, _ in QUERIES:
        # 1. Legacy entity + regex
        t0 = time.perf_counter()
        res_legacy = retrieve_mongodb_legacy(qtext)
        latencies["entity_regex_mongo"].append((time.perf_counter() - t0) * 1000.0)
        outputs["entity_regex_mongo"].append(res_legacy)

        # 2. TF-IDF cosine over full doc text
        t0 = time.perf_counter()
        qv = tfidf.transform([qtext])
        sims_ti = (qv @ doc_tfidf.T).toarray()[0]
        order_ti = np.argsort(-sims_ti)
        latencies["tfidf_cosine"].append((time.perf_counter() - t0) * 1000.0)
        outputs["tfidf_cosine"].append([KNOWLEDGE_BANK[i]["id"] for i in order_ti[:3]])

        # 3. MiniLM dense retrieval
        t0 = time.perf_counter()
        qe = ai_main.get_embedding(qtext)
        sims_ml = doc_embs @ qe
        order_ml = np.argsort(-sims_ml)
        latencies["minilm_dense"].append((time.perf_counter() - t0) * 1000.0)
        outputs["minilm_dense"].append([KNOWLEDGE_BANK[i]["id"] for i in order_ml[:3]])

        # 4. Hybrid: exact entity scoping when company named, MiniLM dense fallback otherwise
        t0 = time.perf_counter()
        q_lower = qtext.lower()
        explicit_comp = None
        for comp in COMPANIES:
            first_word = comp.split()[0].lower()
            if comp.lower() in q_lower or (len(first_word) >= 5 and first_word in q_lower):
                explicit_comp = comp
                break
        if explicit_comp:
            # Rank within matching company using MiniLM
            cand_indices = [i for i, d in enumerate(KNOWLEDGE_BANK) if d["company"] == explicit_comp]
            qe_h = ai_main.get_embedding(qtext)
            cand_scores = [(float(doc_embs[i] @ qe_h), KNOWLEDGE_BANK[i]["id"]) for i in cand_indices]
            cand_scores.sort(key=lambda x: -x[0])
            res_hyb = [doc_id for _, doc_id in cand_scores[:3]]
        else:
            qe_h = ai_main.get_embedding(qtext)
            sims_h = doc_embs @ qe_h
            order_h = np.argsort(-sims_h)
            res_hyb = [KNOWLEDGE_BANK[i]["id"] for i in order_h[:3]]
        latencies["hybrid_entity_minilm"].append((time.perf_counter() - t0) * 1000.0)
        outputs["hybrid_entity_minilm"].append(res_hyb)

    summary = {}
    exp_idx = [i for i, q in enumerate(QUERIES) if q[1] == "explicit"]
    imp_idx = [i for i, q in enumerate(QUERIES) if q[1] == "implicit"]

    for m in methods:
        summary[m] = {
            "overall": eval_rank_metrics(outputs[m], QUERIES),
            "explicit": eval_rank_metrics([outputs[m][i] for i in exp_idx], [QUERIES[i] for i in exp_idx]),
            "implicit": eval_rank_metrics([outputs[m][i] for i in imp_idx], [QUERIES[i] for i in imp_idx]),
            "latency_ms_per_query": round(float(np.mean(latencies[m])), 3),
        }

    out_path = os.path.join(os.path.dirname(__file__), "results_rag_retriever.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
