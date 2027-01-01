# onion_find

**Recherche simple d'adresses `.onion` indexées par [Ahmia](https://ahmia.fi), directement depuis le terminal.**

`onion_find` est un petit outil Python pensé pour Termux et Linux. Il propose un mode interactif ou une recherche en une commande et n'a besoin d'aucune dépendance Python externe.

> **Important :** cet outil interroge Ahmia sur le Web classique. Il ne fait pas transiter la recherche par Tor et ne vérifie pas la fiabilité des sites trouvés. Pour ouvrir une adresse `.onion`, utilise le [Navigateur Tor officiel](https://www.torproject.org/download/).

## Fonctionnalités

- Recherche via Ahmia.
- Mode interactif et mode commande.
- Limite de résultats et délai réseau configurables.
- Détection et dédoublonnage des adresses `.onion`.
- Python standard uniquement : aucun `pip install`.
- Compatible avec Termux et les distributions Linux disposant de Python 3.10 ou plus récent.

## Installation sur Termux

```bash
pkg update
pkg install python git
git clone https://github.com/TON-PSEUDO/onion_find.git
cd onion_find
```

Remplace `TON-PSEUDO` par ton nom d'utilisateur GitHub. Si tu as téléchargé le ZIP, extrais-le puis entre dans le dossier `onion_find`.

## Interface Web locale

Lance les deux moteurs :

```bash
python onion_find.py --web
```

Puis ouvre **http://localhost:8080** dans ton navigateur.

Choisir Ahmia uniquement :

```bash
python onion_find.py --web ahmia
```

Choisir DuckDuckGo :

```bash
python onion_find.py --web duckduckgo
```

Changer le port :

```bash
python onion_find.py --web --port 9090
```

Par défaut, le serveur écoute uniquement sur `127.0.0.1` : il est accessible depuis le même appareil. Ne le rends pas public sans ajouter une authentification et des protections adaptées.

DuckDuckGo est un moteur Web classique ; Ahmia indexe des adresses `.onion`. Cette interface ne remplace pas Tor Browser, ne fournit pas de proxy Tor et ne garantit pas la fiabilité des résultats.

## Utilisation en terminal


Mode interactif :

```bash
python onion_find.py
```

Recherche directe :

```bash
python onion_find.py "privacy"
```

Limiter à 5 résultats :

```bash
python onion_find.py --limit 5 "privacy"
```

Augmenter le délai réseau à 40 secondes :

```bash
python onion_find.py --timeout 40 "privacy"
```

Afficher l'aide :

```bash
python onion_find.py --help
```

## Tor : installation facultative

Tor n'est pas nécessaire pour rechercher sur Ahmia. Pour naviguer ensuite sur les sites `.onion`, installe le navigateur Tor depuis le site officiel :

https://www.torproject.org/download/

Sur Termux, le paquet Tor peut être installé séparément si tu en as besoin :

```bash
pkg install tor
```

## Sécurité et confidentialité

- Les résultats sont fournis par un service tiers et ne sont pas contrôlés par ce projet.
- Une adresse `.onion` trouvée n'est pas une garantie de sécurité, de légalité ou d'authenticité.
- N'entre pas de mot de passe, de donnée personnelle ou d'information bancaire sur un site inconnu.
- Évite de télécharger ou d'exécuter des fichiers provenant de sources non fiables.
- La requête de recherche est envoyée à Ahmia via une connexion Web classique ; ce script ne l'anonymise pas avec Tor.
- Respecte les lois applicables dans ton pays.

## Dépannage

| Problème | Piste |
|---|---|
| `python: command not found` | Installe Python avec `pkg install python` sur Termux. |
| Erreur réseau ou HTTP | Vérifie ta connexion et réessaie plus tard ; Ahmia peut être indisponible ou limiter les requêtes. |
| Aucun résultat | Essaie d'autres mots-clés ; l'index d'Ahmia peut ne rien contenir pour ta recherche. |

## Contribution

Les rapports de bugs et propositions d'amélioration sont les bienvenus. Ouvre une *Issue* en décrivant le problème, les étapes pour le reproduire et la version de Python utilisée.

## Licence

Aucune licence n'est encore définie. Demande l'accord de l'auteur avant de réutiliser ou redistribuer ce code.
