El orden y las dependencias los lleva **`app-orchestrate`** (`/app-orchestrate <App>`): sabe qué sigue y lo anota en `PROGRESO.md`.

| Paso | Skill | Necesita | Deja |
|---|---|---|---|
| 1 | `app-architect` (solo si hay un feature complejo) | init | decisión de arquitectura + ADRs |
| 2 | `app-design` | init | diseño en Claude Design (`design/`) |
| 3 | `app-build` | diseño | app completa con tests, Maestro y QA |
| 4 | `app-website` (pasos 1b y 5b) | app terminada | privacidad, términos, licencias y Acerca de en la app |
| 5 | `app-orchestrate` (capturas) | app terminada | `Images/screens/<idioma>/phone|tablet/light|dark/` |
| 6 | `play-feature-graphic` | capturas | imagen destacada y la paleta/logo de marca |
| 7 | `play-screenshots` | capturas + gráfico | capturas con texto de la ficha |
| 8 | `promo-video` → `promo-ad` (opcionales) | app + gráfico | video y anuncio |
| 9 | `app-website` (sitio) | legal + capturas + gráfico | web en el subdominio, URL de privacidad |
| 10 | `play-launch` | web + capturas con texto | app creada en Play, prueba cerrada (14 días) |
| 11 | `play-production-access` | 14 días, 12 testers | respuestas del formulario de producción |
| 12 | `play-launch` / `app-release` | acceso aprobado | producción; luego versiones nuevas |
