# HWiNFO Thermal Analyzer

Analyse silencieuse de logs HWiNFO64 pour systèmes AMD + NVIDIA.  
Philosophie : **silence d'abord** — on cherche la vitesse minimale viable, pas le seuil de danger.

## Structure

```
hwinfo-analyzer/
├── backend/
│   ├── main.py         # FastAPI — point d'entrée
│   ├── parser.py       # Lecture CSV HWiNFO64
│   ├── analyzer.py     # Logique d'analyse thermique
│   ├── models.py       # Dataclasses / schémas
│   └── constants.py    # Profils matériel (CPU/GPU)
├── frontend/
│   ├── index.html      # UI principale
│   ├── app.js          # Logique UI et appels API
│   ├── charts.js       # Graphiques (Chart.js)
│   ├── i18n.js         # Module i18n
│   └── i18n/
│       ├── fr.json     # Français
│       └── en.json     # Anglais
├── requirements.txt
└── README.md
```

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
cd backend
uvicorn main:app --reload --port 8000
```

Puis ouvrir `http://localhost:8000` dans le navigateur.

## Ajouter un profil matériel

Dans `backend/constants.py`, ajouter une entrée dans `HARDWARE_PROFILES` :

```python
"amd_ryzen9_9950x3d": {
    "name": "AMD Ryzen 9 9950X3D",
    "type": "cpu",
    "tdp_w": 170,
    "ppt_w": 230,
    "tjmax_c": 95,
    "throttle_warn_c": 90,
    "cruise_target_c": 80,
    "cruise_comfort_c": 74,
    "boost_mhz": 5700,
    "voltage_nominal_v": 1.30,
    "voltage_peak_v": 1.40,
},
```

## Ajouter une langue

Dupliquer `frontend/i18n/en.json`, traduire les valeurs, nommer le fichier `[code].json`.  
Ajouter le bouton de sélection de langue dans `frontend/app.js`.

## Guide complet : du BIOS au silence

### Étape 1 — Préparer le terrain (BIOS & PBO)

Avant de toucher aux ventilateurs, on optimise la source de chaleur. Le Ryzen 7 9850X3D/9800X3D adore le sous-voltage (Undervolting).

1. Redémarrez dans votre BIOS.
2. Cherchez l'onglet **Precision Boost Overdrive (PBO)**.
3. Passez en mode **Advanced** et cherchez **Curve Optimizer**.
4. Réglez sur **All Cores**, signe **Negative**, valeur **20** (ou 30 si vous vous sentez chanceux).

> **Bénéfice :** Le CPU demandera moins de tension pour les mêmes performances. Moins de tension = moins de chaleur = moins de bruit.

---

### Étape 2 — Configuration initiale de Fan Control

[Télécharger Fan Control](https://github.com/Rem0o/FanControl.Releases)

1. **Identifier les ventilateurs** : laissez le logiciel détecter chaque ventilateur. Faites-les tourner à 100% un par un pour les identifier à l'oreille, puis nommez-les (CPU, Front, Rear, Top).
2. **Trouver le "Start %"** : c'est la vitesse minimale à laquelle le ventilateur commence réellement à tourner. Notez-la — c'est votre base de silence. Elle sera à renseigner dans `SelectedStart` de chaque contrôle.
3. **Plugin HWiNFO (optionnel mais recommandé)** :
   - Dans HWiNFO64, activez **Shared Memory Support** dans les réglages.
   - Dans Fan Control, installez le plugin HWiNFO pour récupérer des sondes plus précises (température de l'air, VRAM, etc.).

---

### Étape 3 — Créer la courbe Mix intelligente

C'est ici que se joue le long terme. On ne veut pas que les ventilateurs boîtier s'affolent parce que le CPU a fait un pic d'une seconde.

1. **Courbe Graph CPU** : créez une courbe de type Graph pour votre CPU. Augmentez le **Response Time** à 5 ou 10 secondes pour lisser les pics brusques du X3D.
2. **Courbe Graph GPU** : même principe, Response Time plus court (2–3s) car le GPU monte moins brutalement.
3. **Courbe Mix** : cliquez sur "+" → Mix. Sélectionnez les deux courbes, réglez la fonction sur **Max**.

> **Résultat :** vos ventilateurs de boîtier suivront le composant le plus chaud, sans jamais se contredire. Un nouveau GPU ? La courbe Mix s'adaptera automatiquement.

---

### Étape 4 — Monitoring long terme avec cet outil

Pour valider votre calibration sur une semaine de jeu :

1. Lancez **HWiNFO64** en mode "Sensors-only".
2. Cliquez sur l'icône disquette en bas à droite pour démarrer l'enregistrement CSV.
3. Vivez votre vie numérique normalement (jeux, montage vidéo, etc.).
4. **Uploadez le CSV** dans cet analyseur.
5. Lisez les observations et téléchargez le profil Fan Control généré.

**Le test critique :** si votre CPU ou GPU reste stable à 75°C avec les ventilateurs à 100%, baissez le maximum à 80%. Si la température ne monte que de 2°C, vous avez gagné énormément en confort sonore sans rien perdre.

---

### Étape 5 — Courbe de croisière idéale pour le 9850X3D/9800X3D

Points de référence à entrer dans Fan Control (courbe de type Graph) :

| Plage de température | Vitesse ventilateur | Zone |
|---|---|---|
| 0°C – 55°C | 25% | Repos — inaudible |
| 55°C – 75°C | 25% → 45% | Jeu — montée très douce |
| 75°C – 85°C | 45% → 75% | Charge — évacuation active |
| 85°C+ | 100% | Sécurité — éviter le throttle |

> Ces valeurs sont le point de départ. L'analyseur les affine automatiquement en fonction de vos données réelles.

**Stratégie long terme :**
- L'été arrive ? Décalez vos points de +5°C dans Fan Control.
- Nouveau GPU ? La courbe Mix s'adapte sans rien toucher.

---

## Workflow recommandé

1. Configurer le PBO dans le BIOS (Étape 1)
2. Identifier et nommer les ventilateurs dans Fan Control (Étape 2)
3. Jouer 1h+ avec HWiNFO64 en mode enregistrement CSV (Étape 4)
4. Uploader le CSV dans cet analyseur
5. Lire les observations, télécharger le profil Fan Control `.json`
6. Charger le profil dans Fan Control, réassigner les capteurs CPU/GPU
7. Recommencer après 1 semaine d'usage pour affiner
