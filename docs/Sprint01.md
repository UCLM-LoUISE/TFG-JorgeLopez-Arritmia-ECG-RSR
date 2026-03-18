# Documentación y cierre del Sprint 1

## 1) Información general

- **Proyecto:** TFG Jorge López Gómez — Plataforma de apoyo al análisis de arritmias ECG
- **Sprint:** Sprint 1
- **Objetivo del sprint:** Definir una base técnica funcional del backend (API REST inicial) y avanzar en la base documental de la memoria del TFG.

## 2) Resumen ejecutivo

Durante el Sprint 1 se ha completado el diseño e implementación de una **API REST inicial** para ingestión y consulta de señales ECG de 3 derivaciones, junto con una base de pruebas automatizadas y despliegue dockerizado para entorno local. Además, se ha avanzado en la redacción del **Capítulo 1 (Introducción)** de la memoria del TFG.

La historia relacionada con el **pipeline de datos sintéticos y modelo baseline** no se ha completado en este sprint y se traslada al Sprint 2 como prioridad alta.

## 3) Estado del backlog del Sprint 1

| ID | Historia / Tarea | Estado | Resultado |
|---|---|---|---|
| #4 | Diseño de la API REST inicial | ✅ Completada | API operativa con endpoints de ingestión y consulta, validación de datos ECG y persistencia inicial en fichero NDJSON. |
| #1 | Redacción del Capítulo 1: Introducción | ✅ Completada | Capítulo redactado (contexto, motivación, problemática y objetivos del TFG). |
| #7 | Pipeline con datos sintéticos y modelo baseline | ⏭️ Replanificada | Se traslada al Sprint 2 por falta de tiempo. |
| #6 | Documentación y cierre del Sprint 1 | ✅ Completada | Documento de cierre generado (este archivo). |

## 4) Entregable técnico completado: API REST inicial (#4)

### 4.1 Arquitectura base implementada

- Backend en **FastAPI** con versionado bajo `/api/v1`.
- Configuración centralizada mediante `pydantic-settings`.
- Endpoint de disponibilidad (`/health`) para comprobación de estado.
- CORS habilitado para facilitar integración con cliente web y simuladores.

### 4.2 Endpoints implementados

1. **POST `/api/v1/ecg`**
   - Recibe un registro ECG de 3 derivaciones (`lead_i`, `lead_ii`, `lead_iii`).
   - Valida estructura y coherencia de datos (mismas longitudes en derivaciones).
   - Guarda el registro y devuelve confirmación (`status`, `timestamp`, `samples_per_lead`).

2. **GET `/api/v1/ecg/latest?n=10`**
   - Recupera los últimos registros almacenados.
   - Soporta paginación básica por parámetro `n` (rango validado).

3. **GET `/health`**
   - Verifica que el servicio está operativo.

### 4.3 Modelo de datos inicial

- Registro ECG con campos principales:
  - `device_id`
  - `timestamp`
  - `fs_hz`
  - `lead_i`, `lead_ii`, `lead_iii`
  - `source`
- Validación de consistencia: las 3 derivaciones deben tener igual número de muestras.

### 4.4 Persistencia provisional

- Implementación de almacenamiento basada en estrategia (`StorageBackend`).
- Backend activo en Sprint 1: `FileStorage` sobre fichero **NDJSON**.
- **Decisión de arquitectura:** NDJSON se utiliza solo como solución temporal en Sprint 1.
- **Evolución prevista:** en siguientes sprints se sustituirá por **InfluxDB** como almacenamiento principal de series temporales ECG, en línea con el diagrama de arquitectura (`TFG_JorgeLópezGómez.excalidraw`).

### 4.5 Calidad y verificación

- Suite de tests de API con `pytest` + `TestClient`.
- Cobertura funcional mínima validada:
  - `health check`
  - ingestión válida
  - validaciones negativas (campos obligatorios, longitudes incorrectas, derivaciones vacías)
  - recuperación de últimos registros

## 5) Entregable documental completado: Capítulo 1 (#1)

Se da por completada la redacción del capítulo inicial de la memoria con:

- Contexto y motivación del proyecto.
- Problemática de la detección manual de ritmos cardíacos.
- Objetivo general y objetivos específicos.

> Nota: este contenido pertenece a la memoria académica y puede mantenerse en repositorio documental externo al código fuente.

## 6) Trabajo no completado y traspaso a Sprint 2 (#7)

La historia **"Pipeline con datos sintéticos y modelo baseline"** se mueve al siguiente sprint.

### Motivo principal

- Priorización del cierre de la base backend + documentación de memoria.
- Capacidad disponible insuficiente para cerrar pipeline reproducible de extremo a extremo en este sprint.

### Alcance que se arrastra

- Definición formal del formato de datos sintéticos ECG.
- Generación/carga de dataset sintético inicial.
- Preprocesado mínimo (normalización, ventanas).
- Entrenamiento baseline con métricas iniciales.
- Persistencia de artefactos (`modelo + métricas + configuración`).
- Flujo dockerizado y prueba simulador → API.
- Documentación de ejecución y evidencias.

## 7) Riesgos identificados al cierre

1. **Dependencia de datos reales del dispositivo**
   - Mitigación: iniciar Sprint 2 con dataset sintético controlado.

2. **Persistencia temporal no orientada a analítica**
   - Mitigación: mantener interfaz de almacenamiento desacoplada y planificar migración a backend temporal más adecuado.

3. **Falta de baseline ML temprano**
   - Mitigación: ejecutar #7 como prioridad P0/P1 al inicio del Sprint 2.

## 8) Plan de arranque propuesto para Sprint 2

### Prioridad alta (primera mitad del sprint)

1. Cerrar especificación de dataset sintético y generador reproducible.
2. Implementar preprocesado mínimo y script de entrenamiento baseline.
3. Guardar métricas y artefactos versionados para comparación entre iteraciones.

### Prioridad media (segunda mitad del sprint)

4. Integrar simulador de envío de datos sintéticos hacia endpoint `/api/v1/ecg`.
5. Registrar evidencias de trazabilidad (logs, muestras almacenadas y resultados).
6. Documentar pipeline end-to-end para su reutilización.

## 9) Definición de cierre del Sprint 1

Se considera Sprint 1 cerrado al haberse cumplido:

- Entregable backend inicial operativo (API REST v1).
- Base de pruebas funcionales para rutas críticas.
- Redacción del capítulo introductorio de memoria.
- Registro explícito del trabajo pendiente y su replanificación.
