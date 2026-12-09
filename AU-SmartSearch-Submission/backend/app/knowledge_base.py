
from pathlib import Path
import re

import chromadb
from sentence_transformers import SentenceTransformer


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_FILE = BASE_DIR / "data" / "au_bank_knowledge.md"
CHROMA_DIR = BASE_DIR / "chroma_db"

COLLECTION_NAME = "au_bank_knowledge"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

CHUNK_MAX_WORDS = 180
DEFAULT_TOP_K = 3


# ============================================================
# INITIALIZE MODEL AND CHROMADB
# ============================================================

print("Loading embedding model...")

embedding_model = SentenceTransformer(MODEL_NAME)

chroma_client = chromadb.PersistentClient(
    path=str(CHROMA_DIR)
)


# ============================================================
# TEXT PROCESSING
# ============================================================

def clean_text(text: str) -> str:
    """Clean unnecessary whitespace."""

    text = text.replace("\t", " ")
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def tokenize(text: str) -> set:
    """Convert text into lowercase searchable keywords."""

    return set(
        re.findall(r"[a-zA-Z0-9]+", text.lower())
    )


def expand_query_keywords(query: str) -> set:
    """Expand common banking terms for better retrieval."""

    synonyms = {
        "balance": [
            "balance",
            "amb",
            "minimum balance",
            "monthly balance"
        ],
        "minimum": [
            "minimum",
            "min",
            "required"
        ],
        "interest": [
            "interest",
            "rate",
            "return",
            "earning"
        ],
        "deposit": [
            "deposit",
            "investment",
            "saving"
        ],
        "fd": [
            "fd",
            "fixed deposit",
            "fixed deposits"
        ],
        "rd": [
            "rd",
            "recurring deposit",
            "recurring deposits"
        ],
        "lounge": [
            "lounge",
            "airport",
            "airport lounge"
        ],
        "account": [
            "account",
            "savings account",
            "bank account"
        ],
        "monthly": [
            "monthly",
            "every month",
            "installment",
            "instalment"
        ]
    }

    query_words = tokenize(query)
    expanded_words = set(query_words)

    for keyword, related_words in synonyms.items():

        if keyword in query_words:

            for related in related_words:
                expanded_words.update(tokenize(related))

    return expanded_words


# ============================================================
# CHUNKING
# ============================================================

def split_into_chunks(text: str) -> list:
    """
    Split Markdown knowledge base into chunks.

    Preserve heading hierarchy in metadata.
    """

    chunks = []

    current_headings = []
    current_section = "General"
    current_content = []

    def save_current_content():

        nonlocal current_content

        if not current_content:
            return

        content = clean_text(" ".join(current_content))

        if not content:
            current_content = []
            return

        words = content.split()
        heading = " > ".join(current_headings) or "General"

        for i in range(0, len(words), CHUNK_MAX_WORDS):

            chunk_text = " ".join(
                words[i:i + CHUNK_MAX_WORDS]
            )

            chunks.append({
                "content": chunk_text,
                "heading": heading,
                "section": current_section
            })

        current_content = []

    for line in text.splitlines():

        stripped = line.strip()

        if not stripped:
            continue

        heading_match = re.match(
            r"^(#{1,6})\s+(.+)$",
            stripped
        )

        if heading_match:

            save_current_content()

            level = len(heading_match.group(1))
            heading_text = heading_match.group(2).strip()

            current_headings = current_headings[:level - 1]
            current_headings.append(heading_text)

            if level == 1:
                current_section = heading_text

        else:
            current_content.append(stripped)

    save_current_content()

    return chunks


# ============================================================
# BUILD KNOWLEDGE BASE
# ============================================================

def build_knowledge_base():

    print("\nBuilding AU SmartSearch knowledge base...")

    if not DATA_FILE.exists():

        raise FileNotFoundError(
            f"Knowledge base file not found: {DATA_FILE}"
        )

    text = DATA_FILE.read_text(encoding="utf-8")

    chunks = split_into_chunks(text)

    if not chunks:
        raise ValueError(
            "No chunks were created from the knowledge base."
        )

    print(f"Created {len(chunks)} chunks.")

    # Delete old collection before rebuilding.
    try:

        chroma_client.delete_collection(
            name=COLLECTION_NAME
        )

    except Exception:
        pass

    collection = chroma_client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"}
    )

    documents = [
        chunk["content"]
        for chunk in chunks
    ]

    ids = [
        f"chunk_{i}"
        for i in range(len(chunks))
    ]

    metadatas = [
        {
            "heading": chunk["heading"],
            "section": chunk["section"]
        }
        for chunk in chunks
    ]

    print("Generating embeddings...")

    embeddings = embedding_model.encode(
        documents,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
        embeddings=embeddings.tolist()
    )

    print("\nKnowledge base rebuilt successfully!")
    print(f"Total chunks stored: {collection.count()}")

    return collection


