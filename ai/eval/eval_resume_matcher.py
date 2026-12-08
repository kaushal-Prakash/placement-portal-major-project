import json
import math
import os
import re
import sys
import time
from collections import Counter

import numpy as np
from scipy.stats import kendalltau, pearsonr, spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import cohen_kappa_score, mean_absolute_error, mean_squared_error

# Import production scoring functions directly from ai/main.py
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import main as ai_main  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Six Realistic Campus Job Descriptions with Explicit Core Competencies
# ---------------------------------------------------------------------------
JOB_DESCRIPTIONS = [
    {
        "id": "JD1",
        "title": "Backend Distributed Systems Engineer",
        "text": (
            "Seeking a Backend Engineer to build scalable microservices and REST APIs. "
            "Candidates must have strong Python or Go experience using FastAPI or gRPC, "
            "relational database tuning in PostgreSQL, Redis caching, asynchronous message queues "
            "such as Kafka, and containerization with Docker and Kubernetes. Knowledge of "
            "distributed locking, rate limiting, and SQL query optimization is expected."
        ),
        "core_competencies": [
            "backend_api", "python_or_go", "relational_sql", "caching_redis",
            "containers_docker_k8s", "async_messaging", "distributed_systems"
        ],
        "required_skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "Kubernetes", "REST API"],
    },
    {
        "id": "JD2",
        "title": "Full-Stack Web Engineer",
        "text": (
            "Hiring a Full-Stack Developer to craft responsive web dashboards and API gateways. "
            "Requires hands-on proficiency in TypeScript, React, Next.js server-side rendering, "
            "modern CSS utility styling (TailwindCSS), client state management, Node.js and Express "
            "services, MongoDB or PostgreSQL persistence, and JWT authentication flows."
        ),
        "core_competencies": [
            "frontend_react_next", "typescript_js", "node_express_api", "nosql_or_sql_db",
            "css_ui_styling", "auth_security", "state_management"
        ],
        "required_skills": ["TypeScript", "React", "Next.js", "Node.js", "Express", "MongoDB", "TailwindCSS"],
    },
    {
        "id": "JD3",
        "title": "Machine Learning & NLP Engineer",
        "text": (
            "Looking for an ML Engineer to build retrieval-augmented generation pipelines, "
            "semantic ranking models, and tabular risk classifiers. Must know Python, PyTorch "
            "or TensorFlow, Transformer embeddings, Scikit-Learn, Pandas, NumPy, vector search, "
            "and serving models behind FastAPI microservices."
        ),
        "core_competencies": [
            "ml_frameworks", "transformers_nlp", "tabular_ml_sklearn", "python_data_stack",
            "rag_retrieval", "model_serving_api"
        ],
        "required_skills": ["Python", "PyTorch", "NLP", "Machine Learning", "Pandas", "NumPy", "FastAPI"],
    },
    {
        "id": "JD4",
        "title": "Embedded Systems & VLSI Engineer",
        "text": (
            "Recruiting graduate engineers for automotive and industrial R&D. "
            "Strong command of Embedded C, C++, Real-Time Operating Systems (RTOS), "
            "ARM Cortex microcontrollers, interrupt handling, hardware bus protocols (SPI, I2C, CAN, MQTT), "
            "Verilog RTL design, FPGA synthesis, and Linux kernel device drivers."
        ),
        "core_competencies": [
            "embedded_c_cpp", "rtos_firmware", "microcontrollers_arm", "bus_protocols_iot",
            "verilog_vlsi_fpga", "linux_drivers"
        ],
        "required_skills": ["Embedded C", "C++", "Verilog", "VLSI", "Microcontrollers", "IoT", "Linux"],
    },
    {
        "id": "JD5",
        "title": "Cloud & Site Reliability Engineer",
        "text": (
            "Seeking a Cloud Infrastructure and SRE specialist to automate deployments and observability. "
            "Requires Linux systems administration, AWS or GCP cloud architecture, Infrastructure as Code "
            "via Terraform, Docker container orchestration on Kubernetes, CI/CD pipelines, "
            "metrics monitoring, and Python or shell scripting automation."
        ),
        "core_competencies": [
            "cloud_aws_gcp", "iac_terraform", "containers_docker_k8s", "cicd_automation",
            "linux_sysadmin", "observability_sre", "scripting_python_bash"
        ],
        "required_skills": ["AWS", "Docker", "Kubernetes", "Linux", "Python", "Git"],
    },
    {
        "id": "JD6",
        "title": "Enterprise Java & Data Platform Engineer",
        "text": (
            "Hiring Associate Software Engineers for high-throughput financial backend platforms. "
            "Requires strong Java 8+ (Streams, concurrency), object-oriented design, Spring Boot "
            "microservices, complex SQL query optimization, ACID transaction isolation, "
            "Kafka event streams, Git workflows, and automated unit testing."
        ),
        "core_competencies": [
            "java_oop_concurrency", "spring_microservices", "relational_sql", "acid_transactions",
            "async_messaging", "testing_git", "backend_api"
        ],
        "required_skills": ["Java", "SQL", "PostgreSQL", "Docker", "Git", "REST API", "Data Structures"],
    },
]


