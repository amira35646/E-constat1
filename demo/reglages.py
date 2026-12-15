"""Réglages de la démo : les mêmes que le projet, mais avec une base, des photos
et des e-mails rangés dans un dossier temporaire. Vos vraies données ne sont pas touchées."""
import os
from pathlib import Path

from config.settings import *  # noqa: F401,F403

DOSSIER = Path(os.environ['DEMO_DOSSIER'])
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': DOSSIER / 'demo.sqlite3'}}
MEDIA_ROOT = DOSSIER / 'media'
MAILERS = {'default': {
    'BACKEND': 'django.core.mail.backends.filebased.EmailBackend',
    'OPTIONS': {'file_path': str(DOSSIER / 'emails')},
}}

# La vidéo montre le site dans un cadre de téléphone (iframe)
X_FRAME_OPTIONS = 'SAMEORIGIN'
