"""
Vidéo de présentation d'e-Constat (environ 5 minutes), sans commentaires à l'écran.

    python demo/video.py --invisible

Scénario : Malek (A) joint deux photos de la même voiture, dont une truquée. Amira (B) reçoit
le code par e-mail, rejoint le constat avec une photo truquée, puis la remplace.
Même prérequis que demo.py. Résultat : demo/video/presentation.webm
"""
import base64
import email
import html
import io
import re
from email import policy

import pypdfium2
from pypdf import PdfReader

import demo
from demo import AMIRA, MALEK, URL, Demo

demo.RESULTATS = demo.ICI / 'video'
demo.NOM_VIDEO = 'presentation.webm'

# Les véhicules correspondent aux photos
MALEK.update(marque='Nissan', modele='Maxima', degats='Avant entièrement enfoncé, capot plié, portes rayées.')
AMIRA.update(marque='Nissan', modele='Altima', degats='Aile avant gauche arrachée, pare-chocs décroché.')

# Souris visible à l'écran (Chrome ne la filme pas), avec un cercle à chaque clic
demo.BANDEAU = """
(() => {
  if (window.top !== window) return;
  const poser = () => {
    const c = document.createElement('div');
    c.innerHTML = '<svg width="30" height="38" viewBox="0 0 15 19"><path d="M1 1v14l3.6-3.2 2.5 5.7 2.4-1-2.5-5.6H12z" fill="#111" stroke="#fff" stroke-width="1.2"/></svg>';
    c.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;will-change:transform';
    document.body.append(c);
    const aller = (x, y) => { c.style.transform = `translate(${x - 2}px,${y - 2}px)`; };
    aller(+sessionStorage.getItem('sx') || 640, +sessionStorage.getItem('sy') || 400);
    addEventListener('mousemove', e => { aller(e.clientX, e.clientY); sessionStorage.setItem('sx', e.clientX); sessionStorage.setItem('sy', e.clientY); }, true);
    addEventListener('mousedown', e => {
      const r = document.createElement('div');
      r.style.cssText = `position:fixed;left:${e.clientX - 24}px;top:${e.clientY - 24}px;width:48px;height:48px;border-radius:50%;border:5px solid #e0321f;z-index:2147483646;pointer-events:none`;
      document.body.append(r);
      r.animate([{transform: 'scale(.3)', opacity: 1}, {transform: 'scale(1.3)', opacity: 0}], 550).onfinish = () => r.remove();
    }, true);
  };
  document.addEventListener('DOMContentLoaded', poser);
})();
"""

BASE = '<!DOCTYPE html><html lang="fr"><meta charset="utf-8"><link rel="stylesheet" href="/static/css/style.css?v=3">'


