# app.py (la parte de arriba)
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import mysql.connector, qrcode
import secrets
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta,datetime
from werkzeug.utils import secure_filename
from flask_mail import Mail, Message
from opencage.geocoder import OpenCageGeocode
from dotenv import load_dotenv # <-- IMPORTA ESTO
import os

load_dotenv() # <-- AÑADE ESTA LÍNEA AL PRINCIPIO

# Inicialización de la aplicación Flask
app = Flask(__name__)

# --- CONFIGURACIONES SEGURAS --- 
app.secret_key = os.getenv('FLASK_SECRET_KEY')

#Tiempo de Actividad de la sesion en segundos
app.permanent_session_lifetime = timedelta(minutes=5)

db_config = {
    'user': 'root',
    'password': os.getenv('DB_PASSWORD'), # <-- CAMBIO
    'host': '127.0.0.1',
    'database': 'helpmypet'
}

OPENCAGE_API_KEY = os.getenv('OPENCAGE_API_KEY') # <-- CAMBIO
geocoder = OpenCageGeocode(OPENCAGE_API_KEY)

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = os.getenv('MAIL_USERNAME') # <-- CAMBIO
app.config['MAIL_PASSWORD'] = os.getenv('MAIL_PASSWORD') # <-- CAMBIO
app.config['MAIL_DEFAULT_SENDER'] = ('HelpMyPets Alertas', os.getenv('MAIL_USERNAME'))

mail = Mail(app)
# --- FIN DE CONFIGURACIONES ---


@app.before_request
def before_request():
    """
    Función que se ejecuta antes de cada petición para manejar el tiempo de inactividad de la sesión.
    """
    session.permanent = True # Hace que la sesión use el tiempo de vida que configuramos
    # La línea anterior reinicia el temporizador de 30 segundos en cada petición del usuario.



def get_db_connection():
    """Establece y devuelve una conexión a la base de datos."""
    try:
        conn = mysql.connector.connect(**db_config)
        return conn
    except mysql.connector.Error as err:
        print(f"Error de conexión a la base de datos: {err}")
        return None

@app.route('/')
def home():
    """Ruta de inicio que muestra mascotas perdidas y productos de la tienda."""
    conn = None

    nombre_usuario = session.get('nombre_usuario')
    try:
        conn = get_db_connection()
        if conn is None:
            return render_template('main.html', mascotas_perdidas=[], productos=[])

        cursor = conn.cursor(dictionary=True)
        
        # Consulta para mascotas perdidas (como ya la tenías)
        query_mascotas = "SELECT m.id, m.nombre, m.foto, u.nombre AS nombre_dueño FROM mascotas m JOIN usuarios u ON m.dueño_id = u.id WHERE m.estado != 'activo'"
        cursor.execute(query_mascotas)
        mascotas_perdidas = cursor.fetchall()

        # NUEVO: Consulta para obtener los productos de la tienda
        cursor.execute("SELECT * FROM productos ORDER BY precio ASC")
        lista_productos = cursor.fetchall()
        
        # Enviamos AMBAS listas a la plantilla
        return render_template('main.html', mascotas_perdidas=mascotas_perdidas, productos=lista_productos,nombre_usuario=nombre_usuario   # <-- Aquí
        )


    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return render_template('main.html', mascotas_perdidas=[], productos=[], nombre_usuario=nombre_usuario)
    
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/producto/<int:producto_id>')
def detalle_producto(producto_id):
    """Muestra la página de detalle para un producto específico."""
    conn = None
    try:
        conn = get_db_connection()
        if conn is None:
            return "Error de conexión a la base de datos", 500
        
        cursor = conn.cursor(dictionary=True)
        
        # Se busca el producto específico por su ID
        cursor.execute("SELECT * FROM productos WHERE id = %s", (producto_id,))
        producto = cursor.fetchone() # Usamos fetchone() porque solo esperamos un resultado
        
        if not producto:
            # Si no se encuentra un producto con ese ID, muestra un error 404
            flash('Producto no encontrado.', 'error')
            return redirect(url_for('home'))

        # Enviamos el diccionario del producto a una nueva plantilla
        return render_template('detalle_producto.html', producto=producto)

    except mysql.connector.Error as err:    
        flash(f"Error: {err.msg}", 'error')
        return redirect(url_for('home'))
    
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    """Añade un producto al carrito de compras guardado en la sesión."""
    conn = None # Inicializamos la conexión fuera del try
    try:
        # 1. Obtener datos del formulario de forma segura
        producto_id = request.form.get('producto_id')
        # La cantidad por defecto será 1 si no se especifica
        cantidad = int(request.form.get('cantidad', 1))

        # Validar que los datos recibidos son correctos
        if producto_id and cantidad > 0:
            # 2. Conectar y buscar el producto en la BBDD para seguridad
            #    (para usar el precio del servidor, no el que podría manipularse en el frontend)
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT id, nombre, precio, imagen FROM productos WHERE id = %s", (producto_id,))
            producto = cursor.fetchone()

            if producto:
                # 3. Lógica del carrito en la sesión
                # Inicializa el carrito en la sesión si es la primera vez
                if 'cart' not in session:
                    session['cart'] = {}
                
                cart = session['cart']
                producto_id_str = str(producto_id)

                # Si el producto ya está en el carrito, solo aumenta la cantidad
                if producto_id_str in cart:
                    cart[producto_id_str]['cantidad'] += cantidad
                else: 
                    # Si es un producto nuevo, lo añade al carrito
                    cart[producto_id_str] = {
                        'id': producto['id'],
                        'nombre': producto['nombre'],
                        'precio': float(producto['precio']), # Convertir de Decimal a float para la sesión
                        'cantidad': cantidad,
                        'imagen': producto['imagen']
                    }
                
                # Guarda los cambios en la sesión
                session.modified = True 
                flash(f'¡"{producto["nombre"]}" se ha añadido al carrito!', 'success')
            else:
                flash('El producto no existe.', 'error')
        else:
            flash('Datos de producto inválidos.', 'error')

    except Exception as e:
        # Captura cualquier otro error que pueda ocurrir
        flash(f'Ocurrió un error al añadir el producto: {e}', 'error')
    
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
    
    # 4. Redirige al usuario a la página donde estaba
    return redirect(url_for('view_cart'))   

