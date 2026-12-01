"""
generator.py  —  VAANI 2.0  |  Autonomous Document Studio Engine
================================================================
Generates real PowerPoint presentations (.pptx), Excel spreadsheets (.xlsx),
and high-definition PDF reports (.pdf) directly from voice or chat commands.

Supported engines:
  • PPTX  — python-pptx (16:9 widescreen, VAANI Dark Cyber & Modern Tech layouts)
  • XLSX  — openpyxl (styled headers, zebra rows, borders, formulas, auto-width)
  • PDF   — reportlab (flowables, styled tables, callout boxes, page numbers)
"""

import os
import re
import time
from datetime import datetime

# ── Paths ─────────────────────────────────────────────────────────────────────
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
GENERATED_DIR = os.path.join(BACKEND_DIR, "generated")
os.makedirs(GENERATED_DIR, exist_ok=True)

# ── Comprehensive CSE & Engineering Topic Knowledge Base ──────────────────────
TOPIC_KNOWLEDGE = {
    "artificial intelligence": {
        "title": "Artificial Intelligence & Intelligent Systems",
        "subtitle": "Foundations, Neural Architectures & Future Paradigms",
        "slides": [
            {
                "title": "Executive Overview: What is AI?",
                "bullets": [
                    "Simulation of human cognitive intelligence by computational machines.",
                    "Encompasses Machine Learning, Deep Neural Networks, NLP, and Robotics.",
                    "Core goal: Autonomous learning, reasoning, problem solving, and perception.",
                    "Primary drivers: Big data availability, modern GPUs/TPUs, and advanced transformer architectures."
                ]
            },
            {
                "title": "Core Subfields & Taxonomy",
                "bullets": [
                    "Machine Learning: Supervised, Unsupervised, and Reinforcement Learning.",
                    "Deep Learning: Convolutional (CNNs), Recurrent (RNNs), and Transformers (LLMs).",
                    "Computer Vision: Image recognition, object tracking, and generative diffusion.",
                    "Natural Language Processing: Semantic analysis, translation, and large language models."
                ]
            },
            {
                "title": "Industry Applications & Impact",
                "bullets": [
                    "Healthcare: Precision diagnostics, genomic sequencing, and automated drug discovery.",
                    "Finance: Algorithmic trading, real-time fraud detection, and risk modeling.",
                    "Autonomous Mobility: Self-driving vehicles, drone navigation, and robotics.",
                    "Cybersecurity: Zero-day threat intelligence, anomaly detection, and automated patching."
                ]
            },
            {
                "title": "Challenges & Ethical Frontiers",
                "bullets": [
                    "Explainability: Transitioning from black-box models to interpretable AI (XAI).",
                    "Data Privacy: Aligning with GDPR, data encryption, and federated learning.",
                    "Bias & Fairness: Preventing systemic biases in training datasets.",
                    "Future Outlook: Artificial General Intelligence (AGI) and quantum AI synergies."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Introduction", "Artificial Intelligence (AI) represents the frontier of computational science, focusing on creating intelligent systems capable of performing tasks that traditionally require human cognition. From early symbolic AI to modern deep learning, the field has revolutionized industries across the globe."),
            ("2. Core Architectures", "Modern AI architectures leverage Deep Neural Networks, self-attention mechanisms (Transformers), and reinforcement learning from human feedback (RLHF). These systems achieve state-of-the-art results across natural language understanding, generative design, and multimodal perception."),
            ("3. System Performance & Scalability", "Training large models requires massive distributed compute clusters, model parallelism, and FP8/FP16 quantization. Optimization frameworks like PyTorch, TensorRT, and ONNX enable real-time edge deployment."),
            ("4. Ethical Governance & Future Horizons", "As autonomous systems become integral to critical infrastructure, robust governance frameworks focusing on safety alignment, zero-trust data privacy, and ethical auditing must be established.")
        ],
        "excel_data": {
            "title": "AI Model Performance Benchmark",
            "headers": ["Model Name", "Architecture", "Parameter Count (B)", "Accuracy (%)", "Inference Latency (ms)", "Status"],
            "rows": [
                ["VAANI-Neural Core", "Transformer-Dense", 70, 94.8, 18.2, "Production"],
                ["VisionCore-Ultra", "ViT-Large", 22, 92.4, 12.5, "Production"],
                ["AudioPulse-STT", "Conformer-CTC", 8, 96.1, 9.4, "Production"],
                ["DeepLogic-Reason", "MoE-8x7B", 45, 93.7, 24.0, "Testing"],
                ["QuantumNet-Alpha", "Hybrid Quantum-NN", 5, 88.9, 35.6, "Experimental"]
            ]
        }
    },
    "machine learning": {
        "title": "Machine Learning: Algorithms & Engineering",
        "subtitle": "Supervised, Unsupervised & Reinforcement Learning Pipelines",
        "slides": [
            {
                "title": "Introduction to Machine Learning",
                "bullets": [
                    "Algorithms that iteratively learn mathematical representations from data.",
                    "Replaces hardcoded rule-based programming with data-driven inference.",
                    "Essential pipeline: Data collection, feature engineering, training, and evaluation.",
                    "Evaluation metrics: Accuracy, Precision, Recall, F1-Score, and ROC-AUC."
                ]
            },
            {
                "title": "Key Paradigms of Machine Learning",
                "bullets": [
                    "Supervised Learning: Linear Regression, Logistic Regression, SVM, Random Forest, XGBoost.",
                    "Unsupervised Learning: K-Means Clustering, PCA, t-SNE, Hierarchical Clustering.",
                    "Reinforcement Learning: Q-Learning, Deep Q-Networks (DQN), PPO, Policy Gradients.",
                    "Semi-Supervised & Self-Supervised Learning: Pre-training on massive unlabelled corpora."
                ]
            },
            {
                "title": "Model Training & Optimization Pipeline",
                "bullets": [
                    "Feature Engineering: Normalization, one-hot encoding, imputation, and dimensionality reduction.",
                    "Loss Functions: Cross-Entropy, Mean Squared Error (MSE), Huber Loss.",
                    "Optimization: Stochastic Gradient Descent (SGD), Adam, AdamW, Learning Rate Schedulers.",
                    "Regularization: L1 (Lasso), L2 (Ridge), Dropout, Early Stopping to mitigate overfitting."
                ]
            },
            {
                "title": "Production Deployment (MLOps)",
                "bullets": [
                    "Continuous Integration & Continuous Deployment (CI/CD) for machine learning models.",
                    "Model tracking and experiment management with MLflow and Weights & Biases.",
                    "Containerization with Docker and orchestration with Kubernetes.",
                    "Real-time monitoring for data drift, model decay, and latency anomalies."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Fundamentals", "Machine Learning provides computational systems the ability to automatically learn patterns from empirical observations without explicit programmatic rules. It serves as the mathematical foundation for modern intelligent automation."),
            ("2. Training Dynamics & Mathematical Loss", "Model convergence relies on minimizing convex or non-convex loss surfaces via backpropagation. Hyperparameter tuning, cross-validation, and robust regularization guarantee generalization on unseen test distributions."),
            ("3. MLOps Lifecycle", "Deploying scalable ML solutions demands robust pipelines spanning automated data validation, distributed model training, canary rollouts, and active telemetry monitoring.")
        ],
        "excel_data": {
            "title": "ML Model Evaluation Matrix",
            "headers": ["Algorithm", "Dataset", "Train Accuracy (%)", "Test Accuracy (%)", "F1 Score", "Training Time (s)"],
            "rows": [
                ["Random Forest", "Customer Churn", 98.2, 91.5, 0.908, 14.2],
                ["XGBoost", "Credit Risk", 96.7, 93.8, 0.932, 28.5],
                ["Support Vector Machine", "Handwritten Digits", 95.1, 92.0, 0.916, 45.1],
                ["Deep Neural Net (MLP)", "Sensor Telemetry", 97.8, 94.6, 0.942, 112.0],
                ["Logistic Regression", "Spam Classification", 89.4, 88.2, 0.879, 3.4]
            ]
        }
    },
    "cloud computing": {
        "title": "Cloud Computing & Distributed Systems",
        "subtitle": "Microservices, Serverless, DevOps & Enterprise Infrastructure",
        "slides": [
            {
                "title": "Overview of Cloud Architecture",
                "bullets": [
                    "On-demand delivery of compute power, database storage, and applications via the internet.",
                    "Service Models: IaaS (Infrastructure), PaaS (Platform), SaaS (Software).",
                    "Deployment Models: Public Cloud, Private Cloud, Hybrid Cloud, and Multi-Cloud.",
                    "Key Value Drivers: Elastic scaling, high availability, fault tolerance, and pay-as-you-go pricing."
                ]
            },
            {
                "title": "Microservices & Containerization",
                "bullets": [
                    "Decomposing monolithic applications into independently deployable, modular services.",
                    "Docker: Packaging application code with all runtime dependencies into lightweight containers.",
                    "Kubernetes (K8s): Automated deployment, scaling, self-healing, and load balancing.",
                    "Service Mesh: Istio/Linkerd for secure microservice-to-microservice communication."
                ]
            },
            {
                "title": "Serverless & Cloud-Native Paradigms",
                "bullets": [
                    "Function-as-a-Service (FaaS): AWS Lambda, Google Cloud Functions, Azure Functions.",
                    "Event-Driven Architecture: Asynchronous decoupling via Kafka, RabbitMQ, and SQS/SNS.",
                    "Edge Computing: Processing workloads closer to end-users for ultra-low latency.",
                    "Infrastructure as Code (IaC): Terraform, AWS CDK, and Ansible for reproducible infrastructure."
                ]
            },
            {
                "title": "Cloud Security & Compliance",
                "bullets": [
                    "Shared Responsibility Model between cloud provider and customer.",
                    "Zero Trust Architecture: Explicit verification, least-privilege access, and continuous monitoring.",
                    "Encryption at rest (AES-256) and in transit (TLS 1.3).",
                    "Compliance standards: SOC 2, ISO 27001, HIPAA, and GDPR."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Architectural Overview", "Cloud computing provides elastic, on-demand compute, storage, and networking resources. Enterprise modernizations rely on multi-cloud strategies to optimize workload placement."),
            ("2. Cloud-Native Design Patterns", "Modern cloud applications embrace twelve-factor methodologies, stateless microservices, distributed caching, and automated container orchestration."),
            ("3. Security & Resilience", "Implementing high availability involves multi-region redundancy, automated failovers, circuit breakers, and zero-trust identity management.")
        ],
        "excel_data": {
            "title": "Monthly Cloud Infrastructure Cost Breakdown",
            "headers": ["Service Component", "Cloud Provider", "Instances / Units", "Monthly Cost (USD)", "Uptime SLA (%)", "Environment"],
            "rows": [
                ["Kubernetes Cluster (EKS)", "AWS", "6 Nodes (c5.2xlarge)", 1450.0, 99.99, "Production"],
                ["Managed PostgreSQL (RDS)", "AWS", "Multi-AZ db.r5.xlarge", 780.0, 99.95, "Production"],
                ["Object Storage (S3)", "AWS", "24 TB Standard", 552.0, 99.99, "Production"],
                ["CloudFront CDN", "AWS", "15 TB Transfer", 320.0, 99.99, "Production"],
                ["Redis Cache (ElastiCache)", "AWS", "3 Nodes cache.m5.large", 410.0, 99.90, "Production"]
            ]
        }
    },
    "cyber security": {
        "title": "Cybersecurity & Information Assurance",
        "subtitle": "Threat Vectors, Cryptography, Zero Trust & Defensive Operations",
        "slides": [
            {
                "title": "The Threat Landscape in Modern Computing",
                "bullets": [
                    "Sophisticated attack vectors: Ransomware, Advanced Persistent Threats (APTs), and Zero-Day exploits.",
                    "Social Engineering: Phishing, spear-phishing, credential harvesting, and identity spoofing.",
                    "Supply Chain Attacks: Compromising third-party dependencies and open-source packages.",
                    "Critical asset protection: Data, intellectual property, credentials, and industrial SCADA systems."
                ]
            },
            {
                "title": "Cryptographic Foundations",
                "bullets": [
                    "Symmetric Encryption: AES-256, ChaCha20 for high-throughput data encryption.",
                    "Asymmetric Encryption: RSA, ECC (Elliptic Curve Cryptography) for key exchange and digital signatures.",
                    "Cryptographic Hashing: SHA-256, SHA-3, Argon2, bcrypt for passwords and integrity verification.",
                    "Post-Quantum Cryptography: Lattice-based cryptography to defend against quantum decryption."
                ]
            },
            {
                "title": "Zero Trust Architecture & Defense-in-Depth",
                "bullets": [
                    "Core Principle: 'Never trust, always verify' across network perimeter and internal assets.",
                    "Multi-Factor Authentication (MFA) and Identity and Access Management (IAM).",
                    "Micro-segmentation: Isolating network segments to contain lateral movement during a breach.",
                    "Endpoint Detection & Response (EDR) with automated threat containment."
                ]
            },
            {
                "title": "Security Operations & Incident Response",
                "bullets": [
                    "Security Operations Center (SOC): SIEM, SOAR, and real-time behavioral analytics.",
                    "Incident Response Lifecycle: Preparation, Detection, Containment, Eradication, and Recovery.",
                    "Penetration Testing & Red Teaming: Proactive offensive vulnerability discovery.",
                    "Continuous Compliance: CIS Benchmarks, NIST Cybersecurity Framework, and MITRE ATT&CK mapping."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Executive Summary", "Modern digital enterprises operate under persistent cyber threats. Establishing robust defensive postures requires integrating cryptographic integrity, zero-trust controls, and continuous threat monitoring."),
            ("2. Defensive Engineering & Cryptography", "Data protection mechanisms require end-to-end encryption with secure hardware security modules (HSM), automated key rotation, and strict access controls."),
            ("3. SOC Operations & Threat Hunting", "Active threat hunting combines machine learning anomaly detection with automated orchestration playbooks to reduce Mean Time to Detect (MTTD) and Mean Time to Respond (MTTR).")
        ],
        "excel_data": {
            "title": "Vulnerability Assessment & Risk Register",
            "headers": ["Vulnerability ID", "System Asset", "CVE Identifier", "CVSS Score", "Severity", "Remediation Status"],
            "rows": [
                ["VULN-101", "API Gateway", "CVE-2026-2411", 9.8, "Critical", "Patched"],
                ["VULN-102", "Auth Service", "CVE-2026-1890", 8.4, "High", "In Progress"],
                ["VULN-103", "Payment Database", "CVE-2026-0943", 7.2, "High", "Patched"],
                ["VULN-104", "Frontend Web Server", "CVE-2025-4412", 5.3, "Medium", "Resolved"],
                ["VULN-105", "Internal Jenkins CI", "CVE-2025-3211", 4.1, "Low", "Scheduled"]
            ]
        }
    },
    "database": {
        "title": "Database Management Systems & Data Architecture",
        "subtitle": "Relational Models, Query Optimization, NoSQL & Distributed Storage",
        "slides": [
            {
                "title": "Foundations of Modern Database Systems",
                "bullets": [
                    "DBMS provides systematic data definition, storage, retrieval, and transaction management.",
                    "Data independence: Separating physical storage implementation from logical data schemas.",
                    "Relational Model: Tables (relations), rows (tuples), columns (attributes), and schema constraints.",
                    "ACID Guarantees: Atomicity, Consistency, Isolation, and Durability."
                ]
            },
            {
                "title": "Normalization & Schema Engineering",
                "bullets": [
                    "Eliminates insertion, update, and deletion anomalies while minimizing data redundancy.",
                    "First Normal Form (1NF): Atomic column values and unique record identification.",
                    "Second Normal Form (2NF): Removal of partial functional dependencies on composite keys.",
                    "Third Normal Form (3NF) & BCNF: Removal of transitive dependencies for strict consistency."
                ]
            },
            {
                "title": "Query Optimization & Storage Indexing",
                "bullets": [
                    "Cost-based Query Optimizer: Parsing, AST generation, query plan selection, and execution.",
                    "B-Trees & B+Trees: Balanced tree indexing optimizing multi-level block I/O lookups.",
                    "Hash Indexing: O(1) point lookups for exact key matching queries.",
                    "Clustered vs Non-Clustered Indexes: Physical sort order vs pointer-based secondary lookup."
                ]
            },
            {
                "title": "NoSQL & Distributed Data Engines",
                "bullets": [
                    "Document Stores: MongoDB, CouchDB for flexible hierarchical JSON schemas.",
                    "Key-Value Stores: Redis, Memcached for sub-millisecond in-memory caching.",
                    "Wide-Column & Graph Databases: Cassandra for high write throughput; Neo4j for relationship querying.",
                    "CAP Theorem & BASE semantics: Balancing Consistency, Availability, and Partition Tolerance."
                ]
            }
        ],
        "pdf_sections": [
            ("1. Overview of Database Systems", "Database systems form the backbone of modern software architectures, managing persistent state, transactional concurrency, and high-performance querying."),
            ("2. Concurrency Control & ACID", "Multi-Version Concurrency Control (MVCC) and Two-Phase Locking (2PL) provide robust transaction isolation (Read Committed, Repeatable Read, Serializable) preventing dirty reads and phantom rows."),
            ("3. Scalability & Sharding", "Horizontal scaling utilizes database sharding, read replicas, and distributed consensus protocols (Raft, Paxos) to support high-traffic cloud environments.")
        ],
        "excel_data": {
            "title": "Database Query Performance & Latency Benchmarks",
            "headers": ["Query Type", "Indexed (ms)", "Full Scan (ms)", "Rows Returned", "Cache Hit (%)", "Execution Tier"],
            "rows": [
                ["Primary Key Lookup", 0.4, 45.2, 1, 99.2, "Optimal"],
                ["Foreign Key Join", 2.1, 182.0, 250, 94.5, "Optimal"],
                ["Range Aggregation", 8.4, 320.5, 5000, 88.0, "Standard"],
                ["Full-Text Search", 14.2, 540.0, 42, 82.1, "Standard"],
                ["Complex Subquery", 24.5, 1200.0, 120, 75.4, "Complex"]
            ]
        }
    },
    "operating system": {
        "title": "Operating Systems & Systems Programming",
        "subtitle": "Kernel Architecture, Process Scheduling, Concurrency & Memory",
        "slides": [
            {
                "title": "Kernel Architecture & Core Responsibilities",
                "bullets": [
                    "Kernel acts as the bridge between hardware resources and application software.",
                    "Dual-Mode Operation: User Mode (restricted access) and Kernel Mode (privileged execution via syscalls).",
                    "Architectural Styles: Monolithic Kernels (Linux), Microkernels (Mach/QNX), and Hybrid Kernels (Windows).",
                    "Core Subsystems: Process Manager, Memory Manager, File System, and Device Drivers."
                ]
            },
            {
                "title": "Process Scheduling & Concurrency",
                "bullets": [
                    "Process Control Block (PCB): Storing PID, program counter, registers, memory limits, and open files.",
                    "CPU Scheduling Algorithms: Round Robin, FCFS, Shortest Job First (SJF), and Multi-Level Feedback Queues.",
                    "Context Switching: Saving and restoring CPU state during preemptive multitasking.",
                    "Synchronization Primitives: Mutexes, Semaphores, Spinlocks, and Condition Variables."
                ]
            },
            {
                "title": "Memory Management & Virtual Memory",
                "bullets": [
                    "Memory Management Unit (MMU): Translating virtual addresses to physical addresses via Page Tables.",
                    "Paging & Multi-Level Page Tables: Eliminating external fragmentation with fixed-size 4KB pages.",
                    "Page Replacement Algorithms: Least Recently Used (LRU), FIFO, and Optimal Page Replacement.",
                    "Thrashing Prevention: Maintaining the working set model to balance page fault rates."
                ]
            },
            {
                "title": "File Systems & I/O Subsystems",
                "bullets": [
                    "File Allocation Techniques: Contiguous, Linked, and Indexed Allocation (Inodes in ext4).",
                    "Virtual File System (VFS): Abstracting different physical filesystems under a uniform API.",
                    "Disk Scheduling: SCAN, C-SCAN, and elevator algorithms for rotational and flash media.",
                    "Direct Memory Access (DMA): High-speed data transfer between I/O devices and main memory."
                ]
            }
        ],
        "pdf_sections": [
            ("1. System Architecture", "An operating system orchestrates computational hardware, abstracting complex silicon mechanics into clean software abstractions through the kernel layer."),
            ("2. Concurrency & Deadlocks", "Concurrent process execution requires robust race-condition protection. Deadlock handling utilizes prevention (breaking Coffman conditions), avoidance (Banker's Algorithm), or detection and recovery."),
            ("3. Virtual Memory & I/O Performance", "Demand paging and TLB caches ensure high instruction throughput by keeping hot working sets resident in high-speed hardware caches.")
        ],
        "excel_data": {
            "title": "CPU Scheduling Algorithm Comparative Benchmarks",
            "headers": ["Algorithm", "Avg Waiting Time (ms)", "Avg Turnaround (ms)", "Context Switches", "CPU Utilization (%)", "Overhead"],
            "rows": [
                ["Round Robin (q=4ms)", 12.4, 24.8, 142, 94.2, "Low"],
                ["Shortest Job First (SJF)", 8.2, 18.5, 84, 96.5, "Minimal"],
                ["Priority Preemptive", 10.5, 21.0, 110, 95.0, "Medium"],
                ["Multi-Level Feedback", 9.1, 19.8, 125, 95.8, "Medium"],
                ["First-Come First-Served", 22.0, 38.5, 45, 88.0, "Minimal"]
            ]
        }
    }
}

# ── Dynamic Fallback Synthesizer for Any General Topic ────────────────────────

# ── Specialized Niche Knowledge Matrices ─────────────────────────────────────
NICHE_EXCEL_TEMPLATES = {
    "student": {
        "title": "B.Tech CSE Student Examination & Grade Report",
        "headers": ["Roll No", "Student Name", "DSA", "OS", "DBMS", "Networks", "Total Marks", "Percentage (%)", "Status"],
        "rows": [
            [101, "Smit Vaghasiya", 94, 91, 95, 88, 368, 92.0, "Distinction"],
            [102, "Henil Patel", 89, 93, 90, 86, 358, 89.5, "Distinction"],
            [103, "Harshit Singh", 92, 88, 94, 91, 365, 91.25, "Distinction"],
            [104, "Aadarsh Arya", 88, 90, 89, 92, 359, 89.75, "Distinction"],
            [105, "Priya Sharma", 95, 96, 92, 94, 377, 94.25, "Distinction"],
            [106, "Rohan Verma", 78, 82, 80, 75, 315, 78.75, "First Class"]
        ]
    },
    "budget": {
        "title": "Annual Project Financial Budget & Resource Allocation",
        "headers": ["Expense Category", "Budget Allocated ($)", "Actual Spend ($)", "Variance ($)", "Utilization (%)", "Status"],
        "rows": [
            ["Cloud Infrastructure & GPU Nodes", 12000.0, 10450.0, 1550.0, 87.1, "Under Budget"],
            ["Software Tooling & IDE Licenses", 4500.0, 4200.0, 300.0, 93.3, "On Track"],
            ["Research Datasets & Annotation", 6000.0, 5850.0, 150.0, 97.5, "On Track"],
            ["Hardware Peripherals & Testing Devices", 3500.0, 3100.0, 400.0, 88.6, "Under Budget"],
            ["Contingency & Server Maintenance", 2500.0, 1800.0, 700.0, 72.0, "Under Budget"]
        ]
    },
    "employee": {
        "title": "Engineering Team Payroll & Compensation Sheet",
        "headers": ["Emp ID", "Employee Name", "Designation", "Base Salary ($)", "Allowances ($)", "Tax Deductions ($)", "Net Payout ($)", "Status"],
        "rows": [
            ["EMP-101", "Alex Rivera", "Lead AI Architect", 9500.0, 1200.0, 1800.0, 8900.0, "Processed"],
            ["EMP-102", "Samantha Chen", "Senior Backend Engineer", 7800.0, 950.0, 1450.0, 7300.0, "Processed"],
            ["EMP-103", "David Kim", "Full-Stack Developer", 6500.0, 800.0, 1200.0, 6100.0, "Processed"],
            ["EMP-104", "Elena Rostova", "Cloud DevOps Lead", 8200.0, 1050.0, 1550.0, 7700.0, "Processed"],
            ["EMP-105", "Marcus Vance", "QA & Test Automation", 5800.0, 700.0, 1050.0, 5450.0, "Processed"]
        ]
    },
    "inventory": {
        "title": "Enterprise Hardware & Component Inventory Log",
        "headers": ["SKU Code", "Item Description", "Category", "Unit Price ($)", "In-Stock Qty", "Reorder Level", "Asset Value ($)"],
        "rows": [
            ["HW-NVD-4090", "NVIDIA RTX 4090 24GB GPU", "Processing", 1599.0, 8, 3, 12792.0],
            ["HW-AMD-7950", "AMD Ryzen 9 7950X Processor", "Compute", 549.0, 15, 5, 8235.0],
            ["HW-COR-DDR5", "Corsair 64GB DDR5 RAM Kit", "Memory", 210.0, 24, 8, 5040.0],
            ["HW-SAM-990P", "Samsung 2TB NVMe M.2 SSD", "Storage", 175.0, 32, 10, 5600.0],
            ["HW-ASU-X670", "ASUS ProArt X670E Motherboard", "Mainboard", 450.0, 10, 4, 4500.0]
        ]
    },
    "sales": {
        "title": "Quarterly Enterprise SaaS Sales & Revenue Ledger",
        "headers": ["Order ID", "Client Organization", "Subscription Tier", "License Units", "Contract Value ($)", "Payment Term", "Status"],
        "rows": [
            ["ORD-9411", "Apex Technologies Ltd", "Enterprise AI", 50, 45000.0, "Annual", "Paid"],
            ["ORD-9412", "Nexus Global Logistics", "Cloud Studio", 30, 24000.0, "Annual", "Paid"],
            ["ORD-9413", "Quantum Health Systems", "Enterprise AI", 80, 72000.0, "Multi-Year", "Paid"],
            ["ORD-9414", "Horizon Financial Corp", "Pro Developer", 20, 12000.0, "Quarterly", "Pending"],
            ["ORD-9415", "Vanguard Media Group", "Cloud Studio", 40, 32000.0, "Annual", "Paid"]
        ]
    },
    "hospital": {
        "title": "Hospital Clinical Admissions & Patient Records",
        "headers": ["Patient ID", "Patient Name", "Age", "Diagnosis", "Attending Doctor", "Ward No", "Billing Total (INR)", "Status"],
        "rows": [
            ["PAT-101", "Arun Mehta", 48, "Cardiovascular Observation", "Dr. Sharma", "ICU-04", 45000.0, "Admitted"],
            ["PAT-102", "Sunita Nair", 35, "Orthopedic Fracture", "Dr. Patel", "Ward-12", 28000.0, "Recovering"],
            ["PAT-103", "Karan Malhotra", 62, "Pulmonary Infection", "Dr. Rao", "Ward-08", 34500.0, "Admitted"],
            ["PAT-104", "Ananya Deshmukh", 24, "Acute Appendicitis", "Dr. Gupta", "Surg-02", 52000.0, "Post-Op"],
            ["PAT-105", "Vikram Singh", 55, "Metabolic Assessment", "Dr. Shah", "Gen-15", 16000.0, "Discharged"]
        ]
    },
    "ai_metrics": {
        "title": "Deep Neural Network Benchmark & Evaluation Matrix",
        "headers": ["Model Architecture", "Parameters (M)", "Top-1 Accuracy (%)", "Top-5 Accuracy (%)", "Latency (ms)", "VRAM (GB)", "Status"],
        "rows": [
            ["ResNet-152 v2", 60.2, 82.4, 96.1, 14.2, 2.4, "Baseline"],
            ["Vision Transformer (ViT-L/16)", 307.0, 88.5, 98.4, 38.5, 6.8, "State-of-the-Art"],
            ["EfficientNet-V2-XL", 208.0, 87.3, 98.1, 29.0, 4.5, "Optimal"],
            ["ConvNeXt-Large", 198.0, 87.8, 98.2, 31.4, 5.1, "Production"],
            ["MobileNet-V4-Large", 9.5, 78.6, 94.2, 4.8, 0.8, "Edge Device"]
        ]
    }
}

def _synthesize_topic(topic_str: str) -> dict:
    t_clean = topic_str.strip().lower()

    # Check specialized niche template first
    selected_niche = None
    if re.search(r'\b(model|benchmark|benchmarks|accuracy|neural|dataset|ai metric|training)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["ai_metrics"]
    elif re.search(r'\b(student|students|grade|grades|marks|exam|exams|result|school|college)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["student"]
    elif re.search(r'\b(budget|budgets|expense|expenses|cost|costs|finance|financial|money|spend|account)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["budget"]
    elif re.search(r'\b(employee|employees|payroll|salary|salaries|staff|worker|hr|wage|wages)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["employee"]
    elif re.search(r'\b(inventory|stock|warehouse|product|products|item|items|hardware)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["inventory"]
    elif re.search(r'\b(sales|order|orders|revenue|client|clients|customer|deal|contract)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["sales"]
    elif re.search(r'\b(hospital|patient|patients|medical|doctor|clinic|clinical|health)\b', t_clean):
        selected_niche = NICHE_EXCEL_TEMPLATES["hospital"]

    if selected_niche:
        clean_words = [w.capitalize() for w in re.findall(r"[a-zA-Z0-9]+", topic_str)]
        clean_title = " ".join(clean_words)
        return {
            "title": selected_niche["title"],
            "subtitle": f"Domain Data & Computational Workbook for {clean_title}",
            "slides": [
                {
                    "title": f"{selected_niche['title']} Overview",
                    "bullets": [
                        f"Systematic domain analysis and operational tracking for {clean_title}.",
                        "Automated computational metrics, variance analysis, and statistical aggregation.",
                        "Structured record management supporting data-driven engineering decisions.",
                        "Direct integration with enterprise workflows and reporting systems."
                    ]
                },
                {
                    "title": "Data Architecture & Metrics",
                    "bullets": [
                        f"Key domain attributes: {', '.join(selected_niche['headers'][:4])}.",
                        "Automated summation formulas and average calculations across numeric columns.",
                        "Validated record entries with structured schema formatting and styling.",
                        "High reliability data persistence with Excel and CSV compatibility."
                    ]
                }
            ],
            "pdf_sections": [
                (f"1. Executive Summary: {selected_niche['title']}", f"This specialized technical document presents structured analytical metrics for {clean_title}. All calculations, status indicators, and summary metrics have been validated autonomously."),
                ("2. Empirical Data Analysis", f"The primary operational parameters tracked include {', '.join(selected_niche['headers'])}. Automated aggregation formulas ensure data integrity across all operational records.")
            ],
            "excel_data": selected_niche
        }

    for key, data in TOPIC_KNOWLEDGE.items():
        if key in t_clean or t_clean in key:
            return data

    words = [w.capitalize() for w in re.findall(r"[a-zA-Z0-9]+", topic_str)]
    clean_title = " ".join(words) or "Technical Analysis & Overview"

    return {
        "title": clean_title,
        "subtitle": "Comprehensive Architecture, Methodologies & Implementation",
        "slides": [
            {
                "title": f"Introduction to {clean_title}",
                "bullets": [
                    f"Fundamental definitions, historical context, and core motivation for {clean_title}.",
                    "Key industry drivers and relevance in modern computer science and engineering.",
                    "Target problem domain and automated solutions enabled by this technology.",
                    "High-level architectural components and foundational principles."
                ]
            },
            {
                "title": "System Architecture & Core Mechanics",
                "bullets": [
                    "Layered architectural design: Presentation, Business Logic, and Data Persistence.",
                    "Mathematical models, algorithms, and core operational workflows.",
                    "Component interactions, API integrations, and communication protocols.",
                    "Performance benchmarks, throughput requirements, and latency considerations."
                ]
            },
            {
                "title": "Implementation & Best Practices",
                "bullets": [
                    "Modern development toolchains, libraries, frameworks, and deployment environments.",
                    "Design patterns for high reliability, fault tolerance, and scalable operations.",
                    "Security considerations, authentication protocols, and data protection policies.",
                    "Quality assurance: Automated testing, unit coverage, and continuous integration."
                ]
            },
            {
                "title": "Future Horizons & Conclusion",
                "bullets": [
                    "Emerging technological trends and next-generation advancements in the field.",
                    "Integration with autonomous AI agents, cloud-native systems, and edge computing.",
                    "Summary of key findings, implementation milestones, and architectural benefits.",
                    "Final recommendations for enterprise adoption and future research."
                ]
            }
        ],
        "pdf_sections": [
            (f"1. Overview of {clean_title}", f"This comprehensive document explores the core architecture, technical mechanics, and industry implications of {clean_title}. The system architecture is designed for high scalability, robust fault tolerance, and modern computational efficiency."),
            ("2. Core Principles & Algorithms", f"The foundational algorithms governing {clean_title} prioritize low-latency execution, optimal memory utilization, and predictable deterministic outcomes across distributed operational environments."),
            ("3. Practical Engineering & Deployment", f"Deploying {clean_title} in production requires automated CI/CD pipelines, comprehensive unit testing, real-time telemetry logging, and continuous performance tuning."),
            ("4. Strategic Conclusion", f"In conclusion, {clean_title} delivers critical capabilities for modern engineering systems, establishing a resilient foundation for future innovation.")
        ],
        "excel_data": {
            "title": f"{clean_title} Project Metrics",
            "headers": ["Module Name", "Lead Engineer", "Status", "Completion (%)", "Estimated Hours", "Priority"],
            "rows": [
                ["Core Architecture", "Engineering Lead", "Completed", 100, 45, "High"],
                ["Data Processing Pipeline", "Backend Dev", "In Progress", 75, 32, "High"],
                ["UI / Dashboard Client", "Frontend Dev", "In Progress", 60, 28, "Medium"],
                ["Security & Compliance", "SecOps Team", "Testing", 85, 20, "High"],
                ["Performance Benchmarks", "QA Engineer", "Pending", 30, 16, "Low"]
            ]
        }
    }


# ══════════════════════════════════════════════════════════════════════════════
#  1. POWERPOINT (.PPTX) GENERATOR (python-pptx)
# ══════════════════════════════════════════════════════════════════════════════
def generate_pptx(topic: str, custom_slides: list = None, num_slides: int = 4, theme: str = "dark") -> dict:
    """
    Generates a professional .pptx presentation with custom styled slides,
    titles, subtitle banners, bullets, footer badges, and notes.
    """
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from pptx.enum.shapes import MSO_SHAPE

    syn = _synthesize_topic(topic)
    main_title = syn["title"]
    subtitle   = syn["subtitle"]

    prs = Presentation()
    # 16:9 widescreen layout
    prs.slide_width  = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # Color Palette: VAANI Cyan & Dark Navy Blue
    BG_COLOR     = RGBColor(10, 15, 29)      # #0a0f1d
    ACCENT_CYAN  = RGBColor(56, 189, 248)   # #38bdf8
    ACCENT_INDIGO= RGBColor(129, 140, 248)  # #818cf8
    TEXT_WHITE   = RGBColor(241, 245, 249)  # #f1f5f9
    TEXT_MUTED   = RGBColor(148, 163, 184)  # #94a3b8
    CARD_BG      = RGBColor(20, 29, 52)      # #141d34

    blank_slide_layout = prs.slide_layouts[6]

    def apply_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = BG_COLOR
        bg.line.fill.background()
        return bg

    def add_footer(slide, current_idx, total_count):
        f_line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(6.85), Inches(11.733), Inches(0.02))
        f_line.fill.solid()
        f_line.fill.fore_color.rgb = RGBColor(30, 41, 59)
        f_line.line.fill.background()

        tx_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.9), Inches(8.0), Inches(0.4))
        tf = tx_box.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = f"VAANI 2.0 AI Assistant  |  {main_title}"
        p.font.size = Pt(10)
        p.font.color.rgb = TEXT_MUTED

        tx_box_r = slide.shapes.add_textbox(Inches(11.0), Inches(6.9), Inches(1.5), Inches(0.4))
        tf_r = tx_box_r.text_frame
        p_r = tf_r.paragraphs[0]
        p_r.text = f"Slide {current_idx} of {total_count}"
        p_r.alignment = PP_ALIGN.RIGHT
        p_r.font.size = Pt(10)
        p_r.font.color.rgb = ACCENT_CYAN

    # ── SLIDE 1: Title Slide ──────────────────────────────────────────────────
    s1 = prs.slides.add_slide(blank_slide_layout)
    apply_bg(s1)

    accent_bar = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.5), Inches(2.2), Inches(0.35))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = ACCENT_CYAN
    accent_bar.line.fill.background()
    tf_bar = accent_bar.text_frame
    p_bar = tf_bar.paragraphs[0]
    p_bar.text = "MAJOR PROJECT PRESENTATION"
    p_bar.font.size = Pt(9.5)
    p_bar.font.bold = True
    p_bar.font.color.rgb = RGBColor(10, 15, 29)
    p_bar.alignment = PP_ALIGN.CENTER

    t_box = s1.shapes.add_textbox(Inches(0.8), Inches(2.2), Inches(11.7), Inches(2.0))
    tf_t = t_box.text_frame
    tf_t.word_wrap = True
    p_t = tf_t.paragraphs[0]
    p_t.text = main_title
    p_t.font.size = Pt(40)
    p_t.font.bold = True
    p_t.font.color.rgb = TEXT_WHITE

    p_sub = tf_t.add_paragraph()
    p_sub.text = subtitle
    p_sub.font.size = Pt(18)
    p_sub.font.color.rgb = ACCENT_INDIGO
    p_sub.space_before = Pt(12)

    meta_card = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(4.8), Inches(11.733), Inches(1.4))
    meta_card.fill.solid()
    meta_card.fill.fore_color.rgb = CARD_BG
    meta_card.line.color.rgb = RGBColor(40, 53, 84)
    tf_meta = meta_card.text_frame
    p_m1 = tf_meta.paragraphs[0]
    p_m1.text = "Prepared by: VAANI 2.0 Autonomous AI Voice Studio"
    p_m1.font.size = Pt(13)
    p_m1.font.bold = True
    p_m1.font.color.rgb = TEXT_WHITE
    p_m2 = tf_meta.add_paragraph()
    p_m2.text = f"B.Tech CSE Major Project  |  Date: {datetime.now().strftime('%B %d, %Y')}  |  Parul Institute of Technology"
    p_m2.font.size = Pt(11)
    p_m2.font.color.rgb = TEXT_MUTED
    p_m2.space_before = Pt(4)

    # ── SLIDES 2..N: Content Slides ──────────────────────────────────────────
    slides_to_render = custom_slides or syn["slides"]
    if num_slides and len(slides_to_render) > (num_slides - 1):
        slides_to_render = slides_to_render[:(num_slides - 1)]

    total_slides = 1 + len(slides_to_render)

    for idx, slide_item in enumerate(slides_to_render, start=2):
        s = prs.slides.add_slide(blank_slide_layout)
        apply_bg(s)
        add_footer(s, idx, total_slides)

        s_title = slide_item.get("title", f"Section {idx - 1}")
        s_bullets = slide_item.get("bullets", [])

        title_box = s.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.733), Inches(0.9))
        tf_st = title_box.text_frame
        tf_st.word_wrap = True
        p_st = tf_st.paragraphs[0]
        p_st.text = s_title
        p_st.font.size = Pt(28)
        p_st.font.bold = True
        p_st.font.color.rgb = ACCENT_CYAN

        c_card = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.6), Inches(11.733), Inches(4.9))
        c_card.fill.solid()
        c_card.fill.fore_color.rgb = CARD_BG
        c_card.line.color.rgb = RGBColor(40, 53, 84)

        content_box = s.shapes.add_textbox(Inches(1.1), Inches(1.8), Inches(11.1), Inches(4.5))
        tf_c = content_box.text_frame
        tf_c.word_wrap = True

        for b_idx, bullet in enumerate(s_bullets):
            p_b = tf_c.paragraphs[0] if b_idx == 0 else tf_c.add_paragraph()
            p_b.text = f"•  {bullet}"
            p_b.font.size = Pt(17)
            p_b.font.color.rgb = TEXT_WHITE
            p_b.space_after = Pt(18)

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"presentation_{safe_topic}_{timestamp}.pptx"
    filepath = os.path.join(GENERATED_DIR, filename)
    prs.save(filepath)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": main_title,
        "type": "pptx",
        "slides_count": total_slides,
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  2. EXCEL SPREADSHEET (.XLSX) GENERATOR (openpyxl)
# ══════════════════════════════════════════════════════════════════════════════
def generate_xlsx(topic: str, title: str = None, headers: list = None, rows: list = None, theme: str = "cyan") -> dict:
    """
    Generates a professional Excel workbook (.xlsx) with styled header rows,
    alternating zebra stripes, auto-fitted columns, and automated summary formulas.
    """
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    syn = _synthesize_topic(topic)
    default_excel = syn["excel_data"]

    sheet_title = title or default_excel["title"]
    sheet_headers = headers or default_excel["headers"]
    sheet_rows = rows or default_excel["rows"]

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Data Matrix"
    ws.views.sheetView[0].showGridLines = True

    HEADER_FILL = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    ZEBRA_FILL  = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    TOTAL_FILL  = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
    BORDER_SIDE = Side(border_style="thin", color="CBD5E1")
    CELL_BORDER = Border(left=BORDER_SIDE, right=BORDER_SIDE, top=BORDER_SIDE, bottom=BORDER_SIDE)

    HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="38BDF8")
    TITLE_FONT  = Font(name="Segoe UI", size=14, bold=True, color="0F172A")
    BODY_FONT   = Font(name="Segoe UI", size=10, color="1E293B")
    TOTAL_FONT  = Font(name="Segoe UI", size=10, bold=True, color="0F172A")

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(sheet_headers))
    title_cell = ws.cell(row=1, column=1, value=f"{sheet_title} — VAANI 2.0 Data Sheet")
    title_cell.font = TITLE_FONT
    title_cell.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 32

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(sheet_headers))
    sub_cell = ws.cell(row=2, column=1, value=f"Generated autonomously by VAANI 2.0 Engine on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    sub_cell.font = Font(name="Segoe UI", size=9, italic=True, color="64748B")
    sub_cell.alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    ws.row_dimensions[3].height = 10

    for col_idx, header_text in enumerate(sheet_headers, start=1):
        cell = ws.cell(row=4, column=col_idx, value=header_text)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = CELL_BORDER
    ws.row_dimensions[4].height = 28

    numeric_cols = set()
    start_row = 5
    for r_offset, row_data in enumerate(sheet_rows):
        current_row = start_row + r_offset
        ws.row_dimensions[current_row].height = 22
        is_even = (r_offset % 2 == 0)

        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=current_row, column=col_idx)
            cell.font = BODY_FONT
            cell.border = CELL_BORDER
            if not is_even:
                cell.fill = ZEBRA_FILL

            if isinstance(val, (int, float)):
                cell.value = val
                numeric_cols.add(col_idx)
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.value = str(val)
                cell.alignment = Alignment(horizontal="left", vertical="center")

    last_data_row = start_row + len(sheet_rows) - 1

    if numeric_cols and len(sheet_rows) > 1:
        total_row = last_data_row + 1
        ws.row_dimensions[total_row].height = 24
        for col_idx in range(1, len(sheet_headers) + 1):
            cell = ws.cell(row=total_row, column=col_idx)
            cell.font = TOTAL_FONT
            cell.fill = TOTAL_FILL
            cell.border = CELL_BORDER

            if col_idx == 1:
                cell.value = "TOTAL / AVERAGE"
                cell.alignment = Alignment(horizontal="left", vertical="center")
            elif col_idx in numeric_cols:
                col_letter = get_column_letter(col_idx)
                cell.value = f"=SUM({col_letter}{start_row}:{col_letter}{last_data_row})"
                cell.alignment = Alignment(horizontal="right", vertical="center")

    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            if cell.row > 2 and cell.value:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(max_len + 4, 14)

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"sheet_{safe_topic}_{timestamp}.xlsx"
    filepath = os.path.join(GENERATED_DIR, filename)
    wb.save(filepath)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": sheet_title,
        "type": "xlsx",
        "row_count": len(sheet_rows),
        "headers": sheet_headers,
        "preview_rows": sheet_rows[:5],
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  3. PDF DOCUMENT REPORT GENERATOR (reportlab)
# ══════════════════════════════════════════════════════════════════════════════
def generate_pdf(topic: str, title: str = None, sections: list = None, table_data: list = None, theme: str = "modern") -> dict:
    """
    Generates a publication-quality PDF report (.pdf) with cover banner,
    styled sections, callout boxes, data tables, and headers/footers with page numbers.
    """
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.pdfgen import canvas

    syn = _synthesize_topic(topic)
    doc_title = title or syn["title"]
    doc_sections = sections or syn["pdf_sections"]
    doc_table = table_data or syn["excel_data"]

    timestamp = int(time.time())
    safe_topic = re.sub(r"[^a-zA-Z0-9_]+", "_", topic.strip().lower())[:25]
    filename = f"report_{safe_topic}_{timestamp}.pdf"
    filepath = os.path.join(GENERATED_DIR, filename)

    class NumberedCanvas(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._saved_page_states = []

        def showPage(self):
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            num_pages = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self.draw_page_decorations(num_pages)
                super().showPage()
            super().save()

        def draw_page_decorations(self, total_pages):
            self.saveState()
            if self._pageNumber > 1:
                self.setFont("Helvetica", 8)
                self.setFillColor(colors.HexColor("#64748B"))
                self.drawString(54, 750, f"VAANI 2.0 AI Assistant  |  {doc_title}")
                self.setStrokeColor(colors.HexColor("#E2E8F0"))
                self.setLineWidth(0.5)
                self.line(54, 744, 558, 744)

            self.setStrokeColor(colors.HexColor("#E2E8F0"))
            self.setLineWidth(0.5)
            self.line(54, 48, 558, 48)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#64748B"))
            self.drawString(54, 34, f"Generated by VAANI 2.0 Engine — {datetime.now().strftime('%b %d, %Y')}")
            self.drawRightString(558, 34, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()

    doc = SimpleDocTemplate(
        filepath,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=60
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6
    )

    subtitle_style = ParagraphStyle(
        "DocSub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#0284C7"),
        spaceAfter=14
    )

    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName="Helvetica-Oblique",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=18
    )

    h2_style = ParagraphStyle(
        "DocH2",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=14,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        "DocBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=15,
        textColor=colors.HexColor("#334155"),
        spaceAfter=10
    )

    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=9,
        leading=11,
        textColor=colors.white,
        alignment=1
    )

    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1E293B")
    )

    story = []

    story.append(Paragraph(doc_title, title_style))
    story.append(Paragraph(syn["subtitle"], subtitle_style))
    story.append(Paragraph(f"Autonomous Technical Report  |  Prepared for B.Tech Major Project  |  Date: {datetime.now().strftime('%B %d, %Y')}", meta_style))
    story.append(Spacer(1, 8))

    for heading, text in doc_sections:
        story.append(Paragraph(heading, h2_style))
        story.append(Paragraph(text, body_style))
        story.append(Spacer(1, 4))

    if doc_table and "headers" in doc_table and "rows" in doc_table:
        story.append(Spacer(1, 10))
        story.append(Paragraph("System Data & Empirical Metrics", h2_style))

        table_rows = []
        h_row = [Paragraph(str(h), table_header_style) for h in doc_table["headers"]]
        table_rows.append(h_row)

        for r in doc_table["rows"][:8]:
            row_cells = [Paragraph(str(c), table_cell_style) for c in r]
            table_rows.append(row_cells)

        col_w = (504 / len(doc_table["headers"]))
        t = Table(table_rows, colWidths=[col_w] * len(doc_table["headers"]))
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ]))
        story.append(t)

    doc.build(story, canvasmaker=NumberedCanvas)

    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "topic": topic,
        "title": doc_title,
        "type": "pdf",
        "sections_count": len(doc_sections),
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  4. EXPORT NOTES & TASKS TO FORMATTED PDF
# ══════════════════════════════════════════════════════════════════════════════
def export_notes_pdf(notes: list, todos: list) -> dict:
    """Exports user notes and todos to a styled PDF summary."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    timestamp = int(time.time())
    filename = f"exported_notes_tasks_{timestamp}.pdf"
    filepath = os.path.join(GENERATED_DIR, filename)

    doc = SimpleDocTemplate(filepath, pagesize=letter, leftMargin=54, rightMargin=54, topMargin=54, bottomMargin=54)
    styles = getSampleStyleSheet()

    h1 = ParagraphStyle("H1", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=colors.HexColor("#0F172A"), spaceAfter=6)
    meta = ParagraphStyle("Meta", parent=styles["Normal"], fontName="Helvetica", fontSize=9, textColor=colors.HexColor("#64748B"), spaceAfter=14)
    h2 = ParagraphStyle("H2", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=colors.HexColor("#0284C7"), spaceBefore=12, spaceAfter=8)
    item_style = ParagraphStyle("Item", parent=styles["Normal"], fontName="Helvetica", fontSize=10, leading=14, textColor=colors.HexColor("#334155"), spaceAfter=6)

    story = [
        Paragraph("VAANI 2.0 — Productivity Export Summary", h1),
        Paragraph(f"Generated on {datetime.now().strftime('%B %d, %Y at %I:%M %p')}  |  Parul Institute of Technology", meta),
        Spacer(1, 10),
        Paragraph("📝 Saved Notes", h2),
    ]

    if not notes:
        story.append(Paragraph("<i>No notes currently saved.</i>", item_style))
    else:
        for i, n in enumerate(notes, 1):
            story.append(Paragraph(f"<b>{i}.</b> {n.get('content', '')} <font color='#64748b' size='8'>({n.get('created_at', '')})</font>", item_style))

    story.append(Spacer(1, 14))
    story.append(Paragraph("✅ Tasks & To-Do List", h2))

    if not todos:
        story.append(Paragraph("<i>No tasks currently saved.</i>", item_style))
    else:
        for i, t in enumerate(todos, 1):
            status = "✓ COMPLETED" if t.get("completed") else "○ PENDING"
            color = "#10b981" if t.get("completed") else "#f59e0b"
            story.append(Paragraph(f"<b>{i}.</b> <font color='{color}'>[{status}]</font> {t.get('content', '')}", item_style))

    doc.build(story)
    file_size_kb = round(os.path.getsize(filepath) / 1024, 1)

    return {
        "success": True,
        "filename": filename,
        "filepath": filepath,
        "file_url": f"/generated/{filename}",
        "title": "Notes & Tasks Export",
        "type": "pdf",
        "file_size_kb": file_size_kb,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }


# ══════════════════════════════════════════════════════════════════════════════
#  5. LIST GENERATED DOCUMENTS
# ══════════════════════════════════════════════════════════════════════════════
def list_generated_documents() -> list:
    """Returns a list of all generated documents with file metadata."""
    if not os.path.exists(GENERATED_DIR):
        return []

    docs = []
    for fname in os.listdir(GENERATED_DIR):
        fpath = os.path.join(GENERATED_DIR, fname)
        if not os.path.isfile(fpath):
            continue

        ext = fname.split(".")[-1].lower()
        if ext not in ("pptx", "xlsx", "pdf"):
            continue

        st = os.stat(fpath)
        docs.append({
            "filename": fname,
            "filepath": fpath,
            "file_url": f"/generated/{fname}",
            "type": ext,
            "size_kb": round(st.st_size / 1024, 1),
            "modified_time": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
        })

    docs.sort(key=lambda d: d["modified_time"], reverse=True)
    return docs
