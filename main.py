"""Laboratorio de arquitectura: API de categorías y productos con SQLite."""
import os
import sqlite3
from contextlib import contextmanager, asynccontextmanager
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

# 1. Persistencia: el archivo se conserva en la carpeta data del anfitrión.
DB = Path(os.environ.get('DB_PATH', Path(__file__).parent / 'data' / 'inventario.db'))

@contextmanager
def conexion():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    # SQLite exige activar las claves foráneas en cada conexión.
    db.execute('PRAGMA foreign_keys = ON')
    try:
        with db:  # Confirma cambios o revierte la transacción si ocurre un error.
            yield db
    finally:
        db.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with conexion() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS categorias (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            descripcion TEXT
        );
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            precio REAL NOT NULL CHECK(precio > 0),
            stock INTEGER NOT NULL CHECK(stock >= 0),
            categoria_id INTEGER NOT NULL,
            FOREIGN KEY (categoria_id) REFERENCES categorias(id)
                ON DELETE RESTRICT
        );
        CREATE INDEX IF NOT EXISTS idx_productos_categoria
            ON productos(categoria_id);
        ''')
    yield

app = FastAPI(title='API REST de Inventario con SQLite',
              description='Laboratorio: CRUD, relaciones y persistencia',
              version='1.0.0', lifespan=lifespan)

# 2. Contratos de entrada y salida: Pydantic valida los datos recibidos.
class CategoriaCrear(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    descripcion: Optional[str] = Field(default=None, max_length=300)

class Categoria(CategoriaCrear):
    id: int

class ProductoCrear(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    descripcion: Optional[str] = Field(default=None, max_length=300)
    precio: float = Field(gt=0, allow_inf_nan=False)
    stock: int = Field(ge=0)
    categoria_id: int = Field(gt=0)

class Producto(ProductoCrear):
    id: int

class Error(BaseModel):
    detail: str

NO_ENCONTRADO = {404: {'model': Error, 'description': 'Recurso no encontrado'}}
CONFLICTO = {409: {'model': Error, 'description': 'Conflicto de integridad o duplicidad'}}

# 3. Funciones de acceso a datos. Los nombres de tablas son constantes internas;
# los valores recibidos del cliente se pasan como parámetros SQL (?).
def buscar(db, tabla, identificador):
    fila = db.execute(f'SELECT * FROM {tabla} WHERE id = ?', (identificador,)).fetchone()
    if fila is None:
        raise HTTPException(404, 'Recurso no encontrado')
    return dict(fila)

def listar(tabla):
    with conexion() as db:
        return [dict(f) for f in db.execute(f'SELECT * FROM {tabla} ORDER BY id')]

def consultar(tabla, identificador):
    with conexion() as db:
        return buscar(db, tabla, identificador)

def crear(tabla, datos, response, mensaje):
    valores = datos.model_dump()
    columnas = ', '.join(valores)
    marcas = ', '.join('?' for _ in valores)
    try:
        with conexion() as db:
            cursor = db.execute(f'INSERT INTO {tabla} ({columnas}) VALUES ({marcas})',
                                tuple(valores.values()))
            nuevo = buscar(db, tabla, cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, mensaje) from exc
    response.headers['Location'] = f'/{tabla}/{nuevo["id"]}'
    return nuevo

def actualizar(tabla, identificador, datos, mensaje):
    valores = datos.model_dump()
    asignaciones = ', '.join(f'{campo} = ?' for campo in valores)
    try:
        with conexion() as db:
            cursor = db.execute(f'UPDATE {tabla} SET {asignaciones} WHERE id = ?',
                                (*valores.values(), identificador))
            if cursor.rowcount == 0:
                raise HTTPException(404, 'Recurso no encontrado')
            return buscar(db, tabla, identificador)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, mensaje) from exc

def eliminar(tabla, identificador, mensaje):
    try:
        with conexion() as db:
            cursor = db.execute(f'DELETE FROM {tabla} WHERE id = ?', (identificador,))
            if cursor.rowcount == 0:
                raise HTTPException(404, 'Recurso no encontrado')
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, mensaje) from exc
    return Response(status_code=204)

# 4. Endpoints de categorías.
@app.get('/categorias', response_model=list[Categoria], tags=['Categorías'])
def listar_categorias():
    return listar('categorias')

@app.get('/categorias/{categoria_id}', response_model=Categoria,
         tags=['Categorías'], responses=NO_ENCONTRADO)
def consultar_categoria(categoria_id: int):
    return consultar('categorias', categoria_id)

@app.post('/categorias', response_model=Categoria, status_code=201,
          tags=['Categorías'], responses=CONFLICTO)
def crear_categoria(datos: CategoriaCrear, response: Response):
    return crear('categorias', datos, response, 'Ya existe una categoría con ese nombre')

@app.put('/categorias/{categoria_id}', response_model=Categoria,
         tags=['Categorías'], responses={**NO_ENCONTRADO, **CONFLICTO})
def actualizar_categoria(categoria_id: int, datos: CategoriaCrear):
    return actualizar('categorias', categoria_id, datos, 'Nombre de categoría duplicado')

@app.delete('/categorias/{categoria_id}', status_code=204, tags=['Categorías'],
            responses={**NO_ENCONTRADO, **CONFLICTO})
def eliminar_categoria(categoria_id: int):
    return eliminar('categorias', categoria_id, 'La categoría tiene productos asociados')

# 5. Endpoints de productos.
@app.get('/productos', response_model=list[Producto], tags=['Productos'])
def listar_productos():
    return listar('productos')

@app.get('/productos/{producto_id}', response_model=Producto,
         tags=['Productos'], responses=NO_ENCONTRADO)
def consultar_producto(producto_id: int):
    return consultar('productos', producto_id)

@app.post('/productos', response_model=Producto, status_code=201,
          tags=['Productos'], responses=CONFLICTO)
def crear_producto(datos: ProductoCrear, response: Response):
    return crear('productos', datos, response, 'La categoría indicada no existe')

@app.put('/productos/{producto_id}', response_model=Producto,
         tags=['Productos'], responses={**NO_ENCONTRADO, **CONFLICTO})
def actualizar_producto(producto_id: int, datos: ProductoCrear):
    return actualizar('productos', producto_id, datos, 'La categoría indicada no existe')

@app.delete('/productos/{producto_id}', status_code=204, tags=['Productos'],
            responses=NO_ENCONTRADO)
def eliminar_producto(producto_id: int):
    return eliminar('productos', producto_id, 'No se puede eliminar el producto')