@app.route('/cart')
def view_cart():
    """Muestra el contenido del carrito de compras."""
    total_carrito = 0
    

    # Calcula el total del carrito si existe
    if 'cart' in session:
        for item in session['cart'].values():
            total_carrito += item['precio'] * item['cantidad']
            
    return render_template('cart.html', total_carrito=total_carrito)

@app.route('/remove_from_cart/<int:producto_id>', methods=['POST'])
def remove_from_cart(producto_id):
    """Elimina un producto del carrito."""
    if 'cart' in session:
        producto_id_str = str(producto_id)
        if producto_id_str in session['cart']:
            session['cart'].pop(producto_id_str)
            flash('Producto eliminado del carrito.', 'success')
        # Marca la sesión como modificada para asegurar que los cambios se guarden
        session.modified = True
        
    return redirect(url_for('view_cart'))

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    """Maneja el checkout, usando y mostrando datos de la sesión si el usuario está logueado."""
    if 'cart' not in session or not session['cart']:
        flash('Tu carrito está vacío.', 'error')
        return redirect(url_for('view_cart'))

    # Si se envía el formulario (POST)
    if request.method == 'POST':
        # ... (La lógica POST que ya tienes funciona bien con este cambio, no necesitas modificarla)
        usuario_id = session.get('id')
        nombre_cliente = None
        email_cliente = None

        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'error')
            return redirect(url_for('view_cart'))

        try:
            if usuario_id:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT nombre, correo FROM usuarios WHERE id = %s", (usuario_id,))
                usuario = cursor.fetchone()
                if usuario:
                    nombre_cliente = usuario['nombre']
                    email_cliente = usuario['correo']
            else:
                nombre_cliente = request.form['name']
                email_cliente = request.form['email']
            
            if not nombre_cliente or not email_cliente:
                flash('No se pudieron obtener los datos del cliente.', 'error')
                return redirect(url_for('checkout'))

            total_carrito = sum(item['precio'] * item['cantidad'] for item in session['cart'].values())
            
            cursor = conn.cursor()
            query_pedido = "INSERT INTO pedidos (usuario_id, nombre_cliente, email_cliente, total) VALUES (%s, %s, %s, %s)"
            cursor.execute(query_pedido, (usuario_id, nombre_cliente, email_cliente, total_carrito))
            pedido_id = cursor.lastrowid

            for item in session['cart'].values():
                query_detalle = "INSERT INTO detalles_pedido (pedido_id, producto_id, cantidad, precio) VALUES (%s, %s, %s, %s)"
                cursor.execute(query_detalle, (pedido_id, item['id'], item['cantidad'], item['precio']))

            conn.commit()
            session.pop('cart', None)
            flash('¡Compra realizada con éxito! Gracias por tu pedido.', 'success')
            return redirect(url_for('historial_compras'))

        except mysql.connector.Error as err:
            flash(f"Error al procesar el pedido: {err.msg}", 'error')
            conn.rollback()
        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()

    # --- LÓGICA GET MODIFICADA ---
    # Si es GET, buscamos los datos del usuario si está logueado
    usuario_info = None
    if 'loggedin' in session:
        conn = get_db_connection()
        if conn:
            try:
                cursor = conn.cursor(dictionary=True)
                cursor.execute("SELECT nombre, correo FROM usuarios WHERE id = %s", (session['id'],))
                usuario_info = cursor.fetchone()
            except Exception as e:
                print(f"Error al obtener datos para el checkout: {e}")
            finally:
                if conn.is_connected():
                    cursor.close()
                    conn.close()
    
    # Pasamos el diccionario 'usuario_info' a la plantilla.
    # Será None si no está logueado, o contendrá los datos si lo está.
    return render_template('checkout.html', usuario_info=usuario_info)