# ============================================================
# SECTION DETECTION
# ============================================================

def detect_relevant_sections(query: str) -> list:

    query_lower = query.lower()

    section_keywords = {

        "1. Savings Accounts": [
            "saving",
            "savings",
            "amb",
            "minimum balance",
            "monthly balance",
            "zero balance",
            "royale",
            "platinum",
            "digital account",
            "value account",
            "lounge access"
        ],

        "2. Fixed Deposits (FD)": [
            "fixed deposit",
            "fixed deposits",
            "fd interest",
            "fd tenure",
            "fd rate",
            "fd calculator"
        ],

        "3. Recurring Deposits (RD)": [
            "recurring deposit",
            "recurring deposits",
            "monthly instalment",
            "monthly installment"
        ],

        "4. Personal Loans": [
            "personal loan",
            "loan eligibility",
            "loan amount",
            "loan interest"
        ],

        "5. Credit Cards": [
            "credit card",
            "credit cards",
            "card benefits",
            "card fees",
            "card lounge"
        ],

        "6. TDS on Cash Withdrawal": [
            "tds",
            "cash withdrawal",
            "tax deducted"
        ],

        "7. Digital Banking and Customer Support": [
            "au 0101",
            "video banking",
            "customer care",
            "customer support",
            "netbanking",
            "money transfer",
            "fund transfer",
            "transfer money",
            "bank transfer",
            "send money",
            "payment",
            "payments",
            "transaction",
            "transactions",
            "account balance",
            "check balance",
            "balance check",
            "balance enquiry",
            "balance inquiry",
            "available balance",
            "current balance",
            "view balance"
        ]
    }

    matched_sections = []

    for section, keywords in section_keywords.items():

        for keyword in keywords:

            if keyword in query_lower:
                matched_sections.append(section)
                break

    # Detect FD and RD as separate words.
    if re.search(r"\bfd\b", query_lower):

        section = "2. Fixed Deposits (FD)"

        if section not in matched_sections:
            matched_sections.append(section)

    if re.search(r"\brd\b", query_lower):

        section = "3. Recurring Deposits (RD)"

        if section not in matched_sections:
            matched_sections.append(section)

    # Lounge access can be available in savings accounts
    # as well as credit cards.
    if "lounge" in query_lower or "airport" in query_lower:

        for section in [
            "1. Savings Accounts",
            "5. Credit Cards"
        ]:

            if section not in matched_sections:
                matched_sections.append(section)

    return matched_sections


# ============================================================
# PRODUCT DETECTION
# ============================================================

PRODUCT_NAMES = [
    "AU Royale for Chartered Accountants",
    "AU Royale for Company Secretaries",
    "AU Royale Savings Account",
    "AU Platinum Savings Account",
    "AU Value Savings Account",
    "AU Digital Savings Account",
    "AU Fixed Deposit",
    "AU Recurring Deposit",
    "Personal Loan",
    "Credit Card"
]


def detect_product(query: str):
    """
    Detect the most specific banking product mentioned by the user.

    Royale variants are checked before the generic AU Royale account
    so a variant query cannot accidentally become a generic query.
    """

    query_lower = clean_text(query).lower()

    # Specific AU Royale variant: Chartered Accountants.
    if (
        "royale" in query_lower
        and re.search(r"\bchartered accountants?\b", query_lower)
    ):
        return "AU Royale for Chartered Accountants"

    # Specific AU Royale variant: Company Secretaries.
    if (
        "royale" in query_lower
        and re.search(r"\bcompany secretar(?:y|ies)\b", query_lower)
    ):
        return "AU Royale for Company Secretaries"

    # Match the remaining known product names.
    for product in PRODUCT_NAMES:
        if product.lower() in query_lower:
            return product

    return None


