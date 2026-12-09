from flask import Flask, render_template, request, redirect, url_for, session, flash
from db import obtener_conexion

app = Flask(__name__)
app.secret_key = 'clave_secreta_greeen_back'

# Clave requerida para validar el registro de maestros/docentes
CLAVE_DOCENTE_SECRETA = "GREEN2026"


def cerrar_conexion(conexion, cursor=None):
    try:
        if cursor is not None:
            cursor.close()
    except Exception:
        pass

    try:
        if conexion is not None:
            if hasattr(conexion, "is_connected") and conexion.is_connected():
                conexion.close()
            elif getattr(conexion, "open", False):
                conexion.close()
    except Exception:
        pass


def obtener_historial_canjes(cursor, profesor_id=None):
    if profesor_id:
        cursor.execute(
            """
            SELECT
                c.id_canje,
                a.nombre AS nombre_alumno,
                a.grupo AS grupo_alumno,
                r.titulo AS recompensa_canjeada,
                c.puntos_gastados,
                c.fecha_canje
            FROM canjes c
            INNER JOIN alumnos a ON c.id_alumno = a.id_alumno
            INNER JOIN recompensas r ON c.id_recompensa = r.id_recompensa
            WHERE a.profesor_id = %s
            ORDER BY c.fecha_canje DESC
            """,
            (profesor_id,)
        )
    else:
        cursor.execute(
            """
            SELECT
                c.id_canje,
                a.nombre AS nombre_alumno,
                a.grupo AS grupo_alumno,
                r.titulo AS recompensa_canjeada,
                c.puntos_gastados,
                c.fecha_canje
            FROM canjes c
            INNER JOIN alumnos a ON c.id_alumno = a.id_alumno
            INNER JOIN recompensas r ON c.id_recompensa = r.id_recompensa
            ORDER BY c.fecha_canje DESC
            """
        )

    filas = cursor.fetchall()
    historial_canjes = []
    for fila in filas:
        fecha_obj = fila.get('fecha_canje')
        if hasattr(fecha_obj, 'strftime'):
            fecha_str = fecha_obj.strftime('%d/%m/%Y %H:%M:%S')
        else:
            fecha_str = str(fecha_obj or '')

        historial_canjes.append({
            'id_canje': fila.get('id_canje'),
            'nombre_alumno': fila.get('nombre_alumno'),
            'grupo': fila.get('grupo_alumno') or 'Sin Grupo',
            'recompensa': fila.get('recompensa_canjeada'),
            'puntos_gastados': fila.get('puntos_gastados'),
            'fecha_formateada': fecha_str
        })
    return historial_canjes


