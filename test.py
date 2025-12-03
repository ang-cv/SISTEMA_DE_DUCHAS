from config import MYSQL_CONFIG
import pymysql

try:
    conn = pymysql.connect(**MYSQL_CONFIG)
    print(" Conexión exitosa")
    cursor = conn.cursor()
    cursor.execute("SHOW TABLES LIKE 'cabinas'")
    result = cursor.fetchone()
    if result:
        print(" Tabla 'cabinas' encontrada")
    else:
        print(" Tabla 'cabinas' no encontrada")
    conn.close()
except Exception as e:
    print(f" Error: {e}")