def get_product_score(
    query: str,
    document: str,
    heading: str
) -> float:
    """
    Score a chunk only when its heading OR its content identifies
    the requested product.

    This supports Markdown sections where the heading is generic,
    while the actual chunk content identifies a product variant.
    """

    product = detect_product(query)

    if not product:
        return 0.0

    searchable_text = clean_text(f"{heading} {document}").lower()

    has_royale = "royale" in searchable_text
    has_chartered_accountant = bool(
        re.search(r"\bchartered accountants?\b", searchable_text)
    )
    has_company_secretary = bool(
        re.search(r"\bcompany secretar(?:y|ies)\b", searchable_text)
    )

    # A Chartered Accountants query must match evidence for that
    # exact variant, not the generic Royale account.
    if product == "AU Royale for Chartered Accountants":
        return 1.0 if has_royale and has_chartered_accountant else 0.0

    # A Company Secretaries query must match that exact variant.
    if product == "AU Royale for Company Secretaries":
        return 1.0 if has_royale and has_company_secretary else 0.0

    # A generic Royale query must not match either special variant.
    if product == "AU Royale Savings Account":
        if not has_royale:
            return 0.0

        if has_chartered_accountant or has_company_secretary:
            return 0.0

        return 1.0

    # Other products: search both metadata heading and chunk content.
    return 1.0 if product.lower() in searchable_text else 0.0


# ============================================================
# KEYWORD AND PHRASE SCORING
# ============================================================

def calculate_keyword_score(
    query: str,
    document: str
) -> float:

    query_keywords = expand_query_keywords(query)
    document_keywords = tokenize(document)

    if not query_keywords:
        return 0.0

    matched_keywords = (
        query_keywords.intersection(document_keywords)
    )

    return len(matched_keywords) / len(query_keywords)


def calculate_phrase_score(
    query: str,
    document: str
) -> float:

    query_lower = query.lower()
    document_lower = document.lower()

    phrases = [
        "minimum balance",
        "no minimum balance",
        "no minimum monthly balance",
        "airport lounge access",
        "fixed deposit",
        "recurring deposit",
        "monthly interest",
        "average monthly balance"
    ]

    relevant_phrases = [
        phrase for phrase in phrases
        if phrase in query_lower
    ]

    if not relevant_phrases:
        return 0.0

    matched = sum(
        1 for phrase in relevant_phrases
        if phrase in document_lower
    )

    return matched / len(relevant_phrases)


# ============================================================
# SPECIAL QUERY INTENT DETECTION
# ============================================================

def detect_no_minimum_balance_intent(query: str) -> bool:

    query_lower = query.lower()

    phrases = [
        "no minimum balance",
        "without minimum balance",
        "zero balance",
        "zero-balance",
        "no monthly balance",
        "no minimum monthly balance",
        "minimum balance not required",
        "does not require minimum balance",
        "don't require minimum balance",
        "doesn't require minimum balance"
    ]

    return any(
        phrase in query_lower
        for phrase in phrases
    )


def detect_balance_requirement_intent(query: str) -> bool:
    """Detect queries about AMB, minimum balance or balance requirements."""

    query_lower = query.lower()

    phrases = [
        "minimum balance",
        "average monthly balance",
        "monthly balance",
        "balance requirement",
        "balance required",
        "maintain a balance",
        "maintain minimum",
        "amb",
        "zero balance",
    ]

    return any(
        phrase in query_lower
        for phrase in phrases
    )


def detect_transaction_intent(query: str) -> bool:
    """Detect requests to initiate or perform a banking transaction.

    Read-only questions about transaction history are not treated as
    transaction-execution requests.
    """

    query_lower = clean_text(query).lower()

    patterns = [
        r"\btransfer\b",
        r"\bfund transfer\b",
        r"\bmoney transfer\b",
        r"\bbank transfer\b",
        r"\bsend money\b",
        r"\bmake a payment\b",
        r"\bmake payments\b",
        r"\bpay someone\b",
        r"\bpay another account\b",
        r"\b(?:make|perform|execute|initiate|complete)\b.{0,30}\btransactions?\b",
    ]

    return any(re.search(pattern, query_lower) for pattern in patterns)