# ---------------------------------------------------------------------------
# 2. Fifty Diverse Engineering Resumes with Independent Competency Vectors
#    Includes direct matches, synonym/paraphrase specialists, partial fits,
#    cross-domain transfers, and adversarial keyword-stuffed thin profiles.
# ---------------------------------------------------------------------------
def build_resume_corpus():
    resumes = []

    def add(rid, track, style, competencies, depth_factor, text):
        resumes.append({
            "id": rid,
            "track": track,
            "style": style,  # direct | synonym | cross | stuffed | weak
            "competencies": set(competencies),
            "depth_factor": depth_factor,  # 1.0 = genuine projects, 0.35 = stuffed/superficial
            "text": text,
        })

    # --- Track A: Backend Systems (8 resumes) ---
    add("R01", "backend", "direct",
        ["backend_api", "python_or_go", "relational_sql", "caching_redis", "containers_docker_k8s", "async_messaging", "distributed_systems"], 1.0,
        "B.E. CSE (CGPA 8.4). Backend Systems Intern at CloudScale. Engineered high-throughput REST APIs using Python and FastAPI backed by PostgreSQL connection pooling and Redis distributed caching. Implemented Kafka consumer groups for asynchronous order processing, deployed containerized services via Docker and Kubernetes, and eliminated SQL slow queries using composite B-tree indexes.")
    add("R02", "backend", "synonym",
        ["backend_api", "python_or_go", "relational_sql", "caching_redis", "containers_docker_k8s", "async_messaging", "distributed_systems"], 1.0,
        "B.E. ISE (CGPA 8.1). Built low-latency service endpoints in Golang with gRPC protobuf contracts and token-bucket throttling. Tuned relational database schemas using read replicas, partitioning, and MVCC transaction isolation. Designed an event-driven pub/sub broker with dead-letter queues, in-memory key-value TTL eviction, and multi-stage container orchestration.")
    add("R03", "backend", "direct",
        ["backend_api", "python_or_go", "relational_sql", "caching_redis", "containers_docker_k8s"], 1.0,
        "B.E. CSE (CGPA 7.9). Developed an inventory management API server in Python FastAPI and PostgreSQL. Added Redis cache invalidation for product catalog reads and packaged the application with Docker Compose. Wrote integration tests and benchmarked p99 endpoint latency under 40ms.")
    add("R04", "backend", "synonym",
        ["backend_api", "python_or_go", "relational_sql", "distributed_systems", "async_messaging"], 1.0,
        "B.E. ISE (CGPA 8.6). Systems Programming Project: Implemented a Raft-inspired consensus log and an asynchronous task queue worker pool in Python asyncio. Built schema migrations, query plan analysis, and optimistic concurrency control over relational storage engines to sustain 5,000 requests per second.")
    add("R05", "backend", "cross",
        ["backend_api", "python_or_go", "relational_sql", "testing_git"], 1.0,
        "B.E. CSE (CGPA 7.6). Created a Django web portal with PostgreSQL database models, role-based permissions, and Git version control. Familiar with basic Linux commands, unit testing with pytest, and deploying monolithic APIs on virtual machines.")
    add("R06", "backend", "synonym",
        ["backend_api", "java_oop_concurrency", "relational_sql", "caching_redis", "containers_docker_k8s", "distributed_systems"], 1.0,
        "B.E. CSE (CGPA 8.2). Designed fault-tolerant payment ledger services using concurrent thread pools, idempotency keys, write-ahead logging, and distributed lock coordination. Containerized services for cluster deployment and optimized multi-join analytical SQL reports.")
    add("R07", "backend", "stuffed",
        ["backend_api", "python_or_go"], 0.35,
        "B.E. CSE (CGPA 6.8). Coursework student. Keywords: Python, FastAPI, PostgreSQL, Redis, Docker, Kubernetes, Kafka, microservices, REST API, distributed systems, gRPC, SQL optimization. Built a simple college attendance static form using HTML and basic Flask routes.")
    add("R08", "backend", "weak",
        ["testing_git"], 0.7,
        "B.E. Mechanical (CGPA 7.2). Completed introductory programming in C and basic Git commands. Built a CAD simulation script and spreadsheet tracker for mechanical workshop inventory.")

    # --- Track B: Full-Stack Web (8 resumes) ---
    add("R09", "fullstack", "direct",
        ["frontend_react_next", "typescript_js", "node_express_api", "nosql_or_sql_db", "css_ui_styling", "auth_security", "state_management"], 1.0,
        "B.E. ISE (CGPA 8.5). Full-Stack Intern at FitTech. Built responsive dashboards in React and Next.js using TypeScript and TailwindCSS. Implemented Zustand global state management, Node.js and Express REST APIs, MongoDB schema indexing, and JWT bearer authentication with refresh token rotation.")
    add("R10", "fullstack", "synonym",
        ["frontend_react_next", "typescript_js", "node_express_api", "nosql_or_sql_db", "css_ui_styling", "auth_security", "state_management"], 1.0,
        "B.E. CSE (CGPA 8.3). Engineered a collaborative browser workspace featuring App Router server-side rendering, strict typed ECMAScript components, virtual DOM reconciliation tuning, and utility-first CSS design tokens. Backed the UI with asynchronous event-loop web servers, document-store aggregation pipelines, and stateless signed session cookies.")
    add("R11", "fullstack", "direct",
        ["frontend_react_next", "typescript_js", "node_express_api", "nosql_or_sql_db", "css_ui_styling"], 1.0,
        "B.E. CSE (CGPA 7.8). Developed an e-learning portal with React, TypeScript, and TailwindCSS. Built backend endpoints in Express and Node.js connected to PostgreSQL and MongoDB for course tracking and quiz submissions.")
    add("R12", "fullstack", "synonym",
        ["frontend_react_next", "typescript_js", "css_ui_styling", "state_management", "auth_security"], 1.0,
        "B.E. ISE (CGPA 8.0). UI Architecture Lead for college fest platform. Crafted accessible component libraries with Redux Toolkit client stores, optimistic UI mutations, debounced search inputs, cross-origin resource sharing guards, and OAuth2 PKCE login flows.")
    add("R13", "fullstack", "cross",
        ["typescript_js", "node_express_api", "nosql_or_sql_db", "backend_api", "auth_security"], 1.0,
        "B.E. CSE (CGPA 7.7). Backend-leaning JavaScript developer experienced in Express middleware, MongoDB Mongoose ODM, bcrypt password hashing, and GraphQL resolvers. Minimal exposure to React hooks or CSS layout systems.")
    add("R14", "fullstack", "synonym",
        ["frontend_react_next", "typescript_js", "node_express_api", "nosql_or_sql_db", "state_management"], 1.0,
        "B.E. ISE (CGPA 8.2). Created a real-time Kanban board using single-page browser routing, memoized hook selectors, WebSocket live updates over Node HTTP servers, and relational persistence with Prisma ORM.")
    add("R15", "fullstack", "stuffed",
        ["css_ui_styling"], 0.35,
        "B.E. ECE (CGPA 6.9). Skills list: TypeScript, React, Next.js, Node.js, Express, MongoDB, TailwindCSS, JWT, Redux, Zustand, SSR. Created a personal portfolio landing page with three static HTML/CSS pages.")
    add("R16", "fullstack", "weak",
        ["css_ui_styling", "typescript_js"], 0.6,
        "B.E. Civil (CGPA 7.4). Built a basic static calculator using vanilla HTML, CSS, and simple JavaScript click listeners for a first-year web lab.")

    # --- Track C: Machine Learning & NLP (8 resumes) ---
    add("R17", "ml_nlp", "direct",
        ["ml_frameworks", "transformers_nlp", "tabular_ml_sklearn", "python_data_stack", "rag_retrieval", "model_serving_api"], 1.0,
        "B.E. ISE (CGPA 8.9). ML Research Intern. Fine-tuned PyTorch Transformer encoders for semantic document retrieval and built a RAG QA pipeline with dense vector embeddings. Trained Scikit-Learn gradient boosting classifiers over Pandas/NumPy feature pipelines and deployed low-latency inference via FastAPI.")
    add("R18", "ml_nlp", "synonym",
        ["ml_frameworks", "transformers_nlp", "tabular_ml_sklearn", "python_data_stack", "rag_retrieval", "model_serving_api"], 1.0,
        "B.E. CSE (CGPA 8.7). Built an academic paper search assistant using quantized ONNX Siamese sentence encoders, cosine similarity re-ranking, and non-parametric external context grounding. Evaluated SMOTE class balancing and tree ensembles for skewed tabular cohorts, exposed through async Python HTTP inference workers.")
    add("R19", "ml_nlp", "direct",
        ["ml_frameworks", "tabular_ml_sklearn", "python_data_stack", "model_serving_api"], 1.0,
        "B.E. CSE (CGPA 8.1). Developed a credit-risk classifier using Scikit-Learn, Pandas, NumPy, and TensorFlow neural networks. Performed stratified cross-validation, SMOTE oversampling, and served predictions over a FastAPI JSON endpoint.")
    add("R20", "ml_nlp", "synonym",
        ["ml_frameworks", "transformers_nlp", "python_data_stack", "rag_retrieval"], 1.0,
        "B.E. ISE (CGPA 8.5). Implemented bilingual semantic search using HuggingFace BERT tokenizers, mean-pooled dense representations, FAISS approximate nearest neighbors, and cross-encoder reranking over vectorized technical manuals.")
    add("R21", "ml_nlp", "cross",
        ["python_data_stack", "tabular_ml_sklearn", "scripting_python_bash"], 1.0,
        "B.E. ISE (CGPA 7.8). Data Analytics project analyzing retail sales using Pandas dataframes, NumPy arrays, PowerBI dashboards, and linear regression baselines in Scikit-Learn. No deep learning or NLP transformer experience.")
    add("R22", "ml_nlp", "synonym",
        ["ml_frameworks", "transformers_nlp", "tabular_ml_sklearn", "python_data_stack", "model_serving_api"], 1.0,
        "B.E. CSE (CGPA 8.4). Applied knowledge-distilled self-attention language encoders for automated ticket triage alongside gradient boosted decision trees with isotonic calibration, wrapped in containerized Python REST inference services.")
    add("R23", "ml_nlp", "stuffed",
        ["python_data_stack"], 0.35,
        "B.E. CSE (CGPA 7.0). Buzzwords: Machine Learning, Deep Learning, PyTorch, TensorFlow, Transformers, BERT, RAG, Scikit-Learn, Pandas, NumPy, FastAPI, LLM. Ran an online Titanic notebook tutorial copying basic CSV plots.")
    add("R24", "ml_nlp", "weak",
        ["python_data_stack"], 0.7,
        "B.E. Biotechnology (CGPA 7.5). Used Python CSV parsing and matplotlib bar charts for laboratory sensor temperature logging.")

    # --- Track D: Embedded Systems & VLSI (8 resumes) ---
    add("R25", "embedded", "direct",
        ["embedded_c_cpp", "rtos_firmware", "microcontrollers_arm", "bus_protocols_iot", "verilog_vlsi_fpga", "linux_drivers"], 1.0,
        "B.E. ECE (CGPA 8.6). Embedded Systems Intern at Bosch. Wrote bare-metal Embedded C and C++ firmware on ARM Cortex-M4 microcontrollers with FreeRTOS priority-inheritance scheduling, SPI/I2C/CAN bus telemetry, and MQTT IoT gateways. Designed Verilog RTL modules synthesized on FPGA and debugged Linux kernel character device drivers.")
    add("R26", "embedded", "synonym",
        ["embedded_c_cpp", "rtos_firmware", "microcontrollers_arm", "bus_protocols_iot", "verilog_vlsi_fpga", "linux_drivers"], 1.0,
        "B.E. ECE (CGPA 8.4). Developed deterministic automotive ECU firmware using volatile register-mapped I/O, interrupt service routines, and mutex-synchronized real-time tasks on STM32 boards. Simulated digital ASIC datapaths in SystemVerilog with Vivado timing closure, implemented automotive serial bus framing, and cross-compiled kernel modules.")
    add("R27", "embedded", "direct",
        ["embedded_c_cpp", "rtos_firmware", "microcontrollers_arm", "bus_protocols_iot"], 1.0,
        "B.E. ECE (CGPA 8.0). Built a smart-grid energy monitor in Embedded C and C++ running on ESP32 and ARM microcontrollers with RTOS tasks, Modbus/MQTT telemetry, and hardware watchdog timers.")
    add("R28", "embedded", "synonym",
        ["embedded_c_cpp", "verilog_vlsi_fpga", "microcontrollers_arm"], 1.0,
        "B.E. ECE (CGPA 8.2). VLSI & Digital Design Project: Authored parameterized pipelined RISC-V processor cores in hardware description language, verified finite state machines in testbenches, and interfaced GPIO/UART peripherals using low-level C pointer arithmetic.")
    add("R29", "embedded", "cross",
        ["bus_protocols_iot", "scripting_python_bash", "linux_sysadmin"], 1.0,
        "B.E. ECE (CGPA 7.6). Built a Raspberry Pi home weather logger collecting DHT11 readings over Python scripts and posting telemetry via MQTT to a local Linux broker. Limited RTOS or Verilog experience.")
    add("R30", "embedded", "synonym",
        ["embedded_c_cpp", "rtos_firmware", "bus_protocols_iot", "linux_drivers"], 1.0,
        "B.E. ECE (CGPA 7.9). Implemented low-power sleep modes, DMA ring buffers, bitwise register masks, and CAN telemetry frames in C++ for unmanned rover control loops running on embedded Linux and RTOS targets.")
    add("R31", "embedded", "stuffed",
        ["embedded_c_cpp"], 0.35,
        "B.E. ECE (CGPA 6.7). Summary: Embedded C, C++, RTOS, ARM Cortex, SPI, I2C, CAN, MQTT, Verilog, VLSI, FPGA, Linux device drivers. Blinked an LED on Arduino Uno using delay() in a 1-day workshop.")
    add("R32", "embedded", "weak",
        [], 0.7,
        "B.E. ECE (CGPA 7.1). Designed analog op-amp filter circuits on breadboards and simulated basic RLC transient curves in LTSpice.")

    # --- Track E: Cloud & SRE (8 resumes) ---
    add("R33", "cloud_sre", "direct",
        ["cloud_aws_gcp", "iac_terraform", "containers_docker_k8s", "cicd_automation", "linux_sysadmin", "observability_sre", "scripting_python_bash"], 1.0,
        "B.E. CSE (CGPA 8.5). Cloud SRE Intern. Provisioned AWS VPCs, IAM roles, and ECS clusters using Terraform IaC modules. Managed Kubernetes Helm deployments, GitHub Actions CI/CD pipelines, Prometheus/Grafana alerting dashboards, Linux systemd hardening, and Python/Bash automated failover scripts.")
    add("R34", "cloud_sre", "synonym",
        ["cloud_aws_gcp", "iac_terraform", "containers_docker_k8s", "cicd_automation", "linux_sysadmin", "observability_sre", "scripting_python_bash"], 1.0,
        "B.E. ISE (CGPA 8.3). Automated multi-region cloud infrastructure provisioning via declarative state templates and immutable machine images. Maintained container cluster autoscaling, blue-green release pipelines, distributed log aggregation, TLS certificate rotation, and Unix shell troubleshooting for 99.95% uptime targets.")
    add("R35", "cloud_sre", "direct",
        ["cloud_aws_gcp", "containers_docker_k8s", "cicd_automation", "linux_sysadmin", "scripting_python_bash"], 1.0,
        "B.E. CSE (CGPA 7.9). Deployed containerized web workloads on AWS EC2 and EKS using Docker, Kubernetes manifests, GitLab CI/CD runners, Nginx reverse proxies, and automated Python backup scripts on Ubuntu Linux.")
    add("R36", "cloud_sre", "synonym",
        ["cloud_aws_gcp", "iac_terraform", "containers_docker_k8s", "observability_sre"], 1.0,
        "B.E. ISE (CGPA 8.0). Built reproducible cloud sandbox environments using infrastructure-as-code definitions, container health probes, OpenTelemetry tracing collectors, and SLO error-budget burn alerts.")
    add("R37", "cloud_sre", "cross",
        ["containers_docker_k8s", "linux_sysadmin", "testing_git", "backend_api"], 1.0,
        "B.E. CSE (CGPA 7.7). Packaged Python API services into Docker containers, configured Git branching workflows, and hosted a student project on a single Linux VPS with Nginx.")
    add("R38", "cloud_sre", "synonym",
        ["cloud_aws_gcp", "cicd_automation", "linux_sysadmin", "observability_sre", "scripting_python_bash"], 1.0,
        "B.E. CSE (CGPA 8.1). Engineered zero-downtime deployment hooks, cron-driven log rotation, packet-level tcpdump diagnostics, and serverless cloud event triggers with automated Slack incident paging.")
    add("R39", "cloud_sre", "stuffed",
        ["linux_sysadmin"], 0.35,
        "B.E. ISE (CGPA 6.8). Skills: AWS, GCP, Terraform, Docker, Kubernetes, CI/CD, Linux, Prometheus, Bash, Python, SRE. Created one free-tier AWS S3 static bucket to host a PDF resume.")
    add("R40", "cloud_sre", "weak",
        ["testing_git"], 0.7,
        "B.E. CSE (CGPA 7.2). Basic knowledge of Windows command prompt, Git commit/push, and uploading code archives to Google Drive.")

    # --- Track F: Enterprise Java & Data Platform (10 resumes) ---
    add("R41", "java_data", "direct",
        ["java_oop_concurrency", "spring_microservices", "relational_sql", "acid_transactions", "async_messaging", "testing_git", "backend_api"], 1.0,
        "B.E. CSE (CGPA 8.6). Software Engineering Intern at Fidelity Investments. Built Java 8+ Spring Boot microservices utilizing Streams, concurrent thread-safe queues, HashMap collision tuning, ACID transaction isolation in PostgreSQL, Kafka event consumers, Git code reviews, and JUnit automated testing.")
    add("R42", "java_data", "synonym",
        ["java_oop_concurrency", "spring_microservices", "relational_sql", "acid_transactions", "async_messaging", "testing_git", "backend_api"], 1.0,
        "B.E. ISE (CGPA 8.4). Developed JVM-based financial ledger APIs emphasizing immutable value objects, executor thread pools, Saga distributed compensation patterns, clustered SQL index optimization, and brokered asynchronous event streams backed by comprehensive unit test suites.")
    add("R43", "java_data", "direct",
        ["java_oop_concurrency", "spring_microservices", "relational_sql", "acid_transactions", "backend_api"], 1.0,
        "B.E. CSE (CGPA 8.0). Created a banking portfolio REST service in Java and Spring Boot using JPA/Hibernate over MySQL, implementing role checks, normalized relational tables, and transactional rollback guarantees.")
    add("R44", "java_data", "synonym",
        ["java_oop_concurrency", "relational_sql", "acid_transactions", "testing_git"], 1.0,
        "B.E. ISE (CGPA 7.8). Solved 350+ algorithmic data structures problems in Java, implemented custom thread-safe LRU caches and lock-free counters, and wrote complex SQL window-function queries for cohort reporting.")
    add("R45", "java_data", "cross",
        ["java_oop_concurrency", "testing_git", "relational_sql"], 1.0,
        "B.E. CSE (CGPA 7.5). Built a desktop Java Swing library management tool connected to local SQLite via JDBC. Familiar with OOP inheritance, polymorphism, and basic SQL SELECT joins.")
    add("R46", "java_data", "synonym",
        ["java_oop_concurrency", "spring_microservices", "relational_sql", "async_messaging", "containers_docker_k8s", "backend_api"], 1.0,
        "B.E. CSE (CGPA 8.3). Architected multi-module enterprise APIs on the JVM with dependency injection, HikariCP connection pools, message-queue decoupling, and containerized CI pipelines.")
    add("R47", "java_data", "cross",
        ["relational_sql", "backend_api", "python_or_go", "acid_transactions"], 1.0,
        "B.E. ISE (CGPA 8.0). Strong SQL database designer experienced with PostgreSQL isolation levels, ACID guarantees, and Python FastAPI backend endpoints, but primarily works in Python rather than Java.")
    add("R48", "java_data", "cross",
        ["java_oop_concurrency", "spring_microservices", "frontend_react_next", "typescript_js"], 1.0,
        "B.E. CSE (CGPA 8.1). Full-stack builder combining Java Spring Boot APIs with React TypeScript frontends and basic MySQL CRUD persistence.")
    add("R49", "java_data", "stuffed",
        ["java_oop_concurrency"], 0.35,
        "B.E. ISE (CGPA 6.9). Keywords: Java 8, Streams, Spring Boot, SQL, ACID, Kafka, Microservices, Docker, Git, JUnit, Data Structures. Completed a basic Java console hello-world and loop assignment.")
    add("R50", "java_data", "weak",
        ["testing_git"], 0.7,
        "B.E. EEE (CGPA 7.3). Studied circuit theory, power electronics, MATLAB Simulink load-flow simulation, and basic C array sorting in semester 1.")

    return resumes


