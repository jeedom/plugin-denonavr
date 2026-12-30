# Plugin Denon AVR

Plugin pour commander les amplificateurs Denon. Vous pourrez contrôler les entrées à utiliser, sortie de veille, mettre en veille l’amplificateur et contrôler le volume. Vous avez aussi un retour d’état indiquant si la zone est active, le niveau de volume, l’entrée selectionnée et le type audio.

# Configuration du plugin

Après téléchargement du plugin, il vous faudra simplement activer le plugin

# Configuration des équipements

La configuration des équipements Denon est accessible à partir du menu Plugins puis multimedia

Vous retrouvez ici toute la configuration de votre équipement :

-   **Nom de l’équipement Denon** : nom de votre équipement Denon,
-   **Objet parent** : indique l’objet parent auquel appartient l’équipement,
-   **Catégorie** : les catégories de l’équipement (il peut appartenir à plusieurs catégories),
-   **Activer** : permet de rendre votre équipement actif,
-   **Visible** : rend votre équipement visible sur le dashboard,
-   **IP** : IP de l’amplificateur denon
-   **Port** : port de l’amplificateur. Laissez vide pour utiliser le port par défaut (80 en mode Standard, 8080 en mode Heos),
-   **Zone** : zone à contrôler (principale, zone 2 ou zone 3),
-   **Peut être éteint** : à cocher si l’amplificateur n’est plus joignable en veille. Il est alors considéré comme éteint après deux lectures en échec (2 minutes environ en mode Heos, 30 minutes au plus en mode Standard),
-   **API Mode** : *Standard* pour les anciens modèles, *Heos* pour les modèles récents compatibles HEOS (AVC-X3700H par exemple)

> **Note**
>
> Pour pouvoir allumer l’amplificateur depuis Jeedom, son contrôle réseau doit rester actif en veille (menu Réseau de l’amplificateur)

En mode Heos, un démon reste connecté à l’amplificateur (port 23) : les changements faits à la télécommande ou en façade remontent immédiatement et peuvent déclencher des scénarios. Il ne lui envoie aucun ordre. S’il est arrêté, l’état est quand même relu chaque minute.

En dessous vous retrouvez la liste des commandes :

-   **Nom** : le nom affiché sur le dashboard,
-   **Configuration avancé** : permet d’afficher la fenêtre de configuration avancée de la commande,
-   **Options** : vous permet d’afficher ou de masquer certaines commandes et/ou d’en historiser
-   **Tester** : permet de tester la commande

> **Note**
>
> Les commandes sont générées automatiquement en fonction du modèle de votre amplificateur