##RUTAS DE LOGUEO - REGISTRO - LOGOUT - RESTABLECER CONTRASEÑA
@app.route('/login', methods=['GET', 'POST'])
def login():
    """Maneja el inicio de sesión de los usuarios."""
    if request.method == 'POST':
        nombre_usuario = request.form['nombre_usuario']
        contrasena = request.form['contrasena']

        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'error')
            return render_template('auth/login.html')

        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM usuarios WHERE nombre_usuario = %s", (nombre_usuario,))
        usuario = cursor.fetchone()
        cursor.close()
        conn.close()

        # Comprueba si el usuario existe y si la contraseña es correcta
        if usuario and check_password_hash(usuario['contrasena'], contrasena):
            # Configura la sesión del usuario
            session['loggedin'] = True
            session['id'] = usuario['id']
            session['nombre_usuario'] = usuario['nombre_usuario']
            session['nivel_usuario'] = usuario['nivel_usuario']

            # Redirige según el nivel de usuario
            if usuario['nivel_usuario'] == 'administrador':
                return redirect(url_for('dashboard_admin'))
            else: # 'usuario'
                return redirect(url_for('dashboard_usuario'))
        else:
            flash('Usuario o contraseña incorrectos.', 'error')
            return render_template('auth/login.html')

    return render_template('auth/login.html')

@app.route('/registro', methods=['GET', 'POST'])
def registro():
    """Maneja el registro de nuevos usuarios."""
    if request.method == 'POST':
        nombre_usuario = request.form.get('nombre_usuario')
        contrasena_plana = request.form.get('contrasena')
        
        # CORRECCIÓN: Usar paréntesis () para llamar a .get()
        correo = request.form.get('correo')
        nombre = request.form.get('nombre')
        telefono = request.form.get('telefono')
        
        # Validación de campos
        if not nombre_usuario or not contrasena_plana or not correo or not nombre or not telefono:
            flash('Por favor, completa todos los campos.', 'error')
            return render_template('auth/registro.html')

        # Encripta la contraseña antes de guardarla
        contrasena_hash = generate_password_hash(contrasena_plana)
        
        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'error')
            return render_template('auth/registro.html')
            
        cursor = conn.cursor()
        try:
            # CORRECCIÓN: Ajuste de la consulta SQL para incluir todos los campos
            query = "INSERT INTO usuarios (nombre_usuario, contrasena, correo, nombre, telefono, nivel_usuario) VALUES (%s, %s, %s, %s, %s, %s)"
            cursor.execute(query, (nombre_usuario, contrasena_hash, correo, nombre, telefono, 'usuario'))
            conn.commit()
            flash('Registro exitoso. Ahora puedes iniciar sesión.', 'success')

            return redirect(url_for('login'))
        except mysql.connector.Error as err:
            flash(f"Error de base de datos: {err.msg}", 'error')
            conn.rollback()
        finally:
            cursor.close()
            conn.close()

    return render_template('auth/registro.html')

