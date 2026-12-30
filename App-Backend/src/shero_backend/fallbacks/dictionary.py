"""Single-word vocabulary for five customer support intents."""

COMPLAINTS: set[str] = {
    "complaint", "complain", "unhappy", "upset", "frustrated", "disappointed",
    "dissatisfied", "unacceptable", "poor", "bad", "terrible", "unhelpful",
    "rude", "slow", "ignored", "unresolved", "broken", "problem", "issue",
    "error", "fault", "faulty", "defect", "defective", "damaged", "cracked",
    "scratched", "missing", "wrong", "incorrect", "incomplete", "empty",
    "opened", "used", "counterfeit", "fake", "mismatch", "late",
    "delayed", "delay", "lost", "overdue", "stuck", "rejected", "failed",
    "failure", "overcharged", "duplicate", "inaccurate", "undelivered",
    "unresponsive", "unfair", "unsatisfied", "disappointing", "substandard",
    "inconvenient", "glitch", "misleading", "unusable", "discrepancy",
}

GREETINGS: set[str] = {
    "hi", "hello", "hey", "hiya", "howdy", "greetings", "morning",
    "afternoon", "evening", "namaste", "welcome", "thanks", "thankyou",
    "goodbye", "bye", "farewell", "cheers", "hola", "salutations",
    "yo", "aloha", "appreciate", "grateful", "greet",
}

ORDERS: set[str] = {
    "order", "orders", "purchase", "purchases", "history", "recent", "latest",
    "current", "previous", "placed", "confirmed", "confirmation", "pending",
    "processing", "dispatch", "dispatched", "shipped", "shipment", "shipping",
    "delivered", "delivery", "deliver", "parcel", "package", "courier",
    "transit", "track", "tracking", "status", "arrival", "arrive", "eta",
    "estimated", "date", "address", "pincode", "postcode", "postal", "express",
    "standard", "charge", "cost", "fee", "cancel", "cancellation", "modify",
    "edit", "change", "reorder", "quantity", "product", "item", "stock",
    "availability", "restock", "invoice", "receipt", "payment", "checkout",
    "return", "refund", "replacement", "exchange", "seller", "warehouse",
    "fulfillment", "fulfilment", "carrier", "consignment", "waybill",
}

HUMAN_ESCALATION: set[str] = {
    "human", "agent", "representative", "manager", "supervisor", "escalate",
    "escalation", "person", "specialist", "ombudsman", "legal", "lawyer",
    "attorney", "lawsuit", "sue", "court", "regulator", "authority",
    "authorities", "fraud", "fraudulent", "chargeback", "dispute", "disputed",
    "unauthorized", "unrecognised", "unrecognized", "stolen", "compromised",
    "identity", "theft", "billing", "doublecharged", "unsafe", "safety",
    "hazard", "hazardous", "dangerous", "injury", "injured", "shock",
    "overheating", "swelling", "leaking", "toxic", "allergic", "harassment",
    "threat", "threatening", "repeated", "repeatedly", "unresolved",
    "ignored", "again", "dissatisfied", "unacceptable", "unhelpful",
    "unresponsive", "unanswered", "persistent", "recurring",
}

DRAFT_TICKET: set[str] = {
    "ticket", "case", "request", "support", "report", "complaint", "issue",
    "create", "open", "raise", "submit", "file", "log", "draft", "register",
    "lodge", "record", "document", "forward", "investigate", "investigation",
    "review", "reviewer", "followup", "follow", "contact", "callback",
    "reference", "number", "pending", "action", "resolve", "resolution",
    "reopen", "close", "update", "details", "attach", "attachment",
    "evidence", "photo", "proof", "description", "category", "channel",
    "email", "phone", "chat", "assistance", "helpdesk",
}

INTENT_VOCABULARY: dict[str, set[str]] = {
    "complaints": COMPLAINTS,
    "greetings": GREETINGS,
    "orders": ORDERS,
    "human_escalation": HUMAN_ESCALATION,
    "draft_ticket": DRAFT_TICKET,
}
