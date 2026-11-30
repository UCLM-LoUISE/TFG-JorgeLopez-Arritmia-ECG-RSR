"""Pruebas sintéticas de #93: huecos, trazabilidad y espectro irregular sin RAW privado."""
import copy
import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src/data'))
import characterize_ecg_captures as analysis


def batch(index, times, dropped=0):
    """Construye un lote mínimo con diagnósticos sintéticos y contexto estable."""
    result = {key: 0 for key in analysis.DIAGNOSTICS}
    result.update(type='ecg_batch', device_id='synthetic', session_id='session_001',
                  subject_id='subject_001', source='A0', lead='unknown', protocol='mqtt_tls',
                  acquisition_sampling_rate_hz=200, publish_interval_ms=100, queue_capacity=512,
                  dropped_samples=dropped, samples=[{'sample_index':index+i,'time_ms':t,'value':500+i}
                                                    for i,t in enumerate(times)])
    return result


class CaptureCharacterizationTest(unittest.TestCase):
    """Comprueba decisiones que podrían ocultar pérdidas o falsear frecuencias."""

    def test_gaps_distinguish_missing_indices_and_delayed_reads(self):
        """Un índice ausente corta incluso a dt corto; una pausa no inventa descartes."""
        t=np.array([0,5,10,20,36,41]); ix=np.array([10,11,12,15,16,17])
        runs=analysis.continuous_runs(t,ix)
        self.assertEqual(runs,[(0,3),(3,4),(4,6)])
        b=[batch(10,[0,5,10]),batch(15,[20,36,41],2)]
        result=analysis.temporal_summary(b,t,ix,np.arange(6)+500,runs)
        self.assertEqual(result['missing_indices'],2)
        self.assertEqual([g['missing_indices'] for g in result['discontinuities']],[2,0])
        self.assertEqual(result['dropped_delta'],2)
        self.assertEqual(result['received_rate_hz'],5*1000/41)

    def test_restarts_and_duplicates_are_not_silently_sorted(self):
        """Rechaza reinicios y duplicados en vez de fabricar una época continua."""
        for t,ix in [([5,5],[1,2]),([5,4],[1,2]),([0,5],[2,1])]:
            with self.assertRaises(ValueError):analysis.continuous_runs(t,ix)

    def test_quantiles_match_issue84_convention(self):
        """El percentil lower no interpola cifras respecto a #84."""
        self.assertEqual(analysis.stats([1,2,3,100])['median'],2)
        self.assertEqual(analysis.stats([1,2,3,100])['p95'],3)

    def test_selection_is_continuous_disjoint_and_deterministic(self):
        """Selecciona por tiempo, sin atravesar una interrupción entre dos tramos."""
        t=np.r_[np.arange(0,45001,5),np.arange(50000,100001,5)]
        ix=np.r_[np.arange(9001),np.arange(10000,20001)]
        runs=analysis.continuous_runs(t,ix);chosen=analysis.select_segments(t,runs)
        self.assertEqual(chosen,analysis.select_segments(t,runs));self.assertEqual(len(chosen),3)
        rows=set()
        for _,a,b in chosen:
            self.assertTrue(any(start<=a<b<=end for start,end in runs))
            self.assertFalse(rows.intersection(range(a,b)));rows.update(range(a,b))
            self.assertLessEqual(t[b-1]-t[a],12000)
            self.assertGreater(t[b-1]-t[a],11980)

    def test_short_capture_does_not_fabricate_spectral_segments(self):
        """Un tramo insuficiente se conserva sin inventar un análisis de 12 s."""
        t=np.arange(0,10000,5)
        self.assertEqual(analysis.select_segments(t,[(0,len(t))]),[])

    def test_lomb_scargle_recovers_50hz_with_irregular_times(self):
        """Recupera la frecuencia conocida pese al jitter, offset y tendencia."""
        rng=np.random.default_rng(93)
        t=np.cumsum(rng.integers(5,10,1800));t=t[t-t[0]<=12000]
        seconds=(t-t[0])/1000
        y=500+3*seconds+10*np.sin(2*np.pi*50.05*seconds)+4*np.sin(2*np.pi*1.3*seconds)
        _,peak=analysis.spectrum(t,y)
        self.assertAlmostEqual(peak['peak_hz'],50.05,places=2)
        self.assertGreater(peak['prominence_db'],15)

    def test_constant_and_discontinuous_spectra_are_not_misrepresented(self):
        """Una constante no crea pico y un hueco impide usar el periodograma."""
        t=np.arange(0,12001,5)
        power,peak=analysis.spectrum(t,np.full(len(t),500.))
        self.assertTrue(np.all(power==0));self.assertIsNone(peak['peak_hz'])
        with self.assertRaises(ValueError):analysis.spectrum(np.array([0,5,100]),np.array([1,2,3]))

    def test_previous_publish_cost_is_not_assigned_to_same_batch(self):
        """El informe vincula el aumento de descartes al diagnóstico del intento previo."""
        bs=[batch(0,[0,5]),batch(4,[20,25],2)]
        bs[0].update(queue_depth=490,oldest_sample_age_ms=100,last_publish_duration_ms=7)
        bs[1].update(queue_depth=480,oldest_sample_age_ms=150,last_publish_duration_ms=70)
        t=np.array([0,5,20,25]);ix=np.array([0,1,4,5]);runs=analysis.continuous_runs(t,ix)
        result=analysis.temporal_summary(bs,t,ix,np.array([500,501,502,503]),runs)
        update=result['drop_updates'][0]
        self.assertEqual(update['previous_attempt_duration_ms'],70)
        self.assertEqual(update['previous_snapshot_ms'],100)
        self.assertEqual(update['snapshot_ms'],170)
        self.assertEqual(update['previous_queue_depth'],490)

    def test_loader_checks_csv_metadata_and_malformed_raw(self):
        """Rechaza discrepancias de entradas sin omitir silenciosamente muestras."""
        with tempfile.TemporaryDirectory() as directory,patch.object(analysis,'ROOT',Path(directory)):
            root=Path(directory);sid='session_016';bs=[batch(1,[100,105,110])]
            raw=root/f'ml/data/real/raw/subject_001/{sid}/captura_mqtt_original.txt'
            meta=root/f'ml/data/real/metadata/subject_001/{sid}.json'
            processed=root/f'ml/data/real/processed/subject_001/{sid}/samples.csv'
            for p in [raw,meta,processed]:p.parent.mkdir(parents=True,exist_ok=True)
            raw.write_text(json.dumps(bs[0])+'\n')
            metadata={'session_id':sid,'capture':{'valid_messages':3,'total_lines_received':1},
                      'sample_range':{'first_sample_index':1,'last_sample_index':3,'first_time_ms':100,'last_time_ms':110}}
            meta.write_text(json.dumps(metadata))
            with processed.open('w',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['sample_index','time_ms','value','session_id']);writer.writeheader()
                writer.writerows([{**s,'session_id':sid} for s in bs[0]['samples']])
            self.assertEqual(len(analysis.load_capture(sid)[1]),3)
            changed=copy.deepcopy(metadata);changed['sample_range']['last_time_ms']=111;meta.write_text(json.dumps(changed))
            with self.assertRaisesRegex(ValueError,'Metadata y RAW'):analysis.load_capture(sid)
            meta.write_text(json.dumps(metadata));processed.write_text(processed.read_text().replace('501','900'))
            with self.assertRaisesRegex(ValueError,'CSV y RAW'):analysis.load_capture(sid)
            raw.write_text('{invalid}\n')
            with self.assertRaisesRegex(ValueError,'línea 1'):analysis.load_capture(sid)


if __name__=='__main__':
    unittest.main()
