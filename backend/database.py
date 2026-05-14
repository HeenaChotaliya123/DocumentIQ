"""
MongoDB connection utility for DocumentIQ.
Strictly connects to a real MongoDB instance as per the tech stack.
"""

from pymongo import MongoClient
import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()

# Get the URL from the .env file
MONGO_URL = os.getenv("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "documentiq")

client = MongoClient(MONGO_URL)
db = client[DB_NAME]

# Collections
invoices_collection = db["invoices"]
