"""
Démo automatique d'e-Constat : Chrome joue tout le parcours et vérifie chaque étape.

    python demo/demo.py                 fenêtre Chrome visible, rythme lent
                                        (ne pas cliquer dedans pendant la démo)
    python demo/demo.py --rapide        sans pauses
    python demo/demo.py --invisible     sans fenêtre

Prérequis : requirements.txt, puis « pip install playwright pypdf » et Google Chrome.
La vidéo, les captures et le bilan sont écrits dans demo/resultats/.
"""
import email
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta
from email import policy
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader

sys.stdout.reconfigure(encoding='utf-8')

ICI = Path(__file__).resolve().parent
PHOTOS = ICI / 'photos'
RESULTATS = ICI / 'resultats'
NOM_VIDEO = 'demo_econstat.webm'
URL = 'http://127.0.0.1:8123'
MDP = 'Demo-Constat-2026'
RAPIDE = '--rapide' in sys.argv
INVISIBLE = '--invisible' in sys.argv

# Personnes de la démo : toutes les coordonnées sont fictives
MALEK = dict(id='malek.mhamdi', prenom='Malek', nom='Mhamdi', tel='20 000 001',
             adresse='12 avenue Habib Bourguiba, Tunis', permis='DEMO-001', marque='Peugeot', modele='208',
             plaque='215 TUN 4821', assurance='Assurance Démo 1', police='POL-0001',
             degats='Avant droit enfoncé, phare cassé.',
             faits="Je roulais tout droit quand l'autre véhicule a changé de file.")
AMIRA = dict(id='amira.zoghlami', prenom='Amira', nom='Zoghlami', tel='20 000 002',
             adresse='5 rue de Carthage, Sousse', permis='DEMO-002', marque='Nissan', modele='Altima',
             plaque='198 TUN 7354', assurance='Assurance Démo 2', police='POL-0002',
             degats='Aile avant gauche arrachée.',
             faits="Je changeais de file, l'autre véhicule arrivait vite.")
YASSINE = dict(id='yassine.trabelsi', prenom='Yassine', nom='Trabelsi', tel='20 000 003',
               adresse='8 rue Ibn Khaldoun, Sfax', permis='DEMO-003', marque='Kia', modele='Rio',
               plaque='201 TUN 1100', assurance='Assurance Démo 1', police='POL-0003',
               degats='Pare-chocs arrière rayé.', faits="J'étais à l'arrêt au feu rouge.")
FATMA = dict(id='fatma.bensalah', prenom='فاطمة', nom='بن صالح', tel='20 000 004',
             adresse='شارع الحبيب بورقيبة، تونس', permis='DEMO-004', marque='Volkswagen', modele='Polo',
             plaque='222 TUN 3300', assurance='Assurance Démo 2', police='POL-0004',
             degats='خدش في الصدام الأمامي', faits='لم أتمكن من التوقف في الوقت المناسب')

# Bandeau de commentaire, conservé d'une page à l'autre
BANDEAU = """
(() => {
  const poser = () => {
    if (!document.body) return;
    let b = document.getElementById('demo-bandeau');
    if (!b) {
      b = document.createElement('div'); b.id = 'demo-bandeau';
      b.style.cssText = 'position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:99;width:max-content;max-width:92vw;' +
        'padding:12px 24px 10px;border-radius:10px;background:#1b2229;color:#fff;font:400 18px/1.4 Overpass,sans-serif;' +
        'text-align:center;pointer-events:none;border:3px solid #ffc928';
      document.body.append(b);
    }
    b.replaceChildren();
    const ligne = (cle, style) => {
      const t = sessionStorage.getItem(cle); if (!t) return;
      const d = document.createElement('div'); d.textContent = t; d.style.cssText = style; b.append(d);
    };
    ligne('demo', 'font-weight:800;font-size:22px');
    ligne('demo-detail', 'color:#d5dbe1');
    ligne('demo-ok', 'font-weight:800;color:#7ee2a8');
    ligne('demo-echec', 'font-weight:800;color:#ff9d92');
    b.hidden = !b.childNodes.length;
  };
  window.demoPoser = poser;
  document.addEventListener('DOMContentLoaded', poser);
})();
"""

