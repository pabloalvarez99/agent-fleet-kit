# Memoria de la flota

Punto de entrada para personas y agentes. `cb` imprime esta nota.

## Empresas y proyectos
| Empresa | Proyecto | Código | Ficha |
|---|---|---|---|
| Acme | app | `~/src/acme-app` | [[empresas/acme/proyectos/app/ficha]] |
| Globex | mercado | `~/src/globex-mercado` | [[empresas/globex/proyectos/mercado/ficha]] |

## Carpetas
- `empresas/<empresa>/`: `ficha`, `proyectos/<p>/{ficha, estado, decisiones/, runbooks/, docs/, lecciones/}`, `bitacora/<AAAA-MM>/`
- `transversal/`: lo que vale para todas las empresas (`infra/`, `reglas-agentes/`, `decisiones/`, `lecciones/`, `bitacora/`)
- `personal/` · `archivo/` (lo obsoleto: no sale en las búsquedas sin `-a`)

## Cómo se usa
`cb q "pregunta"` (≤5 fragmentos) · `cb b <tema>` · `cb l <nota> -s <sección>` · `cb p <proyecto>` · `cb ctx` (paquete de arranque)
`cb g <carpeta>/<nombre> "Título" < cuerpo` (guarda y hace commit) · `cb e …/estado < cuerpo` · `cb lec "regla"` (tras un error)

Los secretos no van en las notas: `cb g` y `cb lec` rechazan un texto que traiga uno.
