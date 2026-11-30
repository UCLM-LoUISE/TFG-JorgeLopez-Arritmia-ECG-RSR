"""Cross-check E4-C3 visible documents against the independent numeric receipt.

Standard library plus Pillow, pdfinfo and pdftotext. No predictor, statistics
producer, signal or checkpoint is imported. Visual inspection remains separate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from PIL import Image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign',type=Path,required=True)
    parser.add_argument('--presentation',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args();checks=[]
    def check(ok,message):
        checks.append({'check':message,'pass':bool(ok)})
        if not ok:raise AssertionError(message)
    def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    audit=json.loads((a.campaign/'independent-audit.json').read_text())
    render=json.loads((a.campaign/'render-receipt.json').read_text())
    check(audit['status']=='PASS','Independent numeric audit passed')
    check(render['analysis_sha256']==audit['input_sha256']['summary'],'Rendered summary bound to audited bytes')
    m=audit['recomputed']['partitions']['validation']['cohorts']['paired_common']
    for length in('5','7','10'):
        expected=m[length];actual=render['source_metrics'][length]
        for key in('matrix','n','reference_support','coverage','FP','FN','TP','TN'):
            check(actual[key]==expected[key],f'{length}s render source: {key}')
        for key in('macro_f1','sensitivity_afib','precision_afib','specificity'):
            x=actual['operational'][key];y=expected['operational'][key]
            check(x==y or x is not None and y is not None and abs(x-y)<1e-12,f'{length}s render metric {key}')
    for rel,value in render['output_files'].items():
        check(sha(a.presentation/rel)==value,f'Unchanged rendered output {rel}')
    for path in a.presentation.rglob('*'):
        if path.is_file():check(path.suffix.lower()in('.md','.pdf','.html','.txt','.png','.svg'),'Presentation file types: '+path.name)
    expected_stems={p.stem for p in(a.presentation/'figuras/svg').glob('*.svg')}
    check(len(expected_stems)>=9,'At least nine scientific figures')
    for stem in expected_stems:
        for ext in('png','pdf'):
            check((a.presentation/'figuras'/ext/(stem+'.'+ext)).is_file(),stem+' '+ext)
        image=Image.open(a.presentation/'figuras/png'/(stem+'.png'))
        check(image.width>=1800 and image.height>=900,stem+' export resolution')
        check(image.convert('RGB').getextrema()!=((255,255),(255,255),(255,255)),stem+' is not blank')
        ET.parse(a.presentation/'figuras/svg'/(stem+'.svg'))
    def svgtext(name):
        return ' '.join(ET.parse(a.presentation/'figuras/svg'/name).getroot().itertext())
    text=svgtext('01_macro_f1_validacion.svg')
    for length in('5','7','10'):
        value=f"{100*m[length]['operational']['macro_f1']:.2f} %"
        check(value in text,'Visible SVG Macro-F1 '+length+'s = '+value)
    matrices=svgtext('02_matrices_validacion.svg')
    for length in('5','7','10'):
        for row in m[length]['matrix']:
            for value in row:check(str(value)in matrices,'Visible matrix count '+str(value))
    pdf=a.presentation/'01_Resumen_Roberto.pdf'
    pdftext=subprocess.check_output(['pdftotext','-layout',str(pdf),'-'],text=True)
    info=subprocess.check_output(['pdfinfo',str(pdf)],text=True)
    pages=int(re.search(r'Pages:\s+(\d+)',info).group(1))
    check(4<=pages<=12,'Summary page count is plausible and bounded')
    check(len(pdftext)>5000,'Summary PDF has extractable substantive text')
    for length in('5','7','10'):
        check(f"{100*m[length]['operational']['macro_f1']:.2f}"in pdftext,'PDF contains audited Macro-F1 '+length+'s')
    for filename in('02_Informe_completo.html','03_Tablas_resultados.html'):
        body=(a.presentation/filename).read_text()
        for length in('5','7','10'):
            check(f"{100*m[length]['operational']['macro_f1']:.2f}"in body,filename+' Macro-F1 '+length+'s')
        for link in re.findall(r"(?:src|href)=['\"]([^'\"]+)['\"]",body):
            if link.startswith(('http:','https:','data:','#')):continue
            check((a.presentation/link).is_file(),filename+' local link '+link)
    words=len((a.presentation/'04_Mensaje_Teams.txt').read_text().split())
    check(150<=words<=200,'Teams draft contains 150–200 words')
    for path in(a.presentation/'PARA_ENVIAR_POR_TEAMS').glob('*'):
        match={'01_Resumen_Roberto.pdf':pdf,
            '02_MacroF1_validacion_completa.png':a.presentation/'figuras/png/01_macro_f1_validacion.png',
            '03_Matrices_validacion_completa.png':a.presentation/'figuras/png/02_matrices_validacion.png',
            '04_Resultados_por_participante.png':a.presentation/'figuras/png/04_resultados_participante.png'}[path.name]
        check(sha(path)==sha(match),'Teams copy identical: '+path.name)
    result={'schema':'e4c3_presentation_verification/1.0.0','status':'PASS','trained_forwards':0,
        'checks':checks,'check_count':len(checks),'pdf_pages':pages,'teams_word_count':words,
        'source_audit_sha256':sha(a.campaign/'independent-audit.json'),
        'visible_metrics_independently_recomputed':True,
        'limits':'Automated numeric/export/link checks; not a clinical usability study. Separate human inspection of rendered pages and figures is recorded in the closure receipt.'}
    with a.output.open('x')as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps({'status':'PASS','checks':len(checks),'pdf_pages':pages,'teams_words':words,'forwards':0}))


if __name__=='__main__':main()
