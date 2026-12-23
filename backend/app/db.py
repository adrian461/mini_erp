import os
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://erp_user:erp_password@localhost:5432/mini_erp",
)


def get_connection():
    return psycopg.connect(DATABASE_URL)
