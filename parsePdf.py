import os
import sqlite3
import pdfplumber
from openai import OpenAI
from pydantic import BaseModel, Field
from datetime import datetime
from dotenv import load_dotenv
import my


# 1. Define the Structured Output Schema for Transactions
class Transaction(BaseModel):
    date: str = Field(description="Transaction date in YYYY-MM-DD format")
    payee: str = Field(description="Cleaned merchant or payee name")
    amount: float = Field(description="Transaction amount as a positive float")
    memo: str = Field(description="Original description from statement")

class StatementExtract(BaseModel):
    transactions: list[Transaction]

def parse_statement_pdf(pdf_path: str) -> list[Transaction]:
    """Extracts text from PDF and uses OpenAI to return structured transactions."""
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    

    completion = client.beta.chat.completions.parse(
        model="gpt-6-luna",
        reasoning_effort="none",
        seed=42,         # for determinism
        temperature=0,   # otherwise makes wrong decision with no reason
        messages=[
            {
                "role": "system",
                "content":
                """
                You are a financial parsing assistant.
                Extract all credit card transactions from the provided statement text.
                If there are two dates, chose the earlier one.
                Standardize dates to YYYY-MM-DD, clean up merchant names.
                """
            },
            {"role": "user", "content": f"Here is the credit card statement text:\n\n{text}"}
        ],
        response_format=StatementExtract,
    )
    if len(completion.choices) != 1:
        print(completion.choices)
    return completion.choices[0].message.parsed.transactions

def post_to_gnucash_sqlite(db_path: str, transactions: list[Transaction], credit_card_account_guid: str, expense_account_guid: str):
    """
    Inserts transactions into a local GnuCash SQLite database.
    Note: GnuCash uses GUIDs for accounts and splits.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    for tx in transactions:
        # Generate unique hex GUIDs for transaction and splits (32 chars)
        tx_guid = os.urandom(16).hex()
        split1_guid = os.urandom(16).hex()
        split2_guid = os.urandom(16).hex()
        
        # Format date for GnuCash (YYYY-MM-DD HH:MM:SS)
        tx_date = f"{tx.date} 00:00:00"

        # 1. Insert Transaction header
        cursor.execute("""
            INSERT INTO transactions (guid, currency_guid, num, post_date, enter_date, description)
            VALUES (?, 'd128d9c24b94870f7d8c0c97793540d9', ?, ?, datetime('now'), ?)
        """, (tx_guid, tx.memo, tx_date, tx.payee))

        # 2. Insert Split 1: Credit Card Account (Credit the total amount, increasing liability)
        # GnuCash stores values in cents (integer representation) as num/denom
        amount_cents = int(tx.amount * 100)
        cursor.execute("""
            INSERT INTO splits (guid, tx_guid, account_guid, memo, action, recon_flag, recon_date, value_num, value_denom, quantity_num, quantity_denom)
            VALUES (?, ?, ?, ?, '', 'n', NULL, ?, 100, ?, 100)
        """, (split1_guid, tx_guid, credit_card_account_guid, tx.memo, -amount_cents, -amount_cents))

        # 3. Insert Split 2: Expense Account (Debit the total amount)
        cursor.execute("""
            INSERT INTO splits (guid, tx_guid, account_guid, memo, action, recon_flag, recon_date, value_num, value_denom, quantity_num, quantity_denom)
            VALUES (?, ?, ?, ?, '', 'n', NULL, ?, 100, ?, 100)
        """, (split2_guid, tx_guid, expense_account_guid, tx.memo, amount_cents, amount_cents))

    conn.commit()
    conn.close()
    print(f"Successfully posted {len(transactions)} transactions to GnuCash.")


def generate_qif_file(transactions: list[Transaction], output_path: str, nField):
    """Generates a standard QIF file for native GnuCash import."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("!Type:CCard\n")
        for tx in transactions:
            f.write(f"D{tx.date}\n")
            f.write(f"N{nField}\n")            
            f.write(f"T-{tx.amount:.2f}\n") # Negative for credit card charges
            f.write(f"P{tx.payee}\n")
            f.write(f"M{tx.memo}\n")
            f.write("^\n")
    print(f"QIF file generated at {output_path}. Import via File -> Import -> Import QIF in GnuCash.")

# Example execution workflow:
# txs = parse_statement_pdf("statement.pdf")
# post_to_gnucash_sqlite("path_to_gnucash.gnucash", txs, "YOUR_CC_GUID", "YOUR_EXPENSE_GUID")


pdfFile = my.getArg(1, "")
qifFile = my.getArg(2, "transactions.qif")
nField  = my.getArg(3, "")

# Load environment variables from .env
load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

txt = parse_statement_pdf(pdfFile)
print(txt)
generate_qif_file(txt, qifFile, nField)



"""
[ParsedChoice[TypeVar](finish_reason='stop',
                       index=0,
                       logprobs=None,
                       message=ParsedChatCompletionMessage[TypeVar](content='{"transactions":[{"date":"2026-09-23","payee":"Paypal WSJ","amount":47.01,"memo":"PAYPAL *WSJ 402-935-7733 NY"},{"date":"2026-09-26","payee":"Priceline Sonesta Simply","amount":672.86,"memo":"PRICELN*SONESTA SIMPLY 800-774-2354 CT"},{"date":"2026-10-21","payee":"Paypal WSJ","amount":47.01,"memo":"PAYPAL *WSJ 402-935-7733 NY"}]}', refusal=None, role='assistant', annotations=[], audio=None, function_call=None, tool_calls=None, parsed=StatementExtract(transactions=[Transaction(date='2026-09-23', payee='Paypal WSJ', amount=47.01, memo='PAYPAL *WSJ 402-935-7733 NY'), Transaction(date='2026-09-26', payee='Priceline Sonesta Simply', amount=672.86, memo='PRICELN*SONESTA SIMPLY 800-774-2354 CT'), Transaction(date='2026-10-21', payee='Paypal WSJ', amount=47.01, memo='PAYPAL *WSJ 402-935-7733 NY')])))]
"""
