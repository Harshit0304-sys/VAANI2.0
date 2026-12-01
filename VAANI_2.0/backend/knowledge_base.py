"""
knowledge_base.py  —  VAANI 2.0  |  Offline AI Q&A Brain (CSE Knowledge Engine)
================================================================================
Implements TF-IDF (Term Frequency–Inverse Document Frequency) + cosine-similarity
semantic matching in pure Python with ZERO external dependencies.

Includes:
  • 50+ Comprehensive Computer Science & Engineering Viva Questions:
    - Operating Systems (Virtual Memory, Deadlocks, Paging, Process vs Thread)
    - Database Management Systems (ACID, Normalization, Indexing, SQL vs NoSQL)
    - Computer Networks (OSI Model, TCP vs UDP, DNS, HTTP vs HTTPS, Subnetting)
    - Data Structures & Algorithms (Binary Search, QuickSort, Dynamic Programming, Big-O)
    - Software Engineering & OOP (Polymorphism, Inheritance, Design Patterns, SOLID)
    - AI & Machine Learning (Supervised vs Unsupervised, Overfitting, Neural Networks)
    - Cybersecurity & Cloud (Zero Trust, Symmetric vs Asymmetric Encryption, Docker, K8s)
  • VAANI System & Architecture FAQs
"""

import math
import re
from collections import Counter

# ── Stop words — removed before TF-IDF vectorisation ─────────────────────────
STOPWORDS = {
    "a","an","the","is","are","was","were","i","me","my","to","of",
    "in","on","for","and","or","please","vaani","it","its","that",
    "this","with","what","tell","about","explain","define","meaning",
}

