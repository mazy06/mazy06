# Actualiser les statistiques

[GitHub Actions](https://github.com/mazy06/mazy06/actions/workflows/activity.yml) lance le calcul chaque jour à 04 h 27 UTC sur un serveur GitHub. Le bouton **Run workflow** permet aussi de le déclencher à la demande depuis la branche principale. Le Mac du propriétaire peut rester éteint. Un commit est créé uniquement si les chiffres ou les dates changent.

### Accès aux statistiques

Sans secret supplémentaire, le workflow recalcule les compteurs publics sur 30 jours et conserve les derniers agrégats annuels complets avec leurs dates. Le bandeau public utilise la recherche par auteur dans les dépôts publics. Les règles de recherche et celles du graphe des contributions GitHub diffèrent.

Pour actualiser aussi le bilan annuel, créer un [jeton finement paramétré](https://github.com/settings/personal-access-tokens/new?name=mazy06-profile-stats&target_name=mazy06&contents=read&pull_requests=read&issues=read&expires_in=90) dont le propriétaire est **mazy06**. Sélectionner **All repositories** pour couvrir tous les dépôts du compte. Prévoir uniquement les droits de lecture des métadonnées, du contenu, des issues et des pull requests. Ces droits permettent de lire du code, même si les requêtes de ce projet ne consultent que les agrégats. Ne jamais coller le jeton dans le README, une conversation ou un fichier du dépôt.

Enregistrer le jeton directement dans [les secrets Actions du dépôt](https://github.com/mazy06/mazy06/settings/secrets/actions/new) sous `PROFILE_STATS_TOKEN`. Lancer le workflow et vérifier le résumé. Renouveler ce secret avant son expiration. Un jeton manquant préserve le relevé annuel précédent. Une lecture privée refusée ou des chiffres incohérents arrêtent le calcul complet. Seul le jeton éphémère fourni par GitHub au workflow sert à écrire dans le dépôt de profil.

### Contrôle local facultatif

Avec Python 3.9 ou une version ultérieure et la CLI GitHub connectée à `mazy06`, utiliser `python3 scripts/activity.py` pour recalculer tous les agrégats ou `python3 scripts/activity.py --public-only` pour limiter le calcul au bandeau public. Le script seul ne publie rien.

## Périmètre

- La période recouvre les 365 jours UTC complets précédant l’exécution. Le calendrier inclut les contributions publiques et privées comptabilisées par GitHub pour le compte.
- Les commits sont regroupés selon la visibilité actuelle des dépôts auxquels le compte a contribué. Cinq périodes de 73 jours permettent de vérifier le total sans tronquer les résultats journaliers.
- Le nombre de dépôts correspond aux dépôts possédés par le compte à la date du relevé, forks compris. La répartition par langage exclut les forks et les dépôts sans langage principal détecté. Chaque projet retenu a le même poids.
- Le calendrier montre des volumes quotidiens agrégés. Aucun nom de dépôt privé, message de commit ou fichier source privé n’est demandé par les requêtes de statistiques.
- Aucun jeton ni secret ne figure dans les fichiers du projet. Le README et son historique publient uniquement des chiffres agrégés sur le travail privé. Le workflow vérifie le nom, l’identifiant du dépôt de profil et la branche principale. Il ne se déclenche pas sur les pull requests.

## Crédits

Icônes de la section technique issues de [Devicon](https://github.com/devicons/devicon/tree/v2.17.0), avec ajustements de contraste. [Licence MIT](../assets/stack/LICENSE.txt). La bannière utilise des tracés composés avec Jersey 10 et JetBrains Mono. Les boutons et légendes utilisent Manrope.