def compute_ground_truth_relevance(resume, jd):
    """
    Independent competency-based 0-3 relevance rubric:
    - Raw coverage = |C_resume ∩ C_jd| / |C_jd|
    - Weighted by depth_factor (penalizes keyword-stuffed thin resumes lacking applied depth)
    """
    overlap = len(resume["competencies"] & set(jd["core_competencies"]))
    ratio = overlap / len(jd["core_competencies"])
    effective = ratio * resume["depth_factor"]

    if resume["style"] == "stuffed":
        # Keyword-stuffed thin profile never exceeds weak fit (1)
        return 1 if overlap > 0 else 0
    if effective >= 0.70:
        return 3
    if effective >= 0.42:
        return 2
    if effective >= 0.16:
        return 1
    return 0


# ---------------------------------------------------------------------------
# 3. Ranking & Calibration Metrics
# ---------------------------------------------------------------------------
def dcg_at_k(relevances, k):
    rels = np.asarray(relevances[:k], dtype=float)
    if rels.size == 0:
        return 0.0
    discounts = np.log2(np.arange(2, rels.size + 2))
    return float(np.sum((2.0 ** rels - 1.0) / discounts))


def ndcg_at_k(true_rels_sorted_by_pred, all_true_rels, k):
    ideal = sorted(all_true_rels, reverse=True)
    idcg = dcg_at_k(ideal, k)
    if idcg == 0.0:
        return 0.0
    return dcg_at_k(true_rels_sorted_by_pred, k) / idcg


