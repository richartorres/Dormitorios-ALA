# Dormitorios ALA — Sistema ERP de Ventas, Producción e Inventario

Sistema web de gestión empresarial (**ERP**) diseñado para la operación comercial, productiva e inventarial de **Dormitorios ALA**. Centraliza el registro de pedidos y ventas, el cálculo automático de utilidades netas, el control de insumos y recetas de producción (BOM), la gestión de compras a proveedores y la generación de facturas en PDF.

**Aplicación en producción:** [https://dormitorios-ala.onrender.com](https://dormitorios-ala.onrender.com)

---

## Características principales

- **Gestión de Pedidos y Ventas (`sales`):** Registro de pedidos con múltiples ítems (productos de catálogo o descripciones personalizadas), seguimiento de estados (*Recibido*, *En producción*, etc.), cálculo automático de costos de domicilio, total a cobrar y **utilidad neta**.
- **Filtros y Tablero Operativo:** Vista consolidada por bandeja, período, estado específico y rango de fechas, con indicadores en tiempo real de total vendido, cantidad de pedidos/unidades y ganancia neta.
- **Facturación PDF:** Generación de comprobantes/facturas descargables en formato PDF directamente desde cada pedido.
- **Catálogo y Recetas de Producción (`catalog` / `production`):** Administración de categorías, productos, costos de mano de obra y listas de materiales/insumos (`ProductSupply`).
- **Inventario y Movimientos (`inventory`):** Control de stock de insumos (`Supply`) y trazabilidad de entradas y salidas vinculadas a pedidos (`StockMovement`).
- **Compras y Proveedores (`purchasing`):** Registro de proveedores, órdenes de compra y seguimiento de pagos a proveedores.
- **Gestión de Usuarios y Roles (`users`):** Autenticación personalizada y control de acceso por permisos y grupos.
- **Logística y Núcleo (`logistics` / `core`):** Módulos dedicados para coordinación de entregas y funcionalidades transversales del sistema.

---

## Stack tecnológico

| Capa | Tecnología |
| :--- | :--- |
| **Backend** | Python 3, Django |
| **Base de datos (Prod)** | PostgreSQL (Neon Serverless — AWS US East 2, SSL) |
| **Base de datos (Local)** | SQLite 3 |
| **Servidor WSGI** | Gunicorn |
| **Archivos estáticos** | WhiteNoise |
| **Despliegue / Hosting** | Render (Web Service nativo Python) |

---

## Estructura del proyecto

```text
fabrica_erp/
├── apps/
│   ├── catalog/      # Categorías, productos y recetas (insumos por producto)
│   ├── core/         # Utilidades y vistas base
│   ├── inventory/    # Insumos y movimientos de stock
│   ├── logistics/    # Gestión de entregas y domicilios
│   ├── production/   # Control de producción
│   ├── purchasing/   # Proveedores, compras y pagos
│   ├── sales/        # Pedidos, ítems de venta y facturación PDF
│   └── users/        # Modelo de usuario personalizado y autenticación
├── config/           # Configuración de Django (settings, urls, wsgi)
├── static/           # Archivos estáticos propios
├── templates/        # Plantillas HTML
├── manage.py
├── requirements.txt
└── .gitignore
```

---

## Variables de entorno

El proyecto se configura mediante variables de entorno (*nunca subas `.env` ni credenciales al repositorio*):

| Variable | Descripción | Ejemplo |
| :--- | :--- | :--- |
| `SECRET_KEY` | Clave secreta de Django (única y robusta en producción) | `tu-clave-secreta-aleatoria` |
| `DEBUG` | Modo de depuración (`False` en producción) | `False` |
| `DATABASE_URL` | URI de conexión PostgreSQL con SSL habilitado | `postgresql://user:pass@host/neondb?sslmode=require` |
| `WEB_CONCURRENCY` | Número de workers de Gunicorn | `1` |
| `ALLOWED_HOSTS` | Dominios permitidos | `dormitorios-ala.onrender.com` |
| `CSRF_TRUSTED_ORIGINS` | Orígenes confiables para CSRF | `https://dormitorios-ala.onrender.com` |

---

## Instalación y ejecución local

1. **Clonar el repositorio:**

   ```bash
   git clone [https://github.com/richartorres/Dormitorios-ALA.git](https://github.com/richartorres/Dormitorios-ALA.git)
   cd Dormitorios-ALA
   ```

2. **Crear y activar el entorno virtual:**

   ```bash
   python -m venv .venv

   # En Windows (Git Bash):
   source .venv/Scripts/activate

   # En Linux / macOS:
   source .venv/bin/activate
   ```

3. **Instalar dependencias:**

   ```bash
   pip install -r requirements.txt
   ```

4. **Aplicar migraciones y levantar el servidor:**

   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

5. **Acceder en el navegador:** [http://127.0.0.1:8000](http://127.0.0.1:8000)

---

## Despliegue en producción (Render + Neon)

El servicio está desplegado como un Web Service nativo en Python en **Render** conectado a una base de datos PostgreSQL en **Neon** (región AWS US East 2 / Ohio).

- **Build Command:**

  ```bash
  pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate --noinput
  ```

- **Start Command:**

  ```bash
  gunicorn config.wsgi:application
  ```

---

## Migración de datos desde SQLite a PostgreSQL

Si necesitas volver a cargar un volcado inicial hacia una base de datos PostgreSQL limpia:

```bash
# 1. Exportar datos locales (excluyendo sesiones y logs)
python -Xutf8 manage.py dumpdata --natural-foreign --natural-primary \
  --exclude contenttypes --exclude auth.permission --exclude sessions \
  --indent 2 > data_seed.json

# 2. Apuntar a Neon y aplicar migraciones + datos
export DATABASE_URL="postgresql://TU_USUARIO:TU_CLAVE@TU_HOST/neondb?sslmode=require"
python manage.py migrate --noinput
python -Xutf8 manage.py loaddata data_seed.json

# 3. Generar y ejecutar el reset de secuencias en el SQL Editor de Neon
python manage.py sqlsequencereset users catalog sales inventory purchasing

# 4. Limpiar la variable de entorno local
unset DATABASE_URL
```

> **Nota:** `data_seed.json` y `.env` están excluidos en `.gitignore` para evitar filtrar datos sensibles al repositorio.

---

## Seguridad

- `DEBUG=False` en producción.
- Conexión cifrada a PostgreSQL mediante `sslmode=require`.
- `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS` restringidos al dominio oficial.
- Exclusión estricta de `.env`, `db.sqlite3`, `media/` y volcados de datos (`data_seed.json`) en `.gitignore`.

---

## Autor

**Richar Cleisman Torres Gulfo**

- GitHub: [@richartorres](https://github.com/richartorres)
