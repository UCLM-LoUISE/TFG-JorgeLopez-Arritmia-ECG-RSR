# Política temporal común de ventanas de 10 s — revisión 1.0.0

**Fecha de formalización:** 25/10/2026, por encargo documental de #139.
**Estado:** SPECIFIED_PENDING_AUTHOR_REVIEW. Es una especificación nueva,
derivada de la semántica científica existente; no es una identidad histórica
recuperada ni una política ejecutable aprobada retrospectivamente.

## 1. Objeto e identidad

El objeto siguiente identifica exclusivamente duración, stride y desplazamiento
de primera decisión respecto al anclaje, en segundos enteros exactos, conforme
a [#94, §9](issue_94_contrato_senal_procesamiento_inferencia.md). Los nombres de
campo constituyen una representación documental propuesta, no un esquema de
software declarado validado por esta entrega.

```json
{
  "temporal_policy_id": "rhythm_nonoverlap_10s",
  "revision": "1.0.0",
  "duration_seconds": 10,
  "stride_seconds": 10,
  "first_decision_offset_seconds": 10
}
```

El SHA-256 de la política se calcula sobre ese objeto serializado mediante
`json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
separators=(',', ':'))`, codificado en UTF-8 sin salto final. Es la receta
canónica de #120. El informe [#139, §22](../ml/issue_139_finalistas_estabilidad_freeze.md)
registra externamente tanto ese hash como el SHA-256 de los bytes de este
Markdown; son identidades diferentes. Ningún hash se inserta en el propio
objeto o documento para intentar identificarse circularmente.

El identificador y la revisión son nuevos. La futura aceptación debe
referenciar externamente esta versión concreta y sus hashes. Una modificación
de las tres magnitudes requiere revisión e identidad nuevas; no autoriza
cambiar configuraciones, datos o resultados históricos de #123/#139.

## 2. Semántica científica de procedencia

La duración de 10 s, stride de 10 s y primera decisión a 10 s ya están fijados
en el desarrollo de ritmos: [#92](../ml/issue_92_protocolo_ritmos_ecg.md),
[#120](../ml/issue_120_preregistro_evaluacion_reproducible.md) y la
[receta original FCN](../../ml/configs/rhythm_v1/fcn_inicial_v1.json).
La exigencia de identificar la política en el manifiesto procede de
[#95, §4](../ml/issue_95_candidatos_entorno_ritmos.md) y #94 §§9–10.
Esta formalización no selecciona una geometría distinta ni repite experimentos.

En MIT-BIH, cada registro conserva origen temporal cero y reloj de 360 ticks/s:
duración y stride son 3.600 ticks; primera decisión a 3.600 ticks. Las decisiones
son t=10,20,30,… s y la ventana es [t−10,t), sin superar el final disponible.
El intervalo inicial [0,10) contiene 3.600 muestras de la rejilla original;
la marca del extremo final no se incluye. No se concatenan registros o relojes:
201/202 comparten grupo y partición, pero mantienen ventanas y relojes separados.

## 3. Materialización por reloj y época

La política común no incluye clock_id, signal_epoch_id, origen concreto,
frecuencia, purpose, calidad, contexto o warm-up. Esos campos se declaran en
cada WindowPolicy y sus entidades asociadas, como exige #94 §9. La materialización
es exacta: duration_ticks=10·ticks_per_second, stride_ticks=10·ticks_per_second
y first_decision_tick=grid_origin_tick+10·ticks_per_second. El anclaje proviene
de timebase; no puede desplazarse para favorecer episodios o resultados.

Las materializaciones compatibles comparten esta identidad temporal común,
pero tienen identidad propia para su reloj/época. El perfil MLII/mV y las
3.600 muestras pertenecen al manifiesto del modelo y a la rejilla MIT-BIH;
no se deduce un número nominal de muestras del dispositivo A0/ADC a partir de
sus ticks ni se le concede compatibilidad con la FCN. No se remuestrea,
interpolan pérdidas o modifican marcas observadas por identificar la política.

## 4. Aceptación e integración pendientes

El encargo de #139 autoriza crear esta especificación para revisión, sin
aprobar automáticamente el manifiesto concreto o su DoD. No consta aceptación
normativa del autor de este nuevo identificador/revisión; permanece
SPECIFIED_PENDING_AUTHOR_REVIEW. Puede revisarse junto al manifiesto: no se
establece una aprobación adicional independiente sin fuente normativa.
Un hash acredita identidad de contenido, no firma ni consentimiento.

#141 debe materializar y comprobar WindowPolicy por fuente/reloj/época;
#142 debe verificar compatibilidad y equivalencia offline/servicio/Replay,
con el artefacto elegido y los permisos pertinentes. Véanse
[#107](issue_107_replay_fc_localizacion_temporal.md) y
[#125, frontera del consumidor](../ml/issue_125_replay_mitbih_anotaciones.md).
Este documento no implementa esos recorridos, ejecuta inferencias o habilita
test. reference_uniform_v1 es una política de continuidad, no esta política
temporal común. La aceptación del manifiesto, el freeze y cualquier operación
científica continúan separados y pendientes de sus decisiones correspondientes.
