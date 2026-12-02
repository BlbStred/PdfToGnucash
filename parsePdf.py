import os
import sqlite3
import pdfplumber
from openai import OpenAI
from pydantic import BaseModel, Field
from datetime import datetime
from dotenv import load_dotenv
import my


"""
In GnuCash:
  File > Import > Import QIF

  Import QIF files: Next
  Select QIF file to load:  Select transactions.qif
                            double click
                            Next
  Load QIF files:           Start
  Set the default QIF account Name:  Next
  QIF files you have loaded:         Next
  Match QIF accounts with GnuCash accounts: double click on the file transactions and change to Assets:CurrentAssets:Checking Account
                                            Next
  Choose the QIF file curency:              Next
  QIF Import                                Start Import
  Update your GnuCash accounts              Apply
  
"""


# OpenAI allows specifying format of its result using pydantic.
# The classes Transaction and TransactionList are such specification.
# The specification is passed to OpenAI using the parameter response_format,
# which then generates that structure instead of the default string

class Transaction(BaseModel):
    date:   str   = Field(description="Transaction date in YYYY-MM-DD format")
    payee:  str   = Field(description="Cleaned merchant or payee name")
    amount: float = Field(description="Transaction amount as a float")
    

class TransactionList(BaseModel):
    transactions: list[Transaction]  # OpenAI response will have field pased.transactions
    

# OpenAI translates the pdf statement into transactions

def parse_statement_pdf(pdf_path: str) -> list[Transaction]:
    # Convert PDF to a string
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    
    # The meat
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
                Extract all credit card transactions from the provided credit card statement.
                If there are two dates, chose the earlier one.
                Standardize dates to YYYY-MM-DD.
                Do not change merchant names.
                Report expenses as negative numbers and refunds as positive numbers.
                Do not report payments.
                """
            },
            {"role": "user",
             "content": f"credit card statement:{text}"}
        ],
        response_format=TransactionList,
    )

    # I think completion.choices should be a list of length 1.
    # Print something if that is not true
    if len(completion.choices) != 1:
        print(completion.choices)
        
    return completion.choices[0].message.parsed.transactions


def categoryField(nField, payee):
    payee = payee.upper()
    
    if nField == "FR":
        if   "HEALTH"           in payee: category = "Medical"                                
        elif "TARGET"           in payee: category = "Household"
        elif "ACME"             in payee: category = "Household"
        elif "BLOOMINGDALES"    in payee: category = "Clothes"
        elif "SEPTA"            in payee: category = "Transportation"
        elif "HOTEL"            in payee: category = "Entertainment"
        elif "BARNES & NOBLE"   in payee: category = "Education"        
        elif "TRADER JOE"       in payee: category = "Grocery"
        elif "GIANT FOOD"       in payee: category = "Grocery"        
        elif "PRET A "          in payee: category = "Fast Food"
        elif "CAFE"             in payee: category = "Fast Food"        
        elif "BUFFALO EXCHANGE" in payee: category = "Fast Food"        
        elif "MARI MARI"        in payee: category = "Fast Food"
        elif "SWEETGREEN"       in payee: category = "Fast Food"
        elif "DELI"             in payee: category = "Fast Food"
        elif "GRIL"             in payee: category = "Fast Food"
        elif "BAGUETTE"         in payee: category = "Fast Food"
        elif "BAKERY"           in payee: category = "Fast Food"
        elif "WAWA"             in payee: category = "Fast Food"
        elif "PHO STREET"       in payee: category = "Fast Food"
        elif "PIZZA"            in payee: category = "Fast Food"
        elif "KIOSK"            in payee: category = "Fast Food"
        elif "MASTER WOK"       in payee: category = "Fast Food"
        elif "KITCHEN"          in payee: category = "Fast Food"
        elif "HOAGIES"          in payee: category = "Fast Food"
        elif "FRANKS"           in payee: category = "Fast Food"
        elif "NAYA"             in payee: category = "Fast Food"
        elif "7-ELEVEN"         in payee: category = "Fast Food"
        else: return None

        category = "Mindy:" + category

    return "[Expenses:" + category + "]"


            


def generate_qif_file(transactions:    list[Transaction],
                      output_path:     str,
                      registerAccount: str,
                      nField:          str):
    """Generates a standard QIF file for native GnuCash import."""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("!Account\n")
        if registerAccount == "Chase":
            f.write("NAssets:Current Assets:Chase\n")
        else:
            f.write("NAssets:Current Assets:Capitol One:Capitol One Checking\n")
        f.write("TBank\n")     
        f.write("^\n")
        
        f.write("!Type:Bank\n")
        
        for tx in transactions:
            category = categoryField(nField, tx.payee)
            
            f.write(f"D{tx.date}\n")
            f.write(f"N{nField}\n")
            f.write(f"T{tx.amount:.2f}\n") 
            f.write(f"P{tx.payee}\n")
            if category: f.write(f"L{category}\n") 
            f.write("^\n")
    
# MAIN

pdfFile = my.getArg(1, "")                     # input
nField  = my.getArg(2, "")                     # e.g., FR
qifFile = my.getArg(3, "transactions.qif")     # output
regAcct = my.getArg(4, "Chase")                # register account
"""
match(nField):
    case "FR":    categoryField = "[Expenses:Mindy:Fast Food]"  # most common
    case "FID-D": categoryField = "[Expenses:Groceries]"        # most common
    case "FID-Y": categoryField = "[Expenses:Groceries]"        # most common        
"""
# Load environment variables from .env
load_dotenv()

# Initialize OpenAI client
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

txt = parse_statement_pdf(pdfFile)
generate_qif_file(txt, qifFile, regAcct, nField)


