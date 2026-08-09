# Architecture

## Visión general

Local Vision Search utiliza una arquitectura híbrida formada por una aplicación Tauri y un engine Python ejecutado como sidecar.

La interfaz nunca accede directamente a FAISS, SQLite ni ONNX Runtime. Todas las operaciones pasan por el engine local.

```text
Tauri
  │
  │ HTTP / loopback
  ▼
FastAPI
  │
  ├── Indexing
  ├── Search
  ├── Embeddings
  ├── Integrity
  ├── Preview
  │
  ├── SQLite
  └── FAISS
```

## Tauri

Tauri es responsable de:

- ciclo de vida de la aplicación;
- lanzamiento del engine;
- selección de puertos locales;
- generación y transmisión del token local;
- resolución de rutas de recursos;
- cierre del sidecar;
- integración con el sistema operativo.

El frontend no necesita conocer credenciales permanentes ni configuraciones globales del engine.

## Engine

El engine Python implementa una API FastAPI accesible únicamente desde loopback.

Sus principales subsistemas son:

### Ingestion

Escanea las carpetas seleccionadas y extrae:

- ruta absoluta;
- nombre;
- formato;
- MIME;
- dimensiones;
- tamaño;
- tiempos de modificación;
- hash SHA-256.

### Embeddings

El modelo CLIP genera vectores normalizados de 512 dimensiones.

Se utilizan modelos ONNX cuantizados para ejecutar inferencia local mediante ONNX Runtime.

### Vector Store

FAISS mantiene el índice utilizado para búsquedas por similitud.

Los IDs almacenados en FAISS se corresponden con `vector_id` persistidos en SQLite.

### Database

SQLite actúa como fuente persistente de metadatos.

FAISS contiene los vectores, mientras que SQLite conserva la relación entre cada vector y su imagen.

## Consistencia SQLite / FAISS

El proyecto incorpora tres niveles de protección.

### Auditoría

El auditor comprueba:

- existencia de FAISS;
- corrupción;
- dimensiones;
- IDs ausentes;
- IDs huérfanos;
- duplicados;
- correspondencia con SQLite.

### Reconstrucción

Los índices se reconstruyen mediante un archivo temporal.

```text
nuevo índice
    ↓
validación
    ↓
backup
    ↓
os.replace()
```

Nunca se elimina primero el índice existente para intentar construir posteriormente uno nuevo.

### Recuperación

Si el índice desaparece o está corrupto, los embeddings pueden regenerarse utilizando las imágenes registradas en SQLite.

## Actualización de imágenes

Una imagen modificada conserva su `vector_id`.

El vector anterior se retira de FAISS y el nuevo embedding ocupa el mismo identificador.

Esto evita IDs huérfanos.

## Archivos eliminados

Tras una nueva indexación de una carpeta se realiza una reconciliación.

Los archivos registrados que ya no existen:

- se retiran de FAISS;
- se marcan como eliminados en SQLite;
- dejan de aparecer en búsquedas.

Un error temporal de permisos no se interpreta como eliminación.

## Concurrencia

Solo se permite una operación de indexación activa.

Una segunda petición recibe un conflicto mientras la primera está en ejecución.

La cancelación es cooperativa.

Los tramos críticos:

```text
FAISS.remove
FAISS.add
FAISS.save
SQLite.mark_indexed
```

se completan antes de detener el batch para evitar estados parcialmente escritos.

## Shutdown

Durante el cierre:

```text
dejar de aceptar trabajos
        ↓
cancelar trabajo activo
        ↓
esperar punto seguro
        ↓
cerrar FastAPI
        ↓
terminar sidecar
```

El comportamiento final se verificó sin procesos residuales.

## Seguridad de red

El engine debe escuchar exclusivamente sobre:

```text
127.0.0.1
```

La comunicación requiere un token local.

La aplicación no necesita exposición LAN ni WAN para funcionar.