# ── Comprehensive CSE Knowledge Base ──────────────────────────────────────────
# Format: (question_variants_string, detailed_answer_string)
FAQ = [
    # ── VAANI System FAQs ─────────────────────────────────────────────────────
    (
        "what can you do / what are your features / your capabilities",
        "I am VAANI 2.0, an autonomous AI voice assistant and engineering studio. "
        "I can generate real PowerPoint presentations, Excel workbooks with formulas, "
        "and technical PDF reports directly from voice or chat. I also write code in Python, "
        "C++, Java and JavaScript, run live system hardware diagnostics, translate across 17 languages, "
        "manage voice notes, numbered tasks, time reminders, and answer 50+ CSE viva questions."
    ),
    (
        "who created you / who made you / who built you / who developed you",
        "I was built by a final-year B.Tech Computer Science team — "
        "Smit Vaghasiya, Henil Patel, Harshit Singh Kushwah, and Aadarsh Arya — "
        "at Parul Institute of Technology, Vadodara, as their VAANI 2.0 Major Project, "
        "guided by Ms. Sweety Patel."
    ),
    (
        "what is your name / who are you / tell me about yourself",
        "I am VAANI 2.0 — Virtual Artificial Assistant for Natural Interaction. "
        "I am an autonomous, full-stack AI voice assistant and document engineering studio "
        "designed for Computer Science & Engineering students and professionals."
    ),

    # ── Operating Systems (OS) ────────────────────────────────────────────────
    (
        "what is virtual memory / explain virtual memory",
        "Virtual memory is a storage allocation scheme that allows secondary memory (hard disk/SSD) "
        "to be addressed as though it were part of main memory (RAM). It uses hardware memory management "
        "units (MMU) and paging/segmentation so programs larger than physical RAM can execute seamlessly."
    ),
    (
        "what is a deadlock / deadlock conditions / explain deadlock in os",
        "A deadlock occurs in an operating system when a set of concurrent processes are permanently blocked "
        "because each process holds a resource and waits for another resource held by another process. "
        "The four necessary Coffman conditions are: Mutual Exclusion, Hold and Wait, No Preemption, and Circular Wait."
    ),
    (
        "difference between process and thread / process vs thread",
        "A process is an independent executing program with its own dedicated memory space, address space, "
        "and system resources. A thread is a lightweight unit of execution within a process that shares the same "
        "code, data, and address space with peer threads, enabling high-performance concurrency with low context-switching overhead."
    ),
    (
        "what is paging and segmentation / paging vs segmentation",
        "Paging is a memory management scheme that divides physical memory into fixed-size blocks called frames and logical memory into blocks called pages, eliminating external fragmentation. Segmentation divides memory into variable-sized logical modules (functions, arrays, stack) reflecting the programmer's view."
    ),
    (
        "what is a semaphore / semaphore vs mutex in os",
        "A semaphore is a synchronization variable used to control concurrent access to shared resources. A binary semaphore (mutex) has values 0 and 1 providing mutual exclusion with ownership. A counting semaphore has a non-negative integer value controlling access to a finite pool of identical resources."
    ),

    # ── Database Management Systems (DBMS) ────────────────────────────────────
    (
        "what are acid properties / explain acid properties in dbms",
        "ACID properties guarantee reliable database transactions: "
        "Atomicity ensures all operations succeed or none do ('all or nothing'); "
        "Consistency ensures the database transitions from one valid state to another satisfying all integrity constraints; "
        "Isolation ensures concurrent transactions execute without interfering with each other; "
        "Durability guarantees committed transaction changes persist permanently even after system crashes."
    ),
    (
        "what is normalization in dbms / 1nf 2nf 3nf bcnf",
        "Normalization is the systematic process of organizing database tables to eliminate data redundancy and prevent insert, update, and delete anomalies. Key normal forms: 1NF requires atomic values; 2NF removes partial dependency on composite primary keys; 3NF removes transitive dependencies; BCNF ensures every determinant is a candidate key."
    ),
    (
        "difference between sql and nosql / sql vs nosql databases",
        "SQL databases (e.g., PostgreSQL, MySQL, SQLite) are relational, table-based, enforce fixed schemas, use Structured Query Language, and emphasize ACID compliance for structured transactional data. NoSQL databases (e.g., MongoDB, Cassandra, Redis) are non-relational, schema-flexible (document, key-value, graph, wide-column), and designed for horizontal scalability and high distributed throughput."
    ),
    (
        "what is indexing in database / b tree indexing in sql",
        "Database indexing is a data structure technique (predominantly B-Trees and B+Trees) that dramatically accelerates search and retrieval queries on database tables. Without an index, the database engine must execute a full table scan across all rows."
    ),
    (
        "what is a primary key and foreign key / primary key vs foreign key",
        "A Primary Key is a column or set of columns that uniquely identifies every record in a table and cannot contain NULL values. A Foreign Key is a column in one table that references the Primary Key of another table, enforcing referential integrity between related entities."
    ),

    # ── Computer Networks (CN) ────────────────────────────────────────────────
    (
        "explain osi model / 7 layers of osi model",
        "The OSI (Open Systems Interconnection) reference model defines 7 conceptual network layers: "
        "1. Physical (raw bit transmission), "
        "2. Data Link (framing, MAC addressing, error detection), "
        "3. Network (packet routing, IP addressing), "
        "4. Transport (end-to-end reliability, TCP/UDP), "
        "5. Session (dialog management and synchronization), "
        "6. Presentation (data format translation, encryption, compression), "
        "7. Application (user interface protocols like HTTP, DNS, FTP, SMTP)."
    ),
    (
        "difference between tcp and udp / tcp vs udp protocol",
        "TCP (Transmission Control Protocol) is connection-oriented, reliable, guarantees ordered packet delivery, uses a 3-way handshake, and provides error checking and flow control (used for HTTP, SSH, Email). UDP (User Datagram Protocol) is connectionless, lightweight, unreliable, has low latency with no retransmissions, making it ideal for real-time video streaming, gaming, and DNS."
    ),
    (
        "how does dns work / what is domain name system",
        "DNS (Domain Name System) acts as the phonebook of the internet, translating human-friendly domain names (e.g., google.com) into machine-routable IP addresses (e.g., 142.250.190.46). It resolves queries through a hierarchical tree: Recursive Resolver → Root Name Server → TLD Server (.com) → Authoritative Name Server."
    ),
    (
        "difference between http and https / http vs https",
        "HTTP (Hypertext Transfer Protocol) transmits data as clear plaintext over port 80, vulnerable to eavesdropping and man-in-the-middle attacks. HTTPS (HTTP Secure) runs over port 443 and encrypts communications using TLS/SSL cryptographic certificates, ensuring data confidentiality, integrity, and server authentication."
    ),
    (
        "what is an ip address and mac address / ip vs mac address",
        "An IP address (IPv4 32-bit, IPv6 128-bit) is a logical network layer address assigned to identify a device across networks and route packets globally. A MAC address is a 48-bit physical hardware address permanently burned into the Network Interface Card (NIC) by the manufacturer for local link-layer communication."
    ),

    # ── Data Structures & Algorithms (DSA) ────────────────────────────────────
    (
        "what is binary search / binary search algorithm complexity",
        "Binary Search is an efficient divide-and-conquer algorithm for finding an element in a sorted array. It repeatedly compares the target with the middle element, cutting the search interval in half each step. Its time complexity is O(log N) and space complexity is O(1) iterative."
    ),
    (
        "what is quicksort / how does quicksort work / quicksort complexity",
        "QuickSort is a highly efficient divide-and-conquer sorting algorithm. It selects a pivot element, partitions the array into elements smaller and larger than the pivot, and recursively sorts the subarrays. Average time complexity is O(N log N), worst case is O(N^2), and space complexity is O(log N)."
    ),
    (
        "what is dynamic programming / explain dynamic programming",
        "Dynamic Programming (DP) is an algorithm design paradigm that solves complex optimization problems by breaking them down into overlapping subproblems and storing the subproblem solutions (memoization or tabulation) to avoid redundant recalculation. Key prerequisites: Optimal Substructure and Overlapping Subproblems."
    ),
    (
        "what is dijkstra algorithm / dijkstra shortest path",
        "Dijkstra's Algorithm finds the single-source shortest path from a starting vertex to all other vertices in a weighted graph with non-negative edge weights. Using a min-priority queue (min-heap), its time complexity is O((V + E) log V)."
    ),
    (
        "explain big o notation / time and space complexity",
        "Big-O notation is a mathematical notation used in computer science to describe the asymptotic upper bound of an algorithm's runtime or memory requirement as the input size N grows toward infinity. Common complexities: O(1) constant, O(log N) logarithmic, O(N) linear, O(N log N) linearithmic, O(N^2) quadratic, O(2^N) exponential."
    ),

    # ── Software Engineering & OOP ────────────────────────────────────────────
    (
        "what is polymorphism in oop / explain polymorphism",
        "Polymorphism ('many forms') is an object-oriented programming principle that allows entities like functions or operators to behave differently based on the calling object. Compile-time polymorphism includes method overloading and operator overloading; Run-time polymorphism is achieved through method overriding and dynamic method dispatch."
    ),
    (
        "what are the four pillars of oop / object oriented programming principles",
        "The four foundational pillars of Object-Oriented Programming (OOP) are: "
        "1. Encapsulation: Bundling data and methods into a single unit while restricting direct access to object internals. "
        "2. Abstraction: Hiding complex implementation details and exposing only essential interfaces. "
        "3. Inheritance: Enabling a child class to inherit fields and behaviors from a parent class for code reuse. "
        "4. Polymorphism: Allowing entities to take on multiple forms through overriding and overloading."
    ),
    (
        "what is a rest api / what is rest architectural style",
        "REST (Representational State Transfer) is a stateless, client-server architectural style for web services using standard HTTP protocols. Core conventions include HTTP methods (GET for retrieval, POST for creation, PUT/PATCH for updates, DELETE for removal), standard status codes (200 OK, 201 Created, 400 Bad Request, 404 Not Found), and JSON payloads."
    ),
    (
        "what are solid principles / solid principles in software engineering",
        "SOLID is a set of 5 design principles for maintainable software architecture: "
        "S: Single Responsibility Principle (one class, one job); "
        "O: Open/Closed Principle (open for extension, closed for modification); "
        "L: Liskov Substitution Principle (subclasses must be substitutable for base classes); "
        "I: Interface Segregation Principle (prefer many small interfaces over one fat interface); "
        "D: Dependency Inversion Principle (depend upon abstractions, not concretions)."
    ),

    # ── AI, Machine Learning & Deep Learning ──────────────────────────────────
    (
        "what is machine learning / difference between ai ml and deep learning",
        "Artificial Intelligence (AI) is the broad umbrella of simulating human intelligence. Machine Learning (ML) is a subset of AI where algorithms learn statistical models from data without being explicitly programmed. Deep Learning (DL) is a subset of ML using multi-layered artificial neural networks (Transformers, CNNs, RNNs) to learn hierarchical feature representations from massive datasets."
    ),
    (
        "difference between supervised and unsupervised learning / supervised vs unsupervised",
        "Supervised Learning trains models on labeled datasets with known input-output pairs to perform regression or classification (e.g., Random Forest, SVM, Linear Regression). Unsupervised Learning discovers hidden patterns, groupings, or representations in unlabeled data without target outputs (e.g., K-Means clustering, PCA, Autoencoders)."
    ),
    (
        "what is overfitting and underfitting / how to prevent overfitting",
        "Overfitting occurs when a machine learning model learns the training data and noise too closely, failing to generalize to unseen test data (high variance). Underfitting occurs when the model is too simple to capture underlying patterns (high bias). Overfitting is prevented using L1/L2 regularization, dropout, cross-validation, data augmentation, and early stopping."
    ),

    # ── Cloud, Cybersecurity & DevOps ─────────────────────────────────────────
    (
        "what is docker and containerization / docker vs virtual machine",
        "Docker packages applications and all runtime dependencies into lightweight, isolated containers that share the host OS kernel, booting in milliseconds with negligible overhead. Virtual Machines (VMs) virtualize full hardware and run complete guest operating systems on a hypervisor, making them heavier in RAM and startup latency."
    ),
    (
        "difference between symmetric and asymmetric encryption / symmetric vs asymmetric",
        "Symmetric encryption (e.g., AES-256) uses a single shared secret key for both encryption and decryption, offering ultra-high throughput. Asymmetric encryption (e.g., RSA, ECC) uses a mathematically linked key pair: a public key for encryption and a private key for decryption, solving secure key exchange over untrusted networks."
    ),
    (
        "what is zero trust architecture / zero trust security",
        "Zero Trust is an enterprise cybersecurity framework rooted in the principle 'Never Trust, Always Verify'. It assumes that threats exist both inside and outside network perimeters, enforcing strict identity authentication (MFA), least-privilege access, end-to-end encryption, and continuous behavioral telemetry."
    ),
]

