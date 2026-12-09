---
name: explain
description: Explains or summarizes anything in very few, very simple words, in Spanish by default, so it is understood in one read. With no argument it explains the last answer (or last sentence) in 1-2 short lines. With an argument it explains a term ("/explain PEPK"), a pasted text or paragraph, or a file path (a whole page summarized in two lines). Use for "/explain", "explícame eso", "en palabras simples", "resume esto", "no entendí", "qué significa X". Supports --en for English, --example to add one example and --more for up to 5 lines.
---

# Explain

Goal: the user understands in **one read**. Short, plain, concrete.

## Input

`$ARGUMENTS`

| Argument | What to explain |
|---|---|
| (empty) | Your own previous answer in this conversation (or its last sentence if it was one idea) |
| A term or acronym (`PEPK`, `R8`, `Doze`) | What it is and what it is for here |
| A text / paragraph | Its meaning |
| A file path | The file's content (read it first) |
| A question ("¿por qué un doble real?") | The answer, same style |

Flags: `--en` English; `--example` add one concrete example; `--more` up to 5 lines.

## Output rules

1. **Spanish by default.** Plain words a non-specialist understands.
2. **1–2 lines** (a whole page → still 2 lines). Max ~35 words unless `--more`.
3. Start with the idea, no preamble ("Esto significa…" is not needed).
4. **No jargon.** If a technical word is unavoidable, add a 2–4 word gloss in parentheses.
5. Concrete over abstract: "si la app se cierra a mitad de la copia, al volver sigue donde quedó" beats "operación idempotente y reanudable".
6. An example only with `--example`, or when the idea is impossible without one; one line, real names from the current project.
7. No headings, no lists, no tables, no follow-up offers.

## Examples

- `/explain PEPK` → "Es la herramienta de Google que cifra tu clave de firma para subirla a Play sin que nadie más la vea."
- `/explain PROGRESO.md` → "Es la libreta de la app: dice qué está hecho, qué sigue y qué falta de ti, para retomar sin perder nada."
- `/explain` (after a long answer about stale stages) → "Como rehiciste las capturas, el gráfico y la web quedaron viejos y se rehacen solo en lo que cambió."
