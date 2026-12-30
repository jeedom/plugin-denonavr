# Changelog Denon

>**IMPORTANT**
>
>Pour rappel s'il n'y a pas d'information sur la mise à jour, c'est que celle-ci concerne uniquement de la mise à jour de documentation, de traduction ou de texte

# Prochaine version

- Mode Heos : retour d'état (alimentation, entrée, volume, muet, mode audio), choix de l'entrée avec les noms définis dans l'amplificateur
- Mode Heos : le volume est désormais en dB, comme en mode Standard, et la commande Muet coupe réellement le son au lieu de mettre le volume à 0
- Mode Heos : choix du mode audio et état relu chaque minute
- Mode Heos : un démon écoute l'amplificateur, les changements faits à la télécommande remontent immédiatement
- Ajout de la zone 3 et de la commande Etat Muet
- Correction de la prise en compte du port configuré et de l'unité du volume (dB)
- Message explicite quand l'amplificateur est injoignable
- Un amplificateur injoignable est considéré comme éteint après deux lectures en échec, si "Peut être éteint" est coché

# 22/04/2024

- Possibilité de configurer le port surlequel joindre l'amplificateur