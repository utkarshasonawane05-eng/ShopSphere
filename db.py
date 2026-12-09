
import mysql.connector
import os
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        port=int(os.getenv("DB_PORT", "3306"))
    )


if __name__ == "__main__":
    try:
        connection = get_db_connection()
        print("Database connected successfully!")
        connection.close()

    except mysql.connector.Error as error:
        print("Database connection failed:", error)