# Explication affichée sous le titre de chaque étape
DETAILS = {
    "e-Constat : le constat amiable, à deux, en ligne":
        "Le conducteur A commence, le conducteur B le rejoint avec un code.",
    "Inscription : les champs vides sont refusés":
        "On envoie le formulaire vide pour voir les messages d'erreur.",
    "Malek Mhamdi crée son compte : conducteur A": "Son nom et son téléphone seront repris dans ses constats.",
    "Malek démarre le constat et joint trois photos":
        "L'accident, ses informations, son véhicule, ses photos et sa version des faits.",
    "L'IA analyse les trois photos": "Une vraie photo, une photo truquée et une facture.",
    "Le code est prêt à partager avec l'autre conducteur": "Il peut être copié ou envoyé par e-mail.",
    "Verdicts de l'IA : une photo authentique, une suspecte, une hors sujet":
        "Plus le repère est à droite de la jauge, plus la photo semble authentique.",
    "Avec une photo suspecte, la validation est refusée": "Malek essaie quand même de valider sa partie.",
    "Malek supprime les deux photos refusées": "Il ne reste que la vraie photo de la voiture.",
    "Amira Zoghlami crée son compte : conducteur B": "Chaque conducteur a son propre compte et son propre téléphone.",
    "Un mauvais code est refusé": "Après 5 erreurs, les essais sont bloqués pendant 10 minutes.",
    "Avec le bon code, Amira rejoint le constat": "Amira remplit sa partie avec sa propre version des faits.",
    "L'IA hésite sur une photo : une vérification humaine est conseillée":
        "Une photo incertaine n'empêche pas de valider.",
    "Amira valide sa partie": "Après validation, la partie est verrouillée.",
    "Malek valide à son tour : le constat est finalisé": "Les deux parties sont validées : le PDF devient définitif.",
    "Malek retrouve son constat dans sa liste": "Avec le code, le rôle, la date, le lieu et le statut.",
    "Deuxième constat : Yassine Trabelsi": "Cette fois, sans photo et sans e-mail.",
    "Yassine s'impatiente et envoie le formulaire trois fois": "Un seul constat doit être créé.",
    "Avec فاطمة بن صالح, qui écrit en arabe": "Le nom, l'adresse et les circonstances sont saisis en arabe.",
    "Espace administrateur : tous les constats": "L'administrateur voit les constats de tous les conducteurs.",
    "L'administrateur recherche un utilisateur": "Recherche par nom, e-mail ou identifiant.",
    "Le site s'adapte au téléphone": "Le même constat, sur un petit écran.",
}