def renderizar_perfil_alumno(id_alumno):
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        cursor.execute(
            "SELECT id_alumno AS id, nombre, email, grupo, botellas_totales, puntos_acumulados FROM alumnos WHERE id_alumno = %s",
            (id_alumno,)
        )
        alumno = cursor.fetchone()

        if not alumno:
            flash("No se encontró el perfil del alumno.", "warning")
            return redirect(url_for('inicio'))

        cursor.execute("SELECT * FROM recompensas ORDER BY puntos_requeridos ASC")
        recompensas = cursor.fetchall()

        # Historial personal de entregas con día, mes, año y hora formateado en Python
        cursor.execute(
            """
            SELECT
                e.id_entrega,
                e.cantidad_botellas,
                e.puntos_otorgados,
                e.fecha_entrega,
                p.nombre AS nombre_profesor
            FROM entregas_pet e
            LEFT JOIN profesores p ON e.id_profesor = p.id_profesor
            WHERE e.id_alumno = %s
            ORDER BY e.fecha_entrega DESC
            """,
            (id_alumno,)
        )
        historial_raw = cursor.fetchall()

        historial = []
        for fila in historial_raw:
            fecha_obj = fila.get('fecha_entrega')
            if hasattr(fecha_obj, 'strftime'):
                fecha_str = fecha_obj.strftime('%d/%m/%Y %H:%M:%S')
            else:
                fecha_str = str(fecha_obj or '')

            historial.append({
                'id_entrega': fila.get('id_entrega'),
                'cantidad_botellas': fila.get('cantidad_botellas'),
                'puntos_otorgados': fila.get('puntos_otorgados'),
                'fecha_formateada': fecha_str,
                'nombre_profesor': fila.get('nombre_profesor')
            })

        return render_template(
            'perfil_alumno.html',
            usuario=alumno['nombre'],
            botellas=alumno['botellas_totales'],
            puntos=alumno['puntos_acumulados'],
            recompensas=recompensas,
            historial=historial
        )
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# RUTA PRINCIPAL (Carga profesores para el formulario de alumnos)
# -------------------------------------------------------------
@app.route('/')
def inicio():
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT id_profesor AS id, nombre, escuela FROM profesores ORDER BY nombre ASC"
        )
        profesores = cursor.fetchall()
        return render_template('index.html', profesores=profesores)
    except Exception as e:
        print(f"Error al cargar profesores en '/': {e}")
        return render_template('index.html', profesores=[])
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# RUTA DE INICIO DE SESIÓN (CONSULTA AMBAS TABLAS)
# -------------------------------------------------------------
@app.route('/login', methods=['POST'])
def login():
    email = (request.form.get('usuario') or request.form.get('email') or '').strip()
    password = (request.form.get('password') or '').strip()

    if not email or not password:
        return "<h3>Por favor ingresa correo y contraseña. <a href='/'>Volver a intentar</a></h3>"

    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        # 1. Buscar primero en la tabla PROFESORES
        cursor.execute(
            "SELECT id_profesor AS id, nombre, escuela, email, turno FROM profesores WHERE email = %s AND password = %s",
            (email, password)
        )
        profesor = cursor.fetchone()

        if profesor:
            session['id_profesor'] = profesor['id']
            session['profesor_id'] = profesor['id']
            session['nombre_profesor'] = profesor['nombre']
            session['escuela_profesor'] = profesor.get('escuela') or 'Escuela Greeen Back'

            cursor.execute(
                "SELECT id_alumno AS id, nombre, grupo, botellas_totales, puntos_acumulados FROM alumnos WHERE profesor_id = %s ORDER BY nombre ASC",
                (profesor['id'],)
            )
            lista_alumnos = cursor.fetchall()
            historial_canjes = obtener_historial_canjes(cursor, profesor['id'])

            return render_template(
                'dashboard_maestro.html',
                nombre_profesor=profesor['nombre'],
                escuela=session['escuela_profesor'],
                alumnos=lista_alumnos,
                historial_canjes=historial_canjes
            )

        # 2. Si no es profesor, buscar en la tabla ALUMNOS
        cursor.execute(
            "SELECT id_alumno AS id, nombre, email, grupo, botellas_totales, puntos_acumulados FROM alumnos WHERE email = %s AND password = %s",
            (email, password)
        )
        alumno = cursor.fetchone()

        if alumno:
            session['id_alumno'] = alumno['id']
            return renderizar_perfil_alumno(alumno['id'])

        return "<h3>Usuario o contraseña incorrectos. <a href='/'>Volver a intentar</a></h3>"

    except Exception as e:
        return f"<h3>Error al conectar con la base de datos: {e}</h3><p><a href='/'>Volver</a></p>"
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# RUTA PERFIL ALUMNO
# -------------------------------------------------------------
@app.route('/perfil_alumno')
def perfil_alumno():
    id_alumno = session.get('id_alumno')
    if not id_alumno:
        return redirect(url_for('inicio'))
    return renderizar_perfil_alumno(id_alumno)