@app.route('/logout')
def logout():
    """Cierra la sesión del usuario."""
    session.clear()
    flash('Has cerrado sesión correctamente.', 'success')
    return redirect(url_for('home'))

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    """Maneja la solicitud de recuperación de contraseña."""
    if request.method == 'POST':
        email = request.form.get('email')
        
        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'danger')
            return render_template('auth/forgot_password.html')

        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM usuarios WHERE correo = %s", (email,))
            usuario = cursor.fetchone()

            if usuario:
                # 1. Generar token seguro y fecha de expiración (1 hora)
                token = secrets.token_urlsafe(32)
                expiration = datetime.now() + timedelta(hours=1)
                
                # 2. Guardar el token en la base de datos
                cursor.execute(
                    "UPDATE usuarios SET reset_token = %s, reset_token_expiration = %s WHERE id = %s",
                    (token, expiration, usuario['id'])
                )
                conn.commit()

                # 3. Enviar el correo electrónico
                reset_url = url_for('reset_with_token', token=token, _external=True)
                msg = Message(
                    subject="Restablece tu contraseña de HelpMyPets",
                    recipients=[usuario['correo']],
                    html=render_template('email/reset_password_email.html', usuario=usuario, reset_url=reset_url)
                )
                mail.send(msg)

            # Por seguridad, siempre mostramos el mismo mensaje, exista o no el correo
            flash('Si tu correo electrónico está en nuestros registros, recibirás un enlace para restablecer tu contraseña.', 'info')
            return redirect(url_for('login'))

        except Exception as e:
            print(f"Error en forgot_password: {e}")
            flash('Ocurrió un error al procesar tu solicitud.', 'danger')
        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()

    return render_template('auth/forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_with_token(token):
    """Verifica el token y permite al usuario establecer una nueva contraseña."""
    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión a la base de datos.', 'danger')
        return redirect(url_for('login'))

    try:
        cursor = conn.cursor(dictionary=True)
        # Buscar usuario con el token y que no haya expirado
        cursor.execute(
            "SELECT * FROM usuarios WHERE reset_token = %s AND reset_token_expiration > NOW()",
            (token,)
        )
        usuario = cursor.fetchone()

        if not usuario:
            flash('El enlace de recuperación es inválido o ha expirado. Por favor, solicita uno nuevo.', 'warning')
            return redirect(url_for('forgot_password'))

        if request.method == 'POST':
            password = request.form.get('password')
            confirm_password = request.form.get('confirm_password')

            if password != confirm_password:
                flash('Las contraseñas no coinciden.', 'danger')
                return render_template('auth/reset_password.html')

            if len(password) < 8:
                flash('La contraseña debe tener al menos 8 caracteres.', 'danger')
                return render_template('auth/reset_password.html')

            # Actualizar contraseña y anular el token
            hashed_password = generate_password_hash(password)
            cursor.execute(
                "UPDATE usuarios SET contrasena = %s, reset_token = NULL, reset_token_expiration = NULL WHERE id = %s",
                (hashed_password, usuario['id'])
            )
            conn.commit()

            flash('Tu contraseña ha sido actualizada con éxito. Ahora puedes iniciar sesión.', 'success')
            return redirect(url_for('login'))

    except Exception as e:
        print(f"Error en reset_with_token: {e}")
        flash('Ocurrió un error inesperado.', 'danger')
        return redirect(url_for('login'))
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

    # Si es GET, solo muestra el formulario
    return render_template('auth/reset_password.html')

#FUNCIONES USUARIO 
@app.route('/dashboard/usuario/nueva_mascota', methods=['GET', 'POST'])
def nueva_mascota():
    """Maneja la creación de nuevas Mascotas y genera su QR."""
    if 'loggedin' in session and session.get('nivel_usuario') == 'usuario':
        
        if request.method == 'GET':
            return render_template('nueva_mascota.html', nombre_usuario=session['nombre_usuario'])

        if request.method == 'POST':
            # 1. Obtener datos y procesar la foto (sin cambios)
            nombre = request.form['nombre']
            dueno_id = session['id']
            estado = "activo"
            
            foto_file = request.files.get('foto')
            foto_nombre_para_db = None
            if foto_file and foto_file.filename != '':
                foto_nombre_para_db = secure_filename(foto_file.filename)
                upload_folder = os.path.join(app.static_folder, 'uploads', 'mascotas')
                os.makedirs(upload_folder, exist_ok=True)
                ruta_guardado = os.path.join(upload_folder, foto_nombre_para_db)
                foto_file.save(ruta_guardado)

            conn = get_db_connection()
            if conn is None:
                flash('Error de conexión a la base de datos.', 'error')
                return redirect(url_for('dashboard_usuario'))

            try:
                cursor = conn.cursor()
                
                # --- PASO 1: INSERTAR MASCOTA ---
                query_insert = "INSERT INTO mascotas (nombre, dueño_id, foto, estado) VALUES (%s, %s, %s, %s)"
                cursor.execute(query_insert, (nombre, dueno_id, foto_nombre_para_db, estado))
                conn.commit()

                # --- PASO 2: GENERAR QR ---
                id_nueva_mascota = cursor.lastrowid
                url_perfil = url_for('perfil_mascota', mascota_id=id_nueva_mascota, _external=True)
                
                nombre_archivo_qr = f"qr_{id_nueva_mascota}.png"
                carpeta_qr = os.path.join(app.static_folder, 'uploads', 'qrcodes')
                os.makedirs(carpeta_qr, exist_ok=True) # Intenta crear la carpeta
                ruta_qr_completa = os.path.join(carpeta_qr, nombre_archivo_qr)
                
                qr_img = qrcode.make(url_perfil)
                qr_img.save(ruta_qr_completa) # Intenta guardar el archivo
                
                # --- PASO 3: ACTUALIZAR MASCOTA CON EL QR ---
                query_update = "UPDATE mascotas SET qr_code = %s WHERE id = %s"
                cursor.execute(query_update, (nombre_archivo_qr, id_nueva_mascota))
                conn.commit()

                flash('Mascota registrada y QR generado exitosamente.', 'success')

            except mysql.connector.Error as db_err:
                
                flash(f"Error de base de datos: {db_err.msg}", 'error')
                conn.rollback() # Deshace cualquier cambio
            
            except Exception as e:
                
                print(f"ERROR INESPERADO: {e}") 
                flash(f"Ocurrió un error inesperado al generar el QR: {e}", 'error')
                conn.rollback()

            finally:
                if conn.is_connected():
                    cursor.close()
                    conn.close()

            return redirect(url_for('dashboard_usuario'))
    
    flash('Acceso denegado. Por favor, inicia sesión.', 'error')
    return redirect(url_for('login'))

@app.route('/mascota/<int:mascota_id>')
def perfil_mascota(mascota_id):
    """
    Muestra la página pública y envía la notificación por correo.
    """
    conn = get_db_connection()
    if conn is None: return "Error de conexión", 500
    
    try:
        cursor = conn.cursor(dictionary=True)
        
        # --- CONSULTA SQL COMPLETA Y CORREGIDA ---
        # Ahora sí seleccionamos todos los campos que la plantilla necesita
        query = """
            SELECT 
                m.id,
                m.nombre AS nombre_mascota, 
                m.foto, 
                m.estado,
                u.nombre AS nombre_dueño, 
                u.telefono, 
                u.correo AS email_dueño
            FROM mascotas m
            JOIN usuarios u ON m.dueño_id = u.id
            WHERE m.id = %s
        """
        cursor.execute(query, (mascota_id,))
        mascota = cursor.fetchone()
        
        if mascota:            
            # Pasamos el objeto 'mascota' completo a la plantilla
            return render_template('mascota/perfil_mascota.html', mascota=mascota)
        else:
            return "Mascota no encontrada", 404
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/notificar-escaneo', methods=['POST'])
def notificar_escaneo():
    """
    Recibe los datos del escaneo (con o sin coordenadas), busca la dirección
    si es posible, y envía un correo de notificación al dueño de la mascota.
    """
    data = request.json
    mascota_id = data.get('mascota_id')
    lat = data.get('lat')
    lon = data.get('lon')
    
    # Valores por defecto en caso de no recibir ubicación
    ubicacion_texto = "Ubicación no compartida por quien escaneó."
    mapa_url = None
    
    # --- LÓGICA MEJORADA ---
    # Solo intentamos obtener la dirección si recibimos latitud y longitud válidas.
    # Esto evita errores si la geolocalización falla en el navegador del usuario.
    if lat is not None and lon is not None:
        try:
            results = geocoder.reverse_geocode(lat, lon)
            if results and len(results):
                ubicacion_texto = results[0]['formatted']
                mapa_url = f"https://www.google.com/maps?q={lat},{lon}"
        except Exception as e:
            # Si el servicio de geocodificación falla, lo registramos y continuamos
            print(f"Error de geocodificación: {e}")
            ubicacion_texto = "No se pudo determinar la dirección exacta."

    # Conexión a la base de datos para obtener los datos del dueño
    conn = get_db_connection()
    if conn is None:
        return jsonify({'status': 'Error de conexión a la base de datos'}), 500

    try:
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT m.nombre AS nombre_mascota, u.nombre AS nombre_dueño, u.correo AS email_dueño
            FROM mascotas m JOIN usuarios u ON m.dueño_id = u.id WHERE m.id = %s
        """
        cursor.execute(query, (mascota_id,))
        datos_notificacion = cursor.fetchone()

    except mysql.connector.Error as err:
        print(f"Error de base de datos: {err}")
        return jsonify({'status': 'Error al consultar la base de datos'}), 500
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # Si se encontraron los datos de la mascota, se envía el correo
    if datos_notificacion:
        try:
            msg = Message(
                subject=f"Alerta de escaneo para {datos_notificacion['nombre_mascota']}",
                recipients=[datos_notificacion['email_dueño']],
                # La plantilla recibirá los valores, sean los de la ubicación o los de por defecto
                html=render_template('email_alerta.html', 
                                    mascota=datos_notificacion, 
                                    ubicacion=ubicacion_texto,
                                    mapa_url=mapa_url)
            )
            mail.send(msg)
            return jsonify({'status': 'Correo enviado'})
        except Exception as e:
            print(f"ERROR AL ENVIAR CORREO: {e}")
            return jsonify({'status': 'Error al enviar el correo'}), 500
            
    return jsonify({'status': 'Mascota no encontrada'}), 404

@app.route('/mascota/editar/<int:mascota_id>', methods=['GET', 'POST'])
def editar_mascota(mascota_id):
    """Maneja la edición de una mascota existente."""
    if 'loggedin' not in session or session.get('nivel_usuario') != 'usuario':
        flash('Acceso denegado.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión a la base de datos.', 'error')
        return redirect(url_for('dashboard_usuario'))

    # --- Si se envía el formulario (POST), actualizamos los datos en la BBDD ---
    if request.method == 'POST':
        nombre_nuevo = request.form['nombre']
        estado_nuevo = request.form['estado']
        # Puedes añadir más campos aquí si los incluyes en el formulario

        try:
            cursor = conn.cursor()
            # Seguridad: Se incluye dueño_id para que un usuario no pueda editar mascotas de otro
            query = "UPDATE mascotas SET nombre = %s, estado = %s WHERE id = %s AND dueño_id = %s"
            cursor.execute(query, (nombre_nuevo, estado_nuevo, mascota_id, session['id']))
            conn.commit()
            flash('Mascota actualizada correctamente.', 'success')
        except mysql.connector.Error as err:
            flash(f"Error al actualizar la mascota: {err.msg}", 'error')
            conn.rollback()
        finally:
            if conn.is_connected():
                cursor.close()
                conn.close()
        return redirect(url_for('dashboard_usuario'))

    # --- Si se carga la página (GET), mostramos el formulario con los datos actuales ---
    try:
        cursor = conn.cursor(dictionary=True)
        # Buscamos la mascota para asegurarnos de que pertenece al usuario
        cursor.execute("SELECT * FROM mascotas WHERE id = %s AND dueño_id = %s", (mascota_id, session['id']))
        mascota = cursor.fetchone()
        
        if not mascota:
            flash('Mascota no encontrada o no tienes permiso para editarla.', 'error')
            return redirect(url_for('dashboard_usuario'))

        # Creamos un nuevo archivo HTML para este formulario
        return render_template('editar_mascota.html', mascota=mascota)
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/mascota/eliminar/<int:mascota_id>', methods=['POST'])
def eliminar_mascota(mascota_id):
    """Maneja la eliminación de una mascota."""
    
    # 1. Seguridad: Verificar que el usuario haya iniciado sesión.
    if 'loggedin' not in session or session.get('nivel_usuario') != 'usuario':
        flash('Acceso denegado.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión a la base de datos.', 'error')
        return redirect(url_for('dashboard_usuario'))

    try:
        cursor = conn.cursor()
        
        # 2. Seguridad Clave: Asegurarse de que el usuario solo pueda borrar SUS PROPIAS mascotas.
        #    La consulta DELETE comprueba el ID de la mascota Y el ID del dueño (desde la sesión).
        cursor.execute("DELETE FROM mascotas WHERE id = %s AND dueño_id = %s", (mascota_id, session['id']))
        conn.commit()
        
        # 3. Comprobar si realmente se borró una fila.
        if cursor.rowcount > 0:
            flash('Mascota eliminada correctamente.', 'success')
        else:
            flash('No se pudo eliminar la mascota o no tienes permiso para hacerlo.', 'error')
            
    except mysql.connector.Error as err:
        flash(f"Error al eliminar la mascota: {err.msg}", 'error')
        conn.rollback()
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()
            
    # 4. Redirigir de vuelta al dashboard.
    return redirect(url_for('dashboard_usuario'))

@app.route('/mascota/cambiar_estado/<int:mascota_id>', methods=['POST'])
def cambiar_estado_mascota(mascota_id):
    """Alterna el estado de una mascota entre 'activo' y 'desaparecido'."""
    if 'loggedin' not in session:
        flash('Acceso denegado.', 'error')
        return redirect(url_for('login'))

    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión.', 'error')
        return redirect(url_for('dashboard_usuario'))

    try:
        cursor = conn.cursor(dictionary=True)
        
        # 1. Obtenemos el estado actual de la mascota para saber a qué cambiarlo
        #    Nos aseguramos de que la mascota pertenezca al usuario.
        cursor.execute("SELECT estado FROM mascotas WHERE id = %s AND dueño_id = %s", (mascota_id, session['id']))
        mascota = cursor.fetchone()

        if mascota:
            # 2. Determinamos el nuevo estado
            estado_actual = mascota['estado']
            nuevo_estado = 'desaparecido' if estado_actual == 'activo' else 'activo'
            
            # 3. Actualizamos la base de datos con el nuevo estado
            cursor.execute("UPDATE mascotas SET estado = %s WHERE id = %s", (nuevo_estado, mascota_id))
            conn.commit()
            flash(f'El estado de la mascota ha cambiado a "{nuevo_estado}".', 'success')
        else:
            flash('Mascota no encontrada o no tienes permiso.', 'error')

    except mysql.connector.Error as err:
        flash(f"Error al cambiar el estado: {err.msg}", 'error')
        conn.rollback()
    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()
            
    return redirect(url_for('dashboard_usuario'))

@app.route('/dashboard/usuario')
def dashboard_usuario():
    """Dashboard para usuarios: consulta y muestra sus mascotas."""
    
    if 'loggedin' in session and session.get('nivel_usuario') == 'usuario':
        conn = None

        try:
            conn = get_db_connection()
            # ... (manejo de error de conexión) ...

            cursor = conn.cursor(dictionary=True)
            usuario_id = session['id']
            
            # --- CONSULTA SQL CORREGIDA ---
            # Se ha añadido "m.qr_code" a la lista de columnas a seleccionar.
            query = """
                SELECT 
                    m.id, 
                    m.nombre, 
                    m.foto, 
                    m.estado, 
                    m.qr_code,
                    u.nombre AS nombre_dueño
                FROM mascotas m
                JOIN usuarios u ON m.dueño_id = u.id
                WHERE m.dueño_id = %s
            """
            cursor.execute(query, (usuario_id,))
            
            mascotas_del_usuario = cursor.fetchall()
            
            return render_template(
                'usuario/dashboard_usuario.html', 
                nombre_usuario=session['nombre_usuario'], 
                mascotas=mascotas_del_usuario
            )

        except mysql.connector.Error as err:
            flash(f"Error al cargar tus mascotas: {err}", 'error')
            return render_template('usuario/dashboard_usuario.html', nombre_usuario=session['nombre_usuario'], mascotas=[])
        
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()
    
    flash('Acceso denegado. Por favor, inicia sesión.', 'error')
    return redirect(url_for('login'))

# RUTA PARA VER LA PÁGINA DE PQR DEL USUARIO
@app.route('/mis_pqr')
def mis_pqr():
    """Muestra la página con la lista de PQR del usuario."""
    if 'loggedin' not in session:
        flash('Debes iniciar sesión para ver tus reportes.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión a la base de datos.', 'error')
        # Asumiendo que tienes un dashboard de usuario
        return redirect(url_for('dashboard_usuario')) 

    try:
        cursor = conn.cursor(dictionary=True)
        # Seleccionamos todos los PQR del usuario que ha iniciado sesión
        query = "SELECT id, asunto, descripcion, estado, fecha_creacion, respuesta_admin, fecha_respuesta FROM pqr WHERE usuario_id = %s ORDER BY fecha_creacion DESC"
        cursor.execute(query, (session['id'],))
        pqr_list = cursor.fetchall()
        
        # Le pasamos la lista de PQR a tu nueva plantilla
        return render_template('pqr/pqr.html', pqr_list=pqr_list,nombre_usuario=session['nombre_usuario'])
    except mysql.connector.Error as err:
        flash(f"Error al cargar tus reportes: {err.msg}", 'error')
        return redirect(url_for('dashboard_usuario'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()


    if request.method == 'POST':
        asunto = request.form['asunto']
        descripcion = request.form['descripcion']
        estado = 'abierto'  # valor por defecto

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO pqr (asunto, descripcion, estado)
            VALUES (%s, %s, %s)
        """, (asunto, descripcion, estado))
        conn.commit()
        cursor.close()
        conn.close()

        flash('PQR creada correctamente.')
        return redirect(url_for('crear_pqr'))  # o a la vista que lista las PQR

    # Si es GET, simplemente muestra la página con el modal
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM pqr ORDER BY id DESC")
    pqr_list = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template('pqr/pqr.html', pqr_list=pqr_list)

