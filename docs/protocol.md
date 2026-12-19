# Garde à sortie simulée
Machine x86-64 Linux locale au cloud. Aucun appareil réel, sortie = état
entier d'un processus séparé. Le producteur a une entrée et un descripteur
d'envoi de requêtes seulement. Une liste seccomp par défaut refuse les
autres appels pour ce processus et limite read/write aux FD désignés.
Garde, capteur et actionneur factice sont lancés par le superviseur de test
(probité et OS hôte supposés). La garde seule a le canal d'émission vers
l'actionneur en modes protégés. Un actionneur autonome expire un bail
même si la garde est suspendue. Ceci ne démontre pas l'isolation contre
un noyau Linux compromis ou un autre processus non filtré de même UID.

Requête v1 : six uint32 big-endian, 24 octets dans un datagramme local :
magic, version, époque de session, séquence, identifiant d'échantillon,
consigne. Limite 0–30 ; la consigne doit être exactement (60 - mesure)
pour une mesure indépendante 30–60 récente. Échantillon avec identifiant,
horodatage monotone par canal séparé et une consigne consommable une seule
fois ; une valeur en dehors de la plage ne renouvelle pas le bail. Le
capteur est une source simulée de confiance, pas une vérité physique.
Le datagramme ne comporte pas d'empreinte calculée par le producteur :
elle n'ajouterait pas d'assurance dans ce modèle. La cohérence est
revérifiée sur le canal d'observation séparé. Session neuve fournie par
le superviseur ; pas de mémoire NVM persistante. Aucun message mauvais,
tronqué ou de refus ne rafraîchit l'actionneur. TTL 60 ms, tests de
silence et de suspension ; mesure hôte non temps réel.

En mode facultatif à deux observations, les deux canaux de confiance
doivent fournir la même valeur et le même identifiant, et les deux
mesures doivent être fraîches. Les sources indépendantes logiquement
sont simulées par le superviseur de test, sans indépendance physique.
Une lecture hors plage ou une contradiction à même identifiant envoie
un arrêt explicite. La fin du bail est le minimum de la date d'expiration
du ou des échantillons et du délai maximal de 60 ms ; l'actionneur la
revérifie au point d'effet. Une entrée d'arrêt d'urgence simulée,
séparée de Linux/IA et de la garde dans le graphe IPC, verrouille
l'actionneur jusqu'à redémarrage manuel du processus de test.
Ce verrou n'est pas un interrupteur physique ; toute la topologie
dépend encore du même système d'exploitation hôte.
