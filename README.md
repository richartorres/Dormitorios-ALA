# Dormitorios ALA — Sistema ERP de Ventas, Producción e Inventario

Sistema web de gestión empresarial (**ERP**) diseñado para la operación comercial, productiva e inventarial de **Dormitorios ALA**. Centraliza el registro de pedidos y ventas, el cálculo automático de utilidades netas, el control de insumos y recetas de producción (BOM), la gestión de compras a proveedores y la generación de facturas en PDF.

**Aplicación en producción:** [https://dormitorios-ala.onrender.com](https://dormitorios-ala.onrender.com)

---

## Características principales

* **Gestión de Pedidos y Ventas (`sales`):** Registro de pedidos con múltiples ítems (productos de catálogo o descripciones personalizadas), seguimiento de estados (*Recibido*, *En producción*, etc.), cálculo automático de costos de domicilio, total a cobrar y **utilidad neta**.
* **Filtros y Tablero Operativo:** Vista consolidada por bandeja, período, estado específico y rango de fechas, con indicadores en tiempo real de total vendido, cantidad de pedidos/unidades y ganancia neta.
* **Facturación PDF:** Generación de comprobantes/facturas descargables en formato PDF directamente desde cada pedido.
* **Catálogo y Recetas de Producción (`catalog` / `production`):** Administración de categorías, productos, costos de mano de obra y listas de materiales/insumos (`ProductSupply`).
* **Inventario y Movimientos (`inventory`):** Control de stock de insumos (`Supply`) y trazabilidad de entradas y salidas vinculadas a pedidos (`StockMovement`).
* **Compras y Proveedores (`purchasing`):** Registro de proveedores, órdenes de compra y seguimiento de pagos a proveedores.
* **Gestión de Usuarios y Roles (`users`):** Autenticación personalizada y control de acceso por permisos y grupos.
* **Logística y Núcleo (`logistics` / `core`):** Módulos dedicados para coordinación de entregas y funcionalidades transversales del sistema.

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