@app.route('/pqr/crear', methods=['POST'])
def crear_pqr():
    """Procesa los datos del modal para crear un nuevo PQR."""
    if 'loggedin' not in session:
        flash('Tu sesión ha expirado. Por favor, inicia sesión de nuevo.', 'error')
        return redirect(url_for('login'))

    if request.method == 'POST':
        asunto = request.form.get('asunto')
        descripcion = request.form.get('descripcion')
        # Obtenemos el ID del usuario directamente de la sesión
        usuario_id = session['id'] 

        if not asunto or not descripcion:
            flash('El asunto y la descripción no pueden estar vacíos.', 'error')
            return redirect(url_for('mis_pqr'))

        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión, no se pudo enviar el reporte.', 'error')
            return redirect(url_for('mis_pqr'))
        
        try:
            cursor = conn.cursor()
            # --- ESTA ES LA LÍNEA CORREGIDA ---
            # Ahora insertamos explícitamente en las 3 columnas para las que tenemos datos.
            # La base de datos se encargará de poner el estado en 'abierto' por defecto.
            query = "INSERT INTO pqr (usuario_id, asunto, descripcion) VALUES (%s, %s, %s)"
            
            # Pasamos los 3 valores que corresponden a las 3 columnas.
            cursor.execute(query, (usuario_id, asunto, descripcion))
            conn.commit()
            flash('Tu reporte ha sido enviado con éxito.', 'success')
        except mysql.connector.Error as err:
            flash(f"Error al guardar el reporte: {err.msg}", 'error')
            conn.rollback()
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()
    return redirect(url_for('mis_pqr'))

