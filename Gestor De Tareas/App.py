from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from DB_Config import get_db_connection
import bcrypt
import os

app = Flask(__name__)

app.secret_key = "tu_clave_secreta_muy_segura"

# Configurar Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Clase de usuario para Flask-Login
class Usuario(UserMixin):
    def __init__(self, id, nombre, email):
        self.id = id
        self.nombre = nombre
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE id = %s", (user_id,))
    usuario = cursor.fetchone()
    cursor.close()
    conn.close()
    if usuario:
        return Usuario(usuario['id'], usuario['nombre'], usuario['email'])
    return None

# ========== RUTAS DE AUTENTICACIÓN ==========

@app.route('/registro', methods=['GET', 'POST'])
def registro():
    if request.method == 'POST':
        nombre = request.form['nombre']
        email = request.form['email']
        password = request.form['password']
        
        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO usuarios (nombre, email, password) VALUES (%s, %s, %s)",
                (nombre, email, hashed.decode('utf-8'))
            )
            conn.commit()
            flash('¡Registro exitoso! Ahora inicia sesión.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            print(f"Error: {e}")  # Para ver el error real
            flash('El email ya está registrado o hubo un error.', 'danger')
        finally:
            cursor.close()
            conn.close()
    
    return render_template('registro.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM usuarios WHERE email = %s", (email,))
        usuario = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if usuario and bcrypt.checkpw(password.encode('utf-8'), usuario['password'].encode('utf-8')):
            user_obj = Usuario(usuario['id'], usuario['nombre'], usuario['email'])
            login_user(user_obj)
            flash(f'¡Bienvenido {usuario["nombre"]}!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Email o contraseña incorrectos.', 'danger')
    
    return render_template('Iniciar Sesion.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Has cerrado sesión.', 'info')
    return redirect(url_for('login'))

# ========== RUTAS DE TAREAS ==========

@app.route('/')
@login_required
def index():
    """Muestra solo tareas pendientes y en proceso"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Mostrar tareas NO completadas
    cursor.execute(
        "SELECT * FROM tareas WHERE usuario_id = %s AND estado != 'Completada' ORDER BY fecha_creacion DESC",
        (current_user.id,)
    )
    tareas = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('index.html', tareas=tareas)

@app.route('/historial')
@login_required
def historial():
    """Muestra el historial de tareas completadas"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM tareas WHERE usuario_id = %s AND estado = 'Completada' ORDER BY fecha_creacion DESC",
        (current_user.id,)
    )
    tareas_completadas = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('historial.html', tareas=tareas_completadas)

@app.route('/agregar', methods=['POST'])
@login_required
def agregar():
    titulo = request.form['titulo']
    descripcion = request.form['descripcion']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO tareas (titulo, descripcion, usuario_id) VALUES (%s, %s, %s)",
        (titulo, descripcion, current_user.id)
    )
    conn.commit()
    cursor.close()
    conn.close()
    
    flash('Tarea agregada exitosamente', 'success')
    return redirect(url_for('index'))

@app.route('/completar/<int:id>')
@login_required
def completar(id):
    """Marca una tarea como completada"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE tareas SET estado = 'Completada' WHERE id = %s AND usuario_id = %s",
            (id, current_user.id)
        )
        conn.commit()
        flash('¡Tarea completada! 🎉', 'success')
    except Exception as e:
        print(f"Error: {e}")
        flash('Error al completar la tarea', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    # Redirigir a la página anterior (puede ser index o historial)
    return redirect(request.referrer or url_for('index'))

@app.route('/restaurar/<int:id>')
@login_required
def restaurar(id):
    """Restaura una tarea completada a pendiente"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE tareas SET estado = 'Pendiente' WHERE id = %s AND usuario_id = %s",
            (id, current_user.id)
        )
        conn.commit()
        flash('Tarea restaurada a pendiente', 'info')
    except Exception as e:
        print(f"Error: {e}")
        flash('Error al restaurar la tarea', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('historial'))

@app.route('/eliminar/<int:id>')
@login_required
def eliminar(id):
    """Elimina una tarea permanentemente"""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM tareas WHERE id = %s AND usuario_id = %s",
            (id, current_user.id)
        )
        conn.commit()
        flash('Tarea eliminada permanentemente', 'danger')
    except Exception as e:
        print(f"Error: {e}")
        flash('Error al eliminar la tarea', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(request.referrer or url_for('index'))

@app.route('/editar/<int:id>')
@login_required
def editar_form(id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM tareas WHERE id = %s AND usuario_id = %s",
        (id, current_user.id)
    )
    tarea = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('editar.html', tarea=tarea)

@app.route('/actualizar/<int:id>', methods=['POST'])
@login_required
def actualizar(id):
    titulo = request.form['titulo']
    descripcion = request.form['descripcion']
    
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "UPDATE tareas SET titulo = %s, descripcion = %s WHERE id = %s AND usuario_id = %s",
            (titulo, descripcion, id, current_user.id)
        )
        conn.commit()
        flash('Tarea actualizada exitosamente', 'success')
    except Exception as e:
        print(f"Error: {e}")
        flash('Error al actualizar la tarea', 'danger')
    finally:
        cursor.close()
        conn.close()
    
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)