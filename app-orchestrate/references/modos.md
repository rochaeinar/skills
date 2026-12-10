# Modos: velocidad y automático

Son dos ejes independientes: **velocidad** (estándar · fast · ultra) y **automático** (sí/no). Se guardan en
`PROGRESO.md` (`progress.py set <carpeta> mode fast`) y cada skill lanzado recibe ambos en su pedido
("modo fast, automático: no preguntes").

## Velocidad

| | Estándar | Fast | Ultra fast |
|---|---|---|---|
| Para qué | La calidad completa de cada skill (lo de hoy) | Lo mismo en menos horas | Una app simple en revisión de Play en horas |
| Paralelo | No: una etapa a la vez | Sí: etapas sin dependencia entre sí, agentes + scripts en segundo plano | Sí, al máximo |
| `app-design` | Todo: teléfono/tablet, vertical/horizontal, claro/oscuro, estrés de idiomas | Teléfono y tablet vertical, claro/oscuro; horizontal solo donde cambia el layout | Sistema de diseño + pantallas del flujo principal, teléfono vertical claro/oscuro |
| `app-build` unit tests | Toda la lógica que lo merece | Solo lógica crítica (dinero, datos del usuario, cálculos, estados complejos, parsers) | Solo la lógica cuyo error pierde datos o rompe la app |
| `app-build` Maestro | Todas las pantallas + núcleo + horizontal/tablet/RTL | Un flujo de humo por pantalla + núcleo | Un flujo del camino principal (el mismo que hace las capturas) |
| `app-build` QA | Completo, monkey 10 000, MASVS | Monkey 3 000, MASVS, release minificado | Release minificado + monkey 1 000 + lista de Play |
| Idiomas | Los del diseño (hasta 30) | en + es primero; el resto en segundo plano al final | en + es |
| `video` | Sí (aprobado) | Sí, en paralelo | No (se puede hacer después) |
| `anuncio` | Si hay `custom-ads` | Si hay `custom-ads` | No |
| `web` | Diseño aprobado por el usuario | Diseño automático, el usuario ve la vista previa | Diseño automático desde la plantilla, producción al final |
| Capturas | Teléfono + tablet, claro y oscuro, cada idioma | Teléfono + tablet, claro y oscuro, en + es | Teléfono, claro, en + es |
| Review/QA final | Completo | Completo pero sin repetir lo que ya pasó | Lo crítico (crash, firma, políticas) |

Lo que **nunca** se recorta en ningún modo: firma correcta, release minificado probado, políticas de Google con fuente,
datos de seguridad verdaderos, privacidad publicada, sin datos personales en capturas, secretos fuera del repo.

## Automático (`--auto`)

Objetivo: **todas las preguntas al principio**, después Claude sigue solo durante horas sin volver a preguntar.

### 1. Cuestionario único (una sola sesión de preguntas, con `AskUserQuestion`, 4 por vez)
Juntar las preguntas iniciales de **todas** las etapas que van a correr (cada skill las tiene en su fase de
preguntas) y quitar las que ya responde `app.json` o el código. Siempre:

1. **App**: nombre, marca/paquete, idea o texto fuente, idiomas, público y edad, contacto público (correo de la ficha).
2. **Diseño**: ícono (ruta), paleta (mantener / 3 propuestas desde el ícono), tono, alcance, mejoras propuestas (lista
   con recomendación) — requiere que `app-design` haya hecho antes su análisis (fases 1-2, sin preguntar).
3. **Implementación**: lenguaje, librerías propias (`synchronizer`, `custom-ads`), rama y commits, dispositivos
   permitidos, riesgos de políticas con su solución elegida (de `app-build` fases 1-2).
4. **Librerías y servicios** (regla: cambiar o agregar una librería, o algo de pago, requiere aprobación aquí): una
   tabla por necesidad con 2-3 opciones (qué es, licencia, costo, pros, contras) y la recomendada; el usuario elige.
   Lo que no esté aprobado aquí no se agrega después: se resuelve con lo aprobado o queda `todo --owner user`.
5. **Pagos**: presupuesto del video (ElevenLabs, fal.ai; por defecto $20), dominio si hace falta. Tope total. Antes de
   preguntar, `py ~/.claude/skills/promo-video/scripts/accounts.py --budget <$>`: claves, suscripción y saldo; con eso
   se ofrece «con IA / IA parcial / sin IA (costo $0) / recargar y posponer». Formato: solo vertical (no se pregunta; horizontal solo si el usuario lo pide).
6. **Web**: subdominio y cuenta (de `app.json`), aprobar el diseño automáticamente (sí en auto).
7. **Play**: perfil/cuenta, lista de testers (grupo de Google), correo IARC, países, precio (gratis), si la
   producción queda preaprobada el día 14 con criterios.
8. **Commits/push**: commits locales por etapa (recomendado) / también push.

Cada respuesta: `progress.py decide <carpeta> "<pregunta>: <respuesta>" --by user`.

### 2. Lo que solo el usuario puede hacer, juntado
Pedirlo todo **al principio** para no frenar a mitad de la noche: iniciar sesión en el navegador dedicado de Play
(`console.py open --profile <p>`), tokens que falten (Cloudflare, YouTube, Bitbucket: cada `SETUP.md`), contraseña de
la clave en su ventana (app-init), teléfono conectado y desbloqueado. Lo que quede para después (PEPK en
`play-ejecutar`, aprobar la página de revisión de `play-launch`) se avisa con la hora estimada en que se pedirá.

### 3. Ejecución
- Sin preguntas: las dudas se deciden con lo más conservador y coherente con lo aprobado → `decide --by auto`.
- Las pausas de aprobación de cada skill se convierten en "revisar después" (`todo --owner user`), **salvo**: la
  revisión de Play (`play-revision`, la exige `play-launch`), producción y DNS de la web (si no se preaprobaron),
  cualquier gasto fuera del presupuesto y cualquier acción sin vuelta atrás no aprobada en el cuestionario.
- Cafecito `hold` renovado en cada etapa; `/loop` sin intervalo para seguir entre vueltas.
- Informe final: qué se hizo, decisiones automáticas a revisar (lista de `D-xxx`), pendientes del usuario.

### Ejemplo de tiempos (ultra + automático, app simple de 4-6 pantallas)
Cuestionario 15-20 min → diseño 1 h → implementación 2-3 h → legal + capturas + gráfico + capturas con texto + web en
paralelo ~1 h → play-generar 30 min → revisión del usuario → ejecución 30 min. **En revisión de Google en ~6 h**; la
prueba cerrada de 14 días la impone Google.
