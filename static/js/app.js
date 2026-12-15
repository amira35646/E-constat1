// Copier le code du constat
document.getElementById('copier')?.addEventListener('click', async function () {
    const code = document.getElementById('code-valeur').textContent.trim();
    try {
        await navigator.clipboard.writeText(code);
        this.textContent = 'Code copié';
    } catch (e) {
        this.textContent = 'Copie impossible : sélectionnez le code';
    }
});

// Aperçu des photos choisies
document.querySelectorAll('.depot').forEach(function (depot) {
    const champ = depot.querySelector('input[type="file"]');
    const apercus = depot.parentElement.querySelector('.apercus');
    const texte = depot.querySelector('strong');
    const texteInitial = texte.textContent;

    champ.addEventListener('change', function () {
        apercus.querySelectorAll('img').forEach((img) => URL.revokeObjectURL(img.src));
        apercus.replaceChildren();
        for (const fichier of champ.files) {
            if (!fichier.type.startsWith('image/')) continue;
            const img = document.createElement('img');
            img.src = URL.createObjectURL(fichier);
            img.alt = fichier.name;
            apercus.append(img);
        }
        const n = champ.files.length;
        texte.textContent = n ? `${n} photo${n > 1 ? 's' : ''} choisie${n > 1 ? 's' : ''}` : texteInitial;
    });
    ['dragenter', 'dragover'].forEach((e) => depot.addEventListener(e, () => depot.classList.add('survol')));
    ['dragleave', 'drop'].forEach((e) => depot.addEventListener(e, () => depot.classList.remove('survol')));
});

// Écran d'attente : l'analyse des photos peut durer plusieurs secondes
const attente = document.getElementById('attente');
document.querySelectorAll('form[data-analyse]').forEach(function (form) {
    form.addEventListener('submit', function () {
        if (form.querySelector('input[type="file"]')?.files.length) attente.hidden = false;
    });
});
window.addEventListener('pageshow', () => { if (attente) attente.hidden = true; });

// Confirmation avant une action définitive
document.querySelectorAll('form[data-confirmer]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
        if (!confirm(form.dataset.confirmer)) e.preventDefault();
    });
});

// Un formulaire ne part qu'une fois, même si on clique ou appuie sur Entrée plusieurs fois.
// Écouté sur document : passe après les confirmations ci-dessus.
document.addEventListener('submit', function (e) {
    const form = e.target;
    if (e.defaultPrevented || form.method !== 'post') return;
    if (form.dataset.envoye) e.preventDefault();
    form.dataset.envoye = '1';
});
window.addEventListener('pageshow', function () {
    document.querySelectorAll('form[data-envoye]').forEach((form) => delete form.dataset.envoye);
});
