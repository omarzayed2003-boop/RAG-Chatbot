from openai import OpenAI
import os
import json
from dotenv import load_dotenv
from retrieve import search_documents
from customers import (
    search_customers,
    add_customer,
    get_customer_by_identifier,
    update_customer_field,
    query_customers_advanced,
)

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENROUTER_API_KEY"),
    base_url="https://openrouter.ai/api/v1",
)

#suggests this is using OpenRouter's free-tier routing rather than a specific named model.
MODEL = "openrouter/free"

#A thin wrapper: sends a single-turn prompt (no conversation history, no system role) and extracts the text reply.
def llm_answer(prompt):
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.choices[0].message.content


def reply(text, action=None, prefill=None):
    """Standard shape every ask_bot() branch returns, so app.py and the
    frontend always get the same structure back."""
    return {"answer": text, "action": action, "prefill": prefill or {}}


#This is the key design decision in the whole system, and the docstring explains why it exists.
def classify_message(user_message):
    """Single LLM call that figures out what the user wants AND pulls out
    any customer info mentioned. This replaces relying on embedding
    similarity to guess who a message is about - that approach picks
    the closest match, not the CORRECT match, which is why 'update
    Youssef Ali's vendor code' was being routed to Ahmed Hassan.

    intent is one of:
    - "lookup": asking a question about a specific named/ID'd customer
    - "update": wants to change a field for a customer that should
      already exist
    - "new_customer": message provides a full new customer profile
    - "aggregate_query": asks to find/rank/filter customers across the
      whole table (e.g. "highest debt female customer") rather than
      naming one customer
    - "general": anything else (general banking questions, greetings)

    needs_lookup only matters when intent is "general" - it tells us
    whether this question needs OUR bank's specific knowledge base
    (RAG search) or is answerable from ordinary general knowledge
    (which also covers greetings/small talk), so we can skip the
    embedding + database search when it's not needed.
    """
    prompt = f"""Classify this banking-assistant message and extract any
customer info mentioned.

Message: "{user_message}"

Respond with ONLY valid JSON, no markdown fences, in this exact shape:
{{
  "intent": "lookup" or "update" or "new_customer" or "aggregate_query" or "general",
  "customer_identifier": string or null,
  "fields_to_update": {{}},
  "name": string or null,
  "customer_id": string or null,
  "vendor_code": string or null,
  "loan_history": string or null,
  "debt": number or null,
  "gender": string or null,
  "order_by": "debt" or "name" or null,
  "order_dir": "ASC" or "DESC" or null,
  "limit": integer or null,
  "needs_lookup": true or false
}}

Rules:
- "customer_identifier" = the name or customer_id the message is about
  (for lookup/update intents). Use whichever the message actually gives.
- "fields_to_update" = an object of only the fields being changed, e.g.
  {{"vendor_code": "V-CAIRO-99"}} or {{"debt": 5000}}. Empty object if
  intent is not "update".
- "update" = message asks to change/set a field for a customer that
  should already exist (e.g. "update Youssef Ali's vendor code to
  V-CAIRO-99", "set Sara's debt to 0").
- "new_customer" = message gives a full new customer profile, OR asks
  to add a new customer at all (even with no details yet, e.g. "add a
  new customer"). Extract whatever fields ARE mentioned; leave the
  rest null.
- "lookup" = message asks a question about ONE specific named/ID'd
  customer (e.g. "what is Ahmed Hassan's debt?").
- "aggregate_query" = message asks to find/rank/filter customers across
  the WHOLE table rather than naming one customer (e.g. "highest debt
  female customer", "who has the most debt", "list male customers with
  no loan history"). Extract gender if mentioned, order_by (debt/name),
  order_dir (DESC for "highest/most", ASC for "lowest/least"), and
  limit (default 1 if asking for a single top/bottom result, otherwise
  a reasonable number like 5).
- "general" = anything else - general banking questions, greetings, or
  small talk with no specific customer mentioned and no ranking intent.
- "needs_lookup" (only matters when intent is "general") = true if
  answering well requires OUR bank's specific internal policies,
  procedures, fee amounts, or anything that could be outdated or
  different from general knowledge (e.g. "what's our overdraft fee?",
  "how do we handle a fraud dispute?", "what's the process for a loan
  default?"). false if it's answerable from ordinary general/financial
  knowledge that isn't specific to this bank, or is a greeting/small
  talk (e.g. "what is APR?", "explain compound interest", "hi", "how
  are you?", "what's 15% of 200?"). When unsure, default to true - it's
  safer to check our knowledge base than to guess.
"""
    raw = llm_answer(prompt).strip()
    raw = raw.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"intent": "general"}


