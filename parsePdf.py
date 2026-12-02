import os
import sqlite3
import pdfplumber
from openai import OpenAI
from pydantic import BaseModel, Field
from datetime import datetime
from dotenv import load_dotenv
import my



nField  = my.getArg(1, "FR")
regAcct = my.getArg(2, "Chase")                # register account, if not "Chase" then "CapitolOne checking"
pdfFile = my.getArg(3, "statement.pdf")        # input
qifFile = my.getArg(4, "transactions.qif")     # output

"""
Invocation:
  python parsePdf.py
  python parsePdf.py FR    CapitolOne
  python parsePdf.py FID-D
  python parsePdf.py FID-Y CapitolOne in.pdf out.qif  


In GnuCash:
  File > Import > Import QIF

  Import QIF files:                         Next
  Select QIF file to load:                  Select > transactions.qif, double click, Next
  Load QIF files:                           Start
  Set the default QIF account Name:         Next
  QIF files you have loaded:                Next
  Accounts and stock holdings:              Next
  Match QIF accounts with GnuCash accounts: hopefully just Next
  Choose the QIF file curency:              Next
  QIF Import:                               Start Import
  Match existing transactions:              Hopefully just Next
  Select possible duplicates:               Next (there should be no valid duplicates)
  Update your GnuCash accounts:             Apply
  Qif import summary:                       Close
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
    # 1. Convert PDF to a string
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text += page.extract_text() or ""
    
    # 2. The meat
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

    # 3. Sanity check: I think completion.choices should be a list of length 1.
    # Print something if that is not true
    if len(completion.choices) != 1:
        print(completion.choices)

    # 4. Extract the result
    return completion.choices[0].message.parsed.transactions



def categoryField(nField, payee):
    payee = payee.upper()
    
    if nField == "FR":
        if   "HEALTH"           in payee: category = "Medical"                                
        elif "TARGET"           in payee: category = "Household"
        elif "ACME"             in payee: category = "Household"
        elif "CALECO KIOSK"     in payee: category = "Household"        
        elif "BLOOMINGDALES"    in payee: category = "Clothes"
        elif "SEPTA"            in payee: category = "Transportation"
        elif "HOTEL"            in payee: category = "Entertainment"
        elif "RENT-A-CAR"       in payee: category = "Entertainment"
        elif "ERACTOLL"         in payee: category = "Entertainment"                
        elif "BARNES & NOBLE"   in payee: category = "Education"        
        elif "TRADER JOE"       in payee: category = "Grocery"
        elif "GIANT FOOD"       in payee: category = "Grocery"        
        elif "COFFEE"           in payee: category = "Fast Food"
        elif "SUSHI"            in payee: category = "Fast Food"        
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

    else:   # Not FR
        if   "FOODLAND"         in payee: category = "Groceries"
        elif "SAFEWAY"          in payee: category = "Groceries"
        elif "TARGET"           in payee: category = "Groceries"
        elif "WHOLE FOODS"      in payee: category = "Groceries"
        elif "TOKYO CENTRAL"    in payee: category = "Groceries"
        elif "FARMS"            in payee: category = "Groceries"       
        elif "HOUSEMART"        in payee: category = "Hobbies"                    
        elif "SUSHI"            in payee: category = "Dining:Fast Food"
        elif "CAFE"             in payee: category = "Dining:Fast Food"
        elif "COFFEE"           in payee: category = "Dining:Fast Food"                
        elif "RAMEN"            in payee: category = "Dining:Restaurant"             
        else: return None
        

    return "[Expenses:" + category + "]"


            


def generate_qif_file(transactions:    list[Transaction],   # from OpenAI
                      output_path:     str,                 # qif file name
                      registerAccount: str,                 # "Chase" or anything else for CapitolOne checking
                      nField:          str):                # FR or FID-D or FID-Y
    """Generates a standard QIF file for native GnuCash import."""
    with open(output_path, "w", encoding="utf-8") as f:

        # Register account header
        f.write("!Account\n")
        if registerAccount == "Chase":
            f.write("NAssets:Current Assets:Chase\n")
        else:
            f.write("NAssets:Current Assets:Capitol One:Capitol One Checking\n")
        f.write("TBank\n")     
        f.write("^\n")
        
        f.write("!Type:Bank\n")

        # One block per trandsaction
        for tx in transactions:
            category = categoryField(nField, tx.payee)
            
            f.write(f"D{tx.date}\n")
            f.write(f"N{nField}\n")
            f.write(f"T{tx.amount:.2f}\n") 
            f.write(f"P{tx.payee}\n")
            if category: f.write(f"L{category}\n") 
            f.write("^\n")
    
# MAIN

# Load environment variables from .env
load_dotenv()

# Initialize and run OpenAI client
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
transactions = parse_statement_pdf(pdfFile)

generate_qif_file(transactions, qifFile, regAcct, nField)