#RUTA PARA VER HISTORIAL DE COMPRAS
@app.route('/mis_compras')
def historial_compras():
    """Muestra el historial de compras del usuario."""
    if 'loggedin' not in session:
        flash('Debes iniciar sesión para ver tu historial.', 'error')
        return redirect(url_for('login'))
    compraste = request.args.get("compraste")
    usuario_id = session['id']
    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión a la base de datos.', 'error')
        return redirect(url_for('dashboard_usuario'))

    historial_pedidos = []
    try:
        cursor = conn.cursor(dictionary=True)
        
        # 1. Obtener todos los pedidos del usuario, del más reciente al más antiguo
        query_pedidos = "SELECT * FROM pedidos WHERE usuario_id = %s ORDER BY fecha DESC"
        cursor.execute(query_pedidos, (usuario_id,))
        pedidos = cursor.fetchall()

        # 2. Para cada pedido, obtener sus productos detallados
        for pedido in pedidos:
            query_detalles = """
                SELECT dp.cantidad, dp.precio, pr.nombre, pr.imagen
                FROM detalles_pedido dp
                JOIN productos pr ON dp.producto_id = pr.id
                WHERE dp.pedido_id = %s
            """
            cursor.execute(query_detalles, (pedido['id'],))
            detalles = cursor.fetchall()
            pedido['detalles'] = detalles  # Añadimos los productos al diccionario del pedido
            historial_pedidos.append(pedido)

    except mysql.connector.Error as err:
        flash(f"Error al cargar el historial: {err.msg}", 'error')
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template('usuario/historial_compras.html', pedidos=historial_pedidos,nombre_usuario=session['nombre_usuario'],compraste=compraste)