# ── Indexing (runs once at import time) ───────────────────────────────────────
_DOC_TOKENS: list[list[str]] = []
_DF: Counter = Counter()
_N: int = 0

def _stem(w: str) -> str:
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("es") and len(w) > 3 and not w.endswith("ss"):
        return w[:-2]
    if w.endswith("s") and len(w) > 2 and not w.endswith("ss"):
        return w[:-1]
    return w

def _tokenise(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9']+", text.lower())
    return [_stem(w) for w in words if w not in STOPWORDS and len(w) > 1]

def _build():
    global _DOC_TOKENS, _DF, _N
    _DOC_TOKENS, _DF = [], Counter()
    for question, _ in FAQ:
        toks = _tokenise(question.replace("/", " "))
        _DOC_TOKENS.append(toks)
        for w in set(toks):
            _DF[w] += 1
    _N = len(FAQ)

_build()

# ── TF-IDF vector builder ─────────────────────────────────────────────────────
def _vector(tokens: list[str]) -> dict[str, float]:
    tf = Counter(tokens)
    return {
        w: tf[w] * (math.log((1 + _N) / (1 + _DF.get(w, 0))) + 1)
        for w in tf
    }

def _cosine(v1: dict, v2: dict) -> float:
    common = set(v1) & set(v2)
    dot = sum(v1[w] * v2[w] for w in common)
    n1 = math.sqrt(sum(x * x for x in v1.values()))
    n2 = math.sqrt(sum(x * x for x in v2.values()))
    return dot / (n1 * n2) if n1 and n2 else 0.0

# ── Public API ────────────────────────────────────────────────────────────────
CONFIDENCE_THRESHOLD = 0.28

def best_match(query: str) -> tuple[str | None, float]:
    """
    Returns (answer, confidence) if a FAQ entry matches above the threshold,
    or (None, score) to signal the caller should fall back to Wikipedia.
    """
    _PN = re.compile(
        r"^who\s+(is|was|won|played|scored|leads|runs|owns|founded"
        r"|invented|discovered|wrote|built|created)\b", re.IGNORECASE)
    stripped = query.strip()
    if _PN.match(stripped):
        _SELF = re.compile(r"\b(vaani|you|your|creator|team|made|built|developer)\b", re.IGNORECASE)
        if not _SELF.search(stripped):
            return None, 0.0

    tokens = _tokenise(query)
    if not tokens:
        return None, 0.0
    q_vec = _vector(tokens)
    best_score, best_idx = 0.0, -1
    for i, toks in enumerate(_DOC_TOKENS):
        score = _cosine(q_vec, _vector(toks))
        if score > best_score:
            best_score, best_idx = score, i
    if best_idx >= 0 and best_score >= CONFIDENCE_THRESHOLD:
        return FAQ[best_idx][1], round(best_score, 3)
    return None, round(best_score, 3)
