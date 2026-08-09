# Security

## Modelo de seguridad

Local Vision Search está diseñado para procesar colecciones de imágenes privadas sin enviarlas a proveedores externos.

La seguridad se basa en cuatro principios:

1. procesamiento local;
2. exposición exclusiva sobre loopback;
3. autenticación del API local;
4. almacenamiento local controlado por el usuario.

## Procesamiento local

Los embeddings de texto e imagen se generan mediante ONNX Runtime dentro del dispositivo.

La búsqueda FAISS también se ejecuta localmente.

Las imágenes utilizadas como consulta no necesitan enviarse a:

- Google;
- Yandex;
- Microsoft;
- OpenAI;
- Hugging Face;
- otros motores de búsqueda externos.

## API

El engine utiliza una API HTTP porque la aplicación Tauri y el sidecar son procesos independientes.

El servidor debe estar asociado únicamente a:

```text
127.0.0.1
```

Nunca debe publicarse directamente sobre:

```text
0.0.0.0
```

## Autenticación local

Tauri proporciona al engine un token generado para la sesión.

Las peticiones protegidas utilizan:

```text
X-Local-Search-Token
```

Una petición sin el token correcto debe ser rechazada.

## Datos persistentes

El directorio principal en Linux es:

```text
~/.local/share/com.localvisionsearch.app
```

Contiene información como:

- base SQLite;
- índice FAISS;
- previews;
- datos auxiliares de WebKit.

Los permisos del sistema operativo continúan siendo la principal barrera de acceso a esos archivos.

## Recuperación

Un índice FAISS corrupto no sustituye inmediatamente al original.

La recuperación utiliza:

- archivo temporal;
- validación;
- backup;
- reemplazo atómico.

Si SQLite es inválido, la recuperación automática se detiene para evitar pérdida de información.

## Archivos inexistentes

La aplicación diferencia entre:

```text
FileNotFoundError
```

y:

```text
PermissionError
```

Un archivo temporalmente inaccesible no se elimina automáticamente del índice.

## Dependencias

El proyecto utiliza `pnpm` con políticas que bloquean scripts de instalación no aprobados.

Durante el build se autorizó explícitamente `esbuild`, cuya instalación requiere ejecutar su script de preparación binaria.

No se recomienda desactivar globalmente la protección de scripts de pnpm.

## Alcance

La versión 0.1.0 no implementa búsqueda global de imágenes en Internet.

Esto es deliberado: utilizar un servicio de búsqueda inversa externo normalmente implica transferir la imagen o información derivada a infraestructura de terceros.

## Reporte de vulnerabilidades

Las vulnerabilidades no deberían publicarse inicialmente como issues públicos si contienen información explotable.

En un repositorio público debe habilitarse el mecanismo privado de reporte de seguridad de GitHub antes de aceptar informes externos.