##FUNCIONES ADMINISTRADOR##
@app.route('/dashboard/admin')
def dashboard_admin():
    """Dashboard para administradores que ahora también lista todos los usuarios."""
    if 'loggedin' in session and session.get('nivel_usuario') == 'administrador':
        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'error')
            return render_template('admin/dashboard_admin.html', nombre_usuario=session['nombre_usuario'], usuarios=[])

        try:
            cursor = conn.cursor(dictionary=True)
            # Consulta para obtener todos los usuarios excepto el propio administrador
            query = "SELECT id, nombre_usuario, nombre, correo, telefono FROM usuarios WHERE nivel_usuario = 'usuario' ORDER BY id ASC"
            cursor.execute(query)
            lista_usuarios = cursor.fetchall()

            return render_template('admin/dashboard_admin.html', 
                                nombre_usuario=session['nombre_usuario'], 
                                usuarios=lista_usuarios) # <-- Le pasamos la lista a la plantilla
        except mysql.connector.Error as err:
            flash(f"Error al cargar los usuarios: {err.msg}", 'error')
            return render_template('admin/dashboard_admin.html', nombre_usuario=session['nombre_usuario'], usuarios=[])
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()
    
    flash('Acceso denegado. Por favor, inicia sesión como administrador.', 'error')
    return redirect(url_for('login'))

