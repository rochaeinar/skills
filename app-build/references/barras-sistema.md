# Barras del sistema: nada debajo de la barra de navegación (obligatorio)

**Error recurrente.** Pantallas implementadas con botones, listas o paneles debajo de la barra de navegación de Android (3 botones o gestos). Pasó en mapas, lectura paralela y editor de imágenes de Biblia AIO (Galaxy S26 Ultra, Android 17), y en otras apps. Las pantallas se ven bien en el teléfono de prueba con gestos y Android 12–14, y se rompen en Android 15+ con 3 botones.

## Por qué pasa
- `targetSdk` 35+ en Android 15: **edge-to-edge obligatorio**; la app dibuja detrás de la barra de estado y la de navegación.
- `targetSdk` 36 en Android 16+: `windowOptOutEdgeToEdgeEnforcement` **ya no se respeta**. No hay forma de salir.
- La barra de 3 botones mide ~48 dp; la de gestos ~16–24 dp. En horizontal, la de 3 botones puede estar **a un costado** (izquierda o derecha); el recorte de la cámara también.
- Un mecanismo que da el espacio solo a algunas pantallas (un `id` especial, una lista de vistas) deja fuera a toda pantalla nueva que no lo conoce.

## Regla
Toda pantalla, diálogo a pantalla completa, bottom sheet y panel inferior respeta los insets de `systemBars()` + `displayCutout()` (y `ime()` donde hay campos):
- abajo y a los costados: ningún control, último ítem de lista ni panel fijo queda tapado;
- arriba: la barra superior no queda debajo de la barra de estado ni del recorte;
- los fondos y mapas **pueden** ir detrás de las barras (edge-to-edge bien hecho), los controles **no**.

## Diseño (app-design)
- Cada pantalla dibuja la barra de navegación del sistema (3 botones) en el cuadro de teléfono y la zona segura anotada; en horizontal, la barra al costado.
- Los elementos fijos abajo (reproductor, FAB, barra de acciones, controles de un mapa, botones Anterior/Siguiente) se anotan "por encima del inset inferior" con su margen.
- Lista de control por pantalla: "¿algo interactivo dentro de la zona de la barra de navegación (vertical y horizontal)?" debe ser **no**.

## Implementación (app-build, app-bugfix)
- **Un solo mecanismo por defecto para todas las pantallas, sin opt-in.** Una pantalla nueva recibe el espacio sin hacer nada; solo puede elegir *dónde* va (raíz por defecto, o una vista concreta).
  - Vistas/XML: un listener de insets en la actividad o en el fragmento base que aplica padding a la raíz de la pantalla (guardando su padding original en un tag para no sumarlo dos veces) o el margen de una vista elegida. `ViewCompat.setOnApplyWindowInsetsListener` + `WindowInsetsCompat.Type.systemBars() | displayCutout()`.
  - Compose: `enableEdgeToEdge()` en la actividad, `Scaffold` con `contentWindowInsets`, y `Modifier.windowInsetsPadding(WindowInsets.safeDrawing)` / `navigationBarsPadding()` en lo que está fijo abajo. Nunca un `Box` de pantalla completa sin insets.
  - RecyclerView/LazyColumn que llegan al borde: `clipToPadding=false` + padding inferior = inset, para que el último ítem se pueda subir por encima de la barra.
- La decisión (qué padding/margen va dónde) en una clase pura testeable.

## Unit tests (obligatorios)
1. **Test de la regla** (JVM): con una barra de 3 botones (p. ej. 135 px abajo) una pantalla sin vista especial recibe ese padding abajo; con la barra al costado (horizontal) va al costado; el padding propio del layout se conserva y no se suma dos veces.
2. **Test guardián** (JVM, lee el código fuente como los tests de arquitectura): todas las pantallas pasan por el mecanismo, p. ej. el fragmento base lo aplica en `onViewCreated` y ninguna subclase lo sobrescribe sin llamar a `super`; o en Compose, ninguna pantalla raíz se arma fuera del `Scaffold`/contenedor con insets.
3. Al corregir un caso, el test debe fallar con el código viejo (regla de app-bugfix).

## Maestro y dispositivos (automatización)
- Al menos un dispositivo de la corrida con **Android 15+ y navegación de 3 botones** (`adb shell settings get secure navigation_mode` → `0`). En un emulador se cambia con `adb shell cmd overlay enable com.android.internal.systemui.navbar.threebutton`; en un teléfono real se pide al usuario.
- Cada flujo **toca el control más bajo** de su pantalla (Siguiente, Play, el último ítem tras scroll): si está bajo la barra, el toque cae en la barra y el flujo falla.
- Chequeo de límites (sin capturas que se guarden): `uiautomator dump` → el `bounds` inferior de cada control clickeable ≤ el borde superior de la barra (`dumpsys window` → `InsetsSource type=navigationBars frame=[…]`). En horizontal, ningún control dentro de la franja lateral.

## QA (antes de dar por terminado o de un release)
- Recorrer **todas** las pantallas en Android 15+ con 3 botones, en vertical y horizontal, y con gestos.
- También diálogos, bottom sheets, teclado abierto y el reproductor o barra flotante abiertos.
- Cualquier control tapado es un bug bloqueante de producción.
