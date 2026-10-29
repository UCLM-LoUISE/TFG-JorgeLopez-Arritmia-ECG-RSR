# Índice de actualización documental — 29/10/2026

Esta consolidación prepara la tutoría anunciada para el 29/10 hacia las 16:00 (Europe/Madrid). Revisa la lectura actual de los documentos aportados; no modifica experimentos ni convierte planes, propuestas o estados de Git locales en decisiones académicas o cierres remotos.

## Lectura actual

1. [Estado de IA de ritmos, resultados y decisión D02](estado_ia_ritmos_2026-10-29.md).
2. [Estado de plataforma, ECG propio y pendientes de cierre](../architecture/estado_plataforma_ecg_2026-10-29.md).
3. [Guía de ML actualizada](README.md), con las referencias de los recorridos ya implementados.

Fuera del repositorio, en la carpeta personal `TFG-planificacion-local`, se preparan `estado_actual_y_pendientes_tutoria_2026-10-29.md` y `consulta_tutoria_ia_ritmos_2026-10-29.md`. Esta última contiene un resumen breve, preguntas priorizadas y una ficha vacía para registrar respuestas reales. La consulta no se envía al tutor en esta intervención.

## Tratamiento de los documentos científicos aportados

Las adendas son editoriales, fechadas y separadas del cuerpo histórico; no cambian las reglas de los experimentos. La guía README sí actualiza sus afirmaciones vivas que habían quedado obsoletas. Las fuentes ligadas por hash se conservan completas y su evolución se explica desde estos índices.

