# Formation TESPy

**Auteur** · Julien Auzely

**Co-auteur** · Louis Mougenot

## Installer la formation depuis Git

Cette notice part d’un poste où seul VS Code est installé. Choisissez **Windows natif**, **Linux** ou **Windows avec WSL**, puis gardez le même environnement jusqu’au premier notebook.

### 1. Installer Git et Python 3.12

<details>
<summary>Windows natif · PowerShell</summary>

1. Téléchargez et installez Git. Gardez l’option qui rend la commande `git` disponible dans PowerShell. [Git for Windows](https://git-scm.com/install/windows)
2. Sur la page de téléchargement de Python, choisissez le **Python install manager** et installez-le. [Python pour Windows](https://www.python.org/downloads/windows/) · [Documentation du gestionnaire](https://docs.python.org/3/using/windows.html#installing-runtimes)
3. Fermez puis rouvrez VS Code pour qu’il détecte les outils. Choisissez **Terminal → Nouveau terminal** et vérifiez que le terminal est **PowerShell**. Exécutez les commandes une par une.

```powershell
git --version
py install 3.12
py -3.12 --version
```

Attendez une version de Git et une ligne commençant par `Python 3.12`. Si Python 3.12 a déjà été installé avec l’installateur classique, commencez par `py -3.12 --version`.

</details>

<details>
<summary>Linux · Ubuntu 24.04</summary>

Dans VS Code, ouvrez **Terminal → Nouveau terminal**. Les deux premières commandes demandent des droits administrateur. Sur une autre distribution, installez Git, Python 3.12 et le module `venv` avec son gestionnaire de paquets.

```bash
sudo apt update
sudo apt install git python3.12 python3.12-venv
git --version
python3.12 --version
```

Attendez une version de Git et une ligne commençant par `Python 3.12`.

</details>

<details>
<summary>Windows avec WSL · Ubuntu 24.04</summary>

1. Si Ubuntu 24.04 est absent, ouvrez PowerShell **en tant qu’administrateur**, installez la distribution et suivez les indications de redémarrage. [Installation de WSL](https://learn.microsoft.com/windows/wsl/install)

```powershell
wsl --install -d Ubuntu-24.04
```

2. Ouvrez **Ubuntu 24.04** depuis le menu Démarrer. Au premier lancement, créez votre compte Linux. Exécutez les commandes suivantes **dans le terminal Ubuntu**.

```bash
sudo apt update
sudo apt install git python3.12 python3.12-venv
git --version
python3.12 --version
```

3. Dans VS Code, ouvrez **Affichage → Extensions** et installez l’extension Microsoft **WSL** (`ms-vscode-remote.remote-wsl`). Dans la palette de commandes (**Ctrl+Maj+P**), lancez **WSL: Connect to WSL using Distro**, puis sélectionnez Ubuntu 24.04. Vérifiez le badge **WSL** en bas à gauche. Pour la suite, utilisez cette fenêtre et gardez le projet dans votre dossier personnel Linux. [VS Code avec WSL](https://code.visualstudio.com/docs/remote/wsl)

</details>

### 2. Ajouter les extensions Python et Jupyter

Dans VS Code, ouvrez **Affichage → Extensions**. Recherchez les deux identifiants ci-dessous et cliquez sur **Installer**. Sous WSL, choisissez **Install in WSL** si ce bouton est proposé.

- **Python** de Microsoft (`ms-python.python`).
- **Jupyter** de Microsoft (`ms-toolsai.jupyter`).

### 3. Cloner le dépôt de formation

`git clone` crée une copie locale du dépôt dans un nouveau dossier. Dans VS Code, choisissez **Fichier → Ouvrir un dossier…** et ouvrez le dossier **dans lequel** vous voulez créer la copie. Ouvrez ensuite **Terminal → Nouveau terminal**. Avant de lancer la commande, remplacez l’adresse d’exemple par celle de votre édition si le formateur vous en a fourni une. Si la commande affiche `URL_DU_DEPOT_PARTICIPANT`, demandez cette adresse au formateur.

```text
git clone https://git.neext.engineering/Rattata/formation-TESPy.git formation-TESPy
```

Si le serveur demande une connexion, utilisez le compte auquel l’accès a été accordé. En cas d’accès refusé, vérifiez l’adresse, vos droits et, si nécessaire, le VPN de votre organisation.

Une fois le clonage terminé, choisissez à nouveau **Fichier → Ouvrir un dossier…** et ouvrez cette fois **`formation-TESPy`**. Dans l’explorateur de VS Code, vous devez voir `README.md`, `requirements.txt` et le dossier `00_Setup` au même niveau.

### 4. Créer l’environnement Python et installer les dépendances

Ouvrez un **nouveau terminal** dans le dossier cloné. L’environnement `.venv` contient le Python et les bibliothèques de la formation. Exécutez les commandes de votre système dans l’ordre.

<details>
<summary>Windows natif · PowerShell</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

</details>

<details>
<summary>Linux ou WSL · Bash</summary>

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
```

</details>

Le dernier contrôle doit afficher `No broken requirements found.`. Si le terminal ne trouve pas `requirements.txt`, rouvrez le dossier `formation-TESPy` dans VS Code, puis créez un nouveau terminal.

### 5. Sélectionner le kernel et vérifier l’installation

1. Dans l’explorateur de VS Code, ouvrez [le notebook d’installation](00_Setup/00_test_installation.ipynb).
2. En haut à droite du notebook, cliquez sur **Select Kernel → Python Environments** et choisissez **Python 3.12 (.venv)**. Le kernel est le Python qui exécute les cellules. Si nécessaire, utilisez **Select Another Kernel**. [Sélection du kernel dans VS Code](https://code.visualstudio.com/docs/datascience/jupyter-kernel-management)
3. Cliquez sur **Run All** pour exécuter les cellules dans l’ordre. Le notebook affiche le chemin du Python utilisé, les versions de TESPy et de CoolProp et le verdict d’installation.
4. Vérifiez que le calcul de chauffage donne environ **41,81 kW**. Si le notebook signale un problème, appliquez la correction indiquée, cliquez sur **Restart Kernel**, puis relancez **Run All**.

## Présentation de la formation

Quatre séances de **3 heures**, pauses comprises, pour des ingénieurs qui connaissent les bases de Python et de la thermodynamique. Vous apprendrez à construire un réseau TESPy, à contrôler ses résultats, puis à optimiser et à simuler hors nominal un cycle de Rankine fictif.

## Parcours en un coup d’œil

| Séance | Objectif | Cours | Exercices | Correction |
|---|---|---|---|---|
| 1 · Fondamentaux | Construire un réseau et choisir les spécifications indépendantes. | [Cours](01_Fundamentals/01_fundamentals.ipynb) | [Exercices](01_Fundamentals/01_exercises.ipynb) | [Corrigé](01_Fundamentals/01_corrections.ipynb) |
| 2 · Rankine Design | Calculer le point nominal et vérifier les bilans, les états et le pincement. | [Cours](02_Rankine_Design/02_rankine_design.ipynb) | [Exercices](02_Rankine_Design/02_exercises.ipynb) | [Corrigé](02_Rankine_Design/02_corrections.ipynb) |
| 3 · Optimisation | Explorer les sensibilités, appliquer la méthode ε-contrainte et lire le front de Pareto. | [Cours](03_Optimization/03_optimization.ipynb) | [Exercices](03_Optimization/03_exercises.ipynb) | [Corrigé](03_Optimization/03_corrections.ipynb) |
| 4 · Offdesign | Retrouver le nominal, simuler la charge partielle et comparer deux stratégies de régulation. | [Cours](04_Offdesign/04_offdesign.ipynb) | [Exercices](04_Offdesign/04_exercises.ipynb) | [Corrigé](04_Offdesign/04_corrections.ipynb) |

Exécutez les cellules du cours dans l’ordre et passez au cahier d’exercices aux étapes indiquées. Complétez les blocs `TODO`, puis activez les calculs selon les consignes du cahier. Gardez les corrigés pour la mise en commun.

## Déroulé des séances

Les temps sont comptés depuis le début de chaque séance. La pause de 10 minutes et la réserve sont comprises dans les trois heures.

### 1 · Fondamentaux

| Créneau | Activité |
|---|---|
| 00:00–00:20 | Diagnostic initial, lecture du schéma et choix des équations. |
| 00:20–01:15 | Pompe et inconnues, turbine et échangeur. |
| 01:15–01:25 | Pause. |
| 01:25–01:55 | Solveur, sous-détermination et surdétermination. |
| 01:55–02:40 | Exercices prioritaires E1A–D sur la pompe et E3 sur l’échangeur. |
| 02:40–03:00 | Synthèse de 10 min et réserve de 10 min. |

Le séparateur E2, la référence `Ref` et le catalogue avancé sont des approfondissements.

### 2 · Rankine Design

| Créneau | Activité |
|---|---|
| 00:00–00:40 | Bilans, signes, schéma et fiche de spécifications. |
| 00:40–01:20 | Construire les circuits eau et air, puis vérifier la continuité avec E1. |
| 01:20–01:30 | Pause. |
| 01:30–01:58 | Recalculer le rendement avec les enthalpies et étudier l’effet de l’air plus chaud avec E2. |
| 01:58–02:28 | Lire les états sur le diagramme T–s et vérifier les critères physiques. |
| 02:28–02:48 | Classer les diagnostics d’E3 avant de corriger les cas. |
| 02:48–03:00 | Réserve de 12 min. |

Le diagramme p–h et le détail du profil de pincement peuvent être repris après la séance.

### 3 · Analyse paramétrique et optimisation

| Créneau | Activité |
|---|---|
| 00:00–01:05 | Distinguer simulation et décision, lire les sensibilités et classer les points A–D sur papier. |
| 01:05–01:15 | Pause. |
| 01:15–01:45 | Appliquer la méthode ε-contrainte à la main, puis en Python. |
| 01:45–02:30 | Modifier la borne de débit et les plafonds dans E1, puis interpréter le front et les marges. |
| 02:30–03:00 | Limites et synthèse de 18 min, puis réserve de 12 min. |

E2 sur le ventilateur et E3 sur le changement d’objectif sont des approfondissements. Le front de la séance est calculé sur une grille finie.

### 4 · Offdesign

| Créneau | Activité |
|---|---|
| 00:00–00:42 | Distinguer Design et Offdesign, puis lire les caractéristiques et leur domaine. |
| 00:42–01:17 | Configurer une courbe de pompe et l’utiliser dans E1A. |
| 01:17–01:27 | Pause. |
| 01:27–02:02 | Retrouver le nominal du Rankine et étudier la charge partielle. E1B peut se faire en binômes. |
| 02:02–02:31 | Comparer les régulations dans E2 et diagnostiquer une butée. E3 peut être démontré. |
| 02:31–03:00 | Synthèse de 7 min, évaluation de transfert de 10 min et réserve de 12 min. |

Le scénario combiné, les cartes et les exports peuvent être repris après la séance.

## Repères du Rankine nominal

Le [schéma du cycle](assets/diagrams/rankine_process.svg) distingue la boucle d’eau W0–W4 et le refroidissement à l’air A1–A2. Le modèle pédagogique est stationnaire, avec de l’eau pure et de l’air sec. La chaudière reçoit une puissance thermique imposée. Les variations d’énergie cinétique et potentielle, les pertes thermiques parasites et les auxiliaires sont négligés dans le bilan nominal.

| Spécification | Valeur |
|---|---|
| Apport thermique à la chaudière | 10 MW |
| Admission turbine | 35 bar absolus, 440 °C |
| Rendements isentropiques | Pompe 0,80, turbine 0,86 |
| Rapports de pression sortie/entrée | Chaudière 0,96, condenseur côté eau 0,99 et côté air 0,997 |
| Air entrant | 320 kg/s, 20 °C, 1,01325 bar absolus |
| Approche haute du condenseur et sous-refroidissement du condensat | 8 K et 3 K |

Au nominal, le débit d’eau vaut environ **3,210 kg/s**, la pression en sortie de turbine **0,12251 bar absolu** et le titre vapeur **0,9141**. Le cycle produit **2,967 MW mécaniques nets**, soit **29,67 %** de rendement thermique. Le condenseur rejette **7,033 MW** et son UA vaut **453,96 kW/K**. Le [cours Rankine](02_Rankine_Design/02_rankine_design.ipynb) calcule les états détaillés et explique les conventions de signe. La pompe reçoit une puissance positive dans TESPy. La turbine et le rejet thermique côté eau ont un signe négatif.

Après convergence, vérifier les bilans de masse et d’énergie, la cohérence des états, les rendements des machines et les approches du condenseur. Le cas pédagogique retient des tolérances de **10⁻⁶ kg/s** et **1 W**, un titre d’au moins **0,90** pour une sortie turbine diphasique et une approche locale estimée d’au moins **3 K**. Le profil de pincement est échantillonné. En Offdesign, vérifier aussi le domaine des courbes et l’écart à la consigne.

Pour retrouver les appels d’API, utilisez les exemples du cours et la documentation. [Réseaux TESPy](https://tespy.readthedocs.io/en/stable/building_blocks/networks.html) · [Composants TESPy](https://tespy.readthedocs.io/en/stable/building_blocks/components.html) · [Connexions TESPy](https://tespy.readthedocs.io/en/stable/building_blocks/connections.html) · [API CoolProp](https://coolprop.org/coolprop/HighLevelAPI.html)

## Dépannage

| Symptôme | Action |
|---|---|
| Kernel absent ou import impossible | Vérifier le Python affiché dans le notebook d’installation. Réinstaller les dépendances avec celui de `.venv`, puis sélectionner ce kernel dans VS Code. |
| Code partagé ou schéma introuvable | Ouvrir le dossier complet de la formation, qui contient `src/` et `assets/`, puis redémarrer le kernel. |
| Les exercices affichent seulement des consignes | Compléter les blocs `TODO`, puis activer le calcul indiqué. |
| Le solveur attend un paramètre de plus ou signale un conflit | Recompter les spécifications indépendantes. `p0` initialise la pression. Une température de sortie et une puissance imposées peuvent fixer deux fois la même relation. |
| Le calcul converge avec un résultat incohérent | Vérifier unités, phases, bilans et seuils physiques avant de retenir le point. |
| Aucun candidat sous un plafond ε | Comparer le plafond au plus petit UA parmi les points admissibles de la grille. |
| Référence Offdesign absente ou pression hors consigne | Rejouer la cellule qui crée le Design. Pour un point convergé, vérifier la plage des courbes et une éventuelle butée de débit d’air. |

Le test d’installation, l’optimisation et l’Offdesign écrivent leurs résultats dans `outputs/`. Le cours Offdesign régénère sa référence dans `data/design/`.

<!-- FORMATEUR:DEBUT -->
## Pour le formateur

<details>
<summary>Préparer, vérifier et distribuer la formation</summary>

Faire exécuter le notebook d’installation en amont et préparer les corrigés ainsi que les résultats de secours. Préserver la synthèse de chaque séance et les 10 minutes d’évaluation finale en Offdesign.

| Séance | Repli si le groupe prend du retard |
|---|---|
| 1 | Fournir les connexions de la pompe, répartir E1C et E1D entre binômes, puis comparer les résultats. |
| 2 | Fournir la boucle d’eau si elle reste incomplète à l’approche de la pause. Terminer le circuit air et garder le classement des diagnostics avant réparation. |
| 3 | Activer `use_prepared_grid` dans le cahier d’exercices si besoin. Conserver un choix sous plafond et la lecture d’une marge. |
| 4 | Fournir la table de campagne si la résolution bloque. Garder l’interprétation de la butée et l’évaluation de transfert. Le barème est dans le [corrigé Offdesign](04_Offdesign/04_corrections.ipynb). |

Depuis la racine, vérifiez les supports en kernels indépendants avec `.venv/bin/python -m pytest -q`. Sous Windows, utilisez `.\.venv\Scripts\python.exe -m pytest -q`.

Pour publier l’édition participant, préparez un dépôt Git distinct. Renseignez son adresse HTTPS à la place de `URL_DU_DEPOT_PARTICIPANT` dans la commande suivante. Le dossier de destination doit être libre.

```bash
.venv/bin/python scripts/export_formation.py participant ../formation-TESPy-participant --url-participant URL_DU_DEPOT_PARTICIPANT
```

Sous Windows, remplacez `.venv/bin/python` par `.\.venv\Scripts\python.exe`. Publiez les fichiers exportés dans le dépôt participant, avec un historique indépendant du dépôt formateur. Donnez ensuite l’adresse HTTPS du dépôt participant aux inscrits.

</details>
<!-- FORMATEUR:FIN -->
