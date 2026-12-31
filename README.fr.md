# Roborock Vision

🇬🇧 [Read in English](README.md)

Un dashboard prêt à l'emploi pour les robots Roborock dans Home Assistant, avec la vidéo en direct, le pilotage à distance et les photos des objets détectés.

Il fonctionne à côté de l'[intégration Roborock](https://www.home-assistant.io/integrations/roborock/) de Home Assistant et ne la remplace pas. Il ajoute :

- un **dashboard** dans le menu latéral, construit à partir des entités de vos robots : carte, commandes, station, historique et entretien ;
- une **carte** où il suffit de toucher une pièce pour la nettoyer, ou un objet ou un animal détecté pour voir sa photo ;
- la **vidéo en direct**, avec des flèches pour piloter le robot et un bouton pour le renvoyer à sa base ;
- les **modes de nettoyage de l'application Roborock**, dont *aspirer puis laver*.

L'interface est disponible en français et en anglais.

> Projet non officiel, sans lien avec Roborock. Il utilise des éléments internes de l'intégration de Home Assistant : une mise à jour peut casser certaines fonctions.

## Prérequis

- Home Assistant 2026.10 ou plus récent
- L'intégration Roborock de Home Assistant, installée et démarrée

Seules les fonctions prises en charge par votre robot sont affichées :

| Robot | Dashboard et carte | Photos d'objets | Vidéo en direct | Pilotage | Aspirer puis laver |
| --- | --- | --- | --- | --- | --- |
| Saros 20 Flow | ✅ | ✅ | ✅ | ✅ | ✅ |

