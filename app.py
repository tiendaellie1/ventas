import os
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user

app = Flask(__name__)

# --- CONFIGURACIÓN ---
app.config['SECRET_KEY'] = 'dev-key-123'
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'negocio.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- LOGIN MANAGER ---
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)

# --- MODELOS DE BASE DE DATOS ---
class HistorialInversion(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    monto_usd = db.Column(db.Float, nullable=False)
    tc_dia = db.Column(db.Float, nullable=False)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    nota = db.Column(db.String(100))

class GastoViaje(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    descripcion = db.Column(db.String(100))
    monto_usd = db.Column(db.Float)
    tc = db.Column(db.Float) 
    fecha = db.Column(db.DateTime, default=datetime.utcnow)

class Producto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100))
    costo_usd = db.Column(db.Float)
    tc_compra = db.Column(db.Float)
    precio_venta_mxn = db.Column(db.Float)
    stock = db.Column(db.Integer, default=1)
    foto = db.Column(db.String(200), default='default.jpg')
    # Relación para las fotos extras
    fotos_adicionales = db.relationship('FotoProducto', backref='producto', lazy=True, cascade="all, delete-orphan")

class FotoProducto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nombre_archivo = db.Column(db.String(200), nullable=False)
    producto_id = db.Column(db.Integer, db.ForeignKey('producto.id'), nullable=False)

class Venta(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    producto_id = db.Column(db.Integer, db.ForeignKey('producto.id'))
    cliente = db.Column(db.String(100))
    monto_total = db.Column(db.Float)
    monto_pagado = db.Column(db.Float, default=0.0)
    fecha = db.Column(db.DateTime, default=datetime.utcnow)
    tipo_pago = db.Column(db.String(20)) 
    proximo_pago = db.Column(db.DateTime)
    producto = db.relationship('Producto', backref='ventas')

# Crear tablas
with app.app_context():
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)
    db.create_all()

# --- RUTAS ---

@app.route('/catalogo')
def catalogo():
    productos = Producto.query.filter(Producto.stock > 0).all()
    return render_template('catalogo.html', productos=productos)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if request.form.get('username') == 'ELLIEBB' and request.form.get('password') == '04102025':
            login_user(User(1))
            return redirect(url_for('index'))
    return '''
        <style>body{background:#f0f2f5;font-family:sans-serif;display:flex;align-items:center;justify-content:center;height:100vh;margin:0;}.card{background:white;padding:2rem;border-radius:20px;width:300px;text-align:center;box-shadow:0 4px 6px rgba(0,0,0,0.1);}input{width:100%;padding:10px;margin:10px 0;border:1px solid #ddd;border-radius:8px;}button{width:100%;padding:10px;background:#6c5ce7;color:white;border:none;border-radius:8px;font-weight:bold;}</style>
        <div class="card"><h4>Ellieventas Pro</h4><form method="post"><input name="username" placeholder="Usuario"><input type="password" name="password" placeholder="Contraseña"><button type="submit">ENTRAR</button></form></div>
    '''

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    productos = Producto.query.all()
    gastos = GastoViaje.query.order_by(GastoViaje.fecha.desc()).all()
    ventas = Venta.query.order_by(Venta.fecha.desc()).all()
    inversiones = HistorialInversion.query.order_by(HistorialInversion.fecha.desc()).all()
    hoy = datetime.utcnow()
    return render_template('index.html', **locals())

@app.route('/agregar_producto', methods=['POST'])
@login_required
def agregar_producto():
    nombre = request.form.get('nombre')
    costo_usd = float(request.form.get('costo_usd', 0))
    tc = float(request.form.get('tc', 18.5))
    stock = int(request.form.get('stock', 1))
    precio_mxn = float(request.form.get('precio_mxn', 0))

    # Recibimos lista de fotos
    fotos = request.files.getlist('foto')
    
    nuevo_p = Producto(nombre=nombre, costo_usd=costo_usd, tc_compra=tc, 
                       precio_venta_mxn=precio_mxn, stock=stock)
    
    primer_foto = True
    # Limitamos a 4 fotos en el servidor por seguridad
    for i, foto in enumerate(fotos):
        if i < 4 and foto and foto.filename != '':
            timestamp = datetime.utcnow().strftime('%Y%m%d%H%M%S')
            nombre_archivo = secure_filename(f"{timestamp}_{i}_{foto.filename}")
            foto.save(os.path.join(app.config['UPLOAD_FOLDER'], nombre_archivo))
            
            if primer_foto:
                nuevo_p.foto = nombre_archivo
                db.session.add(nuevo_p)
                db.session.flush() # Obtener el ID para las fotos adicionales
                primer_foto = False
            else:
                nueva_f = FotoProducto(nombre_archivo=nombre_archivo, producto_id=nuevo_p.id)
                db.session.add(nueva_f)

    # Registro de gasto
    nuevo_gasto = GastoViaje(descripcion=f"Compra Stock: {nombre}", monto_usd=costo_usd * stock, tc=tc)
    db.session.add(nuevo_gasto)
    
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/registrar_venta', methods=['POST'])
@login_required
def registrar_venta():
    p_id = int(request.form['producto_id'])
    prod = Producto.query.get(p_id)
    frecuencia = request.form.get('tipo_pago')
    monto_total = float(request.form['total'])
    monto_abono = float(request.form['abono'])
    
    if frecuencia == 'Contado':
        monto_pagado = monto_total
        proximo_pago = None
    else:
        monto_pagado = monto_abono
        dias = 7 if frecuencia == 'Semanal' else 15 if frecuencia == 'Quincenal' else 30
        proximo_pago = datetime.utcnow() + timedelta(days=dias)

    if prod and prod.stock > 0:
        nueva_venta = Venta(producto_id=p_id, cliente=request.form['cliente'],
                            monto_total=monto_total, monto_pagado=monto_pagado,
                            tipo_pago=frecuencia, proximo_pago=proximo_pago)
        prod.stock -= 1
        db.session.add(nueva_venta)
        db.session.commit()
    return redirect(url_for('index'))

@app.route('/abono/<int:venta_id>', methods=['POST'])
@login_required
def abono(venta_id):
    venta = Venta.query.get(venta_id)
    monto = float(request.form['monto'])
    venta.monto_pagado += monto
    
    if venta.monto_pagado < venta.monto_total:
        dias = 7 if venta.tipo_pago == 'Semanal' else 15 if venta.tipo_pago == 'Quincenal' else 30
        venta.proximo_pago = datetime.utcnow() + timedelta(days=dias)
    else:
        venta.proximo_pago = None
        
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/eliminar_producto/<int:id>')
@login_required
def eliminar_producto(id):
    p = Producto.query.get_or_404(id)
    
    # Lista de archivos a borrar del servidor
    archivos = [p.foto] + [f.nombre_archivo for f in p.fotos_adicionales]
    for f in archivos:
        if f and f != 'default.jpg':
            try:
                os.remove(os.path.join(app.config['UPLOAD_FOLDER'], f))
            except:
                pass
                
    db.session.delete(p)
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/nueva_inversion', methods=['POST'])
@login_required
def nueva_inversion():
    db.session.add(HistorialInversion(monto_usd=float(request.form['monto_usd']), 
                                      tc_dia=float(request.form['tc']), 
                                      nota=request.form.get('nota')))
    db.session.commit()
    return redirect(url_for('index'))

@app.route('/registrar_gasto', methods=['POST'])
@login_required
def registrar_gasto():
    db.session.add(GastoViaje(descripcion=request.form['descripcion'], 
                              monto_usd=float(request.form['monto_usd']), 
                              tc=float(request.form['tc'])))
    db.session.commit()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)