def ask_bot(user_question):
    classification = classify_message(user_question)
    intent = classification.get("intent", "general")

    # --- Lookup or update an EXISTING customer, found by exact ID/name ---
    if intent in ("lookup", "update"):
        identifier = (
            classification.get("customer_identifier")
            or classification.get("name")
            or classification.get("customer_id")
        )
        customer = get_customer_by_identifier(identifier)

        if not customer:
            prompt = f"""You are Ledger, a friendly AI loan assistant chatting
with a staff member. They asked about a customer named or ID'd
'{identifier}', but no such customer exists in the system. Reply
naturally, in one or two short sentences, telling them you don't have
that customer on file and asking if they'd like to add them as a new
customer."""
            return reply(
                llm_answer(prompt),
                action="offer_add_customer",
                prefill={"name": identifier if identifier else ""},
            )
    #Asks for clarification conversationally rather than guessing or erroring.
        if intent == "update":
            fields = classification.get("fields_to_update") or {}
            if not fields:
                prompt = f"""You are Ledger, a friendly AI loan assistant.
You found the customer {customer['name']} ({customer['customer_id']}),
but the user's message didn't make clear which field to update. Reply
naturally in one short sentence, telling them you found the customer
and asking what should change."""
                return reply(llm_answer(prompt))

            update_customer_field(customer["customer_id"], **fields)
            changes = ", ".join(f"{k} -> {v}" for k, v in fields.items())
            prompt = f"""You are Ledger, a friendly AI loan assistant. You
just successfully updated this customer's record:

Customer: {customer['name']} ({customer['customer_id']})
Changes made: {changes}

Reply naturally in one or two short sentences confirming the update was
made, mentioning the customer's name and what changed."""
            return reply(llm_answer(prompt))

        #This is a grounded-answer prompt — it explicitly constrains the LLM to answer only from the real record, 
        #reducing hallucination risk (e.g., inventing a debt figure).
        # Good practice for a use case where factual accuracy about real financial data matters a lot.
        # intent == "lookup"
        prompt = f"""You are Ledger, an AI loan assistant chatting naturally
with a staff member. Answer their question using ONLY this customer's
real record below. Be direct, specific, and conversational - like
you're answering a colleague, not filling out a form.

Customer record:
- Name: {customer['name']}
- Customer ID: {customer['customer_id']}
- Gender: {customer['gender']}
- Vendor code: {customer['vendor_code']}
- Loan history: {customer['loan_history']}
- Current debt: {customer['debt']}

Question: {user_question}
Answer:"""
        return reply(llm_answer(prompt))

    #Routes filter/rank requests (like "highest debt female customer").
    # --- Aggregate/filter query across the whole table ---
    if intent == "aggregate_query":
        gender = classification.get("gender")
        order_by = classification.get("order_by") or "debt"
        order_dir = classification.get("order_dir") or "DESC"
        limit = classification.get("limit") or 1

        results = query_customers_advanced(
            gender=gender, order_by=order_by, order_dir=order_dir, limit=limit
        )

        if not results:
            prompt = """You are Ledger, a friendly AI loan assistant. A
search for customers matching the user's criteria came back empty.
Reply naturally in one short sentence letting them know nothing
matched."""
            return reply(llm_answer(prompt))
        #this is where a query like "highest debt female customer" becomes fully answerable through natural conversation.
        records_text = "\n".join(
            f"- {c['name']} ({c['customer_id']}), gender: {c['gender']}, "
            f"debt: {c['debt']}, vendor: {c['vendor_code']}, "
            f"loan history: {c['loan_history']}"
            for c in results
        )

        prompt = f"""You are Ledger, an AI loan assistant chatting naturally
with a staff member. They asked: "{user_question}"

Here are the matching customer records, already sorted/filtered per
their request:
{records_text}

Answer their question conversationally using only this data - like
you're telling a colleague the answer, not printing a report. Mention
the relevant names and numbers naturally in sentence form."""
        return reply(llm_answer(prompt))

    # --- Add a brand NEW customer -> show a form instead of guessing fields ---
    if intent == "new_customer":
        prefill = {
            "name": classification.get("name") or "",
            "customer_id": classification.get("customer_id") or "",
            "gender": classification.get("gender") or "",
            "vendor_code": classification.get("vendor_code") or "",
            "loan_history": classification.get("loan_history") or "",
            "debt": classification.get("debt") if classification.get("debt") is not None else "",
        }
        prompt = """You are Ledger, a friendly AI loan assistant. The user
wants to add a new customer. Reply naturally in one short sentence
telling them to fill in the customer's details in the form below. Do
NOT list the fields yourself - a form will appear automatically right
after your message."""
        intro = llm_answer(prompt)
        return reply(intro, action="show_add_customer_form", prefill=prefill)

    #Falls back to the banking-knowledge RAG search from retrieve.py -
    #but only when the classifier actually flagged this as needing it.
    # --- General / greetings / banking knowledge fallback ---
    needs_lookup = classification.get("needs_lookup", True)

    if not needs_lookup:
        # The model can answer this well on its own - skip the
        # embedding + database search entirely.
        prompt = f"""You are Ledger, an AI assistant embedded in a banking
tool. You help staff with customer records, loans, and general banking
tasks - but you're also just a capable, normal AI assistant, so answer
whatever the user actually asks, even if it has nothing to do with
banking (general knowledge, casual conversation, quick calculations,
writing help, coding, advice, anything). Reply naturally and
conversationally, at whatever length the question genuinely needs -
brief for small talk or simple questions, more thorough if the
question calls for it. Don't force a banking angle onto things that
aren't about banking, and don't assume every message is a greeting.

User: "{user_question}"
Answer:"""
        return reply(llm_answer(prompt))

    # needs_lookup is true - this question is likely about our specific
    # policies/procedures, so search the knowledge base before answering.
    try:
        general_matches = search_documents(user_question, top_k=3)
    except Exception as e:
        print(f"Error in search_documents: {e}")
        general_matches = []

    context = "\n\n".join(f"[{cat}] {text}" for text, cat in general_matches) if general_matches else ""

    if context:
        prompt = f"""You are Ledger, an AI loan assistant chatting naturally
with a staff member. Use the reference knowledge below to answer their
question conversationally - like you're explaining it to a colleague
in a normal reply, not writing a formal report. Don't use numbered
section headers; just answer in clear, natural sentences and
paragraphs, covering what the issue is, why it's happening, and what
you'd recommend doing about it.

Reference knowledge:
{context}

Question: {user_question}
Answer:"""
    else:
        # Flagged as needing our knowledge base, but nothing matched -
        # fall back to a general answer rather than leaving the user
        # with nothing.
        prompt = f"""You are Ledger, an AI assistant embedded in a banking
tool. The user asked something that would normally be answered from our
internal knowledge base, but nothing matched. Answer as best you can
from general knowledge, and briefly mention that this isn't something
you have specific internal documentation on if that seems relevant.

User: "{user_question}"
Answer:"""

    return reply(llm_answer(prompt))

#A simple terminal REPL for testing the bot logic directly without spinning up Flask/the frontend — handy for rapid iteration during development.
if __name__ == "__main__":
    print("Banking Solutions Bot ready. Type 'exit' to quit.")
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() == "exit":
            break
        result = ask_bot(user_input)
        print(f"\nBot:\n{result.get('answer')}")
        if result.get("action") == "show_add_customer_form":
            print(f"[form would appear here, prefill: {result.get('prefill')}]")