class Presentation(Demo):
    x, y = 640, 400

    # ---------- Outils ----------
    def dire(self, texte):
        print(f'\n{texte}', flush=True)

    def verifier(self, nom, ok):
        self.bilan.append((nom, bool(ok)))
        print(f"   {'OK   ' if ok else 'ECHEC'}  {nom}", flush=True)

    def page_speciale(self, chemin, contenu):
        """Page propre à la vidéo (carton, messagerie, lecteur PDF), servie sans passer par Django."""
        self.p.route(URL + chemin, lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=BASE + contenu))
        self.aller(chemin)

    def carton(self, titre, nom, fond, encre):
        self.page_speciale('/__carton__/' + re.sub(r'\W', '', titre + nom),
                           f'<body style="background:{fond};color:{encre};display:grid;place-content:center;text-align:center">'
                           f'<h1 style="font-size:76px;margin:0">{titre}</h1><p style="font-size:34px;margin:0 auto">{nom}</p>')
        self.pause(1.9)

    def viser(self, cible):
        self.defiler(cible)
        b = cible.bounding_box()
        x, y = b['x'] + min(b['width'] / 2, 240), b['y'] + b['height'] / 2
        n = 1 if demo.RAPIDE else 22
        for k in range(1, n + 1):
            t = k / n
            t = t * t * (3 - 2 * t)
            self.p.mouse.move(self.x + (x - self.x) * t, self.y + (y - self.y) * t)
            if n > 1:
                self.p.wait_for_timeout(14)
        self.x, self.y = x, y
        self.pause(.35)

    def cliquer(self, selecteur, page_suivante=True):
        cible = self.p.locator(selecteur).first
        self.viser(cible)
        if page_suivante:
            with self.p.expect_navigation(timeout=900_000, wait_until='load'):
                cible.click(timeout=900_000)
        else:
            cible.click()
        self.pause(1)

    def montrer(self, selecteur, duree=3.0):
        self.defiler(self.p.locator(selecteur).first)
        self.pause(duree)

    def saisir(self, selecteur, valeur):
        champ = self.p.locator(selecteur)
        champ.evaluate("e => e.scrollIntoView({behavior: 'smooth', block: 'center'})")
        self.pause(.25)
        champ.fill('')
        champ.press_sequentially(valeur, delay=0 if demo.RAPIDE else (8 if len(valeur) > 35 else 20))
        self.pause(.25)

    def joindre(self, *noms):
        self.viser(self.p.locator('.depot'))
        self.p.set_input_files('input[type=file]', [str(demo.PHOTOS / n) for n in noms])
        self.montrer('.apercus', 3)

    def connecter(self, identifiant):
        self.aller('/')
        self.pause(.6)
        self.cliquer('.nav a:text-is("Se connecter")')
        self.saisir('[name=username]', identifiant)
        self.saisir('[name=password]', demo.MDP)
        self.cliquer('main button[type=submit]')

    def inscrire(self, u):
        self.aller('/')
        self.pause(.8)
        self.cliquer('.nav a:text-is("Créer un compte")')
        for champ, valeur in (('first_name', u['prenom']), ('last_name', u['nom']), ('username', u['id']),
                              ('email', u['id'] + '@exemple.com'), ('telephone', u['tel']),
                              ('password1', demo.MDP), ('password2', demo.MDP)):
            self.saisir(f'[name={champ}]', valeur)
        self.cliquer('main button[type=submit]')

    def messagerie(self, code):
        """Affiche l'e-mail réellement produit par le site pour Amira."""
        for f in (self.dossier / 'emails').glob('*'):
            m = email.message_from_bytes(f.read_bytes(), policy=policy.default)
            texte = m.get_body().get_content()
            if code in texte and 'amira' in m['To']:
                break
        else:
            raise AssertionError("L'e-mail pour Amira est introuvable")
        corps = re.sub(r'(https?://\S+)', r'<a href="\1">\1</a>', html.escape(texte.strip().rstrip('-').strip()))      # tirets ajoutés par le fichier d'e-mail
        corps = corps.replace(f'Code du constat : {code}',
                              f'Code du constat : <strong id="code-mail" style="font-size:1.5em">{code}</strong>', 1)
        sujet = html.escape(m['Subject'])
        self.page_speciale('/__messagerie__/', f'''
<body><header class="topbar"><div class="topbar-inner"><strong style="font-size:1.3rem">Messagerie</strong>
<span class="utilisateur">{html.escape(m['To'])}</span></div></header>
<main class="conteneur"><h1>Boîte de réception (1)</h1>
<button id="mail" class="carte" style="width:100%;border:0;font:inherit;text-align:left;cursor:pointer">
<strong style="font-size:1.15rem">{sujet}</strong><br><span class="sous-texte">e-Constat, à l'instant</span></button>
<article id="lu" class="carte" hidden><h2>{sujet}</h2><p class="sous-texte">De : e-Constat<br>À : {html.escape(m['To'])}</p>
<div style="white-space:pre-line;font-size:1.1rem">{corps}</div></article></main>
<script>mail.onclick = () => {{ mail.hidden = true; mail.style.display = 'none'; lu.hidden = false; }}</script>''')
        self.verifier("L'e-mail du site contient le code", True)

    def telecharger_pdf(self, code):
        bouton = self.p.locator('a:text-is("Télécharger le PDF")')
        self.viser(bouton)
        with self.p.expect_download() as d:
            bouton.click()
        chemin = demo.RESULTATS / d.value.suggested_filename
        d.value.save_as(str(chemin))
        self.pause(1.2)
        contenu = chemin.read_bytes()
        texte = ' '.join(p.extract_text() or '' for p in PdfReader(io.BytesIO(contenu)).pages)
        images = []
        for feuille in pypdfium2.PdfDocument(contenu):
            t = io.BytesIO()
            feuille.render(scale=1.75).to_pil().save(t, 'PNG')
            images.append(base64.b64encode(t.getvalue()).decode())
        self.page_speciale('/__pdf__/', f'''
<body style="background:#5a636c"><header class="topbar" style="position:sticky;top:0"><div class="topbar-inner">
<strong>{chemin.name}</strong><span class="utilisateur">{len(images)} page{'s' if len(images) > 1 else ''}</span></div></header>
<main style="text-align:center;padding:24px">''' + ''.join(
            f'<img class="feuille" src="data:image/png;base64,{i}" style="width:940px;display:block;margin:0 auto 24px">'
            for i in images) + '</main>')
        self.verifier('Le PDF téléchargé contient les deux conducteurs',
                      all(x in texte for x in ('Mhamdi', 'Zoghlami', code)) and 'provisoire' not in texte.lower())
        self.pause(3)
        self.glisser(14)

    def glisser(self, duree, page=None):
        """Fait défiler toute la page à vitesse régulière."""
        (page or self.p).evaluate("""d => new Promise(fin => {
            const y0 = scrollY, y1 = document.documentElement.scrollHeight - innerHeight, t0 = performance.now();
            const pas = t => { const k = Math.min(1, (t - t0) / d); scrollTo(0, y0 + (y1 - y0) * k);
                               k < 1 ? requestAnimationFrame(pas) : fin(); };
            requestAnimationFrame(pas);
        })""", 1 if demo.RAPIDE else duree * 1000)

    # ---------- Scénario ----------
    def jouer(self):
        p = self.p
        self.ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin=URL)

        self.dire('Accueil')
        self.aller('/')
        self.pause(3.5)
        self.montrer('.cotes', 3)
        self.montrer('.controle', 3)

        self.dire('A : inscription et création du constat')
        self.carton('Conducteur A', 'Malek Mhamdi', '#1a4fc0', '#fff')
        self.devenir('malek')
        self.inscrire(MALEK)
        self.cliquer('.cote-a .btn')
        self.accident('Avenue Habib Bourguiba, Tunis', 'amira.zoghlami@exemple.com')
        self.remplir(MALEK)
        self.joindre('voiture_a.jpg', 'voiture_a_truquee.jpg')
        self.cliquer('main button[type=submit]')
        code = p.inner_text('#code-valeur').strip()
        self.pause(3)

        self.dire('A : verdicts, refus de validation, suppression de la photo truquée')
        self.montrer('.alerte-suspecte', 2.5)
        self.montrer('.photos', 6)
        self.verifier('A : une photo authentique et une suspecte',
                      self.verdict('authentique') == 1 and self.verdict('suspecte') == 1)
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier('A : validation refusée', 'Validation impossible' in self.texte())
        self.pause(3)
        self.cliquer('a:text-is("Modifier ma partie")')
        fiches = p.locator('.mes-photos form')
        truquee = next(k for k in range(fiches.count())
                       if 'truquee' in fiches.nth(k).locator('img').get_attribute('src'))
        self.cliquer(f'.mes-photos form:nth-child({truquee + 1}) button')
        self.montrer('.mes-photos', 2)
        self.verifier('A : la photo truquée est supprimée', p.locator('.mes-photos img').count() == 1)
        self.cliquer('main .actions-form a:text-is("Annuler")')
        self.montrer('.partage', 1.5)
        self.cliquer('#copier', page_suivante=False)
        self.pause(1.2)
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier('A : partie validée', 'Votre partie est validée' in self.texte())
        self.pause(2.5)

        self.dire("B : réception de l'e-mail, inscription, code")
        self.carton('Conducteur B', 'Amira Zoghlami', '#ffc928', '#1b2229')
        self.devenir('amira')
        self.messagerie(code)
        self.pause(2)
        self.cliquer('#mail', page_suivante=False)
        self.pause(5)
        self.viser(p.locator('#code-mail'))
        self.pause(2.5)
        self.inscrire(AMIRA)
        self.montrer('.rejoindre', .8)
        self.saisir('[name=code]', 'ABCD1234')
        self.cliquer('.rejoindre button')
        self.verifier('B : mauvais code refusé', 'Code invalide' in self.texte())
        self.pause(1.8)
        self.saisir('[name=code]', code)
        self.pause(.8)
        self.cliquer('.rejoindre button')
        self.pause(1.5)
        self.remplir(AMIRA)
        self.joindre('voiture_b_truquee.jpg')
        self.cliquer('main button[type=submit]')
        self.pause(2.5)

        self.dire('B : photo truquée détectée, puis remplacée')
        self.montrer('.partie-b .photos', 5)
        self.verifier('B : la photo est suspecte', p.locator('.partie-b .verdict-suspecte').count() == 1)
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier('B : validation refusée', 'Validation impossible' in self.texte())
        self.pause(2.5)
        self.cliquer('a:text-is("Modifier ma partie")')
        self.cliquer('.mes-photos form:nth-child(1) button')
        self.joindre('voiture_b.jpg')
        self.cliquer('main .actions-form button')
        self.montrer('.partie-b .photos', 5)
        self.verifier('B : la nouvelle photo est authentique',
                      p.locator('.partie-b .verdict-authentique').count() == 1 and self.verdict('suspecte') == 0)
        self.cliquer('button:text-is("Valider ma partie")')
        self.verifier('Constat finalisé', p.locator('.statut-finalise').count() == 1)
        self.pause(3)
        self.montrer('.parties', 4)
        self.dire('B : PDF')
        self.montrer('.suite', .8)
        self.telecharger_pdf(code)

        self.dire('A : connexion, liste, téléphone')
        self.carton('Conducteur A', 'Malek Mhamdi', '#1a4fc0', '#fff')
        self.devenir('malek-retour')
        self.connecter(MALEK['id'])
        self.cliquer('.nav a:text-is("Mes constats")')
        self.verifier('A : le constat est dans la liste', code in self.texte())
        self.pause(1.5)
        self.cliquer('a:text-is("Ouvrir")')
        self.verifier('A : constat finalisé', p.locator('.statut-finalise').count() == 1)
        self.pause(2)
        self.page_speciale('/__telephone__/', f'''
<body style="background:#d3d9e0;display:grid;place-content:center;height:100vh">
<div style="width:350px;height:690px;padding:12px;background:#11161b;border-radius:40px;overflow:hidden">
<iframe name="tel" src="/constats/{code}/" style="width:390px;height:798px;transform:scale(.836);transform-origin:0 0;border:0;border-radius:34px;background:#fff"></iframe></div>''')
        self.pause(2)
        self.glisser(8, p.frame('tel'))
        self.pause(1)

        self.dire('Administrateur')
        self.carton('Administrateur', 'Suivi des constats et des comptes', '#e9edf1', '#1b2229')
        self.devenir('admin')
        self.connecter('admin.demo')
        self.cliquer('.nav a:text-is("Constats")')
        self.verifier('Admin : voit le constat', code in self.texte())
        self.pause(2)
        self.cliquer(f'a.plaque:text-is("{code}")')
        self.verifier('Admin : consultation sans modification', 'Modifier ma partie' not in self.texte())
        self.montrer('.parties', 2)
        self.cliquer('.nav a:text-is("Utilisateurs")')
        self.pause(2)
        self.saisir('.recherche input', 'zoghlami')
        self.cliquer('.recherche button')
        self.verifier('Admin : recherche', p.locator('.user-cell').count() == 1)
        self.pause(2)
        self.cliquer('button:text-is("Se déconnecter")')
        self.aller('/')
        self.pause(4)


if __name__ == '__main__':
    demo.main(Presentation)