def detect_cross_product_scope(query: str):
    """Identify the destination product in an FD/RD applicability question.

    Example: "Does the RD minimum deposit also apply to Fixed Deposits?"
    should retrieve FD information only, not repeat the RD amount as an FD rule.
    """

    query_lower = clean_text(query).lower()

    mentions_fd = bool(
        re.search(r"\bfds?\b|\bfixed deposits?\b", query_lower)
    )
    mentions_rd = bool(
        re.search(r"\brds?\b|\brecurring deposits?\b", query_lower)
    )

    if not (mentions_fd and mentions_rd):
        return None

    # Look for the destination product after an applicability phrase.
    fd_target_patterns = [
        r"\b(?:apply|applies|applicable)\b.{0,70}\b(?:fds?|fixed deposits?)\b",
        r"\b(?:same|this|that)\b.{0,50}\b(?:fds?|fixed deposits?)\b",
    ]
    rd_target_patterns = [
        r"\b(?:apply|applies|applicable)\b.{0,70}\b(?:rds?|recurring deposits?)\b",
        r"\b(?:same|this|that)\b.{0,50}\b(?:rds?|recurring deposits?)\b",
    ]

    if any(re.search(pattern, query_lower) for pattern in fd_target_patterns):
        return "2. Fixed Deposits (FD)"

    if any(re.search(pattern, query_lower) for pattern in rd_target_patterns):
        return "3. Recurring Deposits (RD)"

    return None


def detect_account_balance_enquiry_intent(query: str) -> bool:
    """Detect requests to check a personal/current account balance.

    This is intentionally distinct from product questions about minimum
    balance, average monthly balance (AMB), or zero-balance account features.
    """

    query_lower = clean_text(query).lower()

    # Do not confuse a live customer balance enquiry with product AMB rules.
    if detect_balance_requirement_intent(query):
        return False

    if detect_no_minimum_balance_intent(query):
        return False

    patterns = [
        r"\baccount balance\b",
        r"\bcurrent balance\b",
        r"\bavailable balance\b",
        r"\bbalance enquiry\b",
        r"\bbalance inquiry\b",
        r"\bbalance check\b",
        r"\bcheck (?:my |the |current |available )?balance\b",
        r"\b(check|view|see|know|find|show|display)\b.{0,45}\bbalance\b",
        r"\bbalance\b.{0,45}\b(check|view|see|know|find|show|display)\b",
        r"\bwhat is my\b.{0,35}\bbalance\b",
        r"\bhow (?:can|do) i\b.{0,55}\b(balance|check)\b",
        r"\bhow to\b.{0,35}\b(check|view|see)\b.{0,25}\bbalance\b",
        r"\b(view|see|check|access|download)\b.{0,40}\b(mini statements?|transaction history|account statements?)\b",
        r"\b(mini statements?|transaction history|account statements?)\b",
    ]

    return any(re.search(pattern, query_lower) for pattern in patterns)


def detect_query_intent(query: str) -> str:
    """Classify the main retrieval intent using explicit priority rules."""

    if detect_transaction_intent(query):
        return "transaction"

    if detect_cross_product_scope(query):
        return "cross_product_scope"

    if detect_account_balance_enquiry_intent(query):
        return "account_balance_enquiry"

    if detect_no_minimum_balance_intent(query):
        return "no_minimum_balance"

    if detect_balance_requirement_intent(query):
        return "balance_requirement"

    if detect_product(query):
        return "product_specific"

    return "general"


# ============================================================
# HYBRID SEARCH
# ============================================================

