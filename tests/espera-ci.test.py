#!/usr/bin/env python3
"""Pruebas de espera-ci. No toca herdr ni GitHub: el tick corre con foto y registro de prueba y un herdr-agente falso."""
import importlib.machinery, importlib.util, json, os, subprocess, sys, tempfile, time, unittest

BIN = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('-') else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'bin')
del sys.argv[1:]
ARCH = f'{BIN}/espera-ci'
l = importlib.machinery.SourceFileLoader('espera_ci', ARCH)
s = importlib.util.spec_from_loader(l.name, l)
m = importlib.util.module_from_spec(s)
l.exec_module(m)
SHA = 'a' * 40


def esp(**k):
    return {'id': 'x', 'pr': 1, 'sha': SHA, 'desde': 100, 'plazo': 10_000, 'reintentos': 0, 'visto': None,
            'destino': {'tipo': 'lanzar', 'nombre': 'v', 'brief': 'b', 'cwd': 'c'}, **k}


def foto(checks='SUCCESS', head=SHA, at=500, numero=1):
    return {'at': {'prs': at}, 'prs': [{'number': numero, 'head': head, 'checks': checks}]}


class Juzgar(unittest.TestCase):
    def test_resultados(self):
        for f, r in [(foto(), 'verde'), (foto('FAILURE'), 'rojo'), (foto('PENDING'), 'sigue'), (foto(None), 'sigue'),
                     (foto(head='b' * 40), 'head-cambió'), (foto(numero=2), 'cerrado')]:
            self.assertEqual(m.juzgar(esp(), f, 600), r)

    def test_foto_vieja_o_anterior_no_decide(self):
        self.assertEqual(m.juzgar(esp(), foto(at=90), 200), 'sigue')
        self.assertEqual(m.juzgar(esp(), foto(at=500), 500 + m.FOTO_MAX_S + 1), 'sigue')
        self.assertEqual(m.juzgar(esp(), {}, 600), 'sigue')

    def test_plazo_gana(self):
        self.assertEqual(m.juzgar(esp(plazo=550), foto(), 600), 'plazo')


class Confirma(unittest.TestCase):
    def test_dos_fotos_distintas(self):
        a, e = m.confirma(esp(), 'verde', 1)
        self.assertFalse(a)
        self.assertFalse(m.confirma(e, 'verde', 1)[0])
        self.assertTrue(m.confirma(e, 'verde', 2)[0])

    def test_cambio_de_opinion_reinicia(self):
        _, e = m.confirma(esp(), 'verde', 1)
        _, e = m.confirma(e, 'rojo', 2)
        self.assertFalse(m.confirma(e, 'verde', 3)[0])
        self.assertIsNone(m.confirma(e, 'sigue', 3)[1]['visto'])

    def test_plazo_no_espera(self):
        self.assertTrue(m.confirma(esp(), 'plazo', 1)[0])


class CiState(unittest.TestCase):
    def test_lectura(self):
        self.assertEqual(m.lee_ci_state('SUCCESS\t1\tj\n', 0), ('verde', [], []))
        self.assertIsNone(m.lee_ci_state('', 2))
        self.assertIsNone(m.lee_ci_state('SUCCESS\t1\ta\nPENDING\t2\tb\nresumen\n', 1))
        self.assertEqual(m.lee_ci_state('FAILURE\t1\ta\nCANCELLED\t2\tb\nIGNORED\t3\tc (x)\n', 1), ('rojo', ['a', 'b'], ['1', '2']))
        self.assertEqual(m.lee_ci_state('CANCELLED\t2\tb\n', 1), ('cancelado', ['b'], ['2']))

    def test_sin_jobs_no_decide(self):
        self.assertIsNone(m.lee_ci_state('no gating run\n', 1))


