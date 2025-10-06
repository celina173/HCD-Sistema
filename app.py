from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
import os
from datetime import datetime
from flask import send_from_directory
from werkzeug.utils import secure_filename
from flask import jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
app.secret_key = ""

# Conexión a MySQL
def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="hcdcolonpba_com", 
        password="**********",  
        database="hcdcolonpba_db"
    )

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = request.form["usuario"]
        clave = request.form["clave"]

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM usuarios WHERE usuario=%s AND clave=%s", (usuario, clave))
        user = cursor.fetchone()

        cursor.fetchall()

        cursor.close()
        conn.close()

        if user:
            session["usuario"] = user["usuario"]
            #return redirect(url_for("inicio"))
            return render_template("inicio.html")
        else:
            flash("Usuario o clave incorrectos")
    return render_template("login.html")


# INICIO
@app.route("/inicio")
def inicio():
    if "usuario" not in session:
        return redirect(url_for("login"))
    return render_template("inicio.html")  

# LISTADO DE ORDENANZAS
@app.route("/ordenanzas", methods=["GET", "POST"])
def ordenanzas():
    if "usuario" not in session:
        return redirect(url_for("login"))

    busqueda = request.args.get("q", "")  

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if busqueda:
        query = """
            SELECT * FROM ordenanzas
            WHERE numero LIKE %s OR nombre LIKE %s
            ORDER BY id DESC
        """
        cursor.execute(query, (f"%{busqueda}%", f"%{busqueda}%"))
    else:
        cursor.execute("SELECT * FROM ordenanzas ORDER BY id DESC")

    todas = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("ordenanzas.html", ordenanzas=todas, busqueda=busqueda)


# Carpeta donde se guardan los PDF 
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "uploads")
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf"}

def allowed_file(filename: str) -> bool:
    _, ext = os.path.splitext(filename)
    return ext.lower() in ALLOWED_EXTENSIONS


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    # Sirve el PDF desde la carpeta de uploads
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

#CARGAR ORDENANZAS
@app.route("/ordenanzas/cargar", methods=["GET", "POST"])
def cargar_ordenanza():
    if "usuario" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        numero = request.form["numero"].strip()
        nombre = request.form["nombre"].strip()

        # 1) Tomamos el archivo
        pdf_file = request.files.get("pdf_file")

        if not pdf_file or pdf_file.filename == "":
            flash("Subí un archivo PDF.")
            return render_template("cargar_ordenanza.html")

        if not allowed_file(pdf_file.filename):
            flash("El archivo debe ser un PDF.")
            return render_template("cargar_ordenanza.html")

        # 2) Armamos un nombre de archivo 
        ext = os.path.splitext(pdf_file.filename)[1].lower()  # ".pdf"
        base = secure_filename(f"{numero}-{nombre}") or "ordenanza"
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{base}-{timestamp}{ext}" 

        # 3) Guardamos en /uploads
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
        pdf_file.save(filepath)

        # 4) Guardamos en la BD la URL interna para abrir el archivo
        link_pdf = url_for("uploaded_file", filename=filename)  

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO ordenanzas (numero, nombre, link_pdf) VALUES (%s, %s, %s)",
            (numero, nombre, link_pdf)
        )
        conn.commit()
        cursor.close()
        conn.close()

        flash("Ordenanza cargada con éxito")
        return redirect(url_for("ordenanzas"))
    


    return render_template("cargar_ordenanza.html")


# EDITAR ORDENANZA
@app.route("/ordenanzas/editar/<int:id>", methods=["POST"])
def editar_ordenanza(id):
    if "usuario" not in session:
        return redirect(url_for("login"))

    numero = request.form["numero"]
    nombre = request.form["nombre"]

    conn = get_db_connection()
    cursor = conn.cursor()

    # Obtener link actual (por si no suben uno nuevo)
    cursor.execute("SELECT link_pdf FROM ordenanzas WHERE id=%s", (id,))
    link_pdf = cursor.fetchone()[0]

    # Si subieron un nuevo archivo lo reemplazamos
    if "pdf_file" in request.files:
        file = request.files["pdf_file"]
        if file and file.filename != "":
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
            link_pdf = url_for("uploaded_file", filename=filename)

    # Actualizamos en la BD
    cursor.execute(
        "UPDATE ordenanzas SET numero=%s, nombre=%s, link_pdf=%s WHERE id=%s",
        (numero, nombre, link_pdf, id),
    )
    conn.commit()
    cursor.close()
    conn.close()

    flash("Ordenanza actualizada con éxito")
    return redirect(url_for("ordenanzas"))


# ANULAR ORDENANZA
@app.route("/ordenanzas/anular/<int:id>")
def anular_ordenanza(id):
    if "usuario" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM ordenanzas WHERE id=%s", (id,))
    conn.commit()
    cursor.close()
    conn.close()

    flash("Ordenanza eliminada con éxito")
    return redirect(url_for("ordenanzas"))

# BUSCADOR
@app.route("/buscar", methods=["GET", "POST"])
def buscar():
    resultados = []
    if request.method == "POST":
        termino = request.form["termino"]

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM ordenanzas WHERE numero LIKE %s OR nombre LIKE %s",
                       (f"%{termino}%", f"%{termino}%"))
        resultados = cursor.fetchall()
        cursor.close()
        conn.close()

    return render_template("buscar.html", resultados=resultados)

# LOGOUT
@app.route("/logout")
def logout():
    session.pop("usuario", None)
    return redirect(url_for("login"))

# BUSCADOR EN WEB
@app.route("/buscar_ajax", methods=["POST"])
def buscar_ajax():
    data = request.get_json()
    termino = data.get("termino", "")

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM ordenanzas WHERE numero LIKE %s OR nombre LIKE %s",
                   (f"%{termino}%", f"%{termino}%"))
    resultados = cursor.fetchall()
    cursor.close()
    conn.close()

    return jsonify(resultados)


@app.route("/api/buscar", methods=["GET"])
def api_buscar():
    termino = request.args.get("termino", "")
    resultados = []
    if termino:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            "SELECT * FROM ordenanzas WHERE numero LIKE %s OR nombre LIKE %s",
            (f"%{termino}%", f"%{termino}%")
        )
        resultados = cursor.fetchall()
        cursor.close()
        conn.close()
    return jsonify(resultados)



if __name__ == "__main__":
    app.run(debug=True)

