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

L'objectif de cet outil est simple : **trouver la vitesse de ventilateur minimale qui maintient le CPU/GPU dans leur zone de confort thermique**, en s'appuyant sur vos données réelles plutôt que sur des valeurs génériques. Chaque étape du guide sert directement cette boucle : enregistrer → analyser → calibrer → recommencer.

---

### Étape 1 — Réduire la chaleur à la source (BIOS & PBO)

Moins le CPU chauffe, moins les ventilateurs ont besoin de tourner. C'est pourquoi on optimise d'abord la source avant de toucher aux courbes.

1. Redémarrez dans votre BIOS.
2. Cherchez l'onglet **Precision Boost Overdrive (PBO)**.
3. Passez en mode **Advanced** et cherchez **Curve Optimizer**.
4. Réglez sur **All Cores**, signe **Negative**, valeur **20** (ou 30 si votre chip le tolère).

> **Pourquoi ?** Le CPU demandera moins de tension pour les mêmes fréquences. Moins de tension = moins de chaleur = plafond thermique plus bas = ventilateurs moins sollicités.  
> L'analyseur vous dira ensuite dans les **insights** si le sous-voltage est suffisant (CPU en zone *cruise_comfort*) ou trop agressif (chutes de fréquence détectées).

---

### Étape 2 — Premier enregistrement CSV (votre référence de base)

**Avant** de configurer quoi que ce soit dans Fan Control, enregistrez votre comportement thermique actuel. C'est la donnée de départ que l'analyseur va traiter.

1. Lancez **HWiNFO64** en mode **Sensors-only**.
2. Dans les réglages HWiNFO, activez **Shared Memory Support** (utile pour Fan Control plus tard).
3. Cliquez sur l'icône **disquette** (bas à droite du panneau capteurs) → démarrez l'enregistrement CSV.
4. Faites une session représentative : 30 min de jeu, un rendu vidéo, une veille prolongée — ou les trois.
5. Arrêtez l'enregistrement.

> **Ce que l'analyseur va lire dans ce CSV :**  
> - Températures CPU (Tctl/Tdie) et GPU (core + hotspot)  
> - Puissance package CPU (PPT) et TGP GPU  
> - Vitesses de rotation des ventilateurs détectés  
> Il calculera les **percentiles P50 / P75 / P95** et la fréquence des pics thermiques pour chaque composant.

---

### Étape 3 — Analyser le CSV et lire les résultats

1. Démarrez l'outil (`uvicorn main:app --reload --port 8000`, puis `http://localhost:8000`).
2. Sélectionnez votre profil CPU (**9850X3D** ou **9800X3D**) et GPU dans les menus déroulants.
3. Uploadez le CSV enregistré à l'étape précédente.

**Ce que vous obtenez :**

| Section | Ce que ça signifie |
|---|---|
| **Insights CPU** | OK si P50 ≤ 72°C (*cruise_comfort*), WARN si P95 ≥ 90°C (*throttle_warn*) |
| **Insights GPU** | % du temps en mode 0 dB (ventilateurs arrêtés), alert si hotspot ≥ 95°C |
| **Spike analysis** | % du temps où la température dépasse la zone de confort de plus de 10°C |
| **Courbe Fan Control suggérée** | Points calculés à partir de vos percentiles réels, pas de valeurs génériques |

> **Le test critique :** si le P95 CPU est à 75°C et que vos ventilateurs tournaient à 100% pendant la session, l'analyseur vous indiquera que vous avez de la marge pour baisser. C'est l'information centrale.

---

### Étape 4 — Configurer Fan Control à partir des données

[Télécharger Fan Control](https://github.com/Rem0o/FanControl.Releases)

#### 4a — Identifier les ventilateurs (une seule fois)

1. Laissez Fan Control détecter chaque ventilateur.
2. Montez-les à 100% un par un pour les identifier à l'oreille. Nommez-les (CPU, Front, Rear, Top).
3. Notez le **"Start %"** de chaque ventilateur : c'est la vitesse minimale à laquelle il tourne réellement. L'analyseur génère ses courbes en tenant compte de ce seuil (champ `SelectedStart` dans le profil `.json` exporté).

#### 4b — Charger le profil exporté par l'analyseur

1. Dans l'interface de l'outil, cliquez sur **Télécharger le profil Fan Control**.
2. Dans Fan Control : **Load** → sélectionnez le `.json` téléchargé.
3. **Réassignez les capteurs** CPU et GPU : Fan Control ne peut pas connaître à l'avance le nom exact des sondes de votre carte mère.

#### 4c — Ajuster la courbe Mix (CPU + GPU ensemble)

Les ventilateurs de boîtier doivent réagir au composant le plus chaud, sans s'affoler sur les pics courts du X3D.

1. **Courbe Graph CPU** : Response Time **8–10 s** pour lisser les pics caractéristiques du cache 3D.
2. **Courbe Graph GPU** : Response Time plus court (**2–3 s**) car le GPU monte plus progressivement.
3. **Courbe Mix** : "+" → Mix → sélectionnez les deux courbes → fonction **Max**.

> Le profil exporté par l'analyseur inclut déjà ces points de départ basés sur vos données.

---

### Étape 5 — Valeurs de référence pour le 9850X3D/9800X3D

Ces points sont le **point de départ généré par l'analyseur** pour une courbe Graph. Il les ajuste automatiquement selon vos P50/P95 réels.

| Plage de température | Vitesse ventilateur | Zone |
|---|---|---|
| 0°C – 55°C | Start % | Repos — inaudible |
| 55°C – 72°C | Start % → 40% | Jeu léger — montée douce |
| 72°C – 82°C | 40% → 70% | Charge soutenue — évacuation active |
| 82°C – 90°C | 70% → 100% | Approche du throttle — sécurisation |
| 90°C+ | 100% | Throttle_warn — refroidissement maximal |

> Si votre P95 CPU est inférieur à 72°C lors de sessions de jeu, l'analyseur décalera les paliers vers le bas — ce qui signifie souvent 5 à 10 points de % de vitesse en moins sur toute la durée de vie.

---

### Étape 6 — Boucle d'affinage (hebdomadaire)

Cet outil n'est pas fait pour être utilisé une seule fois. La boucle est :

```
Enregistrer CSV (1h+ de session réelle)
        ↓
Uploader dans l'analyseur
        ↓
Lire les insights et les nouveaux points de courbe
        ↓
Ajuster le profil dans Fan Control
        ↓
Recommencer la semaine suivante
```

**Quand affiner ?**
- L'été arrive → les températures ambiantes montent → redécalez les paliers de +3–5°C.
- Nouveau GPU inséré → uploadez un nouveau CSV, l'analyseur adapte la courbe Mix.
- Ré-application de pâte thermique → comparez les P95 avant/après directement dans l'outil.

---

## Workflow recommandé

1. Sous-volter le CPU via PBO / Curve Optimizer dans le BIOS
2. Enregistrer un CSV HWiNFO64 pendant une session représentative
3. Uploader le CSV dans cet analyseur, sélectionner les profils CPU/GPU
4. Lire les insights (P50, P95, spikes, 0dB GPU)
5. Télécharger le profil Fan Control `.json` généré
6. Charger le profil dans Fan Control, réassigner les capteurs
7. Répéter après chaque semaine d'usage ou changement matériel