def mrr_binary(true_rels_sorted_by_pred, threshold=2):
    for idx, r in enumerate(true_rels_sorted_by_pred, start=1):
        if r >= threshold:
            return 1.0 / idx
    return 0.0


def evaluate_ranking(scores_matrix, rel_matrix, latencies_ms=None):
    n_jds, n_resumes = scores_matrix.shape
    ndcg5s, ndcg10s, mrrs, rhos, taus = [], [], [], [], []
    for j in range(n_jds):
        s = scores_matrix[j]
        r = rel_matrix[j]
        order = np.argsort(-s, kind="mergesort")
        r_sorted = r[order]
        ndcg5s.append(ndcg_at_k(r_sorted, r, 5))
        ndcg10s.append(ndcg_at_k(r_sorted, r, 10))
        mrrs.append(mrr_binary(r_sorted, threshold=2))
        rho, _ = spearmanr(s, r)
        tau, _ = kendalltau(s, r)
        rhos.append(0.0 if np.isnan(rho) else float(rho))
        taus.append(0.0 if np.isnan(tau) else float(tau))

    # Pair-level bootstrap 95% CI on Spearman rho across all 300 pairs
    rng = np.random.default_rng(42)
    flat_s = scores_matrix.ravel()
    flat_r = rel_matrix.ravel()
    boot_rhos = []
    for _ in range(1000):
        idx = rng.integers(0, len(flat_s), size=len(flat_s))
        br, _ = spearmanr(flat_s[idx], flat_r[idx])
        if not np.isnan(br):
            boot_rhos.append(float(br))

    return {
        "ndcg5_mean": round(float(np.mean(ndcg5s)), 4),
        "ndcg5_std": round(float(np.std(ndcg5s, ddof=1)), 4),
        "ndcg10_mean": round(float(np.mean(ndcg10s)), 4),
        "ndcg10_std": round(float(np.std(ndcg10s, ddof=1)), 4),
        "mrr_mean": round(float(np.mean(mrrs)), 4),
        "spearman_mean": round(float(np.mean(rhos)), 4),
        "spearman_std": round(float(np.std(rhos, ddof=1)), 4),
        "spearman_global": round(float(spearmanr(flat_s, flat_r)[0]), 4),
        "spearman_global_ci95": [
            round(float(np.percentile(boot_rhos, 2.5)), 4),
            round(float(np.percentile(boot_rhos, 97.5)), 4),
        ],
        "kendall_mean": round(float(np.mean(taus)), 4),
        "per_jd_ndcg5": [round(float(x), 4) for x in ndcg5s],
        "per_jd_spearman": [round(float(x), 4) for x in rhos],
        "latency_ms_per_pair": round(float(np.mean(latencies_ms)), 3) if latencies_ms else None,
    }