# -------------------------------------------------------------
# CANJE REAL DE RECOMPENSAS
# -------------------------------------------------------------
@app.route('/canjear/<int:id_recompensa>', methods=['POST'])
def canjear_recompensa(id_recompensa):
    id_alumno = session.get('id_alumno')
    if not id_alumno:
        flash("Tu sesión expiró. Inicia sesión nuevamente para canjear.", "warning")
        return redirect(url_for('inicio'))

    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        # Obtener datos actuales del alumno
        cursor.execute(
            "SELECT id_alumno, nombre, puntos_acumulados FROM alumnos WHERE id_alumno = %s",
            (id_alumno,)
        )
        alumno = cursor.fetchone()

        # Obtener datos de la recompensa
        cursor.execute(
            "SELECT id_recompensa, titulo, puntos_requeridos, stock FROM recompensas WHERE id_recompensa = %s",
            (id_recompensa,)
        )
        recompensa = cursor.fetchone()

        if not alumno or not recompensa:
            flash("No se encontró el alumno o la recompensa seleccionada.", "danger")
            return renderizar_perfil_alumno(id_alumno)

        puntos_actuales = alumno['puntos_acumulados'] or 0
        costo = recompensa['puntos_requeridos'] or 0
        stock_actual = recompensa['stock'] if recompensa['stock'] is not None else 0

        # Validar que tenga puntos suficientes y stock disponible
        if stock_actual <= 0:
            flash(f"La recompensa '{recompensa['titulo']}' está agotada.", "warning")
            return renderizar_perfil_alumno(id_alumno)

        if puntos_actuales < costo:
            faltan = costo - puntos_actuales
            flash(
                f"No te alcanzan los puntos para '{recompensa['titulo']}'. Te faltan {faltan} pts.",
                "warning"
            )
            return renderizar_perfil_alumno(id_alumno)

        # Restar puntos al alumno asegurando que alcance en la misma sentencia
        cursor.execute(
            """
            UPDATE alumnos
            SET puntos_acumulados = puntos_acumulados - %s
            WHERE id_alumno = %s AND puntos_acumulados >= %s
            """,
            (costo, id_alumno, costo)
        )

        if cursor.rowcount == 0:
            conexion.rollback()
            flash("No se pudieron descontar los puntos. Inténtalo de nuevo.", "warning")
            return renderizar_perfil_alumno(id_alumno)

        # Descontar stock de la recompensa
        cursor.execute(
            """
            UPDATE recompensas
            SET stock = stock - 1
            WHERE id_recompensa = %s AND stock > 0
            """,
            (id_recompensa,)
        )

        # Registrar el canje en el historial
        cursor.execute(
            """
            INSERT INTO canjes (id_alumno, id_recompensa, puntos_gastados)
            VALUES (%s, %s, %s)
            """,
            (id_alumno, id_recompensa, costo)
        )

        conexion.commit()
        flash(f"¡Canje exitoso! Reclamaste '{recompensa['titulo']}' por {costo} pts.", "success")
        return renderizar_perfil_alumno(id_alumno)

    except Exception as e:
        try:
            if conexion is not None:
                conexion.rollback()
        except Exception:
            pass
        flash(f"Error al realizar el canje: {e}", "danger")
        return renderizar_perfil_alumno(id_alumno)
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# RUTA DIRECTA AL DASHBOARD MAESTRO
# -------------------------------------------------------------
@app.route('/maestro')
def dashboard_maestro():
    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        profesor_id = session.get('profesor_id') or session.get('id_profesor')
        if profesor_id:
            cursor.execute(
                "SELECT id_alumno AS id, nombre, grupo, botellas_totales, puntos_acumulados FROM alumnos WHERE profesor_id = %s ORDER BY nombre ASC",
                (profesor_id,)
            )
        else:
            cursor.execute(
                "SELECT id_alumno AS id, nombre, grupo, botellas_totales, puntos_acumulados FROM alumnos ORDER BY nombre ASC"
            )

        lista_alumnos = cursor.fetchall()
        historial_canjes = obtener_historial_canjes(cursor, profesor_id)

        return render_template(
            'dashboard_maestro.html',
            nombre_profesor=session.get('nombre_profesor', 'Profesor'),
            escuela=session.get('escuela_profesor', 'Escuela Greeen Back'),
            alumnos=lista_alumnos,
            historial_canjes=historial_canjes
        )
    except Exception as e:
        return f"<h3>Error al cargar panel de maestro: {e}</h3>"
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# ACTUALIZAR BOTELLAS Y PUNTOS DE UN ALUMNO + HISTORIAL
# -------------------------------------------------------------
@app.route('/actualizar_puntos', methods=['POST'])
def actualizar_puntos():
    id_alumno = request.form.get('id_alumno')
    nombre_alumno = (request.form.get('nombre_alumno') or '').strip()

    try:
        botellas_nuevas = int(request.form.get('botellas', 0))
    except ValueError:
        botellas_nuevas = 0

    puntos_nuevos = botellas_nuevas * 5  # Cada botella otorga 5 puntos

    if botellas_nuevas <= 0 or (not nombre_alumno and not id_alumno):
        return "<h3>Cantidad o alumno no válido. <a href='/maestro'>Volver</a></h3>", 400

    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor(dictionary=True)

        if id_alumno:
            cursor.execute(
                "SELECT id_alumno, profesor_id FROM alumnos WHERE id_alumno = %s",
                (int(id_alumno),)
            )
        else:
            cursor.execute(
                "SELECT id_alumno, profesor_id FROM alumnos WHERE nombre = %s",
                (nombre_alumno,)
            )

        alumno_row = cursor.fetchone()
        if not alumno_row:
            return "<h3>Alumno no encontrado. <a href='/maestro'>Volver</a></h3>", 404

        alumno_id_real = int(alumno_row['id_alumno'])
        profesor_id_real = (
            session.get('id_profesor')
            or session.get('profesor_id')
            or alumno_row.get('profesor_id')
        )

        # 1. Sumar botellas y puntos acumulados
        cursor.execute(
            """
            UPDATE alumnos
            SET botellas_totales = botellas_totales + %s,
                puntos_acumulados = puntos_acumulados + %s
            WHERE id_alumno = %s
            """,
            (botellas_nuevas, puntos_nuevos, alumno_id_real)
        )

        # 2. Registrar en entregas_pet con fecha y hora exacta
        if profesor_id_real:
            cursor.execute(
                """
                INSERT INTO entregas_pet (id_alumno, id_profesor, cantidad_botellas, puntos_otorgados, fecha_entrega)
                VALUES (%s, %s, %s, %s, NOW())
                """,
                (alumno_id_real, int(profesor_id_real), botellas_nuevas, puntos_nuevos)
            )
        else:
            cursor.execute(
                """
                INSERT INTO entregas_pet (id_alumno, cantidad_botellas, puntos_otorgados, fecha_entrega)
                VALUES (%s, %s, %s, NOW())
                """,
                (alumno_id_real, botellas_nuevas, puntos_nuevos)
            )

        conexion.commit()
        return redirect(url_for('dashboard_maestro'))

    except Exception as e:
        try:
            if conexion is not None:
                conexion.rollback()
        except Exception:
            pass
        return f"<h3>Error al actualizar los puntos en la base de datos: {e}</h3><p><a href='/maestro'>Volver</a></p>", 500
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# REGISTRO DE ALUMNOS (Y SOPORTE SI SE ENVÍA TIPO='PROFESOR')
# -------------------------------------------------------------
@app.route('/registro', methods=['POST'])
def registro():
    tipo = (request.form.get('tipo') or 'alumno').strip().lower()
    if tipo == 'profesor':
        return registro_profesor()

    nombre = (request.form.get('nombre') or '').strip()
    correo = (request.form.get('correo') or request.form.get('email') or '').strip()
    edad_raw = (request.form.get('edad') or '').strip()
    grupo = (request.form.get('grupo') or '').strip()
    password = (request.form.get('password') or '').strip()
    profesor_id_raw = (request.form.get('profesor_id') or '').strip()

    if not nombre or not correo or not password:
        return "<h3>Faltan datos obligatorios para el registro. <a href='/'>Intentar de nuevo</a></h3>", 400

    edad = int(edad_raw) if edad_raw.isdigit() else None
    profesor_id = int(profesor_id_raw) if profesor_id_raw.isdigit() else None

    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor()

        query = """
            INSERT INTO alumnos (nombre, email, password, edad, grupo, botellas_totales, puntos_acumulados, profesor_id)
            VALUES (%s, %s, %s, %s, %s, 0, 0, %s)
        """
        valores = (nombre, correo, password, edad, grupo, profesor_id)

        cursor.execute(query, valores)
        conexion.commit()

        return """
            <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
                <h2 style="color: #125424;">¡Cuenta de Alumno creada con éxito! 🌱</h2>
                <p>Ya apareces registrado en el sistema con 0 botellas y 0 puntos.</p>
                <a href="/" style="background: #3cd070; color: white; padding: 10px 20px; text-decoration: none; border-radius: 8px;">Volver al Inicio</a>
            </div>
        """

    except Exception as e:
        return f"<h3>Error al registrar alumno (es posible que el correo ya exista o falte seleccionar maestro): {e}</h3><p><a href='/'>Intentar de nuevo</a></p>"
    finally:
        cerrar_conexion(conexion, cursor)