class Forma(unittest.TestCase):
    def test_tabla(self):
        h = 10_000
        for ult, ctx, cwd, pan, r in [(h - 60, 90_000, True, 'muerto', 'reanudar'), (h - 60, 90_000, True, 'con-marca', 'reanudar'),
                                      (h - 60, 90_000, True, 'ocupado', 'nueva'), (h - 3400, 90_000, True, 'muerto', 'nueva'),
                                      (h - 60, 150_001, True, 'muerto', 'nueva'), (h - 60, 90_000, False, 'muerto', 'nueva'),
                                      (None, None, True, 'muerto', 'nueva')]:
            self.assertEqual(m.forma(ult, ctx, cwd, pan, h), r)

    def test_nombres(self):
        self.assertEqual(m.siguiente('verify-pila-full-67'), 'verify-pila-full-67-e1')
        self.assertEqual(m.siguiente('verify-pila-full-67-e1'), 'verify-pila-full-67-e2')


class Tick(unittest.TestCase):
    """Corre el ejecutable de verdad; herdr, herdr-agente y ci-state son falsos."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        d = self.d = self.t.name
        os.makedirs(f'{d}/bin')
        for n, c in [('herdr', 'echo \'{"result":{"agents":[]}}\''),
                     ('herdr-agente', f'echo "$@" >> {d}/lanzados; exit ${{FALLA:-0}}'),
                     ('gh', f'echo "$@" >> {d}/gh'),
                     ('ci-state', f'cat {d}/ci; exit $(cat {d}/ci-rc)')]:
            open(f'{d}/bin/{n}', 'w').write(f'#!/bin/bash\n{c}\n')
            os.chmod(f'{d}/bin/{n}', 0o755)
        self.brief = f'{d}/brief.md'
        open(self.brief, 'w').write('x')
        self.ci('SUCCESS\t1\tj\n', 0)
        self.env = {**os.environ, 'ESPERAS_DIR': f'{d}/e', 'ESPERAS_FOTO': f'{d}/foto.json', 'ESPERAS_APAGADO': f'{d}/apagado',
                    'ESPERAS_CI_STATE': f'{d}/bin/ci-state', 'FLOTA_REPO': 'acme/app', 'FLOTA_CWD': d, 'PATH': f"{d}/bin:{os.environ['PATH']}", 'COLA_MEM_MB': '1'}
        for k in ('CLAUDE_CODE_SESSION_ID', 'HERDR_AGENTE_NOMBRE', 'HERDR_AGENTE_BRIEF', 'HERDR_WORKSPACE_ID'):
            self.env.pop(k, None)

    def tearDown(self):
        self.t.cleanup()

    def ci(self, salida, rc):
        open(f'{self.d}/ci', 'w').write(salida)
        open(f'{self.d}/ci-rc', 'w').write(str(rc))

    def corre(self, *a, env=None):
        return subprocess.run([ARCH, *map(str, a)], capture_output=True, text=True, env={**self.env, **(env or {})})

    def foto(self, checks='SUCCESS', head=SHA):
        with open(f'{self.d}/foto.json', 'w') as f:
            json.dump({'at': {'prs': time.time()}, 'prs': [{'number': 7, 'head': head, 'checks': checks}]}, f)
        time.sleep(0.02)

    def lanzados(self):
        p = f'{self.d}/lanzados'
        return open(p).read().splitlines() if os.path.exists(p) else []

    def registra(self, *a):
        r = self.corre(7, '--sha', SHA, '--lanzar', 'verify-7', self.brief, *a)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), f'ESPERA 7-{SHA[:8]}-verify-7')
        time.sleep(0.02)

    def test_verde_lanza_una_sola_vez_tras_dos_fotos(self):
        self.registra()
        self.foto(); self.corre('tick')
        self.assertEqual(self.lanzados(), [])
        self.foto(); self.corre('tick')
        self.assertEqual(len(self.lanzados()), 1)
        self.assertIn('estado=verde', self.lanzados()[0])
        self.foto(); self.corre('tick')
        self.assertEqual(len(self.lanzados()), 1)
        self.assertEqual(self.corre('lista').stdout, '')

    def test_registrar_dos_veces_es_una_espera(self):
        self.registra(); self.registra()
        self.assertEqual(len(self.corre('lista').stdout.splitlines()), 1)

    def test_seco_no_cambia_nada(self):
        self.registra()
        self.foto(); self.corre('tick')
        self.foto()
        self.assertIn('actuaría', self.corre('tick', '--seco').stdout)
        self.assertEqual(self.lanzados(), [])
        self.assertEqual(len(self.corre('lista').stdout.splitlines()), 1)

    def test_pendiente_no_llama_a_ci_state_ni_lanza(self):
        self.registra()
        self.ci('', 9)
        for _ in range(3):
            self.foto('PENDING'); self.corre('tick')
        self.assertEqual(self.lanzados(), [])

    def test_rojo_con_lanzar_no_abre_sesion(self):
        self.ci('FAILURE\t1\tj\n', 1)
        self.registra()
        self.foto('FAILURE'); self.corre('tick')
        self.foto('FAILURE'); self.corre('tick')
        self.assertEqual(self.lanzados(), [])
        self.assertEqual(self.corre('lista').stdout, '')

    def test_reintento_relanza_y_sigue_esperando(self):
        self.ci('FAILURE\t42\tj\n', 1)
        self.registra('--reintentos', 1)
        self.foto('FAILURE'); self.corre('tick')
        self.foto('FAILURE'); self.corre('tick')
        self.assertIn('run rerun 42 --failed', open(f'{self.d}/gh').read())
        self.assertEqual(len(self.corre('lista').stdout.splitlines()), 1)
        self.assertEqual(self.lanzados(), [])

    def test_ci_en_curso_segun_ci_state_no_decide(self):
        self.ci('PENDING\t1\tj\n', 1)
        self.registra()
        self.foto(); self.corre('tick')
        self.foto(); self.corre('tick')
        self.assertEqual(self.lanzados(), [])
        self.assertEqual(len(self.corre('lista').stdout.splitlines()), 1)

    def test_falla_de_lanzamiento_se_reintenta_y_termina(self):
        self.registra()
        for _ in range(5):
            self.foto(); self.corre('tick', env={'FALLA': '1'})
        self.assertEqual(len(self.lanzados()), 3)
        self.assertEqual(self.corre('lista').stdout, '')

    def test_freno_de_memoria_no_lanza_y_lo_deja_dicho_una_vez(self):
        self.registra()
        for _ in range(4):
            self.foto(); self.corre('tick', env={'COLA_MEM_MB': '99999999'})
        self.assertEqual(self.lanzados(), [])
        self.assertEqual(open(f'{self.d}/e/log').read().count('espera memoria'), 1)
        self.foto(); self.corre('tick')
        self.assertEqual(len(self.lanzados()), 1)

    def test_lanzando_huerfano_vuelve_a_pendiente(self):
        self.registra()
        d = f'{self.d}/e'
        os.makedirs(f'{d}/lanzando')
        n = os.listdir(f'{d}/pendiente')[0]
        os.rename(f'{d}/pendiente/{n}', f'{d}/lanzando/{n}')
        self.foto(); self.corre('tick')
        self.assertEqual(os.listdir(f'{d}/lanzando'), [])
        self.assertEqual(os.listdir(f'{d}/pendiente'), [n])

    def test_apagado_responde_error(self):
        open(f'{self.d}/apagado', 'w').close()
        r = self.corre(7, '--sha', SHA, '--lanzar', 'v', self.brief)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.corre('lista').stdout, '')

    def test_sha_corto_y_sesion_sin_herdr_agente(self):
        self.assertNotEqual(self.corre(7, '--sha', 'abc', '--lanzar', 'v', self.brief).returncode, 0)
        self.assertNotEqual(self.corre(7, '--sha', SHA, '--al-despertar', 'x').returncode, 0)

    def test_continuar_abre_sesion_nueva_si_no_hay_transcript(self):
        r = self.corre(7, '--sha', SHA, '--al-despertar', 'Decide.', env={'CLAUDE_CODE_SESSION_ID': 'sid-no-existe',
                       'HERDR_AGENTE_NOMBRE': 'verify-3', 'HERDR_AGENTE_BRIEF': self.brief, 'HERDR_AGENTE_CWD': self.d})
        self.assertEqual(r.returncode, 0, r.stderr)
        time.sleep(0.02)
        self.foto(); self.corre('tick')
        self.foto(); self.corre('tick')
        self.assertEqual(len(self.lanzados()), 1)
        self.assertTrue(self.lanzados()[0].startswith('verify-3-e1 '))
        self.assertNotIn('--reanudar', self.lanzados()[0])
        self.assertIn('Decide.', self.lanzados()[0])


unittest.main(verbosity=1)
