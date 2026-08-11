import psycopg2
import os
from dotenv import load_dotenv
from embeddings import get_embedding

load_dotenv()


def add_document(text, category="general"):
    conn = psycopg2.connect(os.getenv("DATABASE_URL"))
    cur = conn.cursor()

    embedding = get_embedding(text)
    cur.execute(
        "INSERT INTO documents (content, category, embedding) VALUES (%s, %s, %s)",
        (text, category, embedding)
    )

    conn.commit()
    cur.close()
    conn.close()
    print(f"Inserted 1 entry into category: {category}")


# A small starter knowledge base of common banking problems and
# reasonable solutions. Each entry is stored separately so retrieval
# can pull back the single most relevant one for a given question.
banking_knowledge = [
    {
        "category": "loans",
        "text": """Problem: Customer wants to apply for a personal loan but is
        unsure if they qualify. Solution: Check the customer's credit score,
        monthly income, and existing debt-to-income ratio. Most banks require
        a minimum credit score of 600 and a debt-to-income ratio below 40%.
        If they qualify, guide them to submit income proof, ID, and bank
        statements from the last 3 months. If they don't qualify, suggest a
        secured loan option or recommend improving their credit score first."""
    },
    {
        "category": "fraud",
        "text": """Problem: Customer reports an unauthorized transaction on
        their account. Solution: Immediately freeze the affected card to stop
        further charges. File a dispute/chargeback request with the
        transaction details and date. Advise the customer to change their
        online banking password. Most banks refund confirmed fraudulent
        transactions within 5 to 10 business days after investigation."""
    },
    {
        "category": "account_opening",
        "text": """Problem: Customer wants to open a new savings account.
        Solution: Collect valid government ID, proof of address, and an
        initial deposit if required. Explain minimum balance requirements
        and any monthly maintenance fees. Offer to set up online banking
        and a debit card during the same visit or session to save the
        customer a return trip."""
    },
    {
        "category": "card_issues",
        "text": """Problem: Customer's debit or credit card was lost or
        stolen. Solution: Block the card immediately to prevent misuse.
        Issue a replacement card, which typically arrives within 5 to 7
        business days. Offer a temporary virtual card if the bank supports
        it so the customer isn't without access. Review recent transactions
        together to check for any suspicious activity before the card was
        blocked."""
    },
    {
        "category": "loan_default",
        "text": """Problem: Customer is struggling to make loan repayments
        and is at risk of default. Solution: Review their current income
        and expenses to understand the shortfall. Offer restructuring
        options such as extending the loan term to lower monthly payments,
        a temporary payment deferral, or a reduced interest rate program if
        the bank offers hardship assistance. Escalate to a specialist if the
        customer needs long-term repayment restructuring."""
    },
    {
        "category": "disputes",
        "text": """Problem: Customer wants to dispute a fee or charge they
        believe is incorrect. Solution: Pull up the transaction history and
        verify whether the fee matches the account's terms (e.g., overdraft
        fee, late payment fee). If it's a bank error, reverse the fee
        immediately. If it's a valid fee but the customer is a long-standing
        customer with a clean history, consider a one-time courtesy
        waiver."""
    },
]

if __name__ == "__main__":
    for entry in banking_knowledge:
        add_document(entry["text"], entry["category"])
    print(f"\nDone. Inserted {len(banking_knowledge)} banking knowledge entries.")