def main():
    ai_main.load_model()
    assert ai_main.session is not None, "ONNX model must be loaded for benchmark!"

    resumes = build_resume_corpus()
    assert len(resumes) == 50, f"Expected 50 resumes, got {len(resumes)}"

    n_jds = len(JOB_DESCRIPTIONS)
    n_res = len(resumes)

    rel_matrix = np.zeros((n_jds, n_res), dtype=int)
    for j_idx, jd in enumerate(JOB_DESCRIPTIONS):
        for r_idx, res in enumerate(resumes):
            rel_matrix[j_idx, r_idx] = compute_ground_truth_relevance(res, jd)

    rel_counts = Counter(rel_matrix.ravel().tolist())
    print(f"Benchmark corpus: {n_res} resumes x {n_jds} JDs = {n_res * n_jds} pairs")
    print(f"Relevance label distribution (0/1/2/3): {dict(sorted(rel_counts.items()))}")

    # Score matrices
    s_keyword = np.zeros((n_jds, n_res))
    s_tf_raw = np.zeros((n_jds, n_res))
    s_tf_legacy = np.zeros((n_jds, n_res))
    s_tfidf_lojo = np.zeros((n_jds, n_res))
    s_onnx = np.zeros((n_jds, n_res))

    lat_keyword, lat_tf, lat_tfidf, lat_onnx = [], [], [], []

    for j_idx, jd in enumerate(JOB_DESCRIPTIONS):
        jd_full = f"{jd['title']}. {jd['text']} {' '.join(jd['required_skills'])}"
        jd_skills = ai_main.extract_skills_from_text(jd_full) | {s.title() for s in jd["required_skills"]}

        # Build LOJO corpus (50 resumes + the other 5 JDs, holding out current JD IDF influence)
        lojo_docs = [r["text"] for r in resumes] + [
            f"{other['title']}. {other['text']} {' '.join(other['required_skills'])}"
            for k, other in enumerate(JOB_DESCRIPTIONS) if k != j_idx
        ]
        tfidf_vec = TfidfVectorizer(
            sublinear_tf=True,
            stop_words="english",
            token_pattern=r"\b[a-zA-Z0-9_+#.]+\b",
            ngram_range=(1, 2),
        )
        tfidf_vec.fit(lojo_docs)
        jd_tfidf = tfidf_vec.transform([jd_full])

        for r_idx, res in enumerate(resumes):
            r_text = res["text"]

            # 1. Keyword catalog overlap (%)
            t0 = time.perf_counter()
            r_skills = ai_main.extract_skills_from_text(r_text)
            cov = (len(r_skills & jd_skills) / max(1, len(jd_skills))) * 100.0
            lat_keyword.append((time.perf_counter() - t0) * 1000.0)
            s_keyword[j_idx, r_idx] = cov

            # 2 & 3. Unigram TF cosine (raw and legacy 110*sqrt)
            t0 = time.perf_counter()
            v1 = ai_main.tfidf_vectorize(r_text)
            v2 = ai_main.tfidf_vectorize(jd_full)
            raw_sig = ai_main.tfidf_cosine_similarity(v1, v2)
            lat_tf.append((time.perf_counter() - t0) * 1000.0)
            s_tf_raw[j_idx, r_idx] = raw_sig * 100.0
            s_tf_legacy[j_idx, r_idx] = min(98.0, max(15.0, math.sqrt(raw_sig) * 110.0))

            # 4. LOJO Sublinear TF-IDF (1-2gram, stopword filtered)
            t0 = time.perf_counter()
            r_tfidf = tfidf_vec.transform([r_text])
            tfidf_sim = float((r_tfidf @ jd_tfidf.T).toarray()[0, 0])
            lat_tfidf.append((time.perf_counter() - t0) * 1000.0)
            s_tfidf_lojo[j_idx, r_idx] = tfidf_sim * 100.0

            # 5. ONNX all-MiniLM-L6-v2
            t0 = time.perf_counter()
            e1 = ai_main.get_embedding(r_text)
            e2 = ai_main.get_embedding(jd_full)
            sim = float(np.dot(e1, e2))
            lat_onnx.append((time.perf_counter() - t0) * 1000.0)
            s_onnx[j_idx, r_idx] = max(0.0, min(100.0, sim * 100.0))

    # LOJO Cross-Mode Calibration Study: align TF-IDF (and sqrt TF) to ONNX score scale
    s_tf_lojo_cal = np.zeros_like(s_tf_raw)
    s_tfidf_lojo_cal = np.zeros_like(s_tfidf_lojo)
    cal_params_tf = []
    cal_params_tfidf = []

    for held_j in range(n_jds):
        train_mask = np.ones(n_jds, dtype=bool)
        train_mask[held_j] = False

        # Fit affine mapping on sqrt(raw_tf) -> ONNX score on 5 training JDs
        x_tf_tr = np.sqrt(s_tf_raw[train_mask].ravel() / 100.0).reshape(-1, 1)
        y_tr = s_onnx[train_mask].ravel()
        reg_tf = LinearRegression().fit(x_tf_tr, y_tr)
        cal_params_tf.append((float(reg_tf.intercept_), float(reg_tf.coef_[0])))

        x_tf_te = np.sqrt(s_tf_raw[held_j] / 100.0).reshape(-1, 1)
        s_tf_lojo_cal[held_j] = np.clip(reg_tf.predict(x_tf_te), 0.0, 100.0)

        # Fit affine mapping on sqrt(tfidf) -> ONNX score on 5 training JDs
        x_ti_tr = np.sqrt(s_tfidf_lojo[train_mask].ravel() / 100.0).reshape(-1, 1)
        reg_ti = LinearRegression().fit(x_ti_tr, y_tr)
        cal_params_tfidf.append((float(reg_ti.intercept_), float(reg_ti.coef_[0])))

        x_ti_te = np.sqrt(s_tfidf_lojo[held_j] / 100.0).reshape(-1, 1)
        s_tfidf_lojo_cal[held_j] = np.clip(reg_ti.predict(x_ti_te), 0.0, 100.0)

    # Evaluate ranking metrics
    results = {
        "corpus": {
            "num_resumes": n_res,
            "num_jds": n_jds,
            "num_pairs": n_res * n_jds,
            "relevance_counts": {str(k): int(v) for k, v in sorted(rel_counts.items())},
        },
        "ranking": {
            "keyword_catalog": evaluate_ranking(s_keyword, rel_matrix, lat_keyword),
            "unigram_tf_raw": evaluate_ranking(s_tf_raw, rel_matrix, lat_tf),
            "unigram_tf_legacy_110sqrt": evaluate_ranking(s_tf_legacy, rel_matrix, lat_tf),
            "tfidf_sublinear_lojo": evaluate_ranking(s_tfidf_lojo, rel_matrix, lat_tfidf),
            "tfidf_lojo_calibrated": evaluate_ranking(s_tfidf_lojo_cal, rel_matrix, lat_tfidf),
            "onnx_minilm_l6_v2": evaluate_ranking(s_onnx, rel_matrix, lat_onnx),
        },
        "calibration_vs_onnx": {},
        "adversarial_keyword_stuffing": {},
    }

    # Evaluate scale alignment against ONNX at thresholds T=45 and T=50
    onnx_flat = s_onnx.ravel()
    candidates_for_cal = {
        "unigram_tf_raw": s_tf_raw.ravel(),
        "unigram_tf_legacy_110sqrt": s_tf_legacy.ravel(),
        "tf_sqrt_lojo_calibrated": s_tf_lojo_cal.ravel(),
        "tfidf_sublinear_raw": s_tfidf_lojo.ravel(),
        "tfidf_sqrt_lojo_calibrated": s_tfidf_lojo_cal.ravel(),
    }
    for name, pred_flat in candidates_for_cal.items():
        mae = float(mean_absolute_error(onnx_flat, pred_flat))
        rmse = float(math.sqrt(mean_squared_error(onnx_flat, pred_flat)))
        pr, _ = pearsonr(onnx_flat, pred_flat)
        agr50 = float(np.mean((onnx_flat >= 50.0) == (pred_flat >= 50.0)) * 100.0)
        kap50 = float(cohen_kappa_score(onnx_flat >= 50.0, pred_flat >= 50.0))
        agr45 = float(np.mean((onnx_flat >= 45.0) == (pred_flat >= 45.0)) * 100.0)
        kap45 = float(cohen_kappa_score(onnx_flat >= 45.0, pred_flat >= 45.0))
        results["calibration_vs_onnx"][name] = {
            "mean_score": round(float(np.mean(pred_flat)), 2),
            "std_score": round(float(np.std(pred_flat)), 2),
            "mae_vs_onnx": round(mae, 2),
            "rmse_vs_onnx": round(rmse, 2),
            "pearson_r_vs_onnx": round(float(pr), 4),
            "agree_at_45_pct": round(agr45, 1),
            "kappa_at_45": round(kap45, 3),
            "agree_at_50_pct": round(agr50, 1),
            "kappa_at_50": round(kap50, 3),
        }

    results["calibration_vs_onnx"]["onnx_minilm_l6_v2_ref"] = {
        "mean_score": round(float(np.mean(onnx_flat)), 2),
        "std_score": round(float(np.std(onnx_flat)), 2),
        "mean_rel0": round(float(np.mean(onnx_flat[rel_matrix.ravel() == 0])), 2),
        "mean_rel1": round(float(np.mean(onnx_flat[rel_matrix.ravel() == 1])), 2),
        "mean_rel2": round(float(np.mean(onnx_flat[rel_matrix.ravel() == 2])), 2),
        "mean_rel3": round(float(np.mean(onnx_flat[rel_matrix.ravel() == 3])), 2),
    }

    mean_a_tf = float(np.mean([p[0] for p in cal_params_tf]))
    mean_b_tf = float(np.mean([p[1] for p in cal_params_tf]))
    mean_a_ti = float(np.mean([p[0] for p in cal_params_tfidf]))
    mean_b_ti = float(np.mean([p[1] for p in cal_params_tfidf]))
    results["fitted_calibration_params"] = {
        "tf_sqrt_alpha": round(mean_a_tf, 2),
        "tf_sqrt_beta": round(mean_b_tf, 2),
        "tfidf_sqrt_alpha": round(mean_a_ti, 2),
        "tfidf_sqrt_beta": round(mean_b_ti, 2),
    }

    # Diagnostic 2: Synonym-paraphrase vs Keyword-stuffed profiles inside matching track
    track_to_jd = {
        "backend": 0, "fullstack": 1, "ml_nlp": 2,
        "embedded": 3, "cloud_sre": 4, "java_data": 5
    }
    syn_scores = {"keyword": [], "tf_raw": [], "tfidf": [], "onnx": []}
    stuff_scores = {"keyword": [], "tf_raw": [], "tfidf": [], "onnx": []}
    direct_scores = {"keyword": [], "tf_raw": [], "tfidf": [], "onnx": []}

    for r_idx, res in enumerate(resumes):
        j_idx = track_to_jd[res["track"]]
        bucket = None
        if res["style"] == "synonym" and rel_matrix[j_idx, r_idx] >= 2:
            bucket = syn_scores
        elif res["style"] == "stuffed":
            bucket = stuff_scores
        elif res["style"] == "direct" and rel_matrix[j_idx, r_idx] == 3:
            bucket = direct_scores
        if bucket is not None:
            bucket["keyword"].append(float(s_keyword[j_idx, r_idx]))
            bucket["tf_raw"].append(float(s_tf_raw[j_idx, r_idx]))
            bucket["tfidf"].append(float(s_tfidf_lojo[j_idx, r_idx]))
            bucket["onnx"].append(float(s_onnx[j_idx, r_idx]))

    for label, b in [("direct_rel3", direct_scores), ("synonym_paraphrase", syn_scores), ("keyword_stuffed", stuff_scores)]:
        results["adversarial_keyword_stuffing"][label] = {
            k: round(float(np.mean(v)), 2) for k, v in b.items()
        }

    out_path = os.path.join(os.path.dirname(__file__), "results_resume_matcher.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