def search_knowledge_base(
    query: str,
    top_k: int = DEFAULT_TOP_K
) -> list:

    query = query.strip()

    if not query:
        return []

    if top_k < 1:
        return []

    try:

        collection = chroma_client.get_collection(
            name=COLLECTION_NAME
        )

    except Exception:

        raise RuntimeError(
            "Knowledge base not found. "
            "Run build_knowledge_base() first."
        )

    total_chunks = collection.count()

    if total_chunks == 0:
        return []

    query_embedding = embedding_model.encode(
        [query],
        normalize_embeddings=True
    )[0]

    results = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=total_chunks,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    query_intent = detect_query_intent(query)

    relevant_sections = detect_relevant_sections(query)

    no_minimum_intent = query_intent == "no_minimum_balance"

    balance_requirement_intent = query_intent == "balance_requirement"

    transaction_intent = query_intent == "transaction"

    cross_product_target_section = detect_cross_product_scope(query)
    cross_product_scope_intent = query_intent == "cross_product_scope"

    account_balance_enquiry_intent = (
        query_intent == "account_balance_enquiry"
    )

    requested_product = detect_product(query)

    # Cross-product applicability questions must retrieve only the product
    # the user is asking about as the destination of the applicability check.
    # This prevents an RD amount from being presented as an FD requirement.
    if cross_product_scope_intent and cross_product_target_section:
        relevant_sections = [cross_product_target_section]

    # Personal account-balance enquiries belong to Digital Banking,
    # not to savings-product minimum-balance or AMB information.
    if account_balance_enquiry_intent:
        relevant_sections = [
            "7. Digital Banking and Customer Support"
        ]

    scored_results = []

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):

        heading = metadata.get("heading", "")
        section = metadata.get("section", "")

        # ----------------------------------------------------
        # CROSS-PRODUCT SCOPE FILTER
        # ----------------------------------------------------

        if cross_product_scope_intent and cross_product_target_section:
            if section != cross_product_target_section:
                continue

        # ----------------------------------------------------
        # TRANSACTION / PAYMENT INTENT FILTER
        # ----------------------------------------------------

        if transaction_intent:
            # Use the chunk heading for this filter, not the full body.
            # Generic words such as "payment" can also occur in credit-card
            # articles, which are not relevant to account-to-account transfers.
            heading_lower = clean_text(heading).lower()

            heading_parts = [
                part.strip()
                for part in heading_lower.split(">")
                if part.strip()
            ]
            leaf_heading = heading_parts[-1] if heading_parts else heading_lower

            # For an action/transfer request, cite the general digital-banking
            # capability source, not the separate personal balance-enquiry child.
            is_account_balance_child = any(
                marker in leaf_heading
                for marker in (
                    "account balance enquiry",
                    "account balance inquiry",
                    "balance enquiry",
                    "balance inquiry",
                )
            )

            is_digital_banking_source = (
                section == "7. Digital Banking and Customer Support"
                and not is_account_balance_child
                and (
                    leaf_heading == "au 0101 digital banking"
                    or any(
                        term in leaf_heading
                        for term in (
                            "fund transfer",
                            "money transfer",
                            "bank transfer",
                        )
                    )
                )
            )

            # Do not pass unrelated RD, FD, loan, credit-card or TDS
            # chunks to Gemini for transaction capability questions.
            if not is_digital_banking_source:
                continue

        # ----------------------------------------------------
        # PERSONAL ACCOUNT-BALANCE ENQUIRY SOURCE FILTER
        # ----------------------------------------------------

        account_balance_source_score = 0.0

        if account_balance_enquiry_intent:
            heading_lower = clean_text(heading).lower()

            # The full heading includes its parent section name
            # "Digital Banking and Customer Support" for every child.
            # Do not match that generic parent text: it would also admit
            # Credit Card Support, Video Banking, and unrelated children.
            # Match only a specific account-access subsection instead.
            is_account_access_source = (
                section == "7. Digital Banking and Customer Support"
                and any(
                    term in heading_lower
                    for term in (
                        # Require a dedicated account-access subsection.
                        # Do not accept the generic parent heading "AU 0101
                        # Digital Banking", which may contain unrelated text.
                        "account balance enquiry",
                        "account balance inquiry",
                        "balance enquiry",
                        "balance inquiry",
                        "account balance",
                        "account statement",
                        "balance check",
                    )
                )
            )

            # Keep account-access guidance and discard unrelated product FAQs.
            if not is_account_access_source:
                continue

            account_balance_source_score = 1.0

        # ----------------------------------------------------
        # SEMANTIC SCORE
        # ----------------------------------------------------

        semantic_score = max(
            0.0,
            1.0 - float(distance)
        )

        # ----------------------------------------------------
        # KEYWORD SCORE
        # ----------------------------------------------------

        keyword_score = calculate_keyword_score(
            query,
            document
        )

        # ----------------------------------------------------
        # PHRASE SCORE
        # ----------------------------------------------------

        phrase_score = calculate_phrase_score(
            query,
            document
        )

        # ----------------------------------------------------
        # PRODUCT SCORE
        # ----------------------------------------------------

        product_score = get_product_score(
            query,
            document,
            heading
        )

        # If the customer explicitly names a product, do not fall back
        # to a different product or a generic product variant.
        # If no exact product evidence exists, retrieval should return
        # no result rather than provide potentially misleading details.
        if requested_product and product_score == 0.0:
            continue

        # ----------------------------------------------------
        # SECTION SCORE
        # ----------------------------------------------------

        section_score = (
            1.0
            if section in relevant_sections
            else 0.0
        )

        # ----------------------------------------------------
        # NO MINIMUM BALANCE SCORE
        # ----------------------------------------------------

        no_minimum_score = 0.0
        balance_requirement_score = 0.0

        document_lower = document.lower()
        heading_lower = heading.lower()

        if no_minimum_intent:

            has_no_minimum = bool(
                re.search(
                    r"\bno minimum (?:monthly )?balance\b",
                    document_lower
                )
                or re.search(r"\bzero[- ]balance\b", document_lower)
            )

            is_account_feature = (
                "account features" in heading_lower
                or "account features" in document_lower
                or product_score > 0.0
            )

            if has_no_minimum and is_account_feature:
                no_minimum_score = 1.0

        if balance_requirement_intent:

            balance_terms = [
                "no minimum balance",
                "no minimum monthly balance",
                "zero balance",
                "average monthly balance",
                "minimum balance",
                "amb",
                "monthly balance",
            ]

            if any(term in document_lower for term in balance_terms):
                balance_requirement_score = 1.0

        # ----------------------------------------------------
        # HYBRID SCORE
        # ----------------------------------------------------

        if transaction_intent:

            # Transaction-related questions are restricted to the
            # general AU 0101 / digital banking source above.
            hybrid_score = (
                0.40 * semantic_score
                + 0.25 * keyword_score
                + 0.10 * phrase_score
                + 0.25 * section_score
            )

        elif cross_product_scope_intent:

            # Scope-only retrieval: use evidence from the destination product
            # while excluding the source product's rule from retrieved context.
            hybrid_score = (
                0.30 * semantic_score
                + 0.20 * keyword_score
                + 0.10 * phrase_score
                + 0.40 * section_score
            )

        elif account_balance_enquiry_intent:

            # Personal balance enquiries should retrieve digital account-
            # access guidance, rather than savings-product AMB information.
            hybrid_score = (
                0.30 * semantic_score
                + 0.20 * keyword_score
                + 0.10 * phrase_score
                + 0.15 * section_score
                + 0.25 * account_balance_source_score
            )

        elif requested_product and no_minimum_intent:

            # Product-specific no-minimum-balance query.
            hybrid_score = (
                0.10 * semantic_score
                + 0.10 * keyword_score
                + 0.55 * product_score
                + 0.05 * phrase_score
                + 0.20 * no_minimum_score
            )

        elif requested_product and balance_requirement_intent:

            # Product-specific AMB / minimum-balance query.
            hybrid_score = (
                0.10 * semantic_score
                + 0.15 * keyword_score
                + 0.55 * product_score
                + 0.10 * phrase_score
                + 0.10 * balance_requirement_score
            )

        elif requested_product:

            # Other product-specific query.
            hybrid_score = (
                0.15 * semantic_score
                + 0.15 * keyword_score
                + 0.65 * product_score
                + 0.05 * phrase_score
            )

        elif no_minimum_intent:

            # General no-minimum-balance query.
            hybrid_score = (
                0.20 * semantic_score
                + 0.20 * keyword_score
                + 0.05 * phrase_score
                + 0.20 * section_score
                + 0.35 * no_minimum_score
            )

        elif balance_requirement_intent:

            # General AMB / minimum-balance query.
            hybrid_score = (
                0.25 * semantic_score
                + 0.25 * keyword_score
                + 0.10 * phrase_score
                + 0.15 * section_score
                + 0.25 * balance_requirement_score
            )

        elif relevant_sections:

            # Category-specific query.
            hybrid_score = (
                0.30 * semantic_score
                + 0.25 * keyword_score
                + 0.10 * phrase_score
                + 0.35 * section_score
            )

        else:

            # General query.
            hybrid_score = (
                0.45 * semantic_score
                + 0.40 * keyword_score
                + 0.15 * phrase_score
            )

        scored_results.append({

            "content": document,
            "heading": heading,
            "section": section,
            "intent": query_intent,

            "account_balance_source_score": round(
                account_balance_source_score, 4
            ),

            "semantic_score": round(
                semantic_score, 4
            ),

            "keyword_score": round(
                keyword_score, 4
            ),

            "phrase_score": round(
                phrase_score, 4
            ),

            "product_score": round(
                product_score, 4
            ),

            "section_score": round(
                section_score, 4
            ),

            "no_minimum_score": round(
                no_minimum_score, 4
            ),

            "balance_requirement_score": round(
                balance_requirement_score, 4
            ),

            "hybrid_score": round(
                hybrid_score, 4
            ),

            "distance": round(
                float(distance), 4
            )
        })

    # ============================================================
    # SORT RESULTS BY HIGHEST HYBRID SCORE
    # ============================================================

    scored_results.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True
    )

    if not scored_results:
        return []

    # ============================================================
    # FILTER LOW-RELEVANCE RESULTS
    # ============================================================

    best_score = scored_results[0]["hybrid_score"]

    # Keep results that score at least 55% of the best result,
    # while enforcing a minimum relevance threshold of 0.20.
    relevance_threshold = max(
        0.20,
        best_score * 0.55
    )

    filtered_results = [
        result
        for result in scored_results
        if result["hybrid_score"] >= relevance_threshold
    ]

    # ============================================================
    # REMOVE REPEATED HEADINGS
    # ============================================================

    unique_results = []
    seen_headings = set()

    for result in filtered_results:

        heading_key = (
            result["section"].strip().lower(),
            result["heading"].strip().lower()
        )

        if heading_key in seen_headings:
            continue

        seen_headings.add(heading_key)
        unique_results.append(result)

        if len(unique_results) >= top_k:
            break

    # ============================================================
    # RETURN FILTERED RESULTS
    # ============================================================

    return unique_results