| Documento | Lectura vigente / tratamiento |
|---|---|
| [README](README.md) | Actualizado: dataset/modelos existentes, integración #141–#143 y separación de decisiones pendientes |
| [Auditoría Sprint 01](auditoria_sprint_01.md) | Adenda: auditoría histórica de latidos; no extrapolar a ritmos ni volver a ejecutar notebooks |
| [Protocolo experimental de latidos](protocolo_experimental.md) | Adenda de alcance: #85 se conserva; ritmos tiene protocolo propio. Metodología histórica intacta |
| [#85](issue_85_modelos_clasicos_ecg.md) | Adenda: experimento de latidos congelado; los estados de publicación del informe son de aquella fecha |
| [#86](issue_86_auditoria_mitbih_original.md) | Adenda: auditoría de procedencia histórica; no autorización de nueva consulta de test |
| [#92](issue_92_protocolo_ritmos_ecg.md) | Original íntegro por SHA fijado en construcción/manifiestos. Su «ningún modelo entrenado» describe la fecha inicial; evolución en estado IA |
| [#95](issue_95_candidatos_entorno_ritmos.md) | Original íntegro por SHA; selección y presupuesto históricos, no saldo ni autorización actual |
| [#102](issue_102_auditoria_alcance_ritmos.md) | Original íntegro por SHA; N/AFIB sigue siendo el problema principal, sin clases adicionales nuevas |
| [#103](issue_103_dataset_desarrollo_ritmos.md) | Original íntegro por SHA; Fase B completada y selección 10 s ya realizada. No reabrir comparación de duración |
| [CSV cobertura #103](issue_103_cobertura_desarrollo.csv) | Evidencia numérica inmutable; no recalculada ni editada |
| [#104](issue_104_preparacion_perfiles_ecg.md) | Original íntegro por SHA; preparación científica identidad y perfiles conservados. Filtro visual posterior en #143 |
| [#105](issue_105_metodos_publicados_comparacion_propia.md) | Original íntegro por SHA; métodos seleccionados y pregunta incremental RR pendiente. La errata editorial `Issue rgb(111, 101, 148)` del título se identifica aquí como #105, sin cambiar la fuente congelada |
| [#106](issue_106_generacion_ecg_sintetica.md) | Adenda: McSharry reducido elegido para TECHNICAL_TESTS; implementación #144 no acreditada por fixtures |
| [#109](issue_109_referencias_iniciales_cierre.md) | Original íntegro por SHA; Dummy/RF históricos se reutilizan sin nuevos fits |
| [#120](issue_120_preregistro_evaluacion_reproducible.md) | Adenda: infraestructura aplicada por campañas posteriores; no autoriza reservas nuevas |
| [#121](issue_121_xqrs_viabilidad_rr.md) | Adenda: investigación terminada con gate de calidad FAIL, G1 suspendido; no borrar resultados negativos |
| [#123](issue_123_fcn_inicial_ritmos.md) | Adenda: seed42/época14 conservada para integración; continuidad y controles en #139 |
| [#125](issue_125_replay_mitbih_anotaciones.md) | Adenda: adaptador inicial complementado por consumidor y web posteriores; separar referencia de entrada |
| [#126](issue_126_tst_zerveas_topologia_recursos.md) | Adenda: smoke técnico histórico; el fit TST se documenta en #137 |
| [#127](issue_127_svm_rbf_lightgbm_g2.md) | Adenda: las dos ejecuciones B1 de SVM/LightGBM están completadas; la cabecera de Fase A es histórica |
| [#136](issue_136_bilstm_tcn_ritmos.md) | Adenda: TCN COMPLETED y BiLSTM FAILED con evidencia conservada; aceptación de alcance distinta del éxito del intento |
| [#137](issue_137_tst_zerveas_ritmos.md) | Adenda: TST COMPLETED, resultados adversos y puntuaciones saturadas conservados |
| [#138](issue_138_andreotti_resnet_ritmos.md) | Adenda: Andreotti INTERRUPTED, resultado parcial; no se inventa continuación ni recarga final |
| [#139](issue_139_finalistas_estabilidad_freeze.md) | Original íntegro por objetos D01/§22 aceptados. Seeds43/44 y cinco controles completos; D01 limitado a integración posterior no resuelve D02 ni FREEZE_BLOCKED |

En particular, #139 contiene etapas anteriores que hablan de diferimiento o aceptación pendientes; sus decisiones posteriores y la separación técnica documentada en #142 se explican en el estado IA. No se reescribe el manifiesto aceptado para actualizar una cabecera.

## Plataforma y planificación

Se incorporan avisos de continuidad a siete informes de plataforma: [#141](../architecture/issue_141_consumidor_analitico.md), [#142](../architecture/issue_142_inferencia_replay_dos_fuentes.md), [#143](../architecture/issue_143_filtro_visual_fc_perfiles.md), [fidelidad de Directo](../architecture/ecg_directo_fidelidad_visual.md), [biblioteca MIT-BIH](../architecture/mitbih_biblioteca_48_visor_seguro.md), [demostración FCN](../architecture/mitbih_demostracion_fcn_local.md) y [estimación inicial R-R](../architecture/estimacion_rr_pulso_experimental.md). Se conservan sus cuerpos anteriores, resultados y procedencia de pruebas. La biblioteca de desarrollo no depende de la antigua renovación diaria de lectura, según el cambio documentado; eso no habilita inferencia entrenada sin GO.

Las [decisiones de tutoría del 06/10](../architecture/decisiones_post_tutoria_2026-10-06.md) y la [política temporal](../architecture/temporal_policy_10s_nonoverlap_v1.md) permanecen íntegras. La actualidad se explica sin modificar su identidad ni fabricar nuevas aprobaciones. Cinco colores contextuales de reposo no equivalen a zonas deportivas basadas en FC máxima, y los eventos provisionales del visor no se denominan ondas R acreditadas.

En la planificación personal se actualizan los 22 Markdown aportados mediante prefijos de continuidad, con actualización sustantiva en `contexto_actual_tfg.md` y `planificacionFinalTFG.md`. Se conservan literalmente los cuerpos previos. El JSON `registro_transferencia_2026-10-17.json` mantiene su contenido y fecha históricos. El registro de esta intervención es independiente. No se declara una nueva revisión de LaTeX/Overleaf ni se consideran terminados C5–C8 por existir informes técnicos.

El corte nominal S10 del 25/10 no se amplía retroactivamente. Horas humanas reales: NO_REPORTADAS en la consolidación disponible; no se sustituyen por 60 h planificadas, duración de sesiones, tiempo máquina o fechas Git. #140 y #144 requieren resolución de alcance/condiciones; #145 requiere consolidación y aceptación propias, sin convertir C5/C6 en gates técnicos.

## Verificaciones de esta intervención

- Base local de trabajo: rama `fix/ecg-directo-trazado-y-ruido`, HEAD `6a00a9f7b229766ca30100e9a3176809d15b368e`; limpia antes de documentar. `develop` y `origin/develop` locales en `1b766aa01758b7a3685e2f912016f37d31e6d076`.
- Comparación de cuerpos históricos con respaldos, comprobación de enlaces añadidos y revisión del diff/whitespace documental. Estas comprobaciones no se presentan como pruebas nuevas de software o ciencia.
- Informes de pruebas previas conservados con su fecha y versión. C142 sigue 4/4, 8/8 y AFIB→N; el candidato de eventos sigue NOT_PROMOTED.
- Un intento de lectura de issues mediante el conector GitHub devolvió HTTP 422 por repositorio no accesible/inexistente para la cuenta conectada. No se acreditan estado actual de PR, checks, mergeabilidad ni cierre de issues/milestone. Sin operaciones remotas de escritura.
- Solo documentación: sin entrenamiento, inferencia, amplitudes, test, adquisición, flasheo, modificación de código, staging, commit, push o envío al tutor. Checkpoints, normalizadores, configuraciones, splits, ledger y autorizaciones permanecen intactos.

Las copias anteriores, hashes e inventarios de comparación se guardan localmente en el paquete privado de documentación del 29/10 y se excluyen de publicación. Los resultados presentes en los informes no se vuelven a calcular para esta actualización. La próxima modificación de estado académico debe incorporar una decisión auténtica después de la tutoría.
