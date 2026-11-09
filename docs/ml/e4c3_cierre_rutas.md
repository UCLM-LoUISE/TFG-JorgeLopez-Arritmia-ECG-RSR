# E4-C3 · Conservación original y corrección posterior de rutas

Cierre local del 09/11/2026 en `experiment/contextos-multiescala-e4c`, desde
`13f985903ed7378aa4e5237aa24f8dd2b0c87c3e`. Esta nota es posterior a la
campaña. No sustituye el protocolo, el piloto ni los recibos congelados.

## Identidades y alcance

El primer commit de conservación, **d34831632b9f230f57bc206ca972c1c717faa766**, guarda los 23
archivos públicos originales comprobados contra el ZIP. El commit posterior
que incorpora esta nota modifica exclusivamente `campaign_directory`, añade
`ml/tests/test_e4c3_campaign_directory.py` y documenta la corrección aquí.
La identidad posterior es recuperable con `git log --all --oneline --
docs/ml/e4c3_cierre_rutas.md`; su SHA completo figura también en el recibo
privado final. No se reescribe ningún commit anterior.

Paquete original conservado: `private/E4-C3_revision_tecnica_2026-11-09.zip`,
53.184.195 bytes, 118 entradas, SHA-256
`a5c721e18d187960e9989de4369dba8018d163678cdb38b5bb8ab5be115a7ec3`.
Los nuevos recibos, logs y copias previas están en
`private/e4c3-cierre-2026-11-09/`; no se incorporan a Git.

## Defecto y corrección

La función original comprobaba pertenencia antes de resolver `..`.
Una regresión contra la función real reprodujo el fallo en un repositorio
ficticio temporal: `private/e4c3-mitbih-completo/../../outside-campaign`
creaba una carpeta fuera del árbol autorizado. Nunca se utilizó el directorio
real de evidencias para reproducirlo.

La corrección inspecciona los componentes de la ruta antes de resolverlos,
rechazando enlaces simbólicos de destino, intermedios y colgantes, incluidos
los ocultos por `..`. Después exige que la ruta efectiva pertenezca al árbol
autorizado mediante componentes de `Path`, antes de cualquier `mkdir`.
Las rutas absolutas se aceptan si cumplen estas reglas; las relativas se
interpretan respecto del directorio de trabajo del proceso, como antes.
La ruta canónica, sus subcarpetas y un `..` legítimo dentro del árbol siguen
funcionando. No se incorporan dependencias ni cambios numéricos.

El destino de la campaña archivada se ha contrastado localmente: corresponde
a `private/e4c3-mitbih-completo` dentro del repositorio y ninguno de sus
ancestros es un enlace simbólico. No hay evidencia de que el defecto alterara
resultados. El arreglo no vuelve a preparar tensores, cargar pesos ni calcular
predicciones: solo valida un destino de escritura.

La validación presupone un sistema de archivos local sin sustituciones hostiles
concurrentes de componentes. No es una operación atómica basada en descriptores
de directorio frente a carreras entre comprobación y uso.

## Comprobaciones locales de este cierre

- Original: **130 pruebas artificiales** ejecutadas antes de editar fuentes.
- Regresión de escape: fallo esperado contra el original, con reproducción
  aislada y recibos; después, **139 pruebas artificiales** correctas en total,
  incluidas las nueve regresiones de rutas. No se suman los subconjuntos otra vez.
- ZIP: hash, CRC, rutas y tipos seguros antes de extracción, tamaños y hashes
  de sus 117 archivos manifestados; 23 fuentes públicas idénticas al original.
- SQLite original y copia lógica: contenido idéntico, con 5 metadatos,
  38.922 operaciones y 194.610 eventos; coincidencia con plan y JSONL.
- Auditor independiente original: **3.871.373 comprobaciones elementales**,
  cero errores. No son millones de pruebas unitarias.
- Fidelidad: 240 soportes históricos, igualdad exacta de tensores, clases,
  logits y scores; diferencias máximas cero. Las cuatro diferencias de
  representación de referencia ya documentadas conservan equivalencia
  semántica; no se reescribe el piloto.
- `summary.json`, `temporal.json` y `rows.jsonl`: recálculo desde predicciones
  archivadas idéntico byte a byte, en un destino nuevo.
- Presentación: 196 comprobaciones automáticas; inspección visual de las seis
  páginas del PDF, las nueve figuras, las tablas del resumen y los cuatro
  adjuntos de Teams. El HTML se abre en Chrome local a 1440 × 1200, con revisión
  visual de su primera sección; las 32 tablas y 892 filas se contrastan mediante
  otras 2.418 comprobaciones estructurales y numéricas. Sin defectos bloqueantes
  observados. No equivale a un estudio de usabilidad clínica ni a una
  comprobación visual exhaustiva de todas las secciones HTML, navegadores o
  condiciones de impresión.