@app.route('/admin/mascotas')
def admin_mascotas():
    """Dashboard para que el admin vea todas las mascotas, ordenadas por dueño."""
    # Seguridad: Solo permite el acceso a los administradores
    if 'loggedin' in session and session.get('nivel_usuario') == 'administrador':
        conn = get_db_connection()
        if conn is None:
            flash('Error de conexión a la base de datos.', 'error')
            return redirect(url_for('dashboard_admin'))

        try:
            cursor = conn.cursor(dictionary=True)
            # Hacemos un JOIN para unir la tabla de mascotas con la de usuarios y obtener el nombre del dueño.
            # Ordenamos por el nombre del dueño para que aparezcan agrupadas.
            query = """
                SELECT 
                    m.id, 
                    m.nombre, 
                    m.foto, 
                    m.estado, 
                    u.nombre AS nombre_dueño
                FROM mascotas m
                JOIN usuarios u ON m.dueño_id = u.id
                ORDER BY u.nombre ASC, m.nombre ASC
            """
            cursor.execute(query)
            lista_mascotas = cursor.fetchall()

            # Renderizamos una nueva plantilla dedicada a las mascotasF
            return render_template('admin/mascotas.html', 
                                nombre_usuario=session['nombre_usuario'], 
                                mascotas=lista_mascotas)
        except mysql.connector.Error as err:
            flash(f"Error al cargar las mascotas: {err.msg}", 'error')
            return redirect(url_for('dashboard_admin'))
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()
    
    flash('Acceso denegado. Por favor, inicia sesión como administrador.', 'error')
    return redirect(url_for('login'))

@app.route('/admin/pqr')
def admin_gestionar_pqr():
    """Muestra el panel de PQR al administrador con todos los datos necesarios para el modal."""
    if 'loggedin' not in session or session.get('nivel_usuario') != 'administrador':
        flash('Acceso denegado.', 'error')
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión.', 'error')
        return redirect(url_for('dashboard_admin'))
        
    try:
        cursor = conn.cursor(dictionary=True)
        # Seleccionamos TODOS los campos necesarios para mostrarlos en el modal
        query = """
            SELECT 
                p.id, p.asunto, p.descripcion, p.estado, 
                p.respuesta_admin, p.fecha_creacion,
                u.nombre_usuario, u.correo
            FROM pqr p
            JOIN usuarios u ON p.usuario_id = u.id
            ORDER BY p.estado ASC, p.fecha_creacion DESC
        """
        cursor.execute(query)
        pqr_list = cursor.fetchall()
        
        return render_template('admin/gestionar_pqr.html', pqr_list=pqr_list,nombre_usuario=session['nombre_usuario'])
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/admin/pqr/responder/<int:pqr_id>', methods=['POST'])
def admin_responder_pqr(pqr_id):
    """Procesa el envío del formulario del modal para actualizar un PQR."""
    if 'loggedin' not in session or session.get('nivel_usuario') != 'administrador':
        flash('Acceso denegado.', 'error')
        return redirect(url_for('login'))

    # Esta ruta ahora solo maneja POST
    respuesta = request.form['respuesta_admin']
    nuevo_estado = request.form['estado']
    
    conn = get_db_connection()
    if conn is None:
        flash('Error de conexión.', 'error')
        return redirect(url_for('admin_gestionar_pqr'))
    
    try:
        cursor = conn.cursor()
        query = """
            UPDATE pqr 
            SET respuesta_admin = %s, estado = %s, fecha_respuesta = CURRENT_TIMESTAMP 
            WHERE id = %s
        """
        cursor.execute(query, (respuesta, nuevo_estado, pqr_id))
        conn.commit()
        flash('Respuesta guardada con éxito.', 'success')
    except mysql.connector.Error as err:
        flash(f"Error al guardar la respuesta: {err.msg}", 'error')
        conn.rollback()
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()
    
    return redirect(url_for('admin_gestionar_pqr'))


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0')

