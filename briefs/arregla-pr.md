# Arreglar un PR (el número y el head van en la nota del prompt)

Fallas conocidas de la CI de este repo: `cb l runbooks/ci -s rojo`.
Mira los jobs rojos del head ACTUAL (`gh pr checks`, logs). Si es inestable (falla y pasa con el mismo sha), relanza solo ese job y anótalo; si es real, arréglalo en la rama del PR con un commit chico (nada de --no-verify). Si choca con main, resuelve el conflicto. Si un VERIFY pidió cambios, corrige cada hallazgo de ese comentario.
No esperes la CI con la sesión abierta: termina tu turno; el vigía pide el VERIFY cuando la CI queda verde.
Entrega (≤6 líneas): causa, commit, estado de la CI. FIN-SESIÓN.
