---
name: app-bugfix
description: Arregla un bug o crash de una app Android (Kotlin o Java) de la forma obligatoria - causa raíz y no síntoma (stack trace de Play Console, ANR, reporte de un tester o del QA), la lógica extraída a una clase pura testeable, un test de regresión que falla con el comportamiento viejo y pasa con el nuevo, verificación en el teléfono si se puede, y registro en PROGRESO.md. Si el repo tiene su propio skill bugfix (.claude/skills/bugfix), sus reglas mandan. Úsalo para "arregla este crash", "no funciona X", un stack trace pegado, un bug del QA o de los testers de la prueba cerrada, o cuando otro skill pida corregir la causa raíz.
---

# Arreglar un bug (app-bugfix)

**Primero:** si el repo tiene `.claude/skills/bugfix/SKILL.md` o una "Bug Fix Rule" en `CLAUDE.md`, leerlos y seguir
esas reglas (p. ej. Bible Versions: JUnit 4 sin Mockito ni Robolectric, Java). Lo de abajo es el procedimiento general.

## 1. Causa raíz, no síntoma
- Leer cada frame del stack trace que esté en el paquete de la app, y el código que **produce** los datos implicados
  (dónde se carga la lista, no solo dónde se lee).
- Preguntarse "¿en qué estado real pasa esto?" y confirmarlo en el código: preferencias, idioma, datos vacíos o
  viejos, proceso muerto y restaurado, rotación, hilos, permisos negados, versión de Android, fabricante.
- Buscar bugs hermanos en el mismo camino (estado viejo, valores centinela, nulos, `NO_POSITION`) y arreglarlos juntos.
- **Controles tapados por la barra de navegación** (error recurrente; `~/.claude/skills/app-build/references/barras-sistema.md`): no se arregla solo la pantalla reportada. Se corrige el mecanismo de insets para que cubra **todas** las pantallas por defecto, con el test de la regla y el test guardián, y se verifica en Android 15+ con navegación de 3 botones.
- Explicar la causa al usuario antes o junto con el arreglo.

## 2. Hacer la lógica testeable
- Tests de JVM (los del proyecto: JUnit 4/5, con o sin Mockito según lo que ya use). Las clases de Android
  (`Context`, `View`, `Fragment`) fallan con "Stub!" en la JVM.
- Sacar la decisión del Activity/Fragment/Composable/ViewModel/Adapter a una clase pequeña sin Android, en el mismo
  paquete (Kotlin en proyectos Kotlin o híbridos; Java en proyectos solo Java).
- Las dependencias como una interfaz mínima (o una lambda) que el llamador pasa. La clase de Android queda delgada.

## 3. Test de regresión
- `app/src/test/<mismo paquete>/<Clase>Test.(kt|java)`. Comentario de clase: la excepción, el frame, la causa raíz y
  el escenario real.
- Un test que reproduce el escenario exacto con datos realistas, más bordes: vacío, faltantes, orden, estado viejo.
- Nombres: `queHace_cuandoCondicion` (o el estilo del repo).

## 4. Probar que el test atrapa el bug
- Correr solo el test nuevo: `./gradlew :app:testDebugUnitTest --tests '*<Clase>Test'`.
- Reintroducir el comportamiento viejo en la clase extraída (copia de respaldo en el scratchpad), ver el test en
  **rojo**, restaurar y ver verde. Si el código viejo no se puede expresar en la clase nueva, decirlo y reproducir en
  el teléfono.

## 5. Verificar
- Suite completa de unit tests en verde; compilar el debug si cambió código fuera de la clase testeada.
- Teléfono conectado y bug reproducible: reproducir en el build viejo, verificar el arreglo (reglas de "Device testing"
  del `CLAUDE.md`; respaldar y restaurar los datos que se toquen). Si hay flujo Maestro de esa pantalla, correrlo.
- Crash de release (R8): probar también el release minificado.
- Respetar los fines de línea de cada archivo.

## 6. Informar y registrar
- Causa raíz, qué cambió, tests agregados (y que fallan con lo viejo), resultados, lo que no se verificó.
- `python ~/.claude/skills/app-orchestrate/scripts/progress.py note <carpeta de la app> bugfix "<causa raíz> → <arreglo>, test <Clase>Test"`
  (ciclo `bugfix`; si `PROGRESO.md` no existe, se omite).
- Commit solo si el usuario lo pide. El arreglo llega a los usuarios con `app-release`.
