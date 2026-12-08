# Laboratorio CRUD SQLite
Proyecto base individual. No es necesario modificar código.

Requisitos: Docker Desktop iniciado (o Docker Engine y Compose v2), navegador, conexión a Internet para descargar la imagen y dependencias. Swagger UI usa recursos web externos por defecto.

Desde esta carpeta, ejecutar:

    docker compose up --build -d
    docker compose ps
    docker compose logs --tail=30

Abrir http://localhost:8000/docs y seguir la guía del laboratorio. La base comienza vacía. Crear primero las categorías y después los productos. Usar los identificadores que devuelva la API, no asumir que son 1 y 2.

Para comprobar persistencia:

    docker compose down
    docker compose up -d

El archivo data/inventario.db permanece en el equipo anfitrión. Consultar los recursos retenidos antes y después. No eliminar el archivo.

Para inspeccionar las tablas sin instalar SQLite en el anfitrión:

    docker compose exec api-inventario python -c "import sqlite3; c=sqlite3.connect('/app/data/inventario.db'); print(c.execute('SELECT id,nombre FROM categorias').fetchall()); print(c.execute('SELECT id,nombre,categoria_id FROM productos').fetchall()); c.close()"

Para terminar: docker compose down

Documentación: http://localhost:8000/openapi.json
Proyecto didáctico local: no incluye autenticación, HTTPS, migraciones ni despliegue de producción. Precio REAL simplificado para el ejercicio; en finanzas se recomienda almacenamiento exacto.