Vous avez essayé un autre modèle ? [Ouvrez un ticket](https://github.com/Avataar120/roborock-vision/issues) pour dire ce qui fonctionne. Les séries Q7 et Q10 utilisent un autre protocole et ne sont pas prises en charge. Avec Home Assistant 2026.10, les objets ont une miniature au lieu de la grande photo.

## Installation

### Avec HACS

*Disponible dès que Roborock Vision aura été accepté dans la liste par défaut de HACS.*

1. Dans HACS, cherchez **Roborock Vision** et téléchargez-le.
2. Redémarrez Home Assistant.

En attendant, ajoutez-le comme dépôt personnalisé : dans le menu de HACS, ouvrez **Dépôts personnalisés**, ajoutez `https://github.com/Avataar120/roborock-vision` avec le type **Intégration**, puis suivez les mêmes étapes.

### Manuelle

1. Téléchargez le code source de la [dernière version](https://github.com/Avataar120/roborock-vision/releases/latest).
2. Copiez le dossier `custom_components/roborock_vision` dans le dossier `custom_components` de votre configuration Home Assistant. Créez ce dossier s'il n'existe pas.
3. Redémarrez Home Assistant.

### Configuration

Allez dans **Paramètres → Appareils et services → Ajouter une intégration → Roborock Vision**. Deux réglages sont demandés, modifiables ensuite avec **Configurer** :

- **Schéma vidéo**, utile seulement pour la vidéo en direct. C'est le schéma dessiné dans l'application Roborock, écrit en chiffres. Par exemple, un « L » qui descend à gauche puis va à droite donne `14789`. Indiquez chaque point traversé par le trait.

  ```
  1 2 3
  4 5 6
  7 8 9
  ```

- **Afficher le dashboard dans le menu latéral**, activé par défaut, et le **Nom du dashboard** (« Roborock » par défaut).

Si vous utilisez déjà `pickeld/roborock-camera`, retirez-le d'abord : un seul des deux peut utiliser la caméra à la fois.

## Dashboard

Le dashboard **Roborock** a une page par robot. Il suit vos robots et leurs entités tout seul, et n'est donc pas modifiable. Pour le changer, créez votre propre dashboard avec cette configuration, puis choisissez **Prendre le contrôle** :

```yaml
strategy:
  type: custom:roborock-vision
```

Les cartes s'utilisent aussi dans n'importe quel dashboard, sans ressource à ajouter.

```yaml
type: custom:roborock-map-card
vacuum: vacuum.mon_robot
```

```yaml
type: custom:roborock-live-view-card
entity: camera.mon_robot_camera
```

`custom:roborock-start-card` (`vacuum`) et `custom:roborock-choice-card` (`entity` : un mode de nettoyage, ou un robot pour son aspiration) sont les boutons de démarrage et de mode.

### Photos des objets détectés

Touchez un objet ou un animal sur la carte pour voir la photo prise par le robot. Il n'y a rien d'autre à installer, cette intégration s'occupe de tout :

1. Elle lit les objets dans la carte que l'intégration Roborock de Home Assistant possède déjà : position, type, certitude et nom de la photo. Elle comprend aussi le format plus long des robots récents, dont l'intégration de Home Assistant ne trouve pas les photos.
2. Quand vous touchez un objet, elle demande la grande photo au robot par la connexion Roborock existante. En cas d'échec, elle affiche la miniature.
3. La photo est envoyée à votre navigateur et gardée en mémoire seulement, jamais écrite sur le disque.

Les objets sans photo n'affichent que leur type. Le robot vide sa liste d'objets à chaque nouveau nettoyage.

### Vidéo en direct et pilotage

Le robot n'allume sa caméra que lorsque la fenêtre est ouverte. Évitez les cartes avec `camera_view: live`, qui l'allumeraient à chaque affichage du dashboard.

Maintenez une flèche pour avancer ou tourner, relâchez pour arrêter. Les flèches du clavier fonctionnent aussi. Le premier appui peut prendre quelques secondes.

- Chaque déplacement dure 0,7 seconde : le robot s'arrête seul si la connexion est perdue.
- Le robot ne bouge que si sa vidéo est ouverte.
- Le pilotage est refusé pendant un nettoyage, pour ne pas l'interrompre.
- Le robot reste où il est quand vous fermez la fenêtre.

La vidéo va directement du robot à votre navigateur, ou passe par le relais de Roborock si la connexion directe est impossible.

## Automatisations

L'action `roborock_vision.clean` lance un nettoyage avec le mode actuel, dans certaines pièces ou partout. Les numéros de pièces sont donnés par l'action `roborock.get_maps`.

```yaml
action: roborock_vision.clean
data:
  entity_id: vacuum.mon_robot
  rooms: [16, 17]
```

Les robots capables de laver après avoir aspiré ont aussi deux sélecteurs : **Mode de nettoyage de l'application** et **Frottement**. Le robot n'indique ni le choix entre *aspirer et laver* et *aspirer puis laver*, ni le frottement : un changement fait dans l'application Roborock n'est pas vu ici.

## Vie privée

- Toute personne qui peut ouvrir la caméra dans votre Home Assistant peut voir la vidéo, sans saisir le schéma. Prévenez les personnes qui vivent avec vous.
- L'intégration enregistre l'empreinte du schéma demandée par le robot, pas le schéma lui-même. Un schéma est court, son empreinte est donc facile à inverser : traitez vos sauvegardes Home Assistant comme des données sensibles.
- Les photos d'objets sont gardées en mémoire seulement.
- L'intégration ne contacte aucun autre serveur que ceux déjà utilisés par l'intégration Roborock de Home Assistant.

## Dépannage

- **Pas de caméra :** le robot n'annonce pas de vidéo en direct. Une caméra qui sert seulement à éviter les obstacles ne suffit pas.
- **La vidéo ne démarre pas :** fermez-la d'abord dans l'application Roborock, un seul spectateur est possible à la fois. Certains modèles demandent d'appuyer sur un bouton du robot.
- **Le schéma est refusé :** ouvrez **Configurer** sur l'intégration et saisissez-le à nouveau.
- **Toujours bloqué :** activez le journal de débogage de l'intégration, réessayez, puis ouvrez un ticket avec le journal et les diagnostics. Ils ne contiennent ni le schéma, ni son empreinte, ni les identifiants du robot.

## Crédits

La partie vidéo est basée sur [pickeld/roborock-camera](https://github.com/pickeld/roborock-camera) (MIT). Le projet utilise [python-roborock](https://github.com/Python-roborock/python-roborock), comme l'intégration de Home Assistant.
