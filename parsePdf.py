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
