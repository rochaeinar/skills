---
name: app-architect
description: Análisis de arquitectura e infraestructura de un feature complicado de una app móvil (Android por defecto) ANTES de diseñar o programar - hardware y conectividad (Bluetooth, BLE, HID, USB, NFC, cámara, sensores, GPS), trabajo en segundo plano (WorkManager, servicios en primer plano, alarmas, Doze), sincronización y modo sin conexión, base de datos y migraciones, rendimiento y memoria, pagos y suscripciones, IA en el dispositivo, notificaciones, permisos y políticas de Google Play. Dos modos - descubrimiento (la necesidad cruda, 2-3 opciones reales y un spike) y diseño (cajas, flujos, opción más simple que funciona, revisión de robustez, ADRs). Escribe docs/architecture/<feature>.md y docs/adr/NNNN-*.md en el repo de la app. Úsalo cuando pidan "app-architect", "cómo resolvemos <feature>", "arquitectura de esto", "es posible hacer X en Android", "analiza la infraestructura antes de programar" o cuando app-orchestrate llegue a la etapa arquitectura o a un ciclo feature.
---

# Arquitectura de features complejos (móvil)

Chat en español corto y claro, con ejemplos concretos. El documento y los ADRs en español (o en el idioma del
`CLAUDE.md` del repo). Se usa **antes** de `app-design` (si cambia lo que es posible mostrar) o antes de `app-build`
(si el diseño ya existe).

## Cuándo hace falta (si no, decirlo en una línea y no hacerlo)

Un feature que tiene al menos uno de: hardware o conexión con otro equipo · trabajo que sigue con la app cerrada ·
sincronización o sin conexión · datos grandes o migraciones con datos de usuarios · pagos/suscripciones/anuncios ·
IA o procesamiento pesado en el dispositivo · permisos restringidos o declaraciones de Play · un requisito de
rendimiento (arranque, lista de 50 000 filas, batería) · algo que el equipo no hizo nunca.

## Modos

| Modo | Cuándo | Entrada | Salida |
|---|---|---|---|
| `--descubrimiento` | Arquitectura desconocida, antes del diseño | La necesidad cruda (texto o pedido) | `docs/architecture/<feature>.md` (Modo: descubrimiento): límites, 2-3 opciones, dirección recomendada, spike |
| diseño (por defecto) | Con el diseño o los requisitos claros | Diseño (`design/`) o requisitos | `docs/architecture/<feature>.md` (Modo: diseño) + ADRs |

## Reglas que no se negocian

1. **Cero supuestos.** Cada afirmación con evidencia: `archivo:línea`, salida de un comando, documentación oficial con
   URL y fecha (developer.android.com, políticas de Play, la doc de la librería **en la versión del
   `libs.versions.toml`/`build.gradle`**). Sin evidencia: **NO VERIFICADO** y cómo verificarlo.
2. **Leer antes de diseñar**: el código que toca el feature, `CLAUDE.md`, `app.json` (librerías propias), ADRs previos.
3. **Lo más simple que funciona**, en este orden: código existente → una API de Android/Jetpack ya incluida → una
   librería propia (`data-access`, `RestLog4Android`, `synchronizer`, `custom-ads`) → una pequeña extensión → algo
   nuevo. Una librería externa nueva o algo de pago es **una pregunta** con opciones (licencia, tamaño, mantenimiento,
   costo) y la recomendada; en modo automático solo vale lo aprobado al principio.
4. **Capas claras**: dominio sin Android; casos de uso; puertos (interfaces) con su adaptador real y su **doble real**
   para probar sin el hardware (ver `app-build/references/dobles-reales.md`); UI solo compone.
5. **Las restricciones de la plataforma mandan**: versión mínima y `targetSdk` vigente, Doze y límites de segundo
   plano, tipos de servicio en primer plano y su declaración en Play, permisos en tiempo de uso, Android 14+/15+
   (edge-to-edge, 16 KB), fabricantes que matan procesos (Samsung, Xiaomi). Revisar **en línea** la política vigente.
6. **Esperar que el primer intento falle**: lo más riesgoso → spike (qué, dónde, tiempo máximo, resultado que decide),
   en el teléfono de prueba si es hardware. Cambios reversibles y aditivos (migraciones que no pierden datos).
7. **2-3 opciones reales como máximo**; si una gana claro, decirlo en una línea.

## Proceso

1. **Necesidad** en 2 líneas y los resultados esperados (qué ve el usuario, qué tiene que ser cierto).
2. **Contexto y límites**: minSdk/targetSdk, librerías del proyecto, dispositivos de prueba (`app.json`
   `test_devices`), políticas de Play aplicables, sin conexión, batería, privacidad (qué datos salen del teléfono).
3. **Cajas y flujos** (Mermaid): componentes (pantalla/ViewModel, casos de uso, repositorio, base local, worker o
   servicio, hardware/otro equipo, red) y el flujo clave hoy → propuesto (secuencia para lo asíncrono o concurrente:
   reconexión, proceso muerto, rotación).
4. **Opciones**: tabla con cómo, pros, contras, esfuerzo, reversible, impacto en batería/permisos/Play, y cómo se prueba.
5. **Recomendación** en un párrafo.
6. **Revisión de robustez** (una línea cada una; "n/a — por qué" vale): seguridad (MASVS rápido: almacenamiento, red,
   componentes exportados), datos (migración, idempotencia, duplicados), fallos y qué ve el usuario (sin permiso, sin
   conexión, Bluetooth apagado, proceso muerto), operación (logs con RestLog sin datos sensibles), verificación (qué
   tests y flujos Maestro lo prueban con el doble real), una **prueba de aptitud** (un test que protege la propiedad
   clave), capacidad (datos grandes, batería) y políticas de Play (declaraciones que hará falta llenar en `play-launch`).
7. **Preguntas** que las fuentes no responden: con `AskUserQuestion`, la recomendada primero, siempre "Decidir después
   (supuesto: …)". Cada respuesta al registro de decisiones del documento y a `PROGRESO.md` (`decide`).
8. **ADRs**: uno por decisión de arquitectura (`docs/adr/NNNN-<slug>.md`, número siguiente; estado Aceptado cuando el
   usuario está de acuerdo).
9. **Entrega para los siguientes skills**: qué pantallas o estados nuevos necesita `app-design` (permisos, errores,
   reconexión), qué puertos/dobles/tareas necesita `app-build`, qué declaraciones necesita `play-launch`.
10. **Auto-control**: cada caja existe o está planeada; cada afirmación tiene evidencia o NO VERIFICADO; la opción
    recomendada cumple cada resultado esperado.

## Modos de velocidad (de app-orchestrate)

- **fast**: una tabla de opciones, recomendación y robustez; spike solo si el riesgo es de hardware o de política.
- **ultra**: solo si el feature es imposible de implementar sin decidir antes; una opción, sin spike, decisión como
  `decide --by auto` para revisar.

## Modo revisar

El documento existe → subir `Versión`, línea en el registro de cambios, actualizar solo lo que el motivo exige; avisar
qué etapas quedan viejas (`progress.py reopen <carpeta> diseno` o `implementacion` si cambia lo que hacen).

## Progreso e idempotencia

Cumple `~/.claude/skills/app-orchestrate/references/contrato.md`: etapa `arquitectura` (o ciclo `feature`), `begin` /
`note` / `decide` / `done` en `PROGRESO.md`. Si el documento del feature existe y el código y el pedido no cambiaron,
decirlo y no rehacerlo.
