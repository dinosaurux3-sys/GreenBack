import mysql.connector

def obtener_conexion():
    """Conexión a la base de datos MySQL en la nube (TiDB Cloud)."""
    conexion = mysql.connector.connect(
        host="gateway01.us-east-1.prod.aws.tidbcloud.com",        # Pega aquí el host exacto que te dio TiDB Cloud (ej. gateway01.us-east-1.prod.aws.tidbcloud.com)
        user="24JKfmNWbSvWAWQ.root",             # Tu usuario que te dio TiDB
        password="UBAq9Y0rdfcwueHy",      # Tu contraseña
        database="green_back_db",      # El nombre de tu base de datos
        port=4000                      # Puerto 4000 de TiDB Cloud
    )
    return conexion