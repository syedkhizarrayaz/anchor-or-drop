"""Basel II Level-1 event types and business lines (BCBS 128, Annexes 8-9)."""

EVENT_TYPES = [
    "Internal Fraud",
    "External Fraud",
    "Employment Practices and Workplace Safety",
    "Clients, Products and Business Practices",
    "Damage to Physical Assets",
    "Business Disruption and System Failures",
    "Execution, Delivery and Process Management",
]

EVENT_CODES = {
    "IF": "Internal Fraud",
    "EF": "External Fraud",
    "EPWS": "Employment Practices and Workplace Safety",
    "CPBP": "Clients, Products and Business Practices",
    "DPA": "Damage to Physical Assets",
    "BDSF": "Business Disruption and System Failures",
    "EDPM": "Execution, Delivery and Process Management",
}
CODE_OF = {v: k for k, v in EVENT_CODES.items()}

BUSINESS_LINES = [
    "Corporate Finance",
    "Trading and Sales",
    "Retail Banking",
    "Commercial Banking",
    "Payment and Settlement",
    "Agency Services",
    "Asset Management",
    "Retail Brokerage",
]

# Department names that appear in the narratives. The Basel business line is
# never written in the text; it has to be inferred from the department.
DEPARTMENTS = {
    "Corporate Finance": ["M&A Advisory", "Debt Capital Markets", "Equity Capital Markets", "Corporate Advisory"],
    "Trading and Sales": ["the FX Trading Desk", "the Rates Desk", "the Treasury Dealing Room", "Fixed Income Sales"],
    "Retail Banking": ["Branch Banking", "Cards Operations", "Consumer Lending", "Mortgage Servicing", "Private Banking"],
    "Commercial Banking": ["Trade Finance", "SME Lending", "Corporate Lending", "Project Finance"],
    "Payment and Settlement": ["Payments Operations", "the Clearing and Settlement Unit", "the Wire Transfer Unit", "the Funds Transfer Desk"],
    "Agency Services": ["Custody Services", "Corporate Trust", "Issuer Services", "Escrow Services"],
    "Asset Management": ["Fund Management", "Discretionary Portfolio Management", "Pension Fund Management", "the Mutual Funds Unit"],
    "Retail Brokerage": ["the Retail Brokerage Desk", "Online Share Dealing", "Execution-only Brokerage"],
}

CURRENCIES = ["USD", "EUR", "GBP", "PKR", "TRY", "AED", "CHF"]
CURRENCY_SYMBOL = {"USD": "$", "EUR": "€", "GBP": "£"}

# Fields the model must extract (anchored when the rule is on) and the one
# field it must classify (never anchored: it is a judgement, not a quote).
EXTRACT_FIELDS = [
    "event_date",
    "discovery_date",
    "gross_loss_amount",
    "currency",
    "recovery_amount",
    "business_line",
    "cause",
]
CLASS_FIELD = "event_type"
NUMERIC_DATE_FIELDS = ["event_date", "discovery_date", "gross_loss_amount", "recovery_amount"]
