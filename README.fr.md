# Roborock Vision

🇬🇧 [Read in English](README.md)

Un dashboard prêt à l'emploi pour les robots Roborock dans Home Assistant, avec la vidéo en direct, le pilotage à distance et les photos des objets détectés.

Il fonctionne à côté de l'[intégration Roborock](https://www.home-assistant.io/integrations/roborock/) de Home Assistant et ne la remplace pas. Il ajoute :

- un **dashboard tout fait**, sans rien à construire ni à configurer. Vous [l'ajoutez depuis le menu de Home Assistant](#ajouter-le-dashboard-tout-fait) et il se remplit avec vos robots : carte, commandes, station, historique et entretien ;
- une **carte** où il suffit de toucher une pièce pour la nettoyer, ou un objet ou un animal détecté pour voir sa photo ;
- vos **animaux reconnus** sur les photos du robot, avec [leur propre page](#reconnaître-vos-animaux) ;
- la **vidéo en direct**, avec des flèches pour piloter le robot et un bouton pour le renvoyer à sa base ;
- les **modes de nettoyage de l'application Roborock**, dont *aspirer puis laver* ;
- un **bouton pour chaque programme** créé dans l'application Roborock. Un appui long montre ses nettoyages : ceux lancés depuis Home Assistant ou par son horaire, car le robot n'indique pas quel programme a été lancé depuis l'application. Après en avoir ajouté un dans l'application, rechargez l'intégration Roborock de Home Assistant pour le voir.

L'interface est disponible en français et en anglais.

> Projet non officiel, sans lien avec Roborock ni approuvé par Roborock.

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

Allez dans **Paramètres → Appareils et services → Ajouter une intégration → Roborock Vision**.

1. Saisissez l'**adresse e-mail** de votre compte Roborock. Roborock vous envoie un code.
2. Saisissez le **code**. Roborock Vision a sa propre connexion à votre compte : l'intégration officielle et l'application restent connectées.
3. Saisissez le **schéma vidéo**, utile seulement pour la vidéo en direct. C'est le schéma dessiné dans l'application Roborock, écrit en chiffres. Par exemple, un « L » qui descend à gauche puis va à droite donne `14789`. Indiquez chaque point traversé par le trait. Il se modifie ensuite avec **Configurer**.

   ```
   1 2 3
   4 5 6
   7 8 9
   ```

Si vous utilisez déjà `pickeld/roborock-camera`, retirez-le d'abord : un seul des deux peut utiliser la caméra à la fois.

### Ajouter le dashboard tout fait

Le dashboard complet est fourni avec l'intégration. Il suffit de l'ajouter une fois dans Home Assistant :

1. Allez dans **Paramètres → Tableaux de bord** et choisissez **Ajouter un tableau de bord**.
2. Sous **Tableaux de bord communautaires**, choisissez **Roborock Vision**. S'il n'est pas dans la liste, actualisez la page de votre navigateur.
3. Choisissez un nom, puis **Créer**.

Il est maintenant dans le menu latéral, prêt à l'emploi, avec vos robots déjà dedans.

### Mise à jour depuis la version 0.1

Home Assistant vous demande de vous connecter à votre compte Roborock. Votre schéma vidéo est conservé. Le dashboard n'est plus ajouté tout seul : [ajoutez-le depuis le menu](#ajouter-le-dashboard-tout-fait).

## Dashboard

Le [dashboard tout fait](#ajouter-le-dashboard-tout-fait) a une page par robot et suit vos robots et leurs entités tout seul. Pour changer une page, ouvrez le dashboard, choisissez **Modifier**, puis **Prendre le contrôle**.

Si vous préférez le YAML, créez un tableau de bord vide et collez ceci dans son **éditeur de configuration** :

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

`custom:roborock-start-card` (`vacuum`) et `custom:roborock-choice-card` (`entity` : un mode de nettoyage, ou un robot pour son aspiration) sont les boutons de démarrage et de mode. `custom:roborock-pets-card` (`vacuum`) montre les animaux.

### Photos des objets détectés

Touchez un objet ou un animal sur la carte pour voir la photo prise par le robot. Il n'y a rien d'autre à installer, cette intégration s'occupe de tout :

1. Elle demande sa carte au robot et y lit les objets : position, type, certitude et nom de la photo. Elle comprend aussi le format plus long des robots récents.
2. Quand vous touchez un objet, elle demande la grande photo au robot par le cloud Roborock. En cas d'échec, elle affiche la miniature.
3. La photo est envoyée à votre navigateur et gardée en mémoire seulement, jamais écrite sur le disque, sauf les [photos d'animaux](#reconnaître-vos-animaux) si vous le demandez.

Les objets sans photo n'affichent que leur type. Le robot vide sa liste d'objets à chaque nouveau nettoyage.

### Reconnaître vos animaux

Le robot photographie les animaux qu'il croise, puis oublie les photos au nettoyage suivant. Roborock Vision peut les garder et apprendre qui est qui : chaque animal a alors ses photos, avec la date et la pièce où il a été vu, et son nom sur la carte.

La fonction est désactivée tant que vous ne l'activez pas :

1. Allez dans **Paramètres → Appareils et services → Roborock Vision → Configurer** et activez **Garder les photos d'animaux**. Le dashboard reçoit une page **Animaux**. Actualisez la page de votre navigateur si elle n'apparaît pas.
2. Installez l'application **Roborock Vision Pets**, qui reconnaît les animaux. Sans elle, tout fonctionne mais vous classez toutes les photos à la main.

   [![Ajouter le dépôt à mon Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FAvataar120%2Froborock-vision)

   Ou allez dans **Paramètres → Applications → Installer une application**, ouvrez **Dépôts** dans le menu, ajoutez `https://github.com/Avataar120/roborock-vision`, puis installez **Roborock Vision Pets** et démarrez-la. La première installation prend plusieurs minutes. L'intégration trouve l'application toute seule.
3. Sur la page **Animaux**, dites qui est sur les photos : choisissez **Nouvel animal…** et donnez son nom une fois, puis choisissez-le dans la liste. Choisissez **Pas un animal** quand le robot s'est trompé.

La reconnaissance démarre quand deux animaux ont au moins 5 photos classées à la main. Une photo qui montre clairement un animal est alors classée sans rien demander. En cas de doute, un nom est proposé et vous décidez.

- L'apprentissage n'utilise que les photos que vous avez classées : ses erreurs ne sont donc jamais apprises. Touchez un animal pour vérifier ses photos et les corriger : celles classées automatiquement ont une petite baguette, et **Tout est juste** les fait toutes apprendre d'un coup.
- Avec au moins 20 photos classées à la main sur plusieurs jours, la page indique les résultats de la reconnaissance sur vos propres animaux.
- Les noms en haut de la page n'affichent que les photos d'un animal. **Sélectionner des photos** donne le même nom à plusieurs photos d'un coup.
- Deux animaux qui se ressemblent sont difficiles à distinguer : attendez-vous à plus de questions.
- Chaque robot avec caméra reçoit un capteur, **Photos d'animaux à classer**, pour une notification par exemple.
- Les 200 dernières photos de chaque animal sont gardées, en priorité celles classées à la main. Le robot doit être connecté à Home Assistant pour que ses photos soient gardées.

L'application demande un processeur 64 bits et environ 400 Mo de mémoire. Un Home Assistant installé sans applications (Container) peut aussi l'utiliser. Lancez-la sur un ordinateur de votre réseau, puis saisissez son adresse dans **Configurer**, par exemple `http://192.168.1.10:8101` :

```
docker build -t roborock-vision-pets "https://github.com/Avataar120/roborock-vision.git#main:pet_recognition"
docker run -d --restart unless-stopped -p 8101:8101 --name roborock-vision-pets roborock-vision-pets
```

Elle n'a pas de mot de passe : gardez-la sur votre réseau domestique.

### Vidéo en direct et pilotage

Le robot n'allume sa caméra que lorsque la fenêtre est ouverte. Évitez les cartes avec `camera_view: live`, qui l'allumeraient à chaque affichage du dashboard.

Maintenez une flèche pour avancer ou tourner, relâchez pour arrêter. Les flèches du clavier fonctionnent aussi. Le premier appui peut prendre quelques secondes.

- Chaque déplacement dure 0,7 seconde : le robot s'arrête seul si la connexion est perdue.
- Le robot ne bouge que si sa vidéo est ouverte.
- Le pilotage est refusé pendant un nettoyage, pour ne pas l'interrompre.
- Le robot reste où il est quand vous fermez la fenêtre.

La vidéo va directement du robot à votre navigateur, ou passe par le relais de Roborock si la connexion directe est impossible.

## Automatisations

L'action `roborock_vision.clean` lance un nettoyage avec les réglages du robot, dans certaines pièces ou partout. Les numéros de pièces sont donnés par l'action `roborock.get_maps`.

```yaml
action: roborock_vision.clean
data:
  entity_id: vacuum.mon_robot
  rooms: [16, 17]
```

Les robots capables de laver après avoir aspiré ont aussi deux sélecteurs : **Mode de nettoyage de l'application** et **Frottement**.

- Choisir un mode ne change que le mode. L'aspiration, le débit d'eau et le parcours restent ceux que le robot indique. Après SmartPlan ou un mode sans lavage, les derniers réglages indiqués sont repris. Si l'un d'eux est encore inconnu, rien n'est envoyé : choisissez le mode une fois dans l'application Roborock.
- Le robot n'indique pas le frottement. Le sélecteur montre le dernier choix fait dans Home Assistant, et reste inconnu d'ici là.
- Chaque pièce peut avoir ses propres réglages dans l'application Roborock. Le mode est alors affiché comme inconnu.

## Vie privée

- Toute personne qui peut ouvrir la caméra dans votre Home Assistant peut voir la vidéo, sans saisir le schéma. Prévenez les personnes qui vivent avec vous.
- L'intégration enregistre l'empreinte du schéma demandée par le robot, pas le schéma lui-même. Un schéma est court, son empreinte est donc facile à inverser : traitez vos sauvegardes Home Assistant comme des données sensibles.
- Les photos d'objets sont gardées en mémoire seulement. Les photos d'animaux sont gardées dans Home Assistant, et dans ses sauvegardes, seulement si vous avez activé [cette option](#reconnaître-vos-animaux). Tous les calculs se font chez vous. Elles sont supprimées avec l'intégration.
- La connexion à votre compte Roborock est enregistrée dans Home Assistant, comme celle de l'intégration officielle. Votre adresse e-mail et le code ne sont envoyés qu'à Roborock.
- L'intégration ne contacte que les serveurs de Roborock, vos robots et l'application de reconnaissance.

## Dépannage

- **Pas de caméra :** le robot n'annonce pas de vidéo en direct. Une caméra qui sert seulement à éviter les obstacles ne suffit pas.
- **La vidéo ne démarre pas :** fermez-la d'abord dans l'application Roborock, un seul spectateur est possible à la fois. Certains modèles demandent d'appuyer sur un bouton du robot.
- **Le schéma est refusé :** ouvrez **Configurer** sur l'intégration et saisissez-le à nouveau.
- **Un nouveau robot n'apparaît pas :** rechargez l'intégration.
- **L'application de reconnaissance ne répond pas :** vérifiez qu'elle est démarrée dans **Paramètres → Applications**. Les photos attendent, rien n'est perdu.
- **Toujours bloqué :** activez le journal de débogage de l'intégration, réessayez, puis ouvrez un ticket avec le journal et les diagnostics. Ils ne contiennent ni le schéma, ni son empreinte, ni votre connexion, ni les identifiants du robot.

## Crédits

La partie vidéo est basée sur [pickeld/roborock-camera](https://github.com/pickeld/roborock-camera) (MIT). Le projet utilise [python-roborock](https://github.com/Python-roborock/python-roborock), comme l'intégration de Home Assistant. Les animaux sont reconnus avec [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) et [DINOv2](https://github.com/facebookresearch/dinov2) (Apache 2.0).
