"""A small retrieval knowledge base over the project's own rules, statuses and actions —
the 'explain the logic' half of the chat. Numbers come from SQL (src/db.py); this answers
'why'/'what rule'/'what should I do' questions."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

CHUNKS = [
    "Matching rule for purchases (ITC): an invoice in the Purchase Register is matched to GSTR-2B "
    "using the Supplier GSTIN plus a normalized invoice number (uppercased, spaces/dashes/slashes "
    "removed, leading zeros kept).",
    "Matching rule for sales: an invoice in the Sales Register is matched to GSTR-1 using only the "
    "normalized invoice number (no GSTIN needed, since it's the same seller).",
    "Tolerance: a difference of up to ₹1.00 between the books amount and the government amount is "
    "treated as rounding, not a mismatch.",
    "Status 'Missing in 2B': the purchase invoice exists in the company's books but the supplier has "
    "not filed it in GSTR-2B. Suggested action: obtain supplier filing/2B update; hold ITC until "
    "eligible and reflected.",
    "Status 'Missing in Purchase Register': an invoice appears in GSTR-2B but not in the company's own "
    "Purchase Register. Suggested action: verify whether 2B contains an unrecorded invoice; book only "
    "after document validation.",
    "Status 'Date mismatch': the same invoice has different dates in the books and in GSTR-2B. "
    "Suggested action: validate invoice date and reporting period; check amendment/period cut-off.",
    "Status 'Value mismatch: Taxable_Value' (purchases): the taxable value differs by more than ₹1 "
    "between books and GSTR-2B. Suggested action: compare invoice/tax values with the original tax "
    "invoice and supplier amendment; correct books or follow up.",
    "Status 'Missing in GSTR-1': a sale exists in the Sales Register but wasn't reported in GSTR-1. "
    "Suggested action: check invoice omitted from GSTR-1 and assess amendment/next-period reporting.",
    "Status 'Missing in Sales Register': an invoice appears in GSTR-1 but not in the company's own "
    "Sales Register. Suggested action: validate additional GSTR-1 document and book it if genuine.",
    "Status 'Value mismatch: Taxable_Value' (sales): taxable value differs by more than ₹1 between "
    "books and GSTR-1. Suggested action: reconcile invoice/tax amounts and amend books or return data.",
    "Duplicates: two rows with the same GSTIN + invoice number are flagged 'Review duplicate invoice "
    "key' and listed for manual review. They are never deleted. Only the first occurrence counts "
    "toward the matched total, so the invoice isn't counted twice.",
    "Blocked/ineligible ITC: rows marked ITC_Eligible = No still appear in GSTR-2B and are currently "
    "shown as Matched, since they match for reconciliation purposes even though the credit shouldn't "
    "be claimed. This is flagged as an open question for the business to confirm.",
    "Supplier mismatch / ID-GSTIN conflict: a row's stated Supplier_ID doesn't match the real owner of "
    "its GSTIN in the Supplier Master. This is caught by validation, separately from matching, and is "
    "shown as a data warning.",
    "The matching engine is pure rule-based Python logic, not AI. The AI layer only explains an "
    "exception the rules already produced (likely cause, financial/tax impact, evidence needed, "
    "recommended action) and never decides whether an invoice matches. Every AI output is a suggestion "
    "requiring reviewer approval.",
]

_vectorizer = TfidfVectorizer(stop_words="english")
_matrix = _vectorizer.fit_transform(CHUNKS)


def retrieve(question, k=3):
    q_vec = _vectorizer.transform([question])
    sims = cosine_similarity(q_vec, _matrix).flatten()
    top = sims.argsort()[::-1][:k]
    return [CHUNKS[i] for i in top if sims[i] > 0]