# ============================================================
# TESTING
# ============================================================

if __name__ == "__main__":

    build_knowledge_base()

    # Check whether product headings were stored correctly.
    print("\nCHECKING PRODUCT HEADINGS")
    print("=" * 70)

    collection = chroma_client.get_collection(
        name=COLLECTION_NAME
    )

    stored_data = collection.get(
        include=["metadatas"]
    )

    for metadata in stored_data["metadatas"]:

        heading = metadata.get("heading", "")

        if any(
            product.lower() in heading.lower()
            for product in [
                "AU Value Savings Account",
                "AU Digital Savings Account",
                "AU Royale Savings Account"
            ]
        ):

            print(heading)

    # Test queries.
    test_queries = [

        "What is the minimum balance for AU Value Savings Account?",

        "What are the benefits of AU Digital Savings Account?",

        "What is the AMB for AU Royale Savings Account?",

        "Does AU Royale Savings Account for Chartered Accountants have a minimum balance requirement?",

        "Does AU Royale Savings Account for Company Secretaries have a minimum balance requirement?",

        "Which savings account has no minimum balance?",

        "What balance should I maintain in my savings account?",

        "What is the minimum amount required to open an FD?",

        "Which account offers airport lounge access?",

        "How can I deposit money every month and earn interest?",

        "Can you transfer 5000 from my AU Bank account to another account?",

        "How can I check my current AU Bank account balance?",

        "What is my current AU Small Finance Bank account balance?",

        "Does AU Digital Savings Account require a minimum monthly balance?"
    ]

    print("\n\nAU SMARTSEARCH RETRIEVAL TESTS")
    print("=" * 70)

    for query in test_queries:

        print("\nQUERY:", query)
        print("-" * 70)

        results = search_knowledge_base(
            query,
            top_k=5
            if (
                detect_no_minimum_balance_intent(query)
                or detect_balance_requirement_intent(query)
                or detect_account_balance_enquiry_intent(query)
            )
            else 3
        )

        for index, result in enumerate(results, start=1):

            print(f"\nResult {index}")

            print("Intent:", result["intent"])
            print("Section:", result["section"])
            print("Heading:", result["heading"])
            print(
                "Account Balance Source Score:",
                result["account_balance_source_score"]
            )

            print(
                "Semantic Score:",
                result["semantic_score"]
            )

            print(
                "Keyword Score:",
                result["keyword_score"]
            )

            print(
                "Product Score:",
                result["product_score"]
            )

            print(
                "No Minimum Score:",
                result["no_minimum_score"]
            )

            print(
                "Balance Requirement Score:",
                result["balance_requirement_score"]
            )

            print(
                "Hybrid Score:",
                result["hybrid_score"]
            )

            print("\nContent:")
            print(result["content"])

            print("-" * 70)

    print("\nAll search tests completed!")
