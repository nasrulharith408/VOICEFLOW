import mysql.connector
from config import Config

def execute_query(query, params=None, fetch=False):
    conn = mysql.connector.connect(
        host=Config.DB_HOST,
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
        database=Config.DB_NAME
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, params or ())
    
    if fetch:
        result = cursor.fetchall()
    else:
        conn.commit()
        result = cursor.lastrowid
    
    cursor.close()
    conn.close()
    return result