- Frontend/backend: no se repiten sus suites; fuentes, dependencias y
  configuración permanecen intactas en este cierre. Sus pruebas anteriores
  son evidencia histórica de integración, separada de las pruebas actuales.

Se ejecuta `git diff --cached --check` antes de ambos commits, sin cambiar
su configuración ni omitir hooks. El original contiene dos espacios finales
cosméticos en `ml/scripts/e4c3_render_report.py:405` y `:406`: se conserva
expresamente el aviso del primer commit para no alterar sus bytes verificados.
El segundo diff debe quedar sin avisos. Ningún fallo funcional o de integridad
se acepta por esta excepción de preservación de formato original.

La campaña histórica conserva **38.922 ensembles / 116.766 intentos de
miembros**, incluidos seis ensembles de paridad. **Cero inferencias nuevas con
pesos entrenados en este cierre**; tampoco se decodifican señales ni se
deserializan checkpoints. Los hashes de los archivos autorizados sí se
contrastan. No se abre señal, anotación detallada ni predicción del test reservado.

## Sello científico original y recuperación aislada

`code_files()` sella fuentes y pruebas. El CLI corregido y el nuevo test hacen
que el árbol actual difiera legítimamente de `protocol.json:code_sha256`.
No se actualiza ese sello, `freeze-receipt.json`, el diario ni los hashes
históricos para hacer pasar el código posterior. No se ejecuta `freeze` ni `run`.

Para repetir las verificaciones originales:

1. Exportar el **primer commit de conservación** a una carpeta nueva y aislada,
   por ejemplo mediante `git archive d34831632b9f230f57bc206ca972c1c717faa766 | tar -x -C DESTINO_NUEVO`.
   No sustituir archivos en el árbol operativo ni usar checkout destructivo.
2. Copiar a esa carpeta las dependencias privadas originales autorizadas que
   enumera `protocol.json:files_sha256`, conservando rutas relativas, además de
   los archivos originales de campaña, análisis y presentación necesarios.
   Verificar sus hashes; no inventar fuentes ausentes ni usar enlaces para
   eludir controles. El ZIP excluye deliberadamente RAW y checkpoints y por sí
   solo no permite completar la auditoría de procedencia.
3. En el entorno original compatible, ejecutar únicamente los auditores
   `ml/scripts/e4c3_audit_results.py`, `e4c3_audit_pilot.py` y el verificador
   de presentación, indicando la copia aislada como raíz/campaña y destinos
   **nuevos** para los recibos. Los auditores comprueban hashes sin inferir.
4. Conservar el sello y las tolerancias originales. Una discrepancia real debe
   fallar; no eliminar verificaciones para conseguir un PASS.

El respaldo previo y la copia extraída del ZIP en el nuevo directorio de cierre
permiten contrastar de nuevo los 23 blobs originales. El inventario completo
queda en el recibo inicial y en el propio primer commit.
Se ha probado también la recuperación de sus fuentes mediante `git archive`
en `private/e4c3-cierre-2026-11-09/isolated-original-code/`: las 98 entradas de
`code_files()` coinciden exactamente con el sello original. Esta comprobación
recupera código, no sustituye la auditoría completa de los insumos privados.
El árbol corregido difiere del sello solo en el CLI y la nueva regresión,
como acredita `post-correction-seal.json`; no se ha debilitado la protección.

## Resultados y límites conservados

Validación pareada: 2.316 instantes, 2.043 N y 273 AFIB. Macro-F1 de
89,76 %, 91,44 % y 92,29 % para 5, 7 y 10 s. Siete segundos reduce los FN
de 27 a 26 y aumenta los FP de 50 a 61 frente a diez segundos. No se cambia
la opción inicial 10/10 ni ninguno de los cuatro perfiles web.

Entrenamiento y validación se analizan por separado. La validación ya se usó
durante el desarrollo; solo dos participantes aportan AFIB y ninguno de los
ocho contiene ambas clases binarias. Se transfieren los mismos pesos entrenados
con 10 s, sin reentrenamiento por duración ni fusión simultánea de escalas.
No se demuestra duración óptima, discriminación frente a todos los otros
ritmos, generalización independiente, validación clínica ni eficacia del
dispositivo. No se evalúa el test reservado ni adquisición física. Los tiempos
medidos de cómputo y la cronología ideal simulada no son latencia clínica.

La futura PR debe revisar el conjunto real respecto de `develop`: la referencia
local disponible aún incluye E4-B, E4-C1 y E4-C2 en el diff. El fetch actualizado
falla por autenticación HTTPS; comprobar la base remota y PR existentes antes
de publicar, sin presentar este conjunto como una entrega exclusiva de C3.
No se hace push, PR, merge ni se comienza otra etapa durante este cierre.
