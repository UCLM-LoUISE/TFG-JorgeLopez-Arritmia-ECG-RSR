"""Render E4-C3 archived statistics; never imports or executes a predictor.

Run only after the scientific analysis and separate audit. A new destination is
required; existing presentation documents are never overwritten. JSON evidence
stays outside the presentation folder. This script does not read ECG or weights.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import html
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
import numpy as np

COLORS = {5: "#007A8A", 7: "#4B59A8", 10: "#B15118"}
INK, MUTED, RED = "#183040", "#526575", "#AE2343"
LENGTHS = (5, 7, 10)
TITLE = "Evaluación ampliada de V3 · segmentos de 5, 7 y 10 s"
LIMIT = ("Validación reutilizada para desarrollo; 8 participantes, solo 2 con AFIB. "
         "Mismos pesos entrenados con 10 s. Sin test reservado ni adquisición física.")


def number(value, digits=3):
    return "no estimable" if value is None else f"{value:,.{digits}f}".replace(",", " ")


def percent(value, digits=2):
    return "no estimable" if value is None else number(100*value, digits)+" %"


def escape(value):
    return html.escape(str(value))


def table(headers, rows):
    return ("<div class='table-wrap'><table><thead><tr>"+
            "".join("<th>"+escape(x)+"</th>" for x in headers)+"</tr></thead><tbody>"+
            "".join("<tr>"+"".join("<td>"+escape(x)+"</td>" for x in row)+"</tr>" for row in rows)+
            "</tbody></table></div>")


def html_document(title, body, *, print_mode=False):
    css = """    @page { size:A4; margin:15mm; }
    *{box-sizing:border-box} body{font:15px/1.48 Arial,sans-serif;color:#183040;background:#f4f7fa;margin:0}
    main{max-width:1160px;margin:30px auto;background:white;padding:32px;border-radius:12px}
    h1{font-size:28px;line-height:1.2;margin:0 0 14px}h2{font-size:21px;margin:30px 0 12px}
    h3{font-size:17px}p{margin:10px 0}.eyebrow{font-size:12px;font-weight:bold;color:#007A8A;letter-spacing:1px}
    .note{background:#edf3f8;border-left:4px solid #4B59A8;padding:12px;font-size:14px}
    .table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0}
    th,td{border-bottom:1px solid #d7e1e8;padding:9px;text-align:left;vertical-align:top}th{background:#edf3f8}
    img.figure{width:100%;height:auto;display:block;margin:14px 0}a{color:#006E80}
    .caption,footer{font-size:12px;color:#526575}.page{break-after:page}.page:last-child{break-after:auto}
    @media print{body{background:white;font-size:10pt}main{margin:0;padding:0;max-width:none}h1{font-size:23pt}
    h2{font-size:16pt;margin:14px 0 8px}table{font-size:9pt}th,td{padding:6px}.note{font-size:10pt}
    img.figure{max-height:145mm;object-fit:contain}a{color:inherit;text-decoration:none}footer{font-size:8pt}}
    """
    return ("<!doctype html><html lang='es'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            "<title>"+escape(title)+"</title><style>"+css+"</style><main>"+body+"</main></html>")


def configure_plots():
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":11, "axes.titlesize":13,
        "axes.labelsize":11, "axes.edgecolor":"#BED0DB", "axes.labelcolor":INK,
        "text.color":INK,"xtick.color":INK,"ytick.color":INK,"figure.facecolor":"white",
        "axes.spines.top":False,"axes.spines.right":False,"svg.fonttype":"none",
        "savefig.facecolor":"white", "pdf.fonttype":42})


def decorate(fig, title, subtitle, footer=LIMIT):
    fig.suptitle(title, x=.055, ha="left", fontsize=18, weight="bold", y=.985)
    width=fig.get_size_inches()[0]
    fig.text(.055,.922,textwrap.fill(subtitle,width=int(width*12)),ha="left",va="top",fontsize=10,color=MUTED)
    fig.text(.055,.025,textwrap.fill(footer,width=int(width*14)),ha="left",va="bottom",fontsize=8,color=MUTED)
    fig.subplots_adjust(top=.81,bottom=.17,left=.09,right=.97,wspace=.30,hspace=.55)


def save(fig, stem, out):
    for ext in ("png","svg","pdf"):
        fig.savefig(out/"figuras"/ext/(stem+"."+ext),dpi=300)
    plt.close(fig)


def main_metrics_table(cohort):
    return table(["Entrada / salto", "Instantes N / AFIB", "Macro-F1 operativa", "Sens. AFIB",
                  "PPV AFIB", "FP / FN", "Cobertura"], [
        [f"{L} s / 5 s",f"{cohort[str(L)]['reference_support']['N']} / {cohort[str(L)]['reference_support']['AFIB']}",
         percent(cohort[str(L)]["operational"]["macro_f1"]),
         percent(cohort[str(L)]["operational"]["sensitivity_afib"]),
         percent(cohort[str(L)]["operational"]["precision_afib"]),
         f"{cohort[str(L)]['FP']} / {cohort[str(L)]['FN']}",percent(cohort[str(L)]["coverage"])] for L in LENGTHS])


def union_seconds(rows, fs):
    """Coverage is a union of completed supports, not a sum of overlaps."""
    intervals=sorted((row['start_tick'],row['end_tick'])for row in rows if row['status']=='COMPLETED')
    total=0;start=end=None
    for left,right in intervals:
        if start is None:start,end=left,right
        elif left<=end:end=max(end,right)
        else:total+=end-start;start,end=left,right
    if start is not None:total+=end-start
    return total/fs


def supplementary_tables(summary, inventory, overlap):
    rows=summary['rows']
    content="<h2>Inventario y cobertura del recorrido común</h2><p>Duración de señal original; soporte completado = unión de intervalos, sin sumar los solapamientos. Se excluyen las seis paridades y el intervalo inicial adicional [0, 5). Una señal disponible no implica que toda ella tenga referencia binaria pura.</p>"
    inventory_rows=[]
    for record in inventory['records']:
        rid=record['record_id'];fs=record['ticks_per_second'];end=record.get('end_tick',record['n_samples'])
        current=[r for r in rows if r['record_id']==rid and r['kind']=='common']
        last=max((r['end_tick']for r in current),default=0)
        inventory_rows.append([rid,record['group_id'].removeprefix('mitdb_subject_'),record['split'],
            f"{record['channel_name']} · {record['unit']} · {fs:g} Hz",number(end/fs,3),number(last/fs,3),
            number((end-last)/fs,3),*[number(union_seconds([r for r in current if r['length_seconds']==L],fs),3)for L in LENGTHS]])
    content+=table(['Registro','Participante','Partición','Canal / unidad / frecuencia','Señal (s)','Último cierre (s)','Cola final (s)','Unión 5 s','Unión 7 s','Unión 10 s'],inventory_rows)
    for split,label in(('validation','Validación'),('train','Entrenamiento')):
        part=summary['partitions'][split];initial=part['initial5_separate'];a=initial['binary_pure']
        content+=f"<h2>{label}: intervalo inicial [0, 5) separado</h2><p>Se planificaron {initial['planned_n']} intervalos adicionales. No pertenecen a la comparación pareada de longitudes. Composición completa: {escape(initial['composition'])}.</p>"
        content+=table(['Entrada','N / AFIB puros','Respuestas / elegibles','FP / FN','Macro-F1 operativa','Matriz N/AFIB/no disponible'],[
            ['5 s',f"{a['reference_support']['N']} / {a['reference_support']['AFIB']}",f"{a['answered']} / {a['n']}",f"{a['FP']} / {a['FN']}",percent(a['operational']['macro_f1']),str(a['matrix'])]])
        content+="<h3>Recorrido operativo puro, incluido el intervalo inicial de 5 s</h3><p>Estas poblaciones pueden diferir por duración: resultado complementario, no comparación pareada.</p>"+main_metrics_table(part['operational_pure_with_initial5'])
        cohort=part['cohorts']['paired_common']
        content+="<h3>Por participante: cohorte pareada</h3><p>Una Macro-F1 binaria no es estimable si falta una de las dos clases. Los registros 201 y 202 comparten participante; sus relojes permanecen separados.</p>"+table(
            ['Participante','Entrada','N / AFIB','FP / FN','N correctos / N','Sensibilidad AFIB','Cobertura','Macro-F1 binaria'],[
                [g.removeprefix('mitdb_subject_'),f'{L} s',f"{a['reference_support']['N']} / {a['reference_support']['AFIB']}",
                 f"{a['FP']} / {a['FN']}",percent(a['operational']['specificity']),percent(a['operational']['sensitivity_afib']),
                 percent(a['coverage']),percent(a['operational']['macro_f1'])]
                for g in part['groups']for L in LENGTHS for a in[cohort[str(L)]['by_participant'][g]]])
        content+=f"<h3>{label}: tiempos medidos en esta campaña</h3><p>CPU / FP32, batch 1, cuatro hilos. Preparación e inferencia excluyen registros SQLite. El total incluye los tres registros duraderos previos a cada miembro y los controles; excluye decodificación de fuente, reserva/finalización del ensemble, transporte, navegador y espera de ECG. No es latencia clínica.</p>"
        time_rows=[]
        for L in LENGTHS:
            for field,field_label in(('preparation_seconds','Proyección / preparación'),('inference_seconds','Tres miembros + softmax'),('total_seconds','Total con controles / registros')):
                a=summary['cost'][split][str(L)]['times'][field]
                time_rows.append([f'{L} s',field_label,a['n'],a['missing_n'],
                    number(a['median']*1000 if a['median']is not None else None,3),
                    number(a['p95']*1000 if a['p95']is not None else None,3)])
        content+=table(['Entrada','Medición','n tiempos','Sin tiempo','Mediana (ms)','p95 (ms)'],time_rows)
    content+="<h2>Brecha descriptiva entrenamiento–validación</h2><p>Se muestran poblaciones y composición por separado. No es una prueba causal de sobreajuste ni una comparación de participantes independientes equivalentes.</p>"+table(
        ['Entrada','Train N / AFIB','Val N / AFIB','Δ Macro-F1 (pp)','Δ sensibilidad AFIB (pp)','Δ PPV AFIB (pp)','Δ especificidad (pp)','Δ cobertura (pp)'],[
            [f'{L} s',str(a['train_composition']),str(a['validation_composition']),*[number(a['differences'][key],3)for key in(
                'macro_f1_train_minus_validation_pp','sensitivity_afib_train_minus_validation_pp','precision_afib_train_minus_validation_pp',
                'specificity_train_minus_validation_pp','coverage_train_minus_validation_pp')]]
            for L in LENGTHS for a in[summary['train_validation_diagnostic']['comparisons'][str(L)]]])
    if overlap is not None:
        content+="<h2>Soportes históricos usados para entrenar</h2><p>Todos los participantes de esta tabla se utilizaron para entrenar. «Mismo soporte» acredita fuente, canal, unidad, frecuencia y límites temporales; no demuestra identidad del tensor preparado. Los otros soportes proceden de los mismos participantes: no son una evaluación independiente. Las métricas de estas poblaciones distintas son solo diagnósticas.</p>"+table(
            ['Entrada','Cohorte de soportes','Planificados / puros binarios','N / AFIB','FP / FN','Cobertura','Macro-F1 operativa'],[
                [f'{L} s',label,f"{group['planned_all_references']} / {group['pure_binary_n']}",
                 f"{a['reference_support']['N']} / {a['reference_support']['AFIB']}",f"{a['FP']} / {a['FN']}",percent(a['coverage']),percent(a['operational']['macro_f1'])]
                for L in LENGTHS for key,label in(('exact_historical_training_support','Mismo soporte histórico'),
                    ('other_support_same_training_participants','Otro soporte, mismos participantes'))
                for group in[overlap['lengths'][str(L)][key]]for a in[group['metrics']]])
    else:
        content+="<h2>Soportes históricos de entrenamiento</h2><p>No se proporcionó el cruce de soportes históricos; esta entrega no afirma qué ventanas exactas se utilizaron para ajustar los pesos.</p>"
    return content


def verify_audit_inputs(source, temporal_path, audit):
    """A generic PASS cannot authorize figures from different archived numbers."""
    if audit.get('status')!='PASS'or audit.get('schema')!='e4c3_independent_results_audit/1.0.0':
        raise ValueError('The independent results audit must pass first')
    binding={}
    for name,path in(('summary',source),('temporal',temporal_path)):
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        expected=audit.get('input_sha256',{}).get(name)
        if not expected or digest!=expected:
            raise ValueError(f'Archived {name} differs from the independently audited input')
        binding[name]=digest
    return binding


def result_narrative(summary):
    """Describe archived observations without declaring an optimum or selection."""
    validation=summary['partitions']['validation']
    cohort=validation['cohorts']['paired_common']
    estimable=[L for L in LENGTHS if cohort[str(L)]['operational']['macro_f1']is not None]
    if estimable:
        maximum=max(cohort[str(L)]['operational']['macro_f1']for L in estimable)
        tied=[L for L in estimable if math.isclose(cohort[str(L)]['operational']['macro_f1'],maximum,rel_tol=0,abs_tol=1e-12)]
        names=' y '.join(f'{L} s'for L in tied)
        lead=(f"En esta validación, la mayor Macro-F1 observada es {percent(maximum)}, con segmento de {names}."
              if len(tied)==1 else f"En esta validación hay un empate numérico en la mayor Macro-F1 observada: {names}, con {percent(maximum)}.")
        details=' '.join(f"Con {L} s: sensibilidad AFIB {percent(cohort[str(L)]['operational']['sensitivity_afib'])}, "
            f"{cohort[str(L)]['FP']} falsos positivos, {cohort[str(L)]['FN']} falsos negativos y cobertura {percent(cohort[str(L)]['coverage'])}."for L in tied)
        best='<p><b>'+lead+'</b> '+details+' Es una observación de esta cohorte reutilizada para desarrollo; no demuestra una duración óptima.</p>'
    else:
        best='<p>La Macro-F1 binaria no es estimable en esta cohorte. No se identifica una duración superior con esta métrica.</p>'
    def delta(value):return 'no estimable'if value is None else('+'if value>0 else'')+number(value,3)+' pp'
    comparisons=[]
    for L in (5,7):
        comparison=validation['comparisons_vs_10'][str(L)]
        comparisons.append(f"Frente a 10 s, el segmento de {L} s cambia la Macro-F1 en {delta(comparison['differences']['macro_f1_percentage_points'])} "
            f"y la sensibilidad AFIB en {delta(comparison['differences']['sensitivity_afib_percentage_points'])}; "
            f"corrige {comparison['counts']['corrected_error']} errores e introduce {comparison['counts']['new_error']} errores nuevos "
            'en los mismos instantes anotados. Se conservan ambas direcciones del cambio.')
    comparison_text=''.join('<p>'+text+'</p>'for text in comparisons)
    balanced='; '.join(f"{L} s: {percent(cohort[str(L)]['participant_weighted']['operational']['sensitivity_afib'])}"for L in LENGTHS)
    comparison_text+=("<p>Al dar el mismo peso a cada participante con referencia AFIB, la sensibilidad es "+balanced+
        ". Esta comparación ponderada puede diferir del agregado por ventanas: los dos participantes aportan cantidades muy distintas de AFIB. "
        "No son pesos nuevos del ensemble; solo cambia la ponderación de la evaluación.</p>")
    gaps=summary['train_validation_diagnostic']['comparisons']
    gap_values='; '.join(f"{L} s: {delta(gaps[str(L)]['differences']['macro_f1_train_minus_validation_pp'])}"for L in LENGTHS)
    composition=gaps['10']
    train=composition['train_composition'];val=composition['validation_composition']
    gap=(f"<p>La diferencia de Macro-F1 entre entrenamiento y validación (train menos val) es {gap_values}. "
         f"La cohorte de entrenamiento contiene {train['N']} N y {train['AFIB']} AFIB; la de validación, {val['N']} N y {val['AFIB']} AFIB. "
         'Cambian participantes y composición: esta brecha descriptiva no prueba por sí sola sobreajuste ni generalización independiente.</p>')
    return {'best':best,'comparisons':comparison_text,'gap':gap,'numerical_tie_tolerance':1e-12}


def pilot_reference_note(audit):
    """Keep historical label representation distinct from numerical inference."""
    if audit.get('status')!='PASS':raise ValueError('Independent pilot comparison must pass')
    differences=audit['reference_representation_differences']
    comparison=audit['reference_comparison_summary']
    paired=audit['main_paired_cohort']
    if comparison['difference_count']!=len(differences)or not paired['same_instant_ids']or paired['historical_instants']!=paired['current_instants']:
        raise ValueError('Pilot reference accounting or paired membership differs')
    for row in differences:
        if not all(row[field]is True for field in('semantic_reference_same','binary_pure_membership_unchanged','original_unknown_time_verified'))or row['raw_reference_same']is not False:
            raise ValueError('Unexplained pilot reference difference')
    if not differences:
        return '<p>Las referencias archivadas coinciden literalmente en los soportes comparados.</p>'
    return (f"<p>En {len(differences)} soportes que incluyen tiempo inicial sin anotación hay una diferencia de representación: "
        'C1 registraba ese tiempo como el texto «None» y lo contaba como cubierto; C3 lo conserva como referencia desconocida. '
        f"La cohorte principal de {paired['historical_instants']} instantes pareados permanece intacta. "
        'Los archivos históricos se conservan: esta aclaración no modifica el modelo, sus predicciones ni las tolerancias de comparación numérica.</p>')


def figures(summary, out, root):
    configure_plots()
    v=summary["partitions"]["validation"];t=summary["partitions"]["train"]
    m=v["cohorts"]["paired_common"];tm=t["cohorts"]["paired_common"]
    population=f"Validación pareada: {m['10']['n']} instantes · N={m['10']['reference_support']['N']} · AFIB={m['10']['reference_support']['AFIB']} · 8 participantes"
    fig,ax=plt.subplots(figsize=(12,6))
    values=[m[str(L)]["operational"]["macro_f1"] for L in LENGTHS]
    ax.bar(range(3),values,color=[COLORS[L]for L in LENGTHS],width=.54)
    ax.set(xticks=range(3),xticklabels=[f"Segmento de {L} s\nSalto común de 5 s" for L in LENGTHS],ylim=(0,1.12),ylabel="Macro-F1 operativa")
    ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
    for i,val in enumerate(values):ax.text(i,val+.025,percent(val),ha="center",weight="bold",fontsize=16)
    decorate(fig,"Macro-F1 en validación completa",population);save(fig,"01_macro_f1_validacion",out)

    fig,axs=plt.subplots(1,3,figsize=(14,5.5))
    for ax,L in zip(axs,LENGTHS):
        a=np.array(m[str(L)]["matrix"]);n=a.sum(axis=1)
        normalized=np.divide(a,n[:,None],out=np.zeros(a.shape,dtype=float),where=n[:,None]!=0)
        ax.imshow(normalized,cmap="Blues",vmin=0,vmax=1,aspect="auto")
        for i in range(2):
            for j in range(3):ax.text(j,i,f"{int(a[i,j])}\n{normalized[i,j]*100:.1f} %",ha="center",va="center",fontsize=11,color="white"if normalized[i,j]>.5 else INK)
        ax.set(xticks=range(3),xticklabels=["N","AFIB","Sin respuesta"],yticks=[0,1],yticklabels=["N","AFIB"],title=f"Segmento de {L} s",xlabel="Salida del modelo")
    axs[0].set_ylabel("Referencia anotada")
    decorate(fig,"Matrices de validación · mismos instantes",population+" · porcentajes por fila");save(fig,"02_matrices_validacion",out)

    fig,axs=plt.subplots(1,2,figsize=(13,6))
    for i,(key,label)in enumerate((("sensitivity_afib","Sensibilidad AFIB"),("precision_afib","PPV AFIB"),("specificity","N correctos / N"))):
        axs[0].plot(LENGTHS,[m[str(L)]["operational"][key]for L in LENGTHS],marker="o",label=label)
    axs[0].set(ylim=(0,1.08),xticks=LENGTHS,xlabel="Duración de entrada (s)",ylabel="Proporción");axs[0].yaxis.set_major_formatter(PercentFormatter(1));axs[0].legend(fontsize=9);axs[0].grid(alpha=.2)
    for i,L in enumerate(LENGTHS):
        a=m[str(L)];axs[1].bar(i-.16,a["FP"],width=.30,color=COLORS[L]);axs[1].bar(i+.16,a["FN"],width=.30,color=COLORS[L],hatch="///",alpha=.65)
        axs[1].text(i-.16,a["FP"]+1,str(a["FP"]),ha="center");axs[1].text(i+.16,a["FN"]+1,str(a["FN"]),ha="center")
    axs[1].set(xticks=range(3),xticklabels=[f"{L} s"for L in LENGTHS],ylabel="Errores (FP liso / FN rayado)")
    coverage=" · ".join(f"{L}s: {m[str(L)]['answered']}/{m[str(L)]['n']} respuestas"for L in LENGTHS)
    decorate(fig,"Sensibilidad y errores: no basta una sola métrica",population,coverage+". "+LIMIT);save(fig,"03_sensibilidad_errores_cobertura",out)

    groups=sorted(m["10"]["by_participant"])
    fig,axs=plt.subplots(1,2,figsize=(14,7))
    for ax,cl,title in zip(axs,("N","AFIB"),("N correctos / N anotados","AFIB correctos / AFIB anotados")):
        for j,L in enumerate(LENGTHS):
            vals=[m[str(L)]["by_participant"][g]["operational"]["by_class"][cl]["recall"]for g in groups]
            ax.barh(np.arange(len(groups))+(j-1)*.22,[np.nan if x is None else x for x in vals],height=.20,color=COLORS[L],label=f"{L} s")
        ax.set(yticks=range(len(groups)),yticklabels=[g.removeprefix("mitdb_subject_")for g in groups],xlim=(0,1.12),title=title)
        ax.xaxis.set_major_formatter(PercentFormatter(1));ax.invert_yaxis();ax.grid(axis="x",alpha=.2);ax.set_axisbelow(True)
        ax.set_ylim(len(groups)-.5,-.5)
        for i,g in enumerate(groups):
            n=m["10"]["by_participant"][g]["reference_support"][cl]
            ax.text(1.025,i,f"n={n}"if n else"sin clase",fontsize=9,va="center")
    handles,labels=axs[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc="upper center",bbox_to_anchor=(.5,.90),ncol=3,frameon=False,fontsize=10)
    decorate(fig,"Desglose por participante · validación",population,"Cada persona aporta solo N o solo AFIB en esta cohorte. No se promedia su Macro-F1 como discriminación binaria. "+LIMIT);save(fig,"04_resultados_participante",out)

    fig,axs=plt.subplots(1,2,figsize=(13,6))
    for ax,data,label in ((axs[0],tm,"Entrenamiento · diagnóstico"),(axs[1],m,"Validación · evaluación principal")):
        ax.bar(range(3),[data[str(L)]["operational"]["macro_f1"]for L in LENGTHS],color=[COLORS[L]for L in LENGTHS],width=.55)
        ax.set(xticks=range(3),xticklabels=[f"{L} s"for L in LENGTHS],ylim=(0,1.12),title=label,ylabel="Macro-F1 operativa")
        ax.yaxis.set_major_formatter(PercentFormatter(1));ax.grid(axis="y",alpha=.18);ax.set_axisbelow(True)
        for i,L in enumerate(LENGTHS):ax.text(i,data[str(L)]["operational"]["macro_f1"]+.02,percent(data[str(L)]["operational"]["macro_f1"]),ha="center")
    decorate(fig,"Entrenamiento y validación permanecen separados",f"Train: {tm['10']['n']} instantes / {t['participants']} personas · Val: {m['10']['n']} / {v['participants']}","Poblaciones y composición diferentes: una brecha no diagnostica por sí sola sobreajuste. "+LIMIT);save(fig,"05_train_frente_validacion",out)

    pilot=summary["pilot_fidelity"]["historical_paired"]
    fig,ax=plt.subplots(figsize=(12,6));x=np.arange(3)
    ax.bar(x-.18,[pilot[str(L)]["operational"]["macro_f1"]for L in LENGTHS],width=.34,color=[COLORS[L]for L in LENGTHS],alpha=.45,label="Piloto E4-C1 · 62 instantes")
    ax.bar(x+.18,values,width=.34,color=[COLORS[L]for L in LENGTHS],label=f"Ampliación · {m['10']['n']} instantes")
    ax.set(xticks=x,xticklabels=[f"{L} s"for L in LENGTHS],ylim=(0,1.12),ylabel="Macro-F1 operativa");ax.yaxis.set_major_formatter(PercentFormatter(1));ax.legend(fontsize=10)
    for i,L in enumerate(LENGTHS):
        for dx,val in ((-.18,pilot[str(L)]["operational"]["macro_f1"]),(.18,values[i])):ax.text(i+dx,val+.02,percent(val),ha="center",fontsize=10)
    decorate(fig,"Piloto y ampliación: cambia la muestra, no los pesos",f"Piloto: N=51 / AFIB=11 · Ampliación: N={m['10']['reference_support']['N']} / AFIB={m['10']['reference_support']['AFIB']}","No es una comparación sobre poblaciones idénticas. Fidelidad sobre soportes idénticos se comprueba por separado. "+LIMIT);save(fig,"06_piloto_y_ampliacion",out)

    profiles=summary["temporal_validation"]["profiles"];keys=["10/10","10/5","7/5","5/5"]
    fig,axs=plt.subplots(1,2,figsize=(13,6));xx=np.arange(4)
    yes=[profiles[k]["pooled"]["episodes_with_response"]for k in keys];no=[profiles[k]["pooled"]["episodes_without_response"]for k in keys]
    axs[0].bar(xx,yes,label="Con respuesta AFIB durante",color="#007A8A");axs[0].bar(xx,no,bottom=yes,label="Sin respuesta durante",color=RED)
    axs[0].set(xticks=xx,xticklabels=keys,ylabel="Episodios anotados AFIB",xlabel="Duración / salto (s)");axs[0].legend(fontsize=9)
    for i,(a,b)in enumerate(zip(yes,no)):axs[0].text(i,a+b+.3,f"{a} / {a+b}",ha="center")
    rate=[profiles[k]["pooled"]["new_false_activations_per_N_hour"]for k in keys]
    axs[1].bar(xx,rate,color=[COLORS[int(k.split('/')[0])]for k in keys]);axs[1].set(xticks=xx,xticklabels=keys,ylabel="Nuevas activaciones falsas / hora N",xlabel="Duración / salto (s)")
    for i,z in enumerate(rate):axs[1].text(i,z+.25,number(z,2),ha="center")
    decorate(fig,"Recorrido temporal completo · validación",f"Estado publicado al cierre · {number(profiles['10/5']['pooled']['N_hours'],4)} horas de referencia N", "Simulación ideal offline; una respuesta AFIB no siempre es una activación nueva. 10/10 derivado sin forwards nuevos. "+LIMIT);save(fig,"07_episodios_y_activaciones",out)

    fig,axs=plt.subplots(1,2,figsize=(13,6))
    for ax,field,title in zip(axs,("inference_seconds","total_seconds"),("Tres miembros + softmax","Total con controles y registros de miembros")):
        med=[summary["cost"]["validation"][str(L)]["times"][field]["median"]*1000 for L in LENGTHS]
        p95=[summary["cost"]["validation"][str(L)]["times"][field]["p95"]*1000 for L in LENGTHS]
        ax.bar(range(3),med,color=[COLORS[L]for L in LENGTHS],width=.5,label="Mediana");ax.scatter(range(3),p95,color=INK,marker="D",label="Percentil 95")
        ax.set(xticks=range(3),xticklabels=[f"{L} s"for L in LENGTHS],ylabel="Tiempo medido (ms)",title=title);ax.legend(fontsize=9)
        for i,val in enumerate(med):ax.text(i,val*.5,number(val,2),color="white",ha="center",weight="bold")
    decorate(fig,"Coste medido en la ejecución actual", "CPU / FP32 · batch 1 · 4 hilos · rejilla común de validación", "Total: incluye 3 registros duraderos de miembros; excluye decodificación y reserva/cierre del ensemble. No es latencia clínica. "+LIMIT);save(fig,"08_coste_computacional",out)

    # Prospective rule: first record/end per alternative AND each direction.
    selected=[]
    for L in (5,7):
        discordances=v["comparisons_vs_10"][str(L)]["discordances"]
        for category in ("corrected_error","new_error"):
            candidates=sorted((e for e in discordances if e["classification"]==category),key=lambda e:(e["record_id"],e["end_tick"]))
            if candidates:selected.append((L,category,candidates[0]))
    fig,axs=plt.subplots(max(1,len(selected)),1,figsize=(14,2.8*max(1,len(selected))+1.6),squeeze=False)
    rows=summary["rows"]
    if not selected:axs[0,0].text(.5,.5,"Sin discordancias en la cohorte pareada",ha="center",transform=axs[0,0].transAxes)
    for ax,(L,category,event)in zip(axs[:,0],selected):
        center=event["end_tick"]/360;left=max(10,center-25);right=center+25
        for length in LENGTHS:
            data=sorted((r for r in rows if r["split"]=="validation"and r["record_id"]==event["record_id"]and r["kind"]=="common"and r["length_seconds"]==length and left<=r["end_tick"]/360<=right),key=lambda r:r["end_tick"])
            ax.plot([r["end_tick"]/360 for r in data],[r["analysis_score"] if r["analysis_score"]is not None else np.nan for r in data],marker="o",ms=3,color=COLORS[length],label=f"{length} s")
        ax.axhline(summary["threshold_unchanged"],color=MUTED,ls="--",lw=1,label="Umbral fijo")
        ax.axvline(center,color=RED,lw=1);ax.set(ylim=(-.04,1.08),xlabel="Cierre del soporte en el reloj original (s)",ylabel="Score AFIB")
        label="corrige error de 10 s"if category=="corrected_error"else"introduce error frente a 10 s"
        ax.set_title(f"Registro {event['record_id']} · {L} s {label} · referencia {event['reference']} · cierre {center:g} s",fontsize=11,loc="left");ax.legend(ncol=4,fontsize=8,loc="upper right");ax.grid(alpha=.16)
    decorate(fig,"Discordancias: mejoras y errores nuevos", "Regla fija: primer registro/cierre de cada dirección para 5 y 7 s frente a 10 s", "Scores reales archivados; el punto se publica al cierre. No es ECG ni explicación fisiológica. "+LIMIT);save(fig,"09_cronologias_discordantes",out)
    return selected


def render(args):
    root=args.root.resolve();source=args.analysis.resolve();s=json.loads(source.read_text())
    analysis_inputs=[source]
    temporal_path=source.parent/'temporal.json'
    if 'temporal_validation'not in s:
        s['temporal_validation']=json.loads(temporal_path.read_text());analysis_inputs.append(temporal_path)
    if 'rows'not in s:
        path=source.parent/'rows.jsonl';s['rows']=[json.loads(line)for line in path.read_text().splitlines()if line.strip()];analysis_inputs.append(path)
    args.private=args.private.resolve()
    audit=json.loads(args.audit.read_text())
    audit_binding=verify_audit_inputs(source,temporal_path,audit)
    pilot_audit_path=args.private/'pilot-audit.json'
    pilot_audit=json.loads(pilot_audit_path.read_text())
    for pilot_key,main_key in(('protocol','protocol'),('current_rows','results')):
        if not pilot_audit.get('input_sha256',{}).get(pilot_key)or pilot_audit['input_sha256'][pilot_key]!=audit['input_sha256'].get(main_key):
            raise ValueError('Pilot comparison does not belong to the independently audited campaign')
    reference_note=pilot_reference_note(pilot_audit)
    if any(name=="torch"or name.startswith(("torch.","rhythm.","ml.src.rhythm."))for name in sys.modules):
        raise RuntimeError("The report renderer must not import a predictor or scientific runner")
    out=args.output.resolve()
    if out.exists()and any(path.is_file()or path.is_symlink()for path in out.rglob('*')):
        raise FileExistsError("Choose an empty new revision destination; presentation files are never overwritten")
    out.mkdir(parents=True,exist_ok=True)
    for ext in("png","svg","pdf"):(out/"figuras"/ext).mkdir(parents=True,exist_ok=True)
    teams=out/"PARA_ENVIAR_POR_TEAMS";teams.mkdir(exist_ok=True)
    selected=figures(s,out,root)
    v=s["partitions"]["validation"];t=s["partitions"]["train"];m=v["cohorts"]["paired_common"];tm=t["cohorts"]["paired_common"]
    pilot=s["pilot_fidelity"];temp=s["temporal_validation"]["profiles"]
    narrative=result_narrative(s)
    provenance=json.loads((args.private/"provenance-audit.json").read_text())
    inventory=json.loads((args.private/'inventory.json').read_text())
    overlap_path=args.private/'analysis/training-overlap.json'
    overlap=json.loads(overlap_path.read_text())if overlap_path.exists()else None
    extra_tables=supplementary_tables(s,inventory,overlap)
    ledger=json.loads(sorted(args.private.glob("run-*.json"))[-1].read_text())
    def image(stem):return "<img class='figure' src='figuras/svg/"+stem+".svg' alt='"+stem+"'>"
    def section(title,body):return "<section class='page'><h2>"+title+"</h2>"+body+"<footer>"+escape(LIMIT)+"</footer></section>"
    comparison=table(["Alternativa vs 10 s","Δ Macro-F1 (pp)","Errores corregidos","Errores nuevos","Δ sensibilidad (pp)"],[[f"{L} s",number(v["comparisons_vs_10"][str(L)]["differences"]["macro_f1_percentage_points"],3),v["comparisons_vs_10"][str(L)]["counts"]["corrected_error"],v["comparisons_vs_10"][str(L)]["counts"]["new_error"],number(v["comparisons_vs_10"][str(L)]["differences"]["sensitivity_afib_percentage_points"],3)]for L in (5,7)])
    temporal_table=table(["Perfil (s)","Episodios con respuesta / total","Activación nueva durante","Estado AFIB previo","Solo respuesta posterior","Falsas activaciones / h N","Estado AFIB en N (s)"],[[k,f"{p['pooled']['episodes_with_response']} / {p['pooled']['episodes']}",p['pooled']['episodes_with_new_activation'],p['pooled']['episodes_prior_AFIB'],p['pooled']['episodes_only_post_response'],number(p['pooled']['new_false_activations_per_N_hour']),number(p['pooled']['AFIB_state_on_N_seconds'])]for k,p in temp.items()])
    status_counts=ledger['state']['status_counts']
    campaign_status="Completa"if not any(status_counts.get(k,0)for k in('PENDING','RESERVED'))else"Parcial"
    paragraphs=(f"<p>Se planificaron 8 registros de validación (8 participantes) y, por separado, 28 registros de entrenamiento (27 participantes). La comparación principal contiene <b>{m['10']['n']} instantes pareados</b>: {m['10']['reference_support']['N']} N y {m['10']['reference_support']['AFIB']} AFIB. Los otros ritmos y las transiciones permanecen en el recorrido temporal.</p>"
        f"<p>Estado de campaña: <b>{campaign_status}</b>. {status_counts.get('COMPLETED',0)} trabajos completados, {status_counts.get('FAILED',0)} fallidos, {status_counts.get('INTERRUPTED',0)} interrumpidos y {status_counts.get('PENDING',0)+status_counts.get('RESERVED',0)} pendientes. Se reservaron {ledger['state']['reserved_ensembles']} ensembles / {ledger['state']['reserved_members']} miembros y se registraron {ledger['state']['member_call_attempts']} intentos de invocación, incluidas seis paridades. Una reserva fallida no se reembolsa. No se reutilizaron predicciones históricas para completar la campaña. Las duraciones llegan a tensores de 1800, 2520 y 3600 muestras; media y umbral permanecen fijos.</p>")
    scientific=("<p>La validación seleccionó anteriormente checkpoints, arquitectura, ensemble y umbral; continúa siendo desarrollo reutilizado. Los seis participantes con N no contienen AFIB y los dos con AFIB (203/217) no contienen N: no puede separarse por completo ritmo y características del participante. Miles de ventanas correlacionadas no sustituyen participantes independientes.</p>"
        "<p>Las curvas históricas muestran descenso de pérdida de entrenamiento y empeoramiento de validación al continuar las épocas: indicio compatible con sobreajuste o inestabilidad tardía. La brecha train–val, por sí sola, no determina la causa. No se ha confirmado fuga bloqueante en la cadena trazable; no pueden descartarse derivados semánticos no declarados.</p>"
        "<p>Estos pesos se entrenaron con 10 s; 5/7 s son transferencia de pesos a otra longitud, no modelos reentrenados por duración. Se aplica la misma receta de preparación por separado a cada soporte. Todos los participantes de entrenamiento fueron vistos al ajustar los pesos; un soporte diferente no los convierte en participantes independientes. No hay demostración de duración óptima, eficacia clínica, generalización externa ni eficacia del dispositivo. No se abrió el test reservado ni se ensayó adquisición física.</p>")
    pilot_text=(f"<p>El piloto comparaba 62 instantes pareados (51 N, 11 AFIB). La ampliación utiliza {m['10']['n']}; son muestras diferentes. Sobre los soportes idénticos se localizaron {pilot['exact_matches']} coincidencias, se acreditó identidad en {pilot['identity_verified']} y hubo {len(pilot['unexplained_class_changes'])} cambios de clase inexplicados. La diferencia entre piloto y ampliación no procede de cambiar los pesos.</p>")+reference_note
    app=("<p>La aplicación queda intacta: 10/10 como referencia inicial; también 10/5, 7/5 y 5/5. Esta campaña no cambia el perfil inicial. Solo se usa un perfil por sesión; no combina longitudes en una predicción.</p><p>El siguiente paso científico exige fijar configuración y protocolo final antes de una evaluación separada autorizada, sin escoger luego la duración mirando el test.</p>")
    first="<div class='eyebrow'>E4-C3 · 09/11/2026 · INFORME DE DESARROLLO</div><h1>"+TITLE+"</h1><p class='note'>Evaluación ampliada de los registros de desarrollo de MIT-BIH, con entrenamiento y validación analizados por separado.</p>"
    short=(section("Datos y resultado principal",first+paragraphs+main_metrics_table(m)+narrative['best'])+
        section("Compromisos entre longitudes",narrative['comparisons']+comparison+narrative['gap'])+
        section("Qué cambia al ampliar la muestra",image("06_piloto_y_ampliacion")+pilot_text)+
        section("Dónde acierta y dónde falla",image("04_resultados_participante")+"<p>No es estimable una Macro-F1 de discriminación binaria por cada participante porque ninguno aporta ambas clases. Se muestran aciertos y errores por la clase disponible.</p>")+ 
        section("Episodios y coste temporal",image("07_episodios_y_activaciones")+temporal_table+"<p>Disponibilidad ideal al cierre del soporte: simulación offline sin transporte ni navegador. Una respuesta AFIB durante un episodio no acredita una activación nueva; se conservan estados previos y episodios omitidos. Horizonte posterior fijo: hasta 10 s, limitado por siguiente episodio y EOF.</p>")+ 
        section("Sobreajuste, límites y decisión pendiente",scientific+image("05_train_frente_validacion")+app))
    # Resolve private print-copy assets before the single PDF render.
    chrome=shutil.which("google-chrome")or shutil.which("chromium")
    if not chrome:raise RuntimeError("Headless Chrome required to produce the summary PDF")
    render_work=args.private/('render-'+out.name)
    render_work.mkdir(exist_ok=False)
    print_path=render_work/"summary-print.html"
    print_path.write_text(html_document(TITLE,short.replace("src='figuras/","src='"+(out/"figuras").as_uri()+"/"),print_mode=True))
    subprocess.run([chrome,"--headless=new","--no-sandbox","--disable-gpu","--no-pdf-header-footer",
        "--allow-file-access-from-files",f"--user-data-dir={render_work/'chrome-report-profile'}",
        f"--print-to-pdf={out/'01_Resumen_Roberto.pdf'}",print_path.as_uri()],check=True,capture_output=True)
    all_figs="".join(image(stem)for stem in ["01_macro_f1_validacion","02_matrices_validacion","03_sensibilidad_errores_cobertura","04_resultados_participante","05_train_frente_validacion","06_piloto_y_ampliacion","07_episodios_y_activaciones","08_coste_computacional","09_cronologias_discordantes"])
    body=first+paragraphs+main_metrics_table(m)+narrative['best']+narrative['comparisons']+comparison+narrative['gap']+"<h2>Comparación con el piloto</h2>"+pilot_text+"<h2>Resultados temporales</h2>"+temporal_table+"<h2>Figuras para memoria y presentación</h2>"+all_figs+"<h2>Procedencia y sobreajuste</h2>"+scientific+"<h2>Aplicación y siguiente paso</h2>"+app+"<p><a href='03_Tablas_resultados.html'>Abrir todas las tablas</a></p>"
    (out/"02_Informe_completo.html").write_text(html_document(TITLE,body))
    tabs=first+"<p>Filas de referencia N/AFIB; columnas N/AFIB/no disponible. Las matrices binarias excluyen otras referencias, que se muestran aparte. La ausencia cuenta como falta de acierto operativo; las métricas condicionadas muestran solo respuestas. ‘No estimable’ conserva denominadores cero.</p>"
    for split,label in (("validation","Validación: principal"),("train","Entrenamiento: diagnóstico separado")):
        part=s["partitions"][split];tabs+="<h2>"+label+"</h2>"
        for cohort_name,cohort_label in (("paired_common","Mismos instantes y referencia pura común"),("pure_per_length","Soportes puros propios de cada longitud")):
            cohort=part["cohorts"][cohort_name];tabs+="<h3>"+cohort_label+"</h3>"+main_metrics_table(cohort)
            tabs+=table(["Entrada","F1 N","F1 AFIB","Especificidad operativa","Macro-F1 con respuesta","ROC-AUC disponible","AP disponible","Matriz N/AFIB/sin respuesta"],[[f"{L}s",percent(a["operational"]["by_class"]["N"]["f1"]),percent(a["operational"]["by_class"]["AFIB"]["f1"]),percent(a["operational"]["specificity"]),percent(a["conditional_on_response"]["macro_f1"]),number(a["ranking"]["roc_auc"],6),number(a["ranking"]["average_precision"],6),str(a["matrix"])]for L in LENGTHS for a in [cohort[str(L)]]])
        cohort=part["cohorts"]["paired_common"]
        tabs+="<h3>Por registro (cohorte pareada)</h3>"+table(["Registro","Entrada","N / AFIB","FP / FN","Sensibilidad AFIB","N correctos / N","Cobertura","Macro-F1 binaria"],[[rid,f"{L}s",str(a["reference_support"]),f"{a['FP']} / {a['FN']}",percent(a["operational"]["sensitivity_afib"]),percent(a["operational"]["specificity"]),percent(a["coverage"]),percent(a["operational"]["macro_f1"])]for rid in part["records"]for L in LENGTHS for a in [cohort[str(L)]["by_record"][rid]]])
        tabs+="<h3>Participantes: mismo peso total</h3><p>Peso por soporte = 1 / (G × n_g). La matriz ponderada precede al cálculo de F1; no es una media de F1 de pacientes monoclase. 201/202 comparten participante y conservan relojes separados.</p>"+table(["Entrada","Macro-F1 ponderada","Matriz ponderada","Soportes por participante / peso por soporte"],[[f"{L}s",percent(a["operational"]["macro_f1"]),str(a["matrix"]),"; ".join(f"{k.removeprefix('mitdb_subject_')}: {z['n']} / {z['weight_per_support']:.7f}"for k,z in a["participant_weights"].items())]for L in LENGTHS for a in [cohort[str(L)]["participant_weighted"]]])
        tabs+="<h3>Referencias fuera de la matriz binaria</h3>"+table(["Entrada","Referencia","Trabajos","Salida N","Salida AFIB","Sin respuesta","AFIB / todos"],[[f"{L}s",category,a["n"],a["N"],a["AFIB"],a["unavailable"],percent(a["AFIB_fraction_all_planned"])]for L in LENGTHS for category,a in part["other_rhythm_predictions"][str(L)].items()])
        tabs+="<h3>Composición de todos los finales comunes</h3>"+table(["Entrada","Referencias planificadas"],[[f"{L}s",str(part["composition_common_grid"][str(L)])]for L in LENGTHS])
    tabs+="<h2>Influencia al retirar una persona del resumen</h2><p>No reentrena ni es validación cruzada LOPO. No hay p-valores por ventana ni intervalos que supongan ventanas independientes.</p>"+table(["Participante retirado","5s Macro-F1","7s Macro-F1","10s Macro-F1"],[[g.removeprefix("mitdb_subject_"),*[percent(a["lengths"][str(L)]["operational"]["macro_f1"])for L in LENGTHS]]for g,a in v["influence_remove_one_participant"].items()])
    tabs+="<h2>Recorrido temporal: todos los estados</h2>"+temporal_table
    tabs+="<h3>Todos los episodios AFIB, incluidos omitidos</h3>"+table(["Perfil","Registro","Inicio–fin (s)","Duración","Censura izq/der","AFIB previo","Respuesta durante","Activación nueva","Retraso a primera respuesta (s)","Solo posterior"],[[k,e["record_id"],f"{e['start_seconds']:.3f}–{e['end_seconds']:.3f}",number(e["duration_seconds"]),f"{e['left_censored_by_record']}/{e['right_censored_by_record']}",e["already_afib_before_onset"],e["any_afib_response_during"],e["any_new_activation_during"],number(e["first_response_delay_seconds"]),e["response_only_after_episode_in_fixed_horizon"]]for k,p in temp.items()for r in p["by_record"]for e in r["afib_episodes"]])
    tabs+="<h3>Referencia N: estados, rachas y entradas</h3>"+table(["Perfil","Registro","Horas N","Activaciones nuevas","Activaciones / h N","AFIB sobre N (s)","Sin salida sobre N (s)","Rachas falsas","Mediana / máximo racha (s)","Entradas arrastradas"],[[k,r["record_id"],number(n["N_hours"],6),n["new_false_activations"],number(n["new_false_activations_per_N_hour"]),number(n["published_AFIB_seconds"]),number(n["unavailable_seconds"]),n["false_run_count"],f"{number(n['false_run_duration_seconds']['median'])} / {number(n['false_run_duration_seconds']['maximum'])}",len(n["carried_AFIB_entries"])]for k,p in temp.items()for r in p["by_record"]for n in [r["normal_reference"]]])
    tabs+=extra_tables
    tabs+="<h2>Resumen de curvas históricas; no son nuevas inferencias</h2>"+table(["Semilla","Época seleccionada / final","Loss train seleccionada → final","Loss val seleccionada → final","Macro-F1 val argmax seleccionada → final"],[[a["seed"],f"{a['checkpoint_epoch']} / {a['epochs_run']}",f"{a['selected_train_weighted_loss']:.5f} → {a['last_train_weighted_loss']:.5f}",f"{a['selected_validation_weighted_loss']:.5f} → {a['last_validation_weighted_loss']:.5f}",f"{a['selected_validation_macro_f1_argmax']:.5f} → {a['last_validation_macro_f1_argmax']:.5f}"]for a in provenance["members"]])+scientific
    (out/"03_Tablas_resultados.html").write_text(html_document("E4-C3 · Tablas completas",tabs))
    teams_message=(f"Hola Roberto. He ampliado el estudio a 8 registros completos de validación (8 participantes) y, por separado, 28 de entrenamiento (27 participantes). Se conservan los pesos entrenados con 10 segundos y el umbral. Aplico la misma receta por soporte, con salto común de 5 segundos.\n\n"
        f"La comparación pareada contiene {m['10']['n']} instantes: {m['10']['reference_support']['N']} N y {m['10']['reference_support']['AFIB']} AFIB. La Macro-F1 es {percent(m['5']['operational']['macro_f1'])}, {percent(m['7']['operational']['macro_f1'])} y {percent(m['10']['operational']['macro_f1'])} para 5, 7 y 10 segundos. Los FP/FN son {m['5']['FP']}/{m['5']['FN']}, {m['7']['FP']}/{m['7']['FN']} y {m['10']['FP']}/{m['10']['FN']}, respectivamente.\n\n"
        "Se conservan errores y episodios omitidos. El piloto tenía 62 instantes; la ampliación cambia la muestra. La validación ya se utilizó durante el desarrollo; solo dos participantes aportan AFIB y ninguno de ellos aporta N. Las curvas históricas presentan indicios compatibles con sobreajuste tardío.\n\n"
        "Adjunto resumen, matrices y resultados por participante. No se demuestra una duración óptima ni eficacia clínica. La aplicación conserva sus cuatro perfiles y 10/10 inicial. No se abrió el test reservado ni se ensayó adquisición física.")
    if not 150<=len(teams_message.split())<=200:raise ValueError('Teams draft must contain 150–200 words')
    (out/"04_Mensaje_Teams.txt").write_text(teams_message+"\n")
    limits=("# Límites y diagnóstico de sobreajuste\n\n"+LIMIT+"\n\n"+
        "- Evaluación de desarrollo, con entrenamiento y validación separados; no evaluación externa.\n"
        "- Validación reutilizada al seleccionar checkpoints, arquitectura, ensemble y umbral.\n"
        "- Solo dos participantes AFIB (203/217); ninguno contiene N. Los otros seis solo aportan N. Confusión potencial entre participante y ritmo.\n"
        "- Curvas auténticas: pérdida train desciende mientras validación empeora al prolongar entrenamiento. Compatible con sobreajuste/inestabilidad; ni la brecha ni su ausencia resuelven la causa.\n"
        "- Cadena de procedencia trazable sin fuga bloqueante confirmada; derivados semánticos no declarados no verificables.\n"
        "- 5/7 s transfieren pesos de 10 s; no comparación de entrenamientos específicos por duración.\n"
        "- Miles de ventanas correlacionadas no son miles de personas. No bootstrap ni p-valores por ventana.\n"
        "- Temporal: disponibilidad ideal al cierre, sin transporte; AFIB previo, respuestas y nuevas activaciones se distinguen. Los episodios sin respuesta no se eliminan.\n"
        "- La media de F1 por paciente monoclase no estima discriminación N/AFIB. Se aporta matriz ponderada y análisis de influencia, no LOPO.\n"
        "- No inferir duración óptima, validación clínica o eficacia del dispositivo. No modificar opción inicial basándose solo en este estudio.\n\n"
        "Siguiente paso: fijar configuración y protocolo final antes de una evaluación separada expresamente autorizada. No seleccionar después mirando el test reservado.\n")
    (out/"05_Limites_y_sobreajuste.md").write_text(limits)
    readme=("# Entrega E4-C3\n\n"+TITLE+"\n\n"
        "Para Roberto: copia la carpeta `PARA_ENVIAR_POR_TEAMS/` y el texto de `04_Mensaje_Teams.txt`. El mensaje no se ha enviado.\n\n"
        "Abre `02_Informe_completo.html` para figuras y explicación, y `03_Tablas_resultados.html` para denominadores, registros, ritmos no binarios, episodios omitidos y análisis de influencia.\n\n"
        "Las nueve figuras están en PNG, SVG y PDF. No hay señales ni pesos en esta entrega visual. Las evidencias técnicas permanecen en `private/e4c3-mitbih-completo/`.\n\n"+LIMIT+"\n\n"
        "El estudio no ha cambiado la aplicación, los pesos, el umbral, FC/R-R, biblioteca ni demostraciones.\n")
    (out/"00_LEEME.md").write_text(readme)
    for src,dst in ((out/"01_Resumen_Roberto.pdf",teams/"01_Resumen_Roberto.pdf"),
                    (out/"figuras/png/01_macro_f1_validacion.png",teams/"02_MacroF1_validacion_completa.png"),
                    (out/"figuras/png/02_matrices_validacion.png",teams/"03_Matrices_validacion_completa.png"),
                    (out/"figuras/png/04_resultados_participante.png",teams/"04_Resultados_por_participante.png")):
        shutil.copy2(src,dst)
    receipt={"schema":"e4c3_render/1.0.0","trained_forwards":0,
        "analysis_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
        "analysis_inputs_sha256":{str(p.relative_to(args.private)):hashlib.sha256(p.read_bytes()).hexdigest()for p in analysis_inputs},
        "training_overlap_sha256":hashlib.sha256(overlap_path.read_bytes()).hexdigest()if overlap is not None else None,
        "independent_audit_sha256":hashlib.sha256(args.audit.read_bytes()).hexdigest(),
        "pilot_audit_sha256":hashlib.sha256(pilot_audit_path.read_bytes()).hexdigest(),
        "pilot_reference_clarification":reference_note,
        "independent_audit_input_binding":audit_binding,
        "rows_validation_scope":"rows.jsonl is hashed in this receipt; its presentation/timeline review is separate from the summary/temporal audit binding",
        "teams_word_count":len(teams_message.split()),
        "result_narrative":narrative,
        "discordance_selection":[{"length":L,"category":category,"event":event}for L,category,event in selected],
        "figures":9,"formats":["png","svg","pdf"],"source_metrics":m,
        "output_files":{str(p.relative_to(out)):hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(out.rglob('*'))if p.is_file()}}
    receipt_text=json.dumps(receipt,indent=2,ensure_ascii=False)+"\n"
    with(render_work/'render-receipt.json').open('x')as stream:stream.write(receipt_text)
    canonical_receipt=args.private/'render-receipt.json'
    if not canonical_receipt.exists():
        with canonical_receipt.open('x')as stream:stream.write(receipt_text)
    print(json.dumps({"status":"RENDERED","files":len(receipt['output_files']),"teams_words":receipt['teams_word_count'],"forwards":0}))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path.cwd())
    parser.add_argument("--analysis",type=Path,required=True)
    parser.add_argument("--audit",type=Path,required=True)
    parser.add_argument("--private",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    render(parser.parse_args())
