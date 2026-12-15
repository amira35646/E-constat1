"""Serveur de la démo : charge l'IA avant de démarrer, pour que Chrome n'attende pas."""
import sys
import threading
import time
from pathlib import Path

sys.path[0] = str(Path(__file__).resolve().parent.parent)      # et non demo/, où demo.py masquerait le paquet

import django

django.setup()

from constats.ia import detecteur

PHOTO = Path(__file__).parent / 'photos' / 'voiture_a.jpg'
detecteur.analyser(PHOTO)


def garder_en_memoire():
    """Sans activité, Windows déplace l'IA sur le disque et l'analyse suivante prend des minutes."""
    while True:
        time.sleep(8)
        detecteur.analyser(PHOTO)


threading.Thread(target=garder_en_memoire, daemon=True).start()

from django.core.management import call_command

call_command('runserver', '8123', '--noreload')
