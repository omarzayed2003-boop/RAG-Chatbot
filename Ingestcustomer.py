from customers import add_customer

# Fixed, per-person customer data. Each customer has their own stable
# customer_id, vendor_code, loan_history, debt, and gender — no random
# generation. Since add_customer is an upsert (keyed on customer_id),
# this script is safe to re-run any time you edit an entry below: it
# will update that person's existing row instead of duplicating them.

customers_data = [
    {
        "name": "Ahmed Hassan",
        "customer_id": "C2001",
        "gender": "male",
        "vendor_code": "V-CAIRO-07",
        "loan_history": " Took a personal loan of $10000 in 2023, fully repaid on time.",
        "debt": 0,
    },
    {
        "name": "Sara Mostafa",
        "customer_id": "C2002",
        "gender": "female",
        "vendor_code": "V-ALEX-14",
        "loan_history": "Took a car loan of $15000 in 2024, currently 2 payments behind.",
        "debt": 6000,
    },
    {
        "name": "Youssef Ali",
        "customer_id": "C2003",
        "gender": "male",
        "vendor_code": "V-GIZA-03",
        "loan_history": "Took a business loan of $20000 in 2022, currently on schedule.",
        "debt": 9000,
    },
    {
        "name": "Mona Adel",
        "customer_id": "C2004",
        "gender": "female",
        "vendor_code": "V-MANSOURA-21",
        "loan_history": "No prior loans, new customer as of 2025.",
        "debt": 0,
    },
    {
        "name": "Karim Fathy",
        "customer_id": "C2005",
        "gender": "male",
        "vendor_code": "V-ASWAN-11",
        "loan_history": "Took a home renovation loan of $8000 in 2023, fully repaid.",
        "debt": 0,
    },
    {
        "name": "Nourhan Samir",
        "customer_id": "C2006",
        "gender": "female",
        "vendor_code": "V-LUXOR-05",
        "loan_history": "Took a car loan of $12000 in 2024, currently 3 payments behind.",
        "debt": 4500,
    },
    {
        "name": "Omar Reda",
        "customer_id": "C2007",
        "gender": "male",
        "vendor_code": "V-TANTA-19",
        "loan_history": "Took a personal loan of $5000 in 2025, currently on schedule.",
        "debt": 3000,
    },
    {
        "name": "Heba Nabil",
        "customer_id": "C2008",
        "gender": "female",
        "vendor_code": "V-SUEZ-02",
        "loan_history": "Took a business loan of $18000 in 2022, currently on schedule.",
        "debt": 7000,
    },
]


if __name__ == "__main__":
    for c in customers_data:
        add_customer(**c)
        print(f"Added/updated: {c['name']} ({c['customer_id']}, {c['gender']}) - debt: {c['debt']}")

    print(f"\nInserted/updated {len(customers_data)} customers.")