# -------------------------------------------------------------
# REGISTRO DE PROFESORES
# -------------------------------------------------------------
@app.route('/registro_profesor', methods=['POST'])
def registro_profesor():
    nombre = (request.form.get('nombre') or '').strip()
    escuela = (request.form.get('escuela') or '').strip()
    correo = (request.form.get('correo') or request.form.get('email') or '').strip()
    turno = (request.form.get('turno') or '').strip()
    password = (request.form.get('password') or '').strip()
    codigo_docente = (request.form.get('codigo_docente') or '').strip()

    if codigo_docente != CLAVE_DOCENTE_SECRETA:
        return """
            <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
                <h2 style="color: #c0392b;">⛔ Clave de Verificación Docente Incorrecta</h2>
                <p>No tienes permiso para registrar una cuenta de maestro.</p>
                <a href="/" style="background: #e74c3c; color: white; padding: 10px 20px; text-decoration: none; border-radius: 8px;">Volver</a>
            </div>
        """

    if not nombre or not correo or not password:
        return "<h3>Faltan datos obligatorios para registrar al docente. <a href='/'>Intentar de nuevo</a></h3>", 400

    conexion = None
    cursor = None
    try:
        conexion = obtener_conexion()
        cursor = conexion.cursor()

        query = """
            INSERT INTO profesores (nombre, escuela, email, turno, password)
            VALUES (%s, %s, %s, %s, %s)
        """
        valores = (nombre, escuela, correo, turno, password)

        cursor.execute(query, valores)
        conexion.commit()

        return """
            <div style="font-family: sans-serif; text-align: center; margin-top: 50px;">
                <h2 style="color: #1a52b9;">¡Cuenta Docente creada con éxito! 👨‍🏫</h2>
                <p>Ya puedes iniciar sesión como Maestro con tu correo y contraseña.</p>
                <a href="/" style="background: #2977ac; color: white; padding: 10px 20px; text-decoration: none; border-radius: 8px;">Ir al Inicio</a>
            </div>
        """

    except Exception as e:
        return f"<h3>Error al registrar maestro: {e}</h3><p><a href='/'>Intentar de nuevo</a></p>"
    finally:
        cerrar_conexion(conexion, cursor)


if __name__ == '__main__':
    app.run(debug=True)