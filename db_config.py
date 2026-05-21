import mysql.connector
from mysql.connector import Error

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host='localhost',
            database='hostel_db',   # make sure this matches your DB
            user='root',
            password='1234'   # 🔥 PUT YOUR REAL PASSWORD HERE
        )
        if connection.is_connected():
            return connection
    except Error as e:
        print(f"Error while connecting to MySQL: {e}")
        return None