class Demo:
    def __init__(self, page, contexte, dossier):
        self.p, self.ctx, self.dossier = page, contexte, dossier
        self.sessions, self.actuel = {}, None
        self.bilan = []

    # ---------- Outils ----------
    def pause(self, s=1.6):
        if not RAPIDE:
            self.p.wait_for_timeout(int(s * 1000))

    def dire(self, texte):
        print(f'\n{texte}', flush=True)
        detail = DETAILS.get(texte, '')
        self.p.evaluate("""([t, d]) => {
            sessionStorage.setItem('demo', t); sessionStorage.setItem('demo-detail', d);
            sessionStorage.removeItem('demo-ok'); sessionStorage.removeItem('demo-echec'); demoPoser();
        }""", [texte, detail])
        self.pause(2 + len(texte + detail) / 22)        # le temps de lire

    def verifier(self, nom, ok):
        self.bilan.append((nom, bool(ok)))
        print(f"   {'OK   ' if ok else 'ECHEC'}  {nom}", flush=True)
        self.p.evaluate("""([t, ok]) => {
            sessionStorage.removeItem('demo-ok'); sessionStorage.removeItem('demo-echec');
            sessionStorage.setItem(ok ? 'demo-ok' : 'demo-echec', (ok ? '✓ ' : '✗ ') + t); demoPoser();
        }""", [nom, bool(ok)])
        self.pause(2.6)

    def capture(self, nom):
        self.p.evaluate("document.getElementById('demo-bandeau').hidden = true")
        self.p.screenshot(path=str(RESULTATS / f'{nom}.png'), full_page=True)
        self.p.evaluate('demoPoser()')

    def aller(self, chemin):
        return self.p.goto(URL + chemin, wait_until='load')

    def cliquer(self, selecteur):
        """Clique et attend la page suivante (longtemps : l'analyse IA peut être lente)."""
        cible = self.p.locator(selecteur).first
        self.defiler(cible)
        if not RAPIDE:
            cible.evaluate("e => { e.style.outline = '5px solid #e0321f'; e.style.outlineOffset = '4px'; }")
            self.pause(1.6)
        with self.p.expect_navigation(timeout=900_000, wait_until='load'):
            cible.click(timeout=900_000)

    def defiler(self, cible):
        """Amène l'élément au centre de l'écran, en douceur (1,4 s)."""
        cible.evaluate("""(e, duree) => new Promise(fin => {
            const r = e.getBoundingClientRect(), h = innerHeight - 110, y0 = scrollY;
            const haut = r.height > h ? r.top - 20 : r.top - (h - r.height) / 2;
            const y1 = Math.max(0, Math.min(y0 + haut, document.documentElement.scrollHeight - innerHeight));
            if (!duree || Math.abs(y1 - y0) < 5) { scrollTo(0, y1); return fin(); }
            const t0 = performance.now();
            const pas = t => {
                const k = Math.min(1, (t - t0) / duree), d = k < .5 ? 2 * k * k : 1 - 2 * (1 - k) ** 2;
                scrollTo(0, y0 + (y1 - y0) * d);
                k < 1 ? requestAnimationFrame(pas) : fin();
            };
            requestAnimationFrame(pas);
        })""", 0 if RAPIDE else 1400)

    def montrer(self, selecteur):
        self.defiler(self.p.locator(selecteur).first)
        self.pause(4)

    def saisir(self, selecteur, valeur):
        champ = self.p.locator(selecteur)
        champ.evaluate("(e, d) => e.scrollIntoView({behavior: d ? 'auto' : 'smooth', block: 'center'})", RAPIDE)
        self.pause(.35)
        champ.fill(valeur)
        self.pause(.6)

    def texte(self):
        return self.p.inner_text('main')

    def devenir(self, qui):
        """Change d'utilisateur en échangeant les cookies, comme sur deux téléphones."""
        self.sessions[self.actuel] = self.ctx.cookies()
        self.ctx.clear_cookies()
        if self.sessions.get(qui):
            self.ctx.add_cookies(self.sessions[qui])
        self.actuel = qui

    # ---------- Actions ----------
    def inscrire(self, u):
        self.aller('/comptes/inscription/')
        for champ, valeur in (('first_name', u['prenom']), ('last_name', u['nom']), ('username', u['id']),
                              ('email', u['id'] + '@exemple.com'), ('telephone', u['tel']),
                              ('password1', MDP), ('password2', MDP)):
            self.saisir(f'[name={champ}]', valeur)
        self.cliquer('main button[type=submit]')

    def connecter(self, identifiant):
        self.aller('/comptes/connexion/')
        self.p.fill('[name=username]', identifiant)
        self.p.fill('[name=password]', MDP)
        self.cliquer('main button[type=submit]')

    def remplir(self, u):
        champs = {'partie-prenom': 'prenom', 'partie-nom': 'nom', 'partie-adresse': 'adresse',
                  'partie-telephone': 'tel', 'partie-numero_permis': 'permis', 'vehicule-marque': 'marque',
                  'vehicule-modele': 'modele', 'vehicule-immatriculation': 'plaque',
                  'vehicule-compagnie_assurance': 'assurance', 'vehicule-numero_police': 'police',
                  'vehicule-degats': 'degats', 'partie-circonstances': 'faits'}
        for champ, cle in champs.items():
            self.saisir(f'[name={champ}]', u[cle])

    def accident(self, lieu, email_b=''):
        quand = datetime.now() - timedelta(hours=3)
        self.p.fill('[name=date_accident]', quand.strftime('%Y-%m-%dT%H:%M'))
        self.pause(.6)
        self.saisir('[name=lieu]', lieu)
        self.saisir('[name=email_b]', email_b)

    def joindre(self, *noms):
        self.p.set_input_files('input[type=file]', [str(PHOTOS / n) for n in noms])
        self.montrer('.depot')

    def pdf(self, code):
        r = self.ctx.request.get(f'{URL}/constats/{code}/pdf/')
        (RESULTATS / f'constat_{code}.pdf').write_bytes(r.body())
        return ' '.join((p.extract_text() or '') for p in PdfReader(io.BytesIO(r.body())).pages)

    def verdict(self, classe):
        return self.p.locator(f'.verdict-{classe}').count()

    def rejoindre(self, code):
        self.aller('/')
        self.montrer('.rejoindre')
        self.p.fill('[name=code]', code)
        self.pause(1.5)
        self.cliquer('.rejoindre button')

    # ---------- Scénario ----------
    def jouer(self):
        p = self.p

        self.aller('/')
        self.dire("e-Constat : le constat amiable, à deux, en ligne")
        self.verifier("La page d'accueil s'affiche", p.locator('.route').count() == 1)
        self.montrer('.controle')
        self.capture('01_accueil')
        self.aller('/constats/')
        self.verifier("Sans compte, les constats sont protégés", '/comptes/connexion/' in p.url)

        self.dire("Inscription : les champs vides sont refusés")
        self.aller('/comptes/inscription/')
        self.cliquer('main button[type=submit]')
        self.verifier("Les erreurs d'inscription s'affichent", p.locator('.erreur').count() >= 4)
        self.pause()
        self.dire("Malek Mhamdi crée son compte : conducteur A")
        self.devenir('malek')
        self.inscrire(MALEK)
        self.verifier("Malek Mhamdi a un compte", 'Malek Mhamdi' in p.inner_text('header'))

        self.dire("Malek démarre le constat et joint trois photos")
        self.cliquer('.cote-a .btn')
        self.verifier("Le nom est repris du compte", p.input_value('[name=partie-nom]') == 'Mhamdi')
        self.accident('Avenue Habib Bourguiba, Tunis', 'amira.zoghlami@exemple.com')
        self.remplir(MALEK)
        self.joindre('voiture_a.jpg', 'truquee.jpg', 'facture.jpg')
        self.verifier("L'aperçu des trois photos s'affiche", p.locator('.apercus img').count() == 3)
        self.dire("L'IA analyse les trois photos")
        self.cliquer('main button[type=submit]')
        code = p.inner_text('#code-valeur').strip()
        self.verifier(f"Le constat est créé, code {code}", len(code) == 8)
        self.dire("Le code est prêt à partager avec l'autre conducteur")
        self.montrer('.partage')

        courriers = [email.message_from_bytes(f.read_bytes(), policy=policy.default)
                     for f in (self.dossier / 'emails').glob('*')]
        self.verifier("Un e-mail contenant le code est généré pour Amira",
                      any(code in m.get_body().get_content() and 'amira.zoghlami@exemple.com' in m['To']
                          for m in courriers))

        self.dire("Verdicts de l'IA : une photo authentique, une suspecte, une hors sujet")
        self.montrer('.alerte-suspecte')
        self.montrer('.photos')
        self.pause(3)
        self.verifier("IA : la vraie photo est authentique", self.verdict('authentique') == 1)
        self.verifier("IA : la photo truquée est suspecte", self.verdict('suspecte') == 1)
        self.verifier("IA : la facture n'est pas une voiture", self.verdict('non_voiture') == 1)
        self.verifier("Une alerte signale la photo suspecte", p.locator('.alerte-suspecte').count() == 1)
        self.capture('02_verdicts_ia')

        self.dire("Avec une photo suspecte, la validation est refusée")
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier("La validation est bloquée", 'Validation impossible' in self.texte())
        self.pause()
        self.verifier("Le PDF porte la mention provisoire", 'provisoire' in self.pdf(code).lower())

        self.dire("Malek supprime les deux photos refusées")
        self.cliquer('a:text-is("Modifier ma partie")')
        for _ in range(2):
            self.montrer('.mes-photos')
            with p.expect_navigation():
                p.locator('.mes-photos form').nth(1).locator('button').click()
        self.verifier("Les photos refusées sont supprimées", p.locator('.mes-photos img').count() == 1)
        self.pause()

        self.dire("Amira Zoghlami crée son compte : conducteur B")
        self.devenir('amira')
        self.inscrire(AMIRA)
        self.verifier("Amira Zoghlami a un compte", 'Amira Zoghlami' in p.inner_text('header'))
        r = self.ctx.request.get(f'{URL}/constats/{code}/')
        self.verifier("Sans le code, Amira ne peut pas ouvrir le constat", r.status == 404)

        self.dire("Un mauvais code est refusé")
        self.rejoindre('ABCD1234')
        self.verifier("Le mauvais code est refusé", 'Code invalide' in self.texte())
        self.pause()
        self.dire("Avec le bon code, Amira rejoint le constat")
        self.rejoindre(code.lower())
        self.verifier("Le code est accepté, même en minuscules", p.locator('.entete-b').count() == 1)
        self.remplir(AMIRA)
        self.joindre('voiture_b.jpg', 'voiture_b2.jpg')
        self.cliquer('main button[type=submit]')
        self.verifier("Les deux parties sont réunies", p.locator('.partie-corps .infos').count() == 2)
        self.dire("L'IA hésite sur une photo : une vérification humaine est conseillée")
        self.montrer('.alerte-verifier')
        self.montrer('.partie-b .photos')
        self.verifier("IA : une photo incertaine est à vérifier",
                      self.verdict('incertain') == 1 and p.locator('.alerte-verifier').count() == 1)

        self.dire("Amira valide sa partie")
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier("La partie d'Amira est validée", 'Votre partie est validée' in self.texte())
        self.aller(f'/constats/{code}/modifier-ma-partie/')
        self.verifier("Une partie validée n'est plus modifiable", 'plus modifiable' in self.texte())
        self.pause()

        self.dire("Malek valide à son tour : le constat est finalisé")
        self.devenir('malek')
        self.aller(f'/constats/{code}/')
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier("Le constat est finalisé", p.locator('.statut-finalise').count() == 1)
        self.montrer('.trajet')
        self.montrer('.parties')
        self.capture('03_constat_finalise')
        contenu = self.pdf(code)
        self.verifier("Le PDF final contient Malek Mhamdi et Amira Zoghlami",
                      all(x in contenu for x in ('Mhamdi', 'Zoghlami', code)))
        self.verifier("Le PDF final n'est plus provisoire", 'provisoire' not in contenu.lower())
        self.aller('/constats/')
        self.dire("Malek retrouve son constat dans sa liste")
        self.verifier("La liste affiche le constat", code in self.texte())

        self.dire("Deuxième constat : Yassine Trabelsi")
        self.devenir('yassine')
        self.inscrire(YASSINE)
        self.cliquer('.cote-a .btn')
        self.accident('Route de Gabès, Sfax')
        self.remplir(YASSINE)
        self.dire("Yassine s'impatiente et envoie le formulaire trois fois")
        with p.expect_navigation(timeout=900_000, wait_until='load'):
            p.evaluate("const f = document.querySelector('main form'); for (let i = 0; i < 3; i++) f.requestSubmit();")
        code2 = p.inner_text('#code-valeur').strip()
        self.verifier("Un constat sans photo ni e-mail est accepté", len(code2) == 8)
        self.aller('/constats/')
        self.verifier("Un triple envoi ne crée qu'un seul constat", p.locator('tbody tr').count() == 1)
        self.pause()
        self.dire("Avec فاطمة بن صالح, qui écrit en arabe")
        self.devenir('fatma')
        self.inscrire(FATMA)
        self.rejoindre(code2)
        self.remplir(FATMA)
        self.cliquer('main button[type=submit]')
        self.montrer('.parties')
        self.verifier("Le texte arabe s'affiche sur le site", FATMA['nom'] in self.texte())
        self.capture('04_constat_arabe')
        arabe = self.pdf(code2)
        self.verifier("Le texte arabe est lisible dans le PDF",
                      any('؀' <= c <= 'ۿ' or 'ﭐ' <= c <= '﻿' for c in arabe))
        r = self.ctx.request.get(f'{URL}/constats/{code}/')
        self.verifier("Le constat de Malek et Amira reste privé", r.status == 404)
        r = self.ctx.request.get(f'{URL}/comptes/utilisateurs/')
        self.verifier("Un conducteur n'accède pas aux utilisateurs", r.status == 403)

        self.dire("Espace administrateur : tous les constats")
        self.devenir('admin')
        self.connecter('admin.demo')
        self.aller('/constats/')
        self.verifier("L'administrateur voit les deux constats", code in self.texte() and code2 in self.texte())
        self.pause()
        self.capture('05_admin_constats')
        self.dire("L'administrateur recherche un utilisateur")
        self.aller('/comptes/utilisateurs/')
        self.verifier("L'administrateur voit tous les comptes", p.locator('.user-cell').count() == 5)
        p.fill('.recherche input', 'zoghlami')
        self.pause()
        self.cliquer('.recherche button')
        self.verifier("La recherche trouve Amira Zoghlami",
                      p.locator('.user-cell').count() == 1 and 'Amira' in self.texte())
        self.pause()

        self.dire("Le site s'adapte au téléphone")
        self.devenir('malek')
        p.set_viewport_size({'width': 390, 'height': 720})
        self.aller(f'/constats/{code}/')
        self.verifier("Pas de débordement sur téléphone",
                      p.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        self.montrer('.parties')
        self.capture('06_telephone')
        p.set_viewport_size({'width': 1280, 'height': 720})

        self.aller('/')
        self.cliquer('button:text-is("Se déconnecter")')
        self.verifier("La déconnexion fonctionne", '/comptes/connexion/' in p.url)
        n = sum(ok for _, ok in self.bilan)
        self.dire(f"Démo terminée : {n} vérifications réussies sur {len(self.bilan)}")
        self.pause(6)


def main(scenario=Demo):
    shutil.rmtree(RESULTATS, ignore_errors=True)
    RESULTATS.mkdir()
    tmp = Path(tempfile.mkdtemp(prefix='econstat_demo_'))
    (tmp / 'emails').mkdir()
    env = {**os.environ, 'DJANGO_SETTINGS_MODULE': 'demo.reglages', 'DEMO_DOSSIER': str(tmp),
           'DJANGO_SUPERUSER_PASSWORD': MDP, 'PYTHONIOENCODING': 'utf-8'}
    manage = [sys.executable, str(ICI.parent / 'manage.py')]
    subprocess.run([*manage, 'migrate', '-v', '0'], env=env, cwd=ICI.parent, check=True)
    subprocess.run([*manage, 'createsuperuser', '--noinput', '--username', 'admin.demo',
                    '--email', 'admin@exemple.com', '-v', '0'], env=env, cwd=ICI.parent, check=True)

    journal = open(tmp / 'serveur.log', 'w', encoding='utf-8')
    serveur = subprocess.Popen([sys.executable, str(ICI / 'serveur.py')], env=env, cwd=ICI.parent,
                               stdout=journal, stderr=journal)
    demo, erreur = None, None
    try:
        try:
            urllib.request.urlopen('http://127.0.0.1:8000', timeout=2)
            print("ATTENTION : un autre serveur tourne sur le port 8000. Chaque serveur charge 2,7 Go d'IA ; "
                  "arrêtez-le si l'ordinateur a 8 Go de mémoire, sinon l'analyse sera très lente.")
        except OSError:
            pass
        print("Chargement de l'IA, entre 30 secondes et quelques minutes...", flush=True)
        for _ in range(1200):
            if serveur.poll() is not None:
                sys.exit('Le serveur de démo ne démarre pas : ' + (tmp / 'serveur.log').read_text('utf-8')[-1500:])
            try:
                urllib.request.urlopen(URL, timeout=2)
                break
            except OSError:
                time.sleep(.5)
        with sync_playwright() as pw:
            chrome = pw.chromium.launch(channel='chrome', headless=INVISIBLE, args=[
                # Chrome ne doit pas se mettre en pause si une autre fenêtre le recouvre
                '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding',
                '--disable-features=CalculateNativeWinOcclusion'])
            taille = {'width': 1280, 'height': 720}
            ctx = chrome.new_context(viewport=taille, record_video_dir=str(tmp / 'video'), record_video_size=taille)
            ctx.add_init_script(BANDEAU)
            page = ctx.new_page()
            page.on('dialog', lambda d: d.accept())
            demo = scenario(page, ctx, tmp)
            try:
                demo.jouer()
            except Exception as e:
                erreur = f'{type(e).__name__} : {e}'
                try:
                    page.screenshot(path=str(RESULTATS / 'erreur.png'), timeout=10_000)
                except Exception:
                    pass        # la capture d'erreur est facultative
            ctx.close()
            page.video.save_as(str(RESULTATS / NOM_VIDEO))
            chrome.close()
    finally:
        serveur.terminate()
        serveur.wait()
        journal.close()

    echecs = [nom for nom, ok in demo.bilan if not ok]
    lignes = [f"{'OK   ' if ok else 'ECHEC'}  {nom}" for nom, ok in demo.bilan]
    lignes.append(f'\n{len(demo.bilan) - len(echecs)} vérifications réussies sur {len(demo.bilan)}')
    if erreur:
        lignes.append(f'DÉMO INTERROMPUE : {erreur}')
    (RESULTATS / 'bilan.txt').write_text('\n'.join(lignes), encoding='utf-8')
    print('\n' + '\n'.join(lignes[len(demo.bilan):]))
    for nom in echecs:
        print('ECHEC :', nom)
    print('Résultats :', RESULTATS)
    shutil.copy(tmp / 'serveur.log', RESULTATS / 'serveur.log')
    shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if echecs or erreur else 0)


if __name__ == '__main__':
    main()
