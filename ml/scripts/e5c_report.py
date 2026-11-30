"""Produce reproducible E5-C figures from frozen offline receipts, no inference."""
from pathlib import Path
import argparse
import hashlib
import html
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'ml/src'))
from rhythm.e5c_committee import digest

LABELS = {'V3': 'V3 · 3 CNN C1', 'C2_42': 'CNN C2 dilatada',
          'FCN_42': 'FCN', 'TCN': 'TCN', 'committee': 'Criterio de expertos'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_report_inputs(directory):
    directory = Path(directory)
    protocol = json.loads((directory / 'protocol.json').read_text())
    policy = json.loads((directory / 'policy.json').read_text())
    results = json.loads((directory / 'results.json').read_text())
    if (results['protocol_sha256'] != sha(directory / 'protocol.json')
            or results['policy_sha256_canonical'] != digest(policy)
            or policy['scientific_protocol_sha256'] != results['protocol_sha256']):
        raise ValueError('report_provenance_mismatch')
    if (set(results['comparisons']) != {'P_to_Q', 'Q_to_P'}
            or policy['weights'] != results['comparisons']['P_to_Q']['weights']
            or policy['fit_participants'] != results['comparisons']['P_to_Q']['fit_participants']):
        raise ValueError('report_operational_policy_mismatch')
    for comparison in results['comparisons'].values():
        population = comparison['metrics']['n']
        classes = comparison['metrics']['classes']
        if (set(comparison['fit_participants']) & set(comparison['evaluation_participants'])
                or any(x['n'] != population or x['classes'] != classes
                       for x in comparison['individuals'].values())):
            raise ValueError('report_population_mismatch')
    return protocol, policy, results


def generate(directory, output):
    protocol, policy, results = load_report_inputs(directory)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.patches import FancyBboxPatch
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'savefig.facecolor': 'white', 'svg.hashsalt': 'e5c-frozen-report-v1'})
    palette = ['#135B70', '#6B4C9A', '#B35C16', '#297A62', '#A3234C']
    figures = []

    def save(fig, name, caption):
        fig.savefig(output / (name + '.svg'), bbox_inches='tight', metadata={'Date': None})
        fig.savefig(output / (name + '.png'), bbox_inches='tight', dpi=180)
        plt.close(fig)
        figures.append({'name': name, 'caption': caption})

    fig, ax = plt.subplots(figsize=(13.8, 7.2))
    ax.set(xlim=(0, 14), ylim=(0, 7)); ax.axis('off')
    ax.text(.2, 6.65, 'Una señal, cuatro opiniones, una decisión trazable', fontsize=21, weight='bold', color='#183D4D')
    ax.text(.2, 6.15, 'MIT-BIH · MLII · mV · 360 Hz · contexto de 10 s · análisis cada 10 s', fontsize=12)
    def box(x, y, w, h, text, color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.12',facecolor=color+'13',edgecolor=color,lw=1.5))
        ax.text(x+w/2,y+h/2,text,ha='center',va='center',fontsize=11,color='#173441',linespacing=1.5)
    box(.35,2.4,2.5,1.4,'Segmento auténtico\n3.600 muestras\n[inicio, fin)',palette[0])
    descriptions=['3 C1 → media → umbral V3', 'Convoluciones dilatadas', 'Normalización global de train', 'Preparación nativa en mV']
    for index, expert in enumerate(policy['expert_order']):
        y=4.75-index*1.18
        box(4.0,y,4.0,.8,f"{LABELS[expert]} · {policy['weights'][expert]*100:.2f} %\n{descriptions[index]}",palette[index])
        ax.annotate('',xy=(3.85,y+.4),xytext=(3.0,3.1),arrowprops={'arrowstyle':'->','color':palette[index]})
        ax.annotate('',xy=(9.3,3.1),xytext=(8.15,y+.4),arrowprops={'arrowstyle':'->','color':palette[index]})
    box(9.5,2.05,3.9,2.1,'Apoyo AFIB = Σ peso × voto AFIB\n> 0,5: AFIB · < 0,5: N\nEmpate: no concluyente\nMiembro ausente: no disponible',palette[4])
    ax.text(.35,.6,'Peso = (Macro-F1 × sensibilidad AFIB) / suma de fiabilidades; ajuste exclusivamente en P.',fontsize=11)
    ax.text(.35,.15,'Prototipo de investigación · los votos no son probabilidades clínicas · la referencia anotada no entra al motor.',fontsize=10,color='#4D5F69')
    save(fig,'01_arquitectura_criterio','V3 cuenta como un bloque. C2 comparte parte de su diseño; las cuatro opiniones no son estadísticamente independientes.')

    fig, axes = plt.subplots(1,2,figsize=(13.4,5.7))
    experts = policy['expert_order']; positions=np.arange(len(experts))
    weights=[policy['weights'][e]for e in experts]
    axes[0].barh(positions, weights,color=palette[:4]);axes[0].set_yticks(positions,[LABELS[e] for e in experts]);axes[0].invert_yaxis();axes[0].set_xlim(0,.43);axes[0].set_xlabel('Peso operativo');axes[0].set_title('Influencia fija · ajuste en P',weight='bold')
    for i,w in enumerate(weights):axes[0].text(w+.007,i,f'{w:.2%}',va='center')
    for i,e in enumerate(experts):
        m=results['comparisons']['P_to_Q']['fit_metrics'][e]
        axes[1].scatter(m['macro_f1'],m['sensitivity_AFIB'],s=110,color=palette[i]);axes[1].annotate(LABELS[e],(m['macro_f1'],m['sensitivity_AFIB']),xytext=(6,6),textcoords='offset points',fontsize=10)
    axes[1].set(xlabel='Macro-F1 de ajuste',ylabel='Sensibilidad AFIB de ajuste',xlim=(.35,1.08),ylim=(.35,1.05));axes[1].set_title('La fiabilidad combina ambas métricas',weight='bold');axes[1].grid(alpha=.15)
    fit = results['comparisons']['P_to_Q']['fit_metrics']['V3']
    fig.suptitle(f"Pesos derivados de {fit['n']} ventanas de P: {fit['classes']['N']} N y {fit['classes']['AFIB']} AFIB",fontsize=16,weight='bold')
    fig.text(.02,.015,'Estos valores describen ajuste, no evaluación independiente. No se ofrecen alternativas de pesos en la aplicación.',fontsize=10)
    fig.tight_layout(rect=(0,.055,1,.92));save(fig,'02_pesos_y_fiabilidad','Regla congelada antes de evaluar la nueva combinación. P incluye: '+', '.join(policy['fit_participants'])+'.')

    for direction,title in [('P_to_Q','Evaluación principal · pesos de P sobre Q'),('Q_to_P','Robustez · pesos de Q sobre P (no operativos)')]:
        comp=results['comparisons'][direction]; keys=experts+['committee'];tables=[comp['individuals'].get(e,comp['metrics'])for e in keys]
        fig,axes=plt.subplots(1,2,figsize=(13.5,6));p=np.arange(len(keys));width=.35
        axes[0].bar(p-width/2,[m['macro_f1']for m in tables],width,color='#135B70',label='Macro-F1')
        axes[0].bar(p+width/2,[m['sensitivity_AFIB']for m in tables],width,color='#A3234C',label='Sensibilidad AFIB')
        axes[0].set_xticks(p,[LABELS[e].replace(' · ','\n').replace(' de expertos','\nexpertos')for e in keys],rotation=15,ha='right');axes[0].set_ylim(0,1.12);axes[0].legend(loc='upper left',fontsize=9);axes[0].grid(axis='y',alpha=.15)
        for i,m in enumerate(tables):
            axes[0].text(i-width/2,m['macro_f1']+.02,f"{m['macro_f1']:.3f}",ha='center',fontsize=8)
            axes[0].text(i+width/2,m['sensitivity_AFIB']+.02,f"{m['sensitivity_AFIB']:.3f}",ha='center',fontsize=8)
        axes[1].bar(p-width/2,[m['FP']for m in tables],width,color='#B35C16',label='Falsos positivos')
        axes[1].bar(p+width/2,[m['FN']for m in tables],width,color='#A3234C',label='Falsos negativos AFIB')
        axes[1].set_xticks(p,[LABELS[e].replace(' · ','\n').replace(' de expertos','\nexpertos')for e in keys],rotation=15,ha='right');axes[1].legend(fontsize=9);axes[1].grid(axis='y',alpha=.15)
        for i,m in enumerate(tables):
            for off,key in [(-width/2,'FP'),(width/2,'FN')]:axes[1].text(i+off,m[key]+.4,str(m[key]),ha='center',fontsize=9)
        fig.suptitle(title,fontsize=17,weight='bold');fig.text(.02,.015,f"{comp['metrics']['n']} ventanas · {comp['metrics']['classes']['N']} N / {comp['metrics']['classes']['AFIB']} AFIB · validación reutilizada para desarrollo; no test independiente.",fontsize=10)
        fig.tight_layout(rect=(0,.08,1,.93));save(fig,'03_'+direction,'Los dos sentidos se conservan; no se seleccionó la dirección a partir de sus resultados. Criterios exploratorios conjuntos: no alcanzados.')

    fig,axes=plt.subplots(2,2,figsize=(10,9))
    for i,(direction,title)in enumerate([('P_to_Q','Principal P→Q'),('Q_to_P','Robustez Q→P')]):
        c=results['comparisons'][direction]
        for j,(name,m)in enumerate([('V3',c['individuals']['V3']),('Criterio',c['metrics'])]):
            ax=axes[i,j];matrix=np.array(m['matrix']);den=matrix.sum(axis=1,keepdims=True);scaled=np.divide(matrix,den,out=np.zeros_like(matrix,dtype=float),where=den!=0)
            ax.imshow(scaled,vmin=0,vmax=1,cmap='Blues');ax.set_xticks([0,1,2],['N','AFIB','No disponible']);ax.set_yticks([0,1],['N','AFIB']);ax.set_xlabel('Predicción');ax.set_ylabel('Referencia anotada');ax.set_title(f"{title} · {name}\nMacro-F1 {m['macro_f1']:.4f}",fontsize=12)
            for y in range(2):
                for x in range(3):ax.text(x,y,f'{matrix[y,x]}\n{scaled[y,x]:.1%}',ha='center',va='center',color='white'if scaled[y,x]>.5 else '#173441',weight='bold')
    fig.suptitle('Errores visibles y denominadores conservados',fontsize=18,weight='bold')
    afib_q=results['comparisons']['P_to_Q']['metrics']['classes']['AFIB'];afib_p=results['comparisons']['Q_to_P']['metrics']['classes']['AFIB']
    fig.text(.03,.015,f'Filas normalizadas por referencia. La muestra AFIB es reducida: {afib_q} ventanas en Q y {afib_p} en P, un participante por partición.',fontsize=9)
    fig.tight_layout(rect=(0,.045,1,.94));save(fig,'04_matrices_confusion','Se muestra también la columna no disponible; la cobertura archivada es100%. No se omiten FP ni FN.')

    intro='Criterio de expertos · E5-C · demostrador experimental'
    cards=''.join(f'<section><h2>{html.escape(f["name"])}</h2><a href="{f["name"]}.png"><img src="{f["name"]}.svg" alt="{html.escape(f["caption"])}"></a><p>{html.escape(f["caption"])}</p><p><a href="{f["name"]}.svg">SVG</a> · <a href="{f["name"]}.png">PNG</a></p></section>'for f in figures)
    (output/'index.html').write_text(f'<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{intro}</title><style>body{{font:16px/1.6 system-ui;margin:auto;max-width:1200px;padding:24px;color:#173441;background:#f3f7fa}}section{{background:white;padding:20px;margin:24px 0;border-radius:12px}}img{{width:100%;height:auto}}a{{color:#075c83}}h1{{line-height:1.2}}</style><h1>{intro}</h1><p>Pesos operativos ajustados en P; evaluación principal en Q y robustez inversa. Los criterios exploratorios no se alcanzan en ambos sentidos. No se demuestra superioridad ni validez clínica.</p><p>Solo dos participantes aportan AFIB. Los datos de validación ya participaron en desarrollo previo.</p>{cards}</html>',encoding='utf-8')
    receipt={'schema':'e5c-report/1','inputs':{str(Path(directory)/n):sha(Path(directory)/n)for n in ['protocol.json','policy.json','results.json']},'generator_sha256':sha(__file__),'figures':figures,'files':{p.name:sha(p)for p in sorted(output.iterdir()) if p.is_file()},'new_checkpoint_calls':0}
    (output/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n')
    return receipt


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();r=generate(args.input,args.output)
    print(json.dumps({'figures':len(r['figures']),'new_checkpoint_calls':0,'